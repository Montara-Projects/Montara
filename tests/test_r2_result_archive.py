"""A real download archives its exact authorized output, not the whole cache."""
import json
import pytest
from flask import Flask
from urano.session_auth import SessionStore,SESSION_COOKIE
from urano.project_catalog import ProjectCatalog
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.native_owner_web_gateway import native_owner_gateway_blueprint

@pytest.mark.parametrize('output,expected',[
 ('/var/lib/private/owner-a/Projects/edit.zuckervid/exports/final.mp4',200),
 ('/var/lib/private/owner-b/Projects/edit.zuckervid/final.mp4',503),
 ('/var/lib/private/owner-a/Projects/edit.zuckervid/../other.mp4',503),
 ('/var/lib/private/owner-a/Projects/edit.zuckervid/audio.wav',503),
 (None,503),
])
def test_only_exact_result_is_archived(tmp_path,output,expected):
 sessions=SessionStore(tmp_path/'sessions.sqlite3');session=sessions.issue('owner-a')
 registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'));registry.reserve_new('owner-a');calls=[]
 state={'project_path':'/var/lib/private/owner-a/Projects/edit.zuckervid','status':'done','result':{'path':output}}
 class Reply:
  status=200
  def __init__(self,status):self.is_status=status
  def read(self,_limit):return json.dumps(state).encode()if self.is_status else b'mp4-render'
  def getheader(self,name,default=None):return ('application/json'if self.is_status else 'video/mp4')if name=='Content-Type'else default
 class Connection:
  sock=None
  def request(self,method,url,**kwargs):self.is_status=url=='/api/v1/wizard/status'
  def getresponse(self):return Reply(self.is_status)
  def close(self):pass
 app=Flask(__name__);app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin='https://montara.test',connect_worker=lambda *args:Connection(),private_media_root=lambda _: '/var/lib/private/owner-a',media_worker=lambda *args:calls.append((args[-2],args[-1]))))
 client=app.test_client();client.set_cookie(SESSION_COOKIE,session.token,domain='montara.test');headers={'Origin':'https://montara.test','X-Urano-CSRF':session.csrf,'X-Montara-Engine-Generation':'1'}
 reply=client.get('/urano/v1/native/rpc/api/v1/wizard/result',base_url='https://montara.test',headers=headers)
 assert reply.status_code==expected
 assert [paths for action,paths in calls if action=='archive']==([[output]]if expected==200 else [])
