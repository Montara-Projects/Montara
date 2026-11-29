"""Frontend inventory + real bridge/private classifiers. No renderer or network.

Pending entries are deliberately NOT a functional pass. New calls or policy
changes require an explicit review, rather than silently broadening a proxy.
"""
import json,subprocess,unittest
from pathlib import Path
from urllib.parse import urlsplit
from urano.native_owner_stage_http import native_stage_route
from urano.native_owner_new_latest_http import native_new_latest_target
from urano.native_owner_full_session_http import full_session_target
from urano.native_owner_mix_http import native_mix_target
from urano.native_owner_product_http import product_target
ROOT=Path(__file__).resolve().parents[1]
READS=['/montara/show/editor','/api/v1/show/narrator','/api/v1/show/podcast/plan','/api/v1/show/story/plan','/api/v1/show/decisions','/api/v1/show/podcast/program-preview','/api/v1/show/story/program-preview']
def target(method,url):
 p=urlsplit(url)
 if method=="GET" and p.path=="/montara/companion/version" and not p.query:return "owner-metadata"
 return native_new_latest_target(method,p.path,p.query) or native_stage_route(method,p.path,p.query) or full_session_target(method,p.path,p.query) or native_mix_target(method,p.path,p.query) or product_target(method,p.path,p.query)
def bridge(samples):
 return json.loads(subprocess.check_output(['node',str(ROOT/'tests/api-route-audit/probe.cjs')],input=json.dumps(samples).encode()))
def signature(row):return {k:row[k]for k in ('file','callee','method','pattern','transport')}
class Correspondence(unittest.TestCase):
 def test_frontend_inventory_has_no_unreviewed_additions(self):
  actual=json.loads(subprocess.check_output(['node',str(ROOT/'tests/api-route-audit/inventory.cjs')]))
  reviewed=json.loads((ROOT/'tests/api-route-audit/reviewed.json').read_text())
  self.assertEqual([signature(r)for r in actual],[signature(r)for r in reviewed])
  server=[r for r in reviewed if r.get('sample')]
  results=bridge([{'method':r['method'],'url':r['sample']}for r in server])
  for row,result in zip(server,results):
   with self.subTest(route=row['pattern'],file=row['file']):
    self.assertEqual(result,row['bridge'])
    self.assertEqual(bool(target(row['method'],row['sample'])),row['gateway'])
    self.assertTrue(row['reason'])
 def test_reviewed_show_reads_and_timeline_method_query_matrix(self):
  samples=[]
  for url in READS:
   for method in ('GET','POST','PATCH','DELETE','PUT','HEAD'):
    samples.append({'method':method,'url':url,'allowed':method=='GET'})
   for suffix in ('?owner=other','?project_id=/tmp/other','?x=1&x=2','#fragment'):
    # Fragments do not reach HTTP; the bridge must reject them.
    samples.append({'method':'GET','url':url+suffix,'allowed':False})
  for kind in ('music','show','podcast','story'):
   samples.append({'method':'GET','url':'/api/v1/edit/timeline?kind='+kind,'allowed':True})
  samples += [{'method':'GET','url':'/api/v1/edit/timeline?'+q,'allowed':False}for q in ('kind=../../etc','kind=show&kind=music','kind=show&owner=other','kind=unknown')]
  for row,result in zip(samples,bridge(samples)):
   with self.subTest(**row):
    self.assertEqual(result=='worker',row['allowed'])
    if '#'not in row['url']:self.assertEqual(bool(target(row['method'],row['url'])),row['allowed'])

 def test_existing_static_methods_match_private_classifiers(self):
  paths=['/api/v1/wizard/projects','/api/v1/wizard/projects/new',
   '/api/v1/wizard/projects/open','/api/v1/wizard/projects/delete',
   '/api/v1/wizard/draft','/api/v1/wizard/prepare','/api/v1/wizard/start',
   '/api/v1/wizard/cancel','/api/v1/wizard/status','/api/v1/project',
   '/montara/recovery/latest','/montara/uploads','/montara/branding','/montara/logo',
   '/api/v1/artifacts/sync','/api/v1/wizard/review','/api/v1/wizard/review/replace',
   '/api/v1/wizard/review/render','/api/v1/wizard/upload','/api/v1/wizard/compose',
   '/api/v1/wizard/compose-base','/api/v1/wizard/result','/api/v1/wizard/editor-state',
   '/api/v1/settings/video-light','/api/v1/captions/auto-read','/api/v1/captions/auto-read/status']
  samples=[{'method':m,'url':p}for p in paths for m in ('GET','POST','PATCH','DELETE','PUT','HEAD')]
  for row,result in zip(samples,bridge(samples)):
   with self.subTest(**row):self.assertEqual(result=='worker',bool(target(row['method'],row['url'])))
