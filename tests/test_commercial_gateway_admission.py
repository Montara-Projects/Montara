import uuid
from flask import Flask
from urano.native_owner_web_gateway import native_owner_gateway_blueprint
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.project_catalog import ProjectCatalog
from urano.session_auth import SESSION_COOKIE,SessionStore
from urano.commercial_catalog import PLANS

def test_server_admission_before_worker(tmp_path):
    origin='https://montara.test'
    owner=str(uuid.uuid4())
    sessions=SessionStore(tmp_path/'sessions.sqlite3')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'))
    session=sessions.issue(owner);work=registry.reserve_new(owner)
    calls=[];used=PLANS['plus'].storage_bytes-10
    def media(token,csrf,workspace,generation,action,refs):
        assert token==session.token and workspace==work.workspace_id and generation==1
        assert action=='quota-admission' and refs==[]
        calls.append(action);return dict(ok=True,quota_bytes=used)
    def connect(*args):raise AssertionError('Denied upload must not reach worker')
    app=Flask(__name__)
    app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin=origin,connect_worker=connect,media_worker=media,commercial_plan_resolver=lambda o:'plus',commercial_lock_root=tmp_path))
    browser=app.test_client();browser.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
    headers={'Origin':origin,'X-Urano-CSRF':session.csrf,'X-Montara-Engine-Generation':'1'}
    def upload(size,headers=headers):
        return browser.post('/urano/v1/native/rpc/montara/uploads',base_url=origin,json={'name':'audio.m4a','size':size,'fingerprint':'a'*64},headers=headers)
    assert upload(20,{**headers,'X-Urano-CSRF':'0'*64}).status_code==403
    assert not calls
    assert upload(20).status_code==413
    assert calls==['quota-admission']
    assert upload(20).status_code==413 # lock released even on denial

def test_project_and_full_storage_render_denied_before_worker(tmp_path):
    origin='https://montara.test';owner=str(uuid.uuid4())
    sessions=SessionStore(tmp_path/'sessions.sqlite3')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'))
    session=sessions.issue(owner);work=registry.reserve_new(owner)
    source='/var/lib/private/owner/Uploads/'+'a'*32+'/clip.mp4'
    calls=[]
    def media(token,csrf,workspace,generation,action,refs):
        assert token==session.token and workspace==work.workspace_id and generation==1
        calls.append((action,refs))
        if action=='quota-selection':
            return dict(ok=True,selected_bytes=PLANS['plus'].cloud_project_bytes+1)
        assert action=='quota-admission'
        return dict(ok=True,quota_bytes=PLANS['plus'].storage_bytes)
    def connect(*args):raise AssertionError('Denied request must not reach worker')
    app=Flask(__name__)
    app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin=origin,connect_worker=connect,media_worker=media,commercial_plan_resolver=lambda o:'plus',commercial_lock_root=tmp_path))
    browser=app.test_client();browser.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
    headers={'Origin':origin,'X-Urano-CSRF':session.csrf,'X-Montara-Engine-Generation':'1'}
    result=browser.post('/urano/v1/native/rpc/api/v1/wizard/draft',base_url=origin,json={'videos':[source]},headers=headers)
    assert result.status_code==413, result.json
    assert calls==[('quota-selection',[source])]
    result=browser.post('/urano/v1/native/rpc/montara/push/packs/'+'a'*32+'/export',base_url=origin,json={'ids':['1']},headers=headers)
    assert result.status_code==413, result.json
    assert calls[-1]==('quota-admission',[])
