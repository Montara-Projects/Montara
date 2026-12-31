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
        assert post(a,path+"/cancel",dict(generation=0,session_context=me["session_context"])).status_code==200
        assert get(a,path).get_json()["state"]=="cancelled"
    finally:
        server.shutdown();server.server_close();thread.join(5)
