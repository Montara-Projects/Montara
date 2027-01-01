import hashlib
import hmac
import json
import time
from pathlib import Path

import pytest
from urano.commercial import Billing, PUBLIC, PREFIX, StripeSandbox
from urano.native_owner_app import create_native_owner_api
from urano.google_flow import OIDCSettings
from urano.session_auth import SessionStore, SESSION_COOKIE

ORIGIN = "https://montara.test"
PRICES = {p: "price_" + p for p in PUBLIC}


class Fake:
    def __init__(self):
        self.customers = {}
        self.sessions = {}
        self.subs = {}
        self.event_value = {}
        self.checkouts = 0

    def price(self, pid):
        return dict(id=pid,livemode=False,active=True,currency="eur",unit_amount=PUBLIC[pid[6:]][1],
                    recurring=dict(interval="month",interval_count=1))

    def customer(self, owner, key):
        return self.customers.setdefault(key, dict(id="cus_"+owner,livemode=False))

    def subscriptions(self, customer):
        return self.subs.get(customer, [])

    def checkout(self, customer, price, origin, key):
        self.checkouts += 1
        s = dict(id="cs_"+key,customer=customer,livemode=False,status="open",
                 url="https://checkout.stripe.com/c/pay/"+key)
        self.sessions[s["id"]] = s
        return s

    def checkout_status(self, session):
        return self.sessions[session]

    def portal(self, customer, origin):
        return dict(url="https://billing.stripe.com/p/session/"+customer)

    def event(self, body, sig):
        if sig != "valid":
            raise ValueError()
        return self.event_value


@pytest.fixture
def sandbox(tmp_path):
    fake=Fake()
    billing=Billing(tmp_path/"billing.sqlite3",fake,PRICES)
    app=create_native_owner_api(tmp_path,settings=OIDCSettings(
        client_id="test-client",client_secret="test-secret",redirect_uri=ORIGIN+"/urano/v1/google/callback",
        allowed_emails=frozenset({"test@example.test"})),
        chema_web_root=Path(__file__).resolve().parents[1]/"web",commercial_billing=billing)
    sessions=SessionStore(tmp_path/"sessions.sqlite3")
    def client(owner=None):
        c=app.test_client()
        h={"Origin":ORIGIN}
        if owner:
            issued=sessions.issue(owner)
            c.set_cookie(SESSION_COOKIE,issued.token,domain="montara.test")
            h["X-Urano-CSRF"]=issued.csrf
        return c,h
    return fake,billing,client


def post(c,h,path,data=None):
    return c.post(PREFIX+path,base_url=ORIGIN,headers=h,json=data)


def get(c,path):
    return c.get(PREFIX+path,base_url=ORIGIN)


def test_catalog_and_csrf(sandbox):
    f,b,client=sandbox
    anon,h=client()
    catalog = get(anon,"/plans").json
    assert [p["cents"] for p in catalog["plans"]]==[1499,2999,4990]
    assert [p["storage_bytes"] for p in catalog["plans"]]==[50_000_000_000,130_000_000_000,200_000_000_000]
    assert catalog["trial"]["lifetime_trial"]
    assert "developer" not in json.dumps(catalog)
    assert post(anon,h,"/checkout",{"plan":"starter"}).status_code==401
    a,h=client("a")
    assert post(a,{},"/checkout",{"plan":"starter"}).status_code==403
    assert post(a,h,"/checkout",{"plan":"divider"}).status_code==400
    assert post(a,h,"/checkout",{"plan":"starter","amount":1}).status_code==400
    assert f.checkouts==0


def test_checkout_status_and_owner(sandbox):
    f,b,client=sandbox
    a,h=client("a")
    d,dh=client("b")
    one=post(a,h,"/checkout",{"plan":"starter"})
    assert one.status_code==200
    assert post(a,h,"/checkout",{"plan":"starter"}).json==one.json
    assert f.checkouts==1
    assert post(a,h,"/checkout",{"plan":"pro"}).status_code==409
    assert not get(a,"/account?checkout=returned").json["paid"]
    assert get(d,"/account").json["subscription"]=="none"
    assert post(d,dh,"/portal").status_code==400
    f.subs["cus_a"]=[dict(id="sub_a",livemode=False,customer="cus_a",status="active",
                         items=dict(data=[dict(price=dict(id="price_starter"),quantity=1)]),
                         latest_invoice=dict(status="paid",amount_paid=1499,currency="eur"))]
    assert get(a,"/account").json["paid"] is True
    assert post(a,h,"/checkout",{"plan":"pro"}).status_code==409
    assert post(a,h,"/portal").json["url"].endswith("cus_a")
    f.subs["cus_a"][0]["status"]="past_due"
    assert not get(a,"/account").json["paid"]
    f.subs["cus_a"][0]["status"]="canceled"
    session=next(iter(f.sessions.values()))
    session.update(status="complete",subscription="sub_a")
    assert post(a,h,"/checkout",{"plan":"pro"}).status_code==200
    assert f.checkouts==2


def test_webhook_replay_and_live_rejected(sandbox):
    f,b,client=sandbox
    a,h=client("a")
    post(a,h,"/checkout",{"plan":"starter"})
    obj=next(iter(f.sessions.values()))
    f.event_value=dict(id="evt_1",livemode=False,type="checkout.session.expired",data={"object":obj})
    assert post(a,{},"/webhook",{}).status_code==400
    f.event_value["livemode"]=True
    assert post(a,{"Stripe-Signature":"valid"},"/webhook",{}).status_code==400
    f.event_value["livemode"]=False
    obj["status"]="expired"
    for _ in range(2):
        assert post(a,{"Stripe-Signature":"valid"},"/webhook",{}).status_code==200
    with b.db() as db:
        assert db.execute("SELECT COUNT(*) FROM event").fetchone()[0]==1
    assert post(a,h,"/checkout",{"plan":"plus"}).status_code==200


def test_real_sdk_signature():
    sdk=StripeSandbox("sk_test_dummy","whsec_testing")
    payload=json.dumps(dict(id="evt_signed",object="event",livemode=False,type="invoice.paid",data={"object":{}}))
    now=int(time.time())
    mac=hmac.new(b"whsec_testing",f"{now}.{payload}".encode(),hashlib.sha256).hexdigest()
    event=sdk.event(payload.encode(),f"t={now},v1={mac}")
    assert isinstance(event,dict) and event["id"]=="evt_signed" and isinstance(event["data"],dict)
    with pytest.raises(ValueError):
        sdk.event(payload.encode(),f"t={now},v1=bad")
    with pytest.raises(ValueError):
        StripeSandbox("sk_live_dummy","whsec_testing")


def test_bad_catalog(tmp_path):
    f=Fake()
    f.price=lambda p: {"id":p,"livemode":True}
    with pytest.raises(ValueError):
        Billing(tmp_path/"test.sqlite3",f,PRICES)


def test_managed_plan_follows_verified_events_and_risk_hold(sandbox):
    f,b,client=sandbox
    a,h=client("a")
    assert b.managed_plan("a") is None
    assert post(a,h,"/checkout",{"plan":"starter"}).status_code==200
    assert b.managed_plan("a")=="free"
    sub=dict(id="sub_a",livemode=False,customer="cus_a",status="active",
             items=dict(data=[dict(price=dict(id="price_starter"),quantity=1)]),
             latest_invoice=dict(status="paid",amount_paid=1499,currency="eur"))
    f.subs["cus_a"]=[sub]
    def event(n,name,obj):
        f.event_value=dict(id="evt_"+str(n),livemode=False,type=name,data={"object":obj})
        assert post(a,{"Stripe-Signature":"valid"},"/webhook",{}).status_code==200
    event(1,"invoice.paid",{"customer":"cus_a"})
    assert b.managed_plan("a")=="starter"
    sub["items"]["data"][0]["price"]["id"]="price_plus"
    sub["latest_invoice"].update(amount_paid=1500,billing_reason="subscription_update")
    event(2,"customer.subscription.updated",{"customer":"cus_a"})
    assert b.managed_plan("a")=="plus"
    sub["status"]="past_due"
    event(3,"invoice.payment_failed",{"customer":"cus_a"})
    assert b.managed_plan("a")=="free"
    sub["status"]="active"
    sub["latest_invoice"].update(amount_paid=2999,billing_reason="subscription_cycle")
    event(4,"invoice.paid",{"customer":"cus_a"})
    assert b.managed_plan("a")=="plus"
    sub["status"]="canceled"
    event(5,"customer.subscription.deleted",{"customer":"cus_a"})
    # Late payment notification cannot restore a canceled subscription.
    event(6,"invoice.paid",{"customer":"cus_a"})
    assert b.managed_plan("a")=="free"
    sub["status"]="active"
    event(7,"customer.subscription.updated",{"customer":"cus_a"})
    f.charge=lambda cid:dict(id=cid,customer="cus_a",livemode=False)
    event(8,"charge.refunded",{"id":"ch_a"})
    event(9,"invoice.paid",{"customer":"cus_a"})
    assert b.managed_plan("a")=="free"
    assert b.status("a")["subscription"]=="review"
    assert b.managed_plan("other") is None


def test_authenticated_billing_controls_gateway_quota(tmp_path):
    import uuid
    from urano.commercial_owner_ledger import OwnerLedger
    from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
    from urano.project_catalog import ProjectCatalog
    f=Fake();b=Billing(tmp_path/"billing.sqlite3",f,PRICES)
    ledger=OwnerLedger(tmp_path/"commercial.sqlite3")
    owner=str(uuid.uuid4());manual=str(uuid.uuid4())
    ledger.assign(manual,"developer")
    calls=[]
    def media(*args):
        calls.append(args[-2]);return dict(ok=True,quota_bytes=60_000_000_000)
    def connect(*args):
        raise OSError("fixture worker intentionally unavailable")
    app=create_native_owner_api(tmp_path,settings=OIDCSettings(
        client_id="test",client_secret="test",redirect_uri=ORIGIN+"/urano/v1/google/callback",
        allowed_emails=frozenset({"qa@example.test"})),
        chema_web_root=Path(__file__).resolve().parents[1]/"web",
        commercial_billing=b,commercial_ledger=ledger,commercial_limits=True,
        media_worker=media,connect_worker=connect)
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/"projects.sqlite3"))
    registry.reserve_new(owner)
    issued=SessionStore(tmp_path/"sessions.sqlite3").issue(owner)
    c=app.test_client();c.set_cookie(SESSION_COOKIE,issued.token,domain="montara.test")
    h={"Origin":ORIGIN,"X-Urano-CSRF":issued.csrf,"X-Montara-Engine-Generation":"1"}
    assert post(c,h,"/checkout",{"plan":"starter"}).status_code==200
    account="/urano/v1/native/commercial-ui/account"
    assert c.get(account,base_url=ORIGIN).json["plan"]["id"]=="free"
    customer="cus_"+owner
    f.subs[customer]=[dict(id="sub_test",livemode=False,customer=customer,status="active",
        items=dict(data=[dict(price=dict(id="price_starter"),quantity=1)]),
        latest_invoice=dict(status="paid",amount_paid=1499,currency="eur"))]
    def event(n):
        f.event_value=dict(id="evt_"+str(n),livemode=False,type="invoice.paid",data={"object":{"customer":customer}})
        assert post(c,{"Stripe-Signature":"valid"},"/webhook",{}).status_code==200
    event(1)
    assert c.get(account,base_url=ORIGIN).json["plan"]["id"]=="starter"
    def upload():
        return c.post("/urano/v1/native/rpc/montara/uploads",base_url=ORIGIN,headers=h,
          json={"name":"audio.m4a","size":20,"fingerprint":"a"*64})
    assert upload().status_code==413 # 60 GB exceeds Starter's 50 GB
    assert calls==["quota-admission"]
    f.subs[customer][0]["items"]["data"][0]["price"]["id"]="price_plus"
    f.subs[customer][0]["latest_invoice"]["amount_paid"]=2999
    event(2)
    assert c.get(account,base_url=ORIGIN).json["plan"]["id"]=="plus"
    assert upload().status_code!=413 # 60 GB permitted; fixture worker itself deliberately unavailable
    assert ledger.plan(manual)=="developer"


def test_sdk17_normalizes_nested_api_objects(monkeypatch):
    from types import SimpleNamespace as NS
    import stripe
    sdk=StripeSandbox("rk_test_dummy","whsec_testing")
    def obj(data):
        return stripe.StripeObject.construct_from(data, "rk_test_dummy")
    price=obj({"id":"price_example","recurring":{"interval":"month"}})
    sub=obj({"id":"sub_example","items":{"data":[{"price":{"id":"price_example"}}]}})
    checkout=obj({"id":"cs_test_example","url":"https://checkout.stripe.com/example"})
    sdk.client=NS(v1=NS(
        prices=NS(retrieve=lambda *a:price),
        customers=NS(create=lambda *a,**kw:obj({"id":"cus_example"})),
        subscriptions=NS(list=lambda *a: NS(auto_paging_iter=lambda:iter([sub]))),
        checkout=NS(sessions=NS(create=lambda *a,**kw:checkout,retrieve=lambda *a:checkout)),
        billing_portal=NS(sessions=NS(create=lambda *a:obj({"url":"https://billing.stripe.com/example"}))),
        charges=NS(retrieve=lambda *a:obj({"id":"ch_example"}))))
    assert sdk.price("price_example").get("recurring").get("interval")=="month"
    assert sdk.customer("owner","key").get("id")=="cus_example"
    assert sdk.subscriptions("cus_example")[0]["items"]["data"][0]["price"].get("id")=="price_example"
    assert sdk.checkout("cus_example","price_example",ORIGIN,"key").get("id")=="cs_test_example"
    assert sdk.checkout_status("cs_test_example").get("id")=="cs_test_example"
    assert sdk.portal("cus_example",ORIGIN).get("url").startswith("https://billing.stripe.com/")
    assert sdk.charge("ch_example").get("id")=="ch_example"


def test_main_portal_explicit_configuration():
    from types import SimpleNamespace as NS
    from urano.modular_product_billing import MAIN_SANDBOX_PORTAL
    import stripe
    calls=[]
    def create(params):
        calls.append(params)
        return stripe.StripeObject.construct_from({"url":"https://billing.stripe.com/example"},"rk_test_fixture")
    sdk=StripeSandbox("rk_test_fixture","whsec_fixture",return_path="/urano/v1/public/",integration_identifier="montara-core-qwvkmhps",portal_configuration=MAIN_SANDBOX_PORTAL)
    sdk.client=NS(v1=NS(billing_portal=NS(sessions=NS(create=create))))
    sdk.portal("cus_fixture",ORIGIN)
    assert calls==[{"customer":"cus_fixture","return_url":ORIGIN+"/urano/v1/public/","configuration":MAIN_SANDBOX_PORTAL}]


def test_main_staged_key_private_and_sandbox_only(tmp_path):
    from tools.provision_main_sandbox import load_stripe_key,save
    path=tmp_path/"stripe-key.json"
    save(path,{"key":"rk_test_fixture"})
    assert load_stripe_key(path)=="rk_test_fixture"
    with pytest.raises(FileExistsError):save(path,{"key":"rk_test_other"})
    path.chmod(0o644)
    with pytest.raises(ValueError,match="private"):load_stripe_key(path)
    path.unlink()
    save(path,{"key":"sk_live_fixture"})
    with pytest.raises(ValueError,match="restricted"):load_stripe_key(path)


def test_main_checkout_preserves_eur_no_adaptive_pricing():
    from types import SimpleNamespace as NS
    import stripe
    calls=[]
    def create(params,**kw):
        calls.append(params)
        return stripe.StripeObject.construct_from({"id":"cs_test_fixture"},"rk_test_fixture")
    sdk=StripeSandbox("rk_test_fixture","whsec_fixture",automatic_tax=True,return_path="/urano/v1/public/",integration_identifier="montara-core-qwvkmhps")
    sdk.client=NS(v1=NS(checkout=NS(sessions=NS(create=create))))
    sdk.checkout("cus_fixture","price_fixture",ORIGIN,"key")
    assert calls[0]["adaptive_pricing"]=={"enabled":False}
    assert calls[0]["automatic_tax"]=={"enabled":True}
    assert "payment_method_types" not in calls[0]
