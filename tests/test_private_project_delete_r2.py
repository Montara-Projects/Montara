"""Deletion is metadata-only; missing historical media never authorizes a bypass."""
import json,fcntl,hashlib,shutil
from pathlib import Path
from contextlib import contextmanager
import pytest
from flask import Flask,jsonify,request
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.native_owner_web_gateway import native_owner_gateway_blueprint
from urano.session_auth import SessionStore,SESSION_COOKIE
from urano.project_catalog import ProjectCatalog
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from test_r2_workspace_lifecycle import setup as storage


def native_project(root):
    p=root/'Projects/old.zuckervid';p.mkdir(parents=True)
    (p/'project.json').write_text(json.dumps({'inputs':{'master':str(root/'Uploads/missing.wav')}}))
    (p/'edit_plan.json').write_text(json.dumps({'legacy':'x'*(8*1024**2+1)}))
    return p


class NoRecovery:
    @contextmanager
    def workspace_lock(self):yield
    def hydrate_workspace(self,*args):raise AssertionError('Deletion must not hydrate any recordings')


def test_worker_deletes_large_legacy_edit_without_reading_or_hydrating_it(tmp_path):
    root=tmp_path/'owner';root.mkdir(mode=0o700);p=native_project(root);calls=[]
    app=Flask(__name__)
    @app.post('/api/v1/wizard/projects/delete')
    def delete():
        calls.append(request.json);return jsonify(deleted=request.json['path'])
    app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=NoRecovery(),current_project=lambda:p)
    c=app.test_client();body={'path':str(p),'keep_exports':True}
    assert c.post('/api/v1/wizard/projects/delete',json=body).status_code==200
    assert calls==[body]
    foreign=tmp_path/'foreign';foreign.mkdir();assert c.post('/api/v1/wizard/projects/delete',json={**body,'path':str(foreign)}).status_code==403
    lock=(p/'.pipeline.lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert c.post('/api/v1/wizard/projects/delete',json=body).status_code==409
    finally:lock.close()
    assert len(calls)==1


def test_r2_retirement_is_persistent_and_keeps_all_original_and_export_objects(tmp_path):
    root=tmp_path/'owner';r2=storage(root);p=native_project(root)
    original=root/'Uploads'/('a'*32)/'original.wav';original.parent.mkdir(parents=True);original.write_bytes(b'untouched original')
    export=p/'exports/final.mp4';export.parent.mkdir();export.write_bytes(b'protected export')
    r2.archive_workspace_media(original);r2.archive_workspace_media(export)
    original_bytes=original.read_bytes();objects=dict(r2._client.objects)
    trash=root/'.Trash'/p.name;trash.parent.mkdir();p.rename(trash)
    result=r2.retire_project('Projects/'+p.name);assert result['protected_objects']==1
    assert original.read_bytes()==original_bytes and (trash/'exports/final.mp4').read_bytes()==b'protected export'
    assert r2._client.objects==objects
    assert 'Uploads/'+('a'*32)+'/original.wav'in r2._catalogue()['files']
    assert not any(k.startswith('Projects/'+p.name+'/')for k in r2._catalogue()['files'])
    assert r2.retire_project('Projects/'+p.name)==result # idempotent metadata retirement
    cold=type(r2)(r2._client,'private-bucket').bind_workspace(root,str(__import__('uuid').UUID(hex=r2._workspace)))
    assert cold.hydrate_workspace([p])=={'files':0,'bytes':0}and not p.exists()
    assert cold._catalogue()['retired_projects']['Projects/'+p.name]
    with pytest.raises(Exception):cold.retire_project('../other')
    with pytest.raises(Exception):cold.retire_project('Uploads/'+('a'*32))
    existing=native_project(root)
    with pytest.raises(Exception):cold.retire_project('Projects/'+existing.name)


def gateway(tmp_path,*,busy=False,retire_failure=False,kept_exports=None):
    sessions=SessionStore(tmp_path/'sessions.sqlite3');s=sessions.issue('a')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'));registry.reserve_new('a')
    root='/var/lib/private/owner-a';p=root+'/Projects/legacy.zuckervid';audio='b'*32;calls=[]
    class Reply:
        status=200
        def __init__(self,url):self.url=url
        def read(self,n):
            value=({'status':'running'if busy else'idle'}if self.url in('/api/v1/wizard/status','/api/v1/captions/auto-read/status')else
                   {'deleted':p,'kept_exports':kept_exports or [],'trash_path':root+'/.Trash/legacy.zuckervid'}if self.url=='/api/v1/wizard/projects/delete'else
                   {'deleted':audio,'kept_media':True})
            return json.dumps(value).encode()
        def getheader(self,k,default=None):return 'application/json'if k=='Content-Type'else default
    class Connection:
        sock=None
        def request(self,method,url,**kw):calls.append(('http',url));self.url=url
        def getresponse(self):return Reply(self.url)
        def close(self):pass
    def media(*args):
        action,paths=args[-2:];calls.append((action,paths))
        if action=='hydrate':raise AssertionError('Unexpected media hydration')
        if action=='retire-project'and retire_failure:raise ConnectionError('unavailable')
    app=Flask(__name__);app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin='https://montara.test',connect_worker=lambda *a:Connection(),media_worker=media,private_media_root=lambda _:root))
    c=app.test_client();c.set_cookie(SESSION_COOKIE,s.token,domain='montara.test');h={'Origin':'https://montara.test','X-Urano-CSRF':s.csrf,'X-Montara-Engine-Generation':'1'}
    return c,h,calls,p,audio


@pytest.mark.parametrize('audio',[False,True])
def test_gateway_retires_only_verified_deleted_identity_without_hydration(tmp_path,audio):
    c,h,calls,p,aid=gateway(tmp_path);url='montara/mix/projects/'+aid+'/delete'if audio else'api/v1/wizard/projects/delete'
    response=c.post('/urano/v1/native/rpc/'+url,base_url='https://montara.test',headers=h,json={'revision':1,'keep_exports':True}if audio else{'path':p,'keep_exports':False})
    assert response.status_code==200,response.data
    assert ('retire-project',['AudioProjects/'+aid+'.json'if audio else p])in calls
    assert not any(x[0]=='hydrate'for x in calls)


def test_busy_or_unverified_requests_cannot_delete(tmp_path):
    c,h,calls,p,aid=gateway(tmp_path,busy=True);url='/urano/v1/native/rpc/api/v1/wizard/projects/delete'
    assert c.post(url,base_url='https://montara.test',headers=h,json={'path':p}).status_code==409
    assert ('http','/api/v1/wizard/projects/delete')not in calls
    calls.clear();h.pop('X-Urano-CSRF')
    assert c.post(url,base_url='https://montara.test',headers=h,json={'path':p}).status_code in(401,403)and not calls


def test_retirement_failure_is_reported_without_claiming_cloud_success(tmp_path):
    c,h,calls,p,aid=gateway(tmp_path,retire_failure=True)
    r=c.post('/urano/v1/native/rpc/api/v1/wizard/projects/delete',base_url='https://montara.test',headers=h,json={'path':p})
    assert r.status_code==503 and b'retired locally'in r.data


def test_existing_session_status_poll_does_not_restore_media(tmp_path):
    c,h,calls,p,aid=gateway(tmp_path)
    r=c.get('/urano/v1/native/rpc/montara/session/'+('a'*12),base_url='https://montara.test',headers=h)
    assert r.status_code==200,r.data
    assert not any(x[0]=='hydrate'for x in calls)


def test_private_worker_session_poll_is_metadata_only(tmp_path):
    root=tmp_path/'owner';root.mkdir(mode=0o700);p=native_project(root)
    app=Flask(__name__)
    @app.get('/montara/session/<identity>')
    def status(identity):return jsonify(id=identity,status='review')
    app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=NoRecovery(),current_project=lambda:p)
    assert app.test_client().get('/montara/session/'+('a'*12)).status_code==200


def test_audio_retirement_never_touches_shared_sources_or_exports(tmp_path):
    root=tmp_path/'owner';r2=storage(root);key='c'*32
    p=root/'AudioProjects'/(key+'.json');p.parent.mkdir();p.write_text('{}')
    shared=root/'Uploads'/('d'*32)/'source.wav';shared.parent.mkdir(parents=True);shared.write_bytes(b'keep')
    r2.archive_workspace_media(shared);before=dict(r2._client.objects)
    with pytest.raises(Exception):r2.retire_project(str(p.relative_to(root)))
    p.unlink();assert r2.retire_project(str(p.relative_to(root)))['protected_objects']==0
    assert r2._client.objects==before and shared.read_bytes()==b'keep'
    assert str(shared.relative_to(root))in r2._catalogue()['files']


def test_retired_project_name_reuse_preserves_each_version_of_its_exports(tmp_path):
    root=tmp_path/'owner';r2=storage(root)
    for content in (b'first export',b'new export'):
        p=native_project(root);export=p/'final.mp4';export.write_bytes(content)
        r2.archive_workspace_media(export)
        shutil.rmtree(p) # disposable unit fixture; product uses original recoverable Trash
        r2.retire_project('Projects/'+p.name)
    retired=r2._catalogue()['retired_projects']['Projects/old.zuckervid']
    assert len(retired)==2 and len(r2._client.objects)==2


def test_gateway_keeps_recipe_sidecar_without_archiving_it_as_media(tmp_path):
    root='/var/lib/private/owner-a/Exports/legacy'
    recipe=root+'/final.recipe.json';video=root+'/final.MP4'
    c,h,calls,p,_=gateway(tmp_path,kept_exports=[recipe,video])
    r=c.post('/urano/v1/native/rpc/api/v1/wizard/projects/delete',base_url='https://montara.test',headers=h,json={'path':p,'keep_exports':True})
    assert r.status_code==200,r.data
    assert r.json['kept_exports']==[recipe,video]
    assert ('archive',[video]) in calls
    assert ('retire-project',[p]) in calls
    assert not any(recipe in refs for action,refs in calls if action=='archive')


@pytest.mark.parametrize('path',['/var/lib/private/other/Exports/legacy/final.json','/var/lib/private/owner-a/Exports/../foreign/final.json'])
def test_gateway_rejects_untrusted_kept_sidecar_before_retirement(tmp_path,path):
    c,h,calls,p,_=gateway(tmp_path,kept_exports=[path])
    r=c.post('/urano/v1/native/rpc/api/v1/wizard/projects/delete',base_url='https://montara.test',headers=h,json={'path':p,'keep_exports':True})
    assert r.status_code==503
    assert not any(action in ('archive','retire-project') for action,_ in calls)
