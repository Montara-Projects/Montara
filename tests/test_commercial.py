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
                         latest_invoice=dict(status="paid",amount_paid=1499))]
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
    assert sdk.event(payload.encode(),f"t={now},v1={mac}")["id"]=="evt_signed"
    with pytest.raises(ValueError):
        sdk.event(payload.encode(),f"t={now},v1=bad")
    with pytest.raises(ValueError):
        StripeSandbox("sk_live_dummy","whsec_testing")


def test_bad_catalog(tmp_path):
    f=Fake()
    f.price=lambda p: {"id":p,"livemode":True}
    with pytest.raises(ValueError):
        Billing(tmp_path/"test.sqlite3",f,PRICES)
