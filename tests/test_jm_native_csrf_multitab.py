"""Native Owner refresh is stable across tabs, without loosening any guard."""
import time
from concurrent.futures import ThreadPoolExecutor
from urano.session_auth import SESSION_COOKIE
from test_native_owner_app_assembly import NativeOwnerAppAssemblyTests as Assembly, ORIGIN

class TestNativeCsrfMultitab(Assembly):
    def client_for(self, issued):
        client=self.app.test_client()
        client.set_cookie(SESSION_COOKIE,issued.token,domain="montara.test")
        return client

    def refresh(self,client):
        response=client.post("/urano/v1/session/refresh",base_url=ORIGIN,
                             headers={"Origin":ORIGIN})
        assert response.status_code==200
        assert "no-store" in response.headers["Cache-Control"]
        return response.json["csrf"]

    def test_second_tab_does_not_invalidate_first_tab(self):
        issued=self.sessions.issue("owner-a")
        first,second=self.client_for(issued),self.client_for(issued)
        a=self.refresh(first)
        b=self.refresh(second)
        headers={"Origin":ORIGIN,"X-Urano-CSRF":a,"X-Montara-Engine-Generation":"1"}
        # No registered workspace: authorized routes reach 409, not 403.
        for method,path,body in (
            ("GET","montara/companion/version",None),
            ("POST","montara/uploads",{"name":"sample.wav","size":1000}),
            ("POST","montara/uploads/"+"b"*32+"/finish",{}),
        ):
            response=first.open("/urano/v1/native/rpc/"+path,method=method,
                                base_url=ORIGIN,headers=headers,json=body)
            assert response.status_code==409,(path,response.status_code,response.json)
        assert a==b
        assert self.sessions.verify(issued.token).matches_csrf(a)
        assert self.sessions.verify(issued.token).expires_at==issued.expires_at
        assert len(self.calls)==0
        assert first.post("/urano/v1/native/ensure",base_url=ORIGIN,headers=headers).status_code==200

    def test_native_csrf_is_session_bound_and_does_not_extend_expiry(self):
        issued=self.sessions.issue("owner-a")
        other=self.sessions.issue("owner-b")
        a=self.refresh(self.client_for(issued))
        b=self.refresh(self.client_for(other))
        assert a!=b and a!=issued.csrf and a!=issued.token
        assert not self.sessions.verify(other.token).matches_csrf(a)
        headers={"Origin":ORIGIN,"X-Urano-CSRF":a}
        assert self.client_for(other).post("/urano/v1/native/ensure",base_url=ORIGIN,headers=headers).status_code==403
        assert not self.calls
        expired=self.sessions.issue("owner-a",ttl_seconds=1,now=int(time.time())-2)
        assert self.client_for(expired).post("/urano/v1/session/refresh",base_url=ORIGIN,headers={"Origin":ORIGIN}).status_code==401
        self.sessions.revoke(issued.token)
        assert self.client_for(issued).post("/urano/v1/session/refresh",base_url=ORIGIN,headers={"Origin":ORIGIN}).status_code==401

    def test_concurrent_native_refresh_and_origin(self):
        issued=self.sessions.issue("owner-a")
        with ThreadPoolExecutor(max_workers=4) as pool:
            tokens=list(pool.map(lambda _: self.refresh(self.client_for(issued)),range(12)))
        assert len(set(tokens))==1
        assert self.sessions.verify(issued.token).matches_csrf(tokens[0])
        assert self.client_for(issued).post("/urano/v1/session/refresh",base_url=ORIGIN,headers={"Origin":"https://attacker.example"}).status_code==403
        assert self.sessions.verify(issued.token).matches_csrf(tokens[0])
        assert self.sessions.verify(issued.token).expires_at==issued.expires_at
