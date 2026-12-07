import test_native_owner_h3_authenticated_gateway as fixture
from flask import jsonify
class Harness(fixture.NativeOwnerH3AuthenticatedGatewayTests):
 __test__=False
 allow_test_owner_close=True
 busy=False
 def configure_worker(self,app,owner,workspace,home):
  app.add_url_rule('/api/v1/captions/auto-read/status','caption_status',lambda:jsonify(status='running'if self.busy else'idle'))

def test_owner_close_authenticated_csrf_scoped_and_busy():
 h=Harness(methodName='runTest');h.setUp()
 try:
  for account,owner in ((h.a,'owner-a'),(h.b,'owner-b')):
   headers=h.user(account);assert h.ensure(headers).status_code==200
   scope={**headers,'X-Montara-Engine-Generation':'1'}
   page=h.client.get('/urano/v1/native/close',headers=headers,base_url=fixture.ORIGIN)
   assert page.status_code==200 and 'frame-ancestors' in page.headers['Content-Security-Policy']
   assert account.csrf.encode()not in page.data
   assert h.client.post('/urano/v1/native/close',headers={**scope,'X-Urano-CSRF':'0'*64},base_url=fixture.ORIGIN).status_code==403
   h.busy=True
   assert h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN).status_code==409
   h.busy=False
   assert h.client.post('/urano/v1/native/close',headers=scope,json={'project_id':'other'},base_url=fixture.ORIGIN).status_code==400
   response=h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN)
   assert response.status_code==200 and response.json['state']=='stopped'
   assert h.native_calls[-1][0:2]==(owner,'close-owner')
  h.client.delete_cookie(fixture.SESSION_COOKIE,domain='montara.test')
  assert h.client.get('/urano/v1/native/close',base_url=fixture.ORIGIN).status_code==401
 finally:h.doCleanups()

def test_pending_cloud_checkpoint_is_202_and_never_claims_closed_or_reconnects_dead_worker():
 h=Harness(methodName='runTest');h.setUp()
 try:
  headers=h.user(h.a);assert h.ensure(headers).status_code==200
  workspace=h.registry.get('owner-a').workspace_id
  scope={**headers,'X-Montara-Engine-Generation':'1'}
  h.owner_close_reply={'ok':True,'state':'closing','project_id':workspace}
  pending=h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN)
  assert pending.status_code==202 and pending.json['state']=='closing'
  h.owner_close_status={'ok':True,'state':'unknown','active_project_id':workspace,'generation':1,'closing':True}
  stale=h.client.post('/urano/v1/native/close',headers={**scope,'X-Montara-Engine-Generation':'2'},base_url=fixture.ORIGIN)
  assert stale.status_code==409
  h.stop_worker(workspace)  # R2 archival runs after the exact cgroup is empty.
  polled=h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN)
  assert polled.status_code==202 and polled.json['state']=='closing'
  h.owner_close_reply={'ok':True,'state':'stopped','project_id':workspace}
  done=h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN)
  assert done.status_code==200 and done.json['state']=='stopped'
  h.owner_close_status={'ok':True,'state':'off','active_project_id':None}
  assert h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN).status_code==200
  assert h.client.post('/urano/v1/native/close',headers={**scope,'X-Urano-CSRF':'0'*64},base_url=fixture.ORIGIN).status_code==403
  h.owner_close_status={'ok':True,'state':'unknown','active_project_id':'foreign','closing':True}
  assert h.client.post('/urano/v1/native/close',headers=scope,base_url=fixture.ORIGIN).status_code==503
 finally:h.doCleanups()
