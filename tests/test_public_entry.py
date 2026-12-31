from pathlib import Path
from urano.native_owner_app import create_native_owner_api
from urano.google_flow import OIDCSettings
from urano.session_auth import SessionStore,SESSION_COOKIE
ORIGIN='https://montara.test'
WEB=Path(__file__).resolve().parents[1]/'web'
def test_guest_browse_without_worker_and_private_routes_stay_private(tmp_path):
    calls=[]
    app=create_native_owner_api(tmp_path,settings=OIDCSettings('test-client','test-secret',ORIGIN+'/urano/v1/google/callback',frozenset({'a@example.test'})),chema_web_root=WEB,ensure_worker=lambda *a:calls.append(a),public_entry=True)
    c=app.test_client()
    root=c.get('/',base_url=ORIGIN)
    assert root.location=='/urano/v1/public/'
    page=c.get(root.location,base_url=ORIGIN)
    assert page.status_code==200
    for marker in (b'data-intent="music"',b'data-platform="reel"',b'data-platform="youtube"',b'guestAuth',b'guestLogin'):
        assert marker in page.data
    assert b'type="file"' not in page.data and b'owner-bridge.js' not in page.data and b'test-secret' not in page.data
    assert c.get('/urano/v1/public/assets/montara.css',base_url=ORIGIN).status_code==200
    assert c.get('/urano/v1/public/assets/montara.js',base_url=ORIGIN).status_code==404
    assert c.get('/urano/v1/native/montara.js',base_url=ORIGIN).status_code==401
    assert c.get('/urano/v1/native/',base_url=ORIGIN).location=='/'
    assert c.post('/urano/v1/native/ensure',base_url=ORIGIN,headers={'Origin':ORIGIN}).status_code==401
    assert not calls
    issued=SessionStore(tmp_path/'sessions.sqlite3').issue('owner-a')
    c.set_cookie(SESSION_COOKIE,issued.token,domain='montara.test')
    assert c.get('/',base_url=ORIGIN).location=='/urano/v1/native/'
    assert c.get('/urano/v1/native/',base_url=ORIGIN).status_code==200
    assert c.get('/urano/v1/public/',base_url='https://evil.test').status_code==403

