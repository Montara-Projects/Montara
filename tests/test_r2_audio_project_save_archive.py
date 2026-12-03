import json
from flask import Flask
from urano.session_auth import SessionStore,SESSION_COOKIE
from urano.project_catalog import ProjectCatalog
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.native_owner_web_gateway import native_owner_gateway_blueprint


def gateway(tmp_path,*,cloud_down=False):
    sessions=SessionStore(tmp_path/'sessions.sqlite3');session=sessions.issue('owner-a')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'));registry.reserve_new('owner-a')
    pid='c'*32;root='/var/lib/private/owner-a';source=root+'/Uploads/'+('a'*32)+'/track.wav';calls=[]
    class Reply:
        status=200
        def __init__(self,path):self.path=path
        def read(self,_limit):return json.dumps({'id':pid,'revision':1}if self.path=='/montara/mix/projects'else{'id':pid,'sources':[source],'master_path':None}).encode()
        def getheader(self,name,default=None):return 'application/json'if name=='Content-Type'else default
    class Connection:
        sock=None
        def request(self,method,path,**kwargs):self.path=path
        def getresponse(self):return Reply(self.path)
        def close(self):pass
    def media(*args):
        action,paths=args[-2:];calls.append((action,paths))
        if action=='archive'and cloud_down:raise ConnectionError('R2 unavailable')
    app=Flask(__name__);app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin='https://montara.test',connect_worker=lambda *args:Connection(),private_media_root=lambda _:root,media_worker=media))
    client=app.test_client();client.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
    headers={'Origin':'https://montara.test','X-Urano-CSRF':session.csrf,'X-Montara-Engine-Generation':'1'}
    # The saved project references the stable upload; this old preview in the
    # incoming request must not be mistaken for the durable saved source.
    body={'name':'song','sources':[root+'/Sessions/'+('b'*12)+'/preview/6/tracks/track.wav'],'controls':{}}
    return client,headers,body,calls,source


def test_audio_save_archives_the_server_saved_sources_not_only_the_summary(tmp_path):
    client,headers,body,calls,source=gateway(tmp_path)
    reply=client.post('/urano/v1/native/rpc/montara/mix/projects',base_url='https://montara.test',headers=headers,json=body)
    assert reply.status_code==200,reply.data
    assert [paths for action,paths in calls if action=='archive']==[[source]]


def test_audio_save_cloud_failure_is_visible_without_success_fallback(tmp_path):
    client,headers,body,calls,source=gateway(tmp_path,cloud_down=True)
    reply=client.post('/urano/v1/native/rpc/montara/mix/projects',base_url='https://montara.test',headers=headers,json=body)
    assert reply.status_code==503
    assert [paths for action,paths in calls if action=='archive']==[[source]]


def test_audio_save_without_csrf_never_archives_or_reaches_worker(tmp_path):
    client,headers,body,calls,source=gateway(tmp_path);headers.pop('X-Urano-CSRF')
    reply=client.post('/urano/v1/native/rpc/montara/mix/projects',base_url='https://montara.test',headers=headers,json=body)
    assert reply.status_code in(401,403)and not calls
