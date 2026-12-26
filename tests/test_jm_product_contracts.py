import io,json,unittest
from urllib.parse import urlencode
from urano.native_owner_product_http import product_target,valid_product_body,registered_upload,completed_source_matches
from test_jm_api_route_correspondence import bridge
import test_native_owner_h3_authenticated_gateway as fixture

class ProductContracts(unittest.TestCase):
 def test_closed_method_and_query_matrix(self):
  contracts=[('PATCH','/api/v1/show/review/proposal-1'),('PATCH','/api/v1/show/audio/tracks/proposal-1'),('POST','/montara/master'),('GET','/montara/master/'+'a'*12),('DELETE','/montara/master/'+'a'*12),('GET','/montara/master/'+'a'*12+'/result'),('POST','/montara/mix/'+'a'*12+'/reference'),('GET','/montara/music'),('POST','/montara/music/import'),('POST','/montara/music/link'),('GET','/montara/music/link'),('GET','/montara/music/more'),('POST','/montara/music/more'),('POST','/montara/music/place/'+'a'*64),('GET','/montara/music/file/'+'a'*64),('POST','/montara/push/photo-stories/upload'),('POST','/montara/push/packs'),('GET','/montara/push/packs/latest'),('GET','/montara/push/packs/'+'a'*32),('PATCH','/montara/push/packs/'+'a'*32),('PATCH','/montara/push/packs/'+'a'*32+'/reels/1'),('POST','/montara/push/packs/'+'a'*32+'/export'),('GET','/montara/push/packs/'+'a'*32+'/media'),('GET','/montara/push/packs/'+'a'*32+'/reels/1/file'),('GET','/api/v1/show/scenes'),('POST','/api/v1/show/captions/enabled'),('POST','/api/v1/show/captions/style'),('PATCH','/api/v1/show/captions/cue-1')]
  samples=[{'method':m,'url':p}for p in sorted(set(p for _,p in contracts))for m in ('GET','POST','PATCH','PUT','DELETE','HEAD')]
  for row,result in zip(samples,bridge(samples)):
   expected=(row['method'],row['url'])in contracts
   with self.subTest(**row):
    self.assertEqual(bool(product_target(row['method'],row['url'])),expected)
    self.assertEqual(result=='worker',expected)
    self.assertIsNone(product_target(row['method'],row['url'],'owner=other'))
 def test_sources_and_mutation_payloads(self):
  source='/private/Uploads/'+'a'*32+'/canción.wav'
  self.assertEqual(registered_upload({'tracks':[source]},'/montara/master')[1],source)
  self.assertIsNone(registered_upload({'tracks':['/etc/passwd']},'/montara/master'))
  self.assertFalse(completed_source_matches(source,{'songs':None}))
  self.assertFalse(completed_source_matches(source,{'songs':[{'path':'/other/song.wav'}]}))
  self.assertTrue(completed_source_matches(source,{'songs':[{'path':source}]}))
  self.assertTrue(valid_product_body('/montara/master',{'tracks':[source]}))
  self.assertFalse(valid_product_body('/montara/master',{'tracks':[source],'owner':'other'}))
  self.assertFalse(valid_product_body('/montara/push/packs',{'url':'https://127.0.0.1'}))
  for url in ('http://youtu.be/id','https://evil.test/','https://name:password@youtube.com/id','https://youtube.com:444/id'):
   self.assertFalse(valid_product_body('/montara/music/link',{'url':url}))

class ProductGateway(fixture.NativeOwnerH3AuthenticatedGatewayTests):
 __test__=False
 def configure_worker(self,app,owner,workspace,home):
  from flask import jsonify,request
  old=app.view_functions['resume_upload'];finish=app.view_functions['finish_upload']
  app.view_functions['resume_upload']=lambda uid: jsonify(id=uid,complete=True)if uid=='c'*32 else old(uid)
  source=str(home/'Uploads'/('c'*32)/'song.wav')
  app.view_functions['finish_upload']=lambda uid: jsonify(songs=[{'path':source}])if uid=='c'*32 else finish(uid)
  app.view_functions['status']=lambda:jsonify(status='idle',project_path=str(home/'Projects'/'new.zuckervid'))
  def start():
   self.native_calls.append((owner,'master-start',request.get_json()['tracks']))
   return jsonify(id='a'*12,owner=owner),202
  app.add_url_rule('/montara/master','master_start',start,methods=['POST'])
  def audio():return jsonify(owner=owner,name=request.files['file'].filename,bytes=len(request.files['file'].read()))
  app.add_url_rule('/montara/music/import','music_import',audio,methods=['POST'])
  app.add_url_rule('/montara/mix/'+('a'*12)+'/reference','reference_import',audio,methods=['POST'])
  app.add_url_rule('/montara/push/packs/'+('a'*32)+'/reels/1','pack_save',lambda:jsonify(owner=owner,**request.get_json()),methods=['PATCH'])
  app.add_url_rule('/api/v1/show/review/proposal-1','show_review_save',lambda:jsonify(owner=owner,**request.get_json()),methods=['PATCH'])
  app.add_url_rule('/api/v1/show/captions/enabled','caption_enabled',lambda:jsonify(owner=owner,**request.get_json()),methods=['POST'])

def test_real_owner_transport_products():
 # Controlled handlers, real auth/CSRF/broker/Unix FD, no render/model download.
 h=ProductGateway(methodName='runTest');h.setUp()
 try:
  ah=h.user(h.a);assert h.ensure(ah).status_code==200
  wa=h.registry.get('owner-a');source=str(h.workers[wa.workspace_id][0]/'WizardUploads/camera.mp4')
  scope={**ah,'X-Montara-Engine-Generation':'1'}
  valid=str(h.workers[wa.workspace_id][0]/'Uploads'/('c'*32)/'song.wav')
  assert h.rpc('POST','montara/master',scope,json={'tracks':[valid]}).status_code==202
  assert ('owner-a','master-start',[valid])in h.native_calls
  # Own UUID with a foreign prefix must fail the canonical worker proof.
  assert h.rpc('POST','montara/master',scope,json={'tracks':['/other/Uploads/'+('c'*32)+'/song.wav']}).status_code==403
  for account,owner in ((h.a,'owner-a'),(h.b,'owner-b')):
   auth=h.user(account);assert h.ensure(auth).status_code==200
   headers={**auth,'X-Montara-Engine-Generation':'1'}
   if owner=='owner-b':assert h.rpc('POST','montara/master',headers,json={'tracks':[valid]}).status_code==403
   for route in ('montara/music/import','montara/mix/'+('a'*12)+'/reference'):
    response=h.rpc('POST',route,headers,data={'file':(io.BytesIO(b'RIFFtest'),'Essai é.wav')})
    assert response.status_code==200,response.data
    assert response.json=={'owner':owner,'name':'Essai é.wav','bytes':8}
   response=h.rpc('POST','montara/push/packs/'+('a'*32)+'/reels/1/save',headers,json={'revision':0,'selected':True})
   assert response.status_code==200 and response.json['owner']==owner
  h.user(h.a)
  project=str(h.workers[wa.workspace_id][0]/'Projects'/'new.zuckervid')
  saved=h.rpc('POST','api/v1/show/review/proposal-1/save',scope,json={'project_id':project,'zoom':1.3})
  assert saved.status_code==200 and saved.json['zoom']==1.3
  assert h.rpc('POST','api/v1/show/review/proposal-1/save',scope,json={'project_id':project,'source':'/etc/passwd'}).status_code==400
  assert h.rpc('POST','montara/push/packs',scope,json={'source':valid}).status_code==409
  # Arbitrary local files and source injections are rejected before any DSP.
  for route,body in [('montara/master',{'tracks':['/etc/passwd']}),('montara/push/packs',{'source':source,'url':'https://evil.test'})]:
   assert h.rpc('POST',route,scope,json=body).status_code in (400,403)
  for route in ('montara/music/import','montara/mix/'+'a'*12+'/reference'):
   assert h.rpc('POST',route,scope,data={'file':(io.BytesIO(b'RIFFtest'),'Essai é.wav'),'path':'/etc/passwd'}).status_code==400
   assert h.rpc('POST',route,{**scope,'X-Urano-CSRF':'0'*64},data={'file':(io.BytesIO(b'a'),'a.wav')}).status_code==403
  assert h.rpc('POST','api/v1/show/captions/enabled',scope,json={'project_id':'/other/project','enabled':True}).status_code==409
 finally:h.doCleanups()

def test_show_source_queries_and_closed_names():
 source='/private/Uploads/'+('a'*32)+'/vídeo original.mp4'
 query=urlencode({'path':source});url='/api/v1/show/source?'+query
 assert product_target('GET','/api/v1/show/source',query).kind=='review-media'
 assert bridge([{'method':'GET','url':url}])==['worker']
 for q in (query+'&owner=other',query+'&'+query,'path=relative.mp4'):
  assert product_target('GET','/api/v1/show/source',q)is None
  assert bridge([{'method':'GET','url':'/api/v1/show/source?'+q}])==['blocked']

# Run separately with the approved Engine PYTHONPATH; not required by CI's
# dependency-free classifier suite and never skipped to hide a failure.

def test_show_edits_reject_file_fields_and_unscoped_updates():
 route='/api/v1/show/review/proposal-1'
 assert valid_product_body(route,{'project_id':'/own/project','zoom':1.2})
 for body in ({'zoom':1.2},{'project_id':'/own/project','source':'/etc/passwd'},{'project_id':'/own/project','picture':'/other/pic.jpg'},{'project_id':'/own/project','zoom':float('nan')}):
  assert not valid_product_body(route,body)
