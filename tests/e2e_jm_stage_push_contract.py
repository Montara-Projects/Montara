"""Bounded G01-contract journey through real Owner gateway and real Engine."""
import os,json,time,threading,subprocess,shutil,hashlib,sys,argparse
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--bundle',type=Path,required=True)
parser.add_argument('--engine',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
BASE=args.bundle.resolve(strict=True)
ENGINE=args.engine.resolve(strict=True)
sys.path[:0]=[str(BASE),str(BASE/'tests'),str(ENGINE)]
import test_native_owner_h3_authenticated_gateway as fixture
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server
import app as montara
montara.ENGINE=ENGINE
OUT=args.output.resolve();assert not OUT.exists();OUT.mkdir(mode=0o700,parents=True)
START_FREE=shutil.disk_usage('/').free
assert START_FREE>1200*1024**2,'Not enough disk for bounded test'

def command(*args):return subprocess.check_output(args,stderr=subprocess.STDOUT,text=True)
def budget():
 free=shutil.disk_usage('/').free
 assert free>768*1024**2 and START_FREE-free<500*1024**2,'QA capacity reserve reached'

class Real(fixture.NativeOwnerH3AuthenticatedGatewayTests):
 __test__=False
 def create_worker(self,owner,workspace):
  home=self.root/'worker-data'/workspace;runtime=self.root/'worker-run'/workspace
  home.mkdir(parents=True,mode=0o700,exist_ok=True);runtime.mkdir(parents=True,mode=0o700,exist_ok=True)
  os.environ['HOME']=str(home);os.environ['ZUCKER_DATA_ROOT']=str(home);os.environ['NUMBA_CACHE_DIR']=str(home/'numba');os.environ['MPLCONFIGDIR']=str(home/'mpl')
  worker=montara.create_montara_app(home,samples=False)
  worker.wsgi_app=NativeOwnerWorkspaceGate(worker.wsgi_app,data_root=home)
  server,_=create_private_jm_wsgi_server(worker,runtime);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.workers[workspace]=(home,runtime,server,thread);self.addCleanup(self.stop_worker,workspace)

h=Real(methodName='runTest');h.setUp();reports=[]
try:
 media=h.root/'media';media.mkdir();master=media/'master.wav'
 command('ffmpeg','-v','error','-f','lavfi','-i','anoisesrc=color=pink:seed=1234:amplitude=0.2:duration=20','-ar','48000',str(master))
 for camera,hue in [('camera-a.mp4','null'),('camera-b.mp4','hue=h=90')]:
  command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=24:duration=20','-i',str(master),'-vf',hue,'-c:v','libx264','-threads','2','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(media/camera))
 a={**h.user(h.a),'X-Montara-Engine-Generation':'1'};assert h.ensure(a).status_code==200
 def rpc(method,path,body=None):
  r=h.rpc(method,path,a,**({'json':body}if body is not None else{}));assert r.status_code<300,(method,path,r.status_code,r.data[:1500]);return r
 def wait(stops,limit=240):
  until=time.monotonic()+limit
  while time.monotonic()<until:
   budget();s=rpc('GET','api/v1/wizard/status').json
   if s.get('status')in stops:return s
   assert s.get('status')not in('failed','cancelled'),s
   time.sleep(.5)
  raise AssertionError(('QA time limit',s))
 paths=[]
 for f in [media/'camera-a.mp4',media/'camera-b.mp4',master]:
  r=h.rpc('POST','api/v1/wizard/upload',{**a,'X-Zucker-Filename':f.name},data=f.read_bytes(),content_type='application/octet-stream');assert r.status_code==200,r.data
  records=(r.json.get('videos') or [])+(r.json.get('audio')or[])
  print('UPLOAD',f.name,r.status_code,list(r.json),flush=True)
  if not records:
   records=[x for vals in r.json.values()if isinstance(vals,list)for x in vals if isinstance(x,dict) and x.get('path')]
  paths.append(records[0]['path'])
 for mode,platform in [('stage','youtube'),('push','reel')]:
  budget();began=time.monotonic();rpc('POST','api/v1/wizard/projects/new',{})
  data={'name':'Synthetic '+mode,'platform':platform,'master':paths[2],'songs':'','videos':paths[:2],'audio_paths':[paths[2]]}
  project=rpc('POST','api/v1/wizard/draft',data).json['project_id'];data['project_id']=project
  rpc('POST','montara/branding',{'mode':'none'})
  rpc('POST','api/v1/settings/camera-types',{'project_id':project,'camera_types':dict.fromkeys(paths[:2],'fixed')})
  if mode=='stage':
   rpc('POST','api/v1/settings/video-light',{'project_id':project,'enabled':True})
   rpc('POST','api/v1/wizard/prepare',data);prepared=wait({'waiting_choice','waiting_review'})
   sync=rpc('GET','api/v1/artifacts/sync').json
   (OUT/'stage-sync.json').write_text(json.dumps(sync,indent=2))
  rpc('POST','api/v1/wizard/start',{**data,'reel_duration_sec':15,'reel_aspect':'9:16','trim_start_sec':0,'trim_end_sec':15 if mode=='push' else 20})
  s=wait({'waiting_review','done'},limit=360);assert s['status']=='waiting_review',s
  review=rpc('GET','api/v1/wizard/review?render=0').json
  shot=rpc('GET','api/v1/edit/shot?index=0').json
  saved=rpc('POST','api/v1/edit/shot/save',{'project_id':shot['project_id'],'revision':shot['revision'],'index':0,'choice':0,'edit_component':'framing','apply_to_source':False,'movement':False,'flat_framing':{'zoom':1.25,'x':.4,'y':.6}}).json
  meta=rpc('GET','api/v1/wizard/editor-state').json
  state={'step':'frames','audioTask':None}
  rpc('POST','api/v1/wizard/editor-state',{'project_id':project,'revision':meta['revision'],'state':state})
  plan=Path(project)/'artifacts/edit_plan.json';before=plan.read_bytes()
  rpc('POST','api/v1/wizard/projects/open',{'path':project});assert plan.read_bytes()==before
  assert rpc('GET','api/v1/wizard/editor-state').json['state']==state
  rpc('POST','api/v1/wizard/review/render',{});s=wait({'done','completed'},limit=360)
  if mode=='push':
   clean=rpc('GET','api/v1/wizard/result').data
   body={'cues':[{'lines':['MONTARA QA CAPTIONS'],'start':1,'end':5,'words':[],'style_override':{'horizontal':50,'vertical':70,'size':90,'color':'#FFFFFF','font':'Arial','animation_in':'none','animation_out':'none','fun_effect':'none'}}],'style':'clean_bottom','lang':'en','texts':[],'images':[],'videos':[],'header':{'title_enabled':False,'title':'','logo_source':'none'},'letterbox':{'enabled':False}}
   rpc('POST','api/v1/wizard/compose',body);s=wait({'done','completed'},limit=240)
   assert rpc('GET','api/v1/wizard/compose').json['cue_track']['cues']==body['cues']
  output=OUT/(mode+'.mp4');output.write_bytes(rpc('GET','api/v1/wizard/result').data)
  probe=json.loads(command('ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)))
  assert {x['codec_type']for x in probe['streams']}=={'video','audio'}
  command('ffmpeg','-v','error','-xerror','-i',str(output),'-map','0:v:0','-map','0:a:0','-f','null','-')
  command('ffmpeg','-v','error','-ss','2','-i',str(output),'-frames:v','1',str(OUT/(mode+'-frame.png')))
  meta=rpc('GET','api/v1/wizard/editor-state').json;rpc('POST','api/v1/wizard/editor-state',{'project_id':project,'revision':meta['revision'],'state':{'step':'result'}})
  rpc('POST','api/v1/wizard/projects/open',{'path':project});assert rpc('GET','api/v1/wizard/status').json.get('status')in('done','completed')
  assert rpc('GET','api/v1/wizard/result').data==output.read_bytes()
  report={'mode':mode,'pass':True,'duration':probe['format']['duration'],'streams':[(x['codec_name'],x.get('width'),x.get('height'))for x in probe['streams']],'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'bytes':output.stat().st_size,'decode':True,'reopen':True,'captions':mode=='push','seconds':round(time.monotonic()-began,2)}
  reports.append(report);(OUT/'report.json').write_text(json.dumps(reports,indent=2));print(json.dumps(report),flush=True)
 print('API_JOURNEYS_PASS',flush=True)
except BaseException as e:
 (OUT/'failure.txt').write_text(repr(e));raise
finally:
 try:
  if h.workers:h.rpc('POST','api/v1/wizard/cancel',a,json={})
 except Exception:pass
 h.doCleanups()
