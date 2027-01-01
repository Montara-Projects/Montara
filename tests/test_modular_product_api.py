from uuid import uuid4
from threading import Thread
from montara_core.api.authenticated import create_authenticated_server
from montara_core.application.identity import AuthenticationService
from montara_core.application.projects import ProjectService
from montara_core.application.jobs import JobService
from montara_core.bootstrap.core import CoreServices
from urano.modular_core_preview import build_local_preview
from test_modular_core_preview import FixtureProvider, ORIGIN, WEB, ACCOUNT, get, post, sign_in
from test_modular_product_authority import setup,payload
from urllib.parse import urlencode

def test_authenticated_product_api(tmp_path):
    store,now,account=setup(tmp_path)
    owner,project,ids=account("pro")
    provider=FixtureProvider()
    auth=AuthenticationService(store,provider)
    # Same Core store for auth, projects and product admission; no legacy session.
    services=CoreServices(ProjectService(store),JobService(store),None,None,store)
    server=create_authenticated_server(0,ORIGIN,services,auth)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    app=build_local_preview(WEB,ORIGIN,auth=auth,core_server=server,plan_resolver=lambda _:None,product_store=store)
    def login(subject):
        client=app.test_client()
        state,code=provider.issue(get(client,"/auth/login").location,subject)
        assert get(client,"/auth/callback?"+urlencode(dict(state=state,code=code))).status_code==303
        me=get(client,"/api/me").get_json()
        return client,me
    try:
        # setup owner used https://idp.test and "pro"; FixtureProvider same issuer.
        a,me=login("pro");assert me["account_id"]==owner
        b,other=login("unrelated")
        assert get(a,ACCOUNT).get_json()["plan"]["id"]=="pro"
        store.set_product_entitlement(owner,"plus","month")
        assert get(a,ACCOUNT).get_json()["plan"]["id"]=="plus"
        store.set_product_entitlement(owner,"pro","month")
        route="/api/product/projects/"+project+"/jobs"
        body=dict(key="http",kind="push",recipe=payload(ids,1080),session_context=me["session_context"])
        assert post(b,route,{**body,"session_context":other["session_context"]}).status_code==404
        assert post(a,route,{**body,"plan":"developer"}).status_code==400
        assert post(a,route,{**body,"session_context":other["session_context"]}).status_code==401
        accepted=post(a,route,body);assert accepted.status_code==202,accepted.data
        job=accepted.get_json()["id"]
        path="/api/product/jobs/"+job
        assert get(a,path).get_json()["state"]=="queued"
        assert get(b,path).status_code==404
        assert get(a,path+"/download").status_code==409
        assert get(a,path+"/play").status_code==409
        assert get(b,path+"/play").status_code==404
        assert post(a,path+"/cancel",dict(generation=0,session_context=me["session_context"])).status_code==200
        assert get(a,path).get_json()["state"]=="cancelled"
    finally:
        server.shutdown();server.server_close();thread.join(5)

def test_authenticated_real_media_import(tmp_path):
    import os
    from pathlib import Path
    import pytest
    root=os.getenv("MONTARA_REAL_INPUT")
    if not root:pytest.skip("authorized real QA media required")
    root=Path(root)
    store,now,account=setup(tmp_path)
    owner,project,_=account("pro")
    provider=FixtureProvider();auth=AuthenticationService(store,provider)
    services=CoreServices(ProjectService(store),JobService(store),None,None,store)
    server=create_authenticated_server(0,ORIGIN,services,auth)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    app=build_local_preview(WEB,ORIGIN,auth=auth,core_server=server,plan_resolver=lambda _:None,product_store=store)
    def login(subject):
        client=app.test_client()
        state,code=provider.issue(get(client,"/auth/login").location,subject)
        assert get(client,"/auth/callback?"+urlencode(dict(state=state,code=code))).status_code==303
        return client,get(client,"/api/me").get_json()["session_context"]
    try:
        a,ctx=login("pro");b,other=login("unrelated")
        route="/api/product/projects/"+project+"/sources"
        def upload(client,context,data):
            return client.post(route,base_url=ORIGIN,data=data,content_type="application/octet-stream",
                headers={"Origin":ORIGIN,"X-Montara-Session-Context":context})
        photo=(root/"photo-1.jpg").read_bytes()
        audio=(root/"original.m4a").read_bytes()
        assert upload(b,other,photo).status_code==404
        assert upload(a,other,photo).status_code==401
        first=upload(a,ctx,photo);assert first.status_code==201,first.data
        second=upload(a,ctx,audio);assert second.status_code==201,second.data
        assert first.json["kind"]=="photo" and second.json["kind"]=="audio"
        assert second.json["duration_ms"]>19000
        assert get(b,route).status_code==404
        assert len(get(a,route).json)==5
        assert upload(a,ctx,b"not media").status_code==400
        assert len(get(a,route).json)==5
        store._storage_policy=lambda *args:False
        assert upload(a,ctx,photo).status_code==409
        assert not list(store.source_root.glob(".incoming-*"))
    finally:
        server.shutdown();server.server_close();thread.join(5)

def test_core_billing_sandbox_lifecycle(tmp_path):
    import time, hashlib, hmac, json
    import pytest
    from montara_core.domain.jobs import TransitionError, JobState
    from test_commercial import Fake,PRICES
    from urano.commercial import Billing, StripeSandbox
    store,now,account=setup(tmp_path)
    owner,project,ids=account("free")
    fake=Fake()
    # Real Stripe SDK signature verification against a generated fixture secret.
    # Provider state is mocked; this is not a delivered Sandbox webhook.
    sdk=StripeSandbox("rk_test_unit_fixture","whsec_unit_fixture")
    fake.event=sdk.event
    billing=Billing(tmp_path/"billing.sqlite",fake,PRICES)
    provider=FixtureProvider();auth=AuthenticationService(store,provider)
    services=CoreServices(ProjectService(store),JobService(store),None,None,store)
    server=create_authenticated_server(0,ORIGIN,services,auth)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    app=build_local_preview(WEB,ORIGIN,auth=auth,core_server=server,plan_resolver=lambda _:None,product_store=store,product_billing=billing)
    try:
        a=app.test_client()
        state,code=provider.issue(get(a,"/auth/login").location,"free")
        assert get(a,"/auth/callback?"+urlencode(dict(state=state,code=code))).status_code==303
        ctx=get(a,"/api/me").json["session_context"]
        prefix="/api/product/billing"
        assert post(a,prefix+"/checkout",dict(plan="developer",session_context=ctx)).status_code==400
        assert post(a,prefix+"/checkout",dict(plan="starter",session_context=ctx)).status_code==200
        assert store.product_plan(owner)=="free"
        customer="cus_"+owner;start=int(time.time())-100
        sub=dict(id="sub_test",livemode=False,customer=customer,status="active",
            items=dict(data=[dict(price=dict(id="price_starter"),quantity=1,current_period_start=start,current_period_end=start+2592000)]),
            latest_invoice=dict(status="paid",amount_paid=1499,currency="eur"))
        fake.subs[customer]=[sub]
        def event(n,kind,obj,signature="valid"):
            body=json.dumps(dict(id="evt_"+str(n),object="event",livemode=False,type=kind,data={"object":obj})).encode()
            timestamp=int(time.time())
            sig=hmac.new(sdk.secret.encode(),str(timestamp).encode()+b"."+body,hashlib.sha256).hexdigest()
            header=f"t={timestamp},v1={sig}" if signature=="valid" else f"t={timestamp},v1={'0'*64}"
            return a.post(prefix+"/webhook",base_url=ORIGIN,data=body,content_type="application/json",headers={"Stripe-Signature":header})
        assert event(1,"invoice.paid",{"customer":customer},"bad").status_code==400
        assert store.product_plan(owner)=="free"
        # A signed event is retryable if Core temporarily cannot commit.
        original_apply=store.set_product_entitlement
        def unavailable(*args):raise ValueError("simulated Core unavailable")
        store.set_product_entitlement=unavailable
        try:assert event(1,"invoice.paid",{"customer":customer}).status_code==503
        finally:store.set_product_entitlement=original_apply
        assert store.product_plan(owner)=="free"
        assert event(1,"invoice.paid",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="starter"
        assert get(a,ACCOUNT).json["plan"]["id"]=="starter"
        assert event(1,"invoice.paid",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="starter"
        # Server admission uses the verified plan for both quotas and queue rank.
        store.check_product_upload(owner,project,900_000_000)
        with pytest.raises(TransitionError):store.check_product_upload(owner,project,1_000_000_001)
        for n in range(4):
            job=store.submit_product(owner,project,"starter-use-"+str(n),"push",payload(ids,1080))
            now[0]+=120
            claim=store.claim_product();assert claim.attempt.job_id==job.id and claim.plan=="starter"
            store.output_path(claim).write_bytes(b"billing-fixture")
            store.finish_product(claim,duration_ms=30000)
        with pytest.raises(TransitionError):store.submit_product(owner,project,"starter-over","push",payload(ids,1080))
        # Duplicate delivery does not reset the cycle or production allowance.
        assert event(1,"invoice.paid",{"customer":customer}).status_code==200
        with pytest.raises(TransitionError):store.submit_product(owner,project,"starter-duplicate","push",payload(ids,1080))
        # A new verified billing period renews the allowance.
        sub["items"]["data"][0]["current_period_start"]=start+50
        sub["items"]["data"][0]["current_period_end"]=start+50+2592000
        assert event(10,"invoice.paid",{"customer":customer}).status_code==200
        queued=store.submit_product(owner,project,"renewal","push",payload(ids,1080))
        sub["status"]="past_due"
        assert event(2,"invoice.payment_failed",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="free"
        now[0]+=120
        assert store.claim_product() is None
        assert store.get(owner,queued.id).state==JobState.CANCELLED
        with pytest.raises(TransitionError):store.check_product_upload(owner,project,900_000_000)
        with pytest.raises(TransitionError):store.submit_product(owner,project,"unpaid","push",payload(ids,1080))
        # Out-of-order paid delivery cannot resurrect an unpaid account.
        assert event(1,"invoice.paid",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="free"
        sub["status"]="active";sub["items"]["data"][0]["price"]["id"]="price_plus"
        sub["latest_invoice"]["amount_paid"]=2999
        assert event(3,"invoice.paid",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="plus"
        sub["status"]="canceled"
        assert event(4,"customer.subscription.deleted",{"customer":customer}).status_code==200
        assert store.product_plan(owner)=="free"
    finally:
        server.shutdown();server.server_close();thread.join(5)
