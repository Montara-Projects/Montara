"""Acceptance of first local JM/Core seam. Provider is test-only, no billing."""
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from http.cookies import SimpleCookie
import base64
import hashlib
import secrets
import threading
from uuid import uuid4

import pytest
from montara_core.api.authenticated import create_authenticated_server, SESSION
from montara_core.application.identity import AuthenticationService, AuthError
from montara_core.bootstrap.config import Config
from montara_core.bootstrap.core import build_core
from urano.modular_core_preview import build_local_preview
from urano.commercial_owner_ledger import OwnerLedger

ORIGIN="https://montara.test"
WEB=Path(__file__).resolve().parents[1]/"web"
ACCOUNT="/urano/v1/native/commercial-ui/account"


class FixtureProvider:
    def __init__(self):
        self.codes={}
    def authorization_url(self,state,nonce,challenge):
        return "https://idp.test/authorize?"+urlencode(dict(state=state,nonce=nonce,challenge=challenge))
    def issue(self,url,subject):
        query=parse_qs(urlsplit(url).query)
        code=secrets.token_urlsafe(24)
        self.codes[code]=(query["challenge"][0],query["nonce"][0],subject)
        return query["state"][0],code
    def exchange(self,code,verifier,nonce):
        value=self.codes.pop(code,None)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        if value is None or value[:2]!=(challenge,nonce):
            raise AuthError("invalid fixture credential")
        return "https://idp.test",value[2]


@pytest.fixture
def system(tmp_path):
    config=Config(sqlite_path=tmp_path/"core.db")
    core=build_core(config)
    provider=FixtureProvider()
    auth=AuthenticationService(core.identity,provider)
    server=create_authenticated_server(0,ORIGIN,core,auth)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    plans=OwnerLedger(tmp_path/"commercial.db")
    app=build_local_preview(WEB,ORIGIN,auth=auth,core_server=server,plan_resolver=plans.optional_plan)
    try:
        yield app,core,provider,plans,config,auth,server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def get(client,path,**kwargs):
    return client.get(path,base_url=ORIGIN,**kwargs)


def post(client,path,body,**kwargs):
    return client.post(path,base_url=ORIGIN,json=body,headers={"Origin":ORIGIN},**kwargs)


def sign_in(system,subject,plan):
    app,core,provider,plans,*_=system
    client=app.test_client()
    begin=get(client,"/auth/login")
    assert begin.status_code==303
    state,code=provider.issue(begin.location,subject)
    end=get(client,"/auth/callback?"+urlencode(dict(state=state,code=code)))
    assert end.status_code==303
    assert end.location=="/urano/v1/public/"
    cookie=SimpleCookie()
    for header in end.headers.getlist("Set-Cookie"):cookie.load(header)
    assert cookie[SESSION]["secure"] and cookie[SESSION]["httponly"]
    me=get(client,"/api/me")
    assert me.status_code==200
    info=me.get_json()
    if plan is not None:plans.assign(info["account_id"],plan)
    return client,info


def test_guest_real_jm_ui_no_legacy_authority(system):
    app,*_=system
    client=app.test_client()
    page=get(client,"/urano/v1/public/")
    assert page.status_code==200
    assert b'data-platform="reel"' in page.data and b'data-platform="youtube"' in page.data
    assert b'href="/auth/login"' in page.data and b'/urano/v1/google/start' not in page.data
    assert b'id="coreProjectPanel" hidden' in page.data
    assert get(client,"/urano/v1/public/assets/core-projects.js").status_code==200
    assert get(client,"/api/me").status_code==401
    assert get(client,ACCOUNT).status_code==401
    assert get(client,"/urano/v1/native/").status_code==404
    assert get(client,"/api/jobs").status_code==404


def test_core_session_and_catalogue_same_owner_and_hidden_plan(system):
    a,info_a=sign_in(system,"alice","starter")
    b,info_b=sign_in(system,"bob","developer")
    assert info_a["account_id"]!=info_b["account_id"]
    paid=get(a,ACCOUNT).get_json()
    assert paid["plan"]["id"]=="starter" and paid["plan"]["storage_bytes"]==50_000_000_000
    assert [p["id"] for p in paid["plans"]]==["starter","plus","pro"]
    assert paid["checkout_enabled"] is False and paid["enforcement"] is False
    dev=get(b,ACCOUNT).get_json()
    assert dev["private_plan"] is True and dev["plan"] is None
    assert "developer" not in [p["id"] for p in dev["plans"]]


def test_project_create_cross_owner_and_persistence(system):
    a,info_a=sign_in(system,"alice","starter")
    b,info_b=sign_in(system,"bob","plus")
    saved=post(a,"/api/projects",dict(name="Concert A",session_context=info_a["session_context"]))
    assert saved.status_code==201,saved.data
    project=saved.get_json()
    assert project["owner_id"]==info_a["account_id"]
    assert get(a,"/api/projects").get_json()==[project]
    assert get(b,"/api/projects").get_json()==[]
    foreign=get(b,"/api/projects/"+project["id"])
    missing=get(b,"/api/projects/"+str(uuid4()))
    assert foreign.status_code==missing.status_code==404
    assert foreign.get_json()==missing.get_json()
    reopened=build_core(system[4])
    assert reopened.projects.get_project(info_a["account_id"],project["id"]).name=="Concert A"


def test_csrf_and_actor_injection_rejected(system):
    a,info_a=sign_in(system,"alice","free")
    _,info_b=sign_in(system,"bob","pro")
    assert post(a,"/api/projects",dict(name="No",session_context=info_b["session_context"])).status_code==409
    assert post(a,"/api/projects",dict(name="No",session_context=info_a["session_context"],owner_id=info_b["account_id"])).status_code==400
    assert a.post("/api/projects",base_url=ORIGIN,json=dict(name="No",session_context=info_a["session_context"]),headers={"Origin":"https://evil.test"}).status_code==403
    assert get(a,"/api/projects").get_json()==[]


def test_logout_invalidates_both_surfaces(system):
    a,info=sign_in(system,"alice","free")
    assert post(a,"/auth/logout",dict(session_context=info["session_context"])).status_code==303
    assert get(a,"/api/me").status_code==401
    assert get(a,ACCOUNT).status_code==401


def test_legacy_cookie_and_forged_header_not_accepted(system):
    client=system[0].test_client()
    client.set_cookie("__Host-montara-urano","legacy",domain="montara.test")
    assert get(client,ACCOUNT,headers={"X-Owner-ID":"admin"}).status_code==401
    assert get(client,"/api/me",headers={"X-Owner-ID":"admin"}).status_code==401
    assert client.get("/api/me",base_url="https://evil.test").status_code==403


def test_unassigned_plan_has_no_entitlement(system):
    a,info=sign_in(system,"alice",None)
    result=get(a,ACCOUNT)
    assert result.status_code==200
    assert result.get_json()["plan"] is None


def test_public_domain_is_refused(system):
    _,_,_,plans,_,auth,server=system
    with pytest.raises(ValueError,match="isolated"):
        build_local_preview(WEB,"https://montara.media",auth=auth,core_server=server,plan_resolver=plans.optional_plan)
