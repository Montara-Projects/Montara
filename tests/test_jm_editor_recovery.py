"""Real Owner gateway, CSRF, Unix admission and Engine recovery handler; no renders."""
from pathlib import Path
from types import SimpleNamespace
from flask import jsonify,request
import test_native_owner_h3_authenticated_gateway as fixture
from server.editor_state import register

class Harness(fixture.NativeOwnerH3AuthenticatedGatewayTests):
 __test__=False
 def configure_worker(self,app,owner,workspace,home):
  folder=home/'Projects'/'Recovery.zuckervid';folder.mkdir(parents=True,exist_ok=True)
  register(app,SimpleNamespace(project=SimpleNamespace(folder=folder)),lambda s:s.project,lambda:request.get_json(),lambda c,m,s:(jsonify(error={'code':c,'message':m}),s))

def test_owner_recovery_close_reopen_csrf_and_cross_owner():
 h=Harness(methodName='runTest');h.setUp()
 try:
  a={**h.user(h.a),'X-Montara-Engine-Generation':'1'};h.ensure(a);b={**h.user(h.b),'X-Montara-Engine-Generation':'1'};h.ensure(b);a={**h.user(h.a),'X-Montara-Engine-Generation':'1'}
  current=h.rpc('GET','api/v1/wizard/editor-state',a).json
  payload={'project_id':current['project_id'],'revision':current['revision'],'state':{'step':'captions','captions':{'list':[{'text':'Private draft','start':1,'end':4,'x':50,'y':80,'size':52,'font':'','color':None,'effect':'fade'}],'style':'clean_bottom','timed':True,'title':''}}}
  assert h.rpc('POST','api/v1/wizard/editor-state',a,json=payload).status_code==200
  assert h.rpc('GET','api/v1/wizard/editor-state',a).json['state']==payload['state']
  b={**h.user(h.b),'X-Montara-Engine-Generation':'1'}
  assert h.rpc('POST','api/v1/wizard/editor-state',b,json=payload).status_code==400
  assert h.rpc('GET','api/v1/wizard/editor-state',b).json['state']=={}
  a={**h.user(h.a),'X-Montara-Engine-Generation':'1'}
  assert h.rpc('POST','api/v1/wizard/editor-state',{**a,'X-Urano-CSRF':'0'*64},json=payload).status_code==403
  assert h.rpc('POST','api/v1/wizard/editor-state',a,json=payload).status_code==409
 finally:h.doCleanups()
