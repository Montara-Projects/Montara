"""Isolated real Owner audio contract; needs Engine Python, FFmpeg and a new output directory.
No active services, real users or existing projects are used.
"""
import os,sys,json,time,threading,subprocess,hashlib,io,tempfile,shutil
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];ENGINE=Path(os.environ['MONTARA_TEST_ENGINE_ROOT']).resolve()
sys.path[:0]=[str(BASE),str(BASE/'tests'),str(ENGINE)]
import test_native_owner_h3_authenticated_gateway as fixture
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server
import app as montara
montara.ENGINE=ENGINE
OUT=Path(os.environ['MONTARA_TEST_OUTPUT']).resolve();assert not OUT.exists();OUT.mkdir(mode=0o700)
assert shutil.disk_usage('/').free>1024**3
class Real(fixture.NativeOwnerH3AuthenticatedGatewayTests):
 __test__=False
 def create_worker(self,owner,workspace):
  home=self.root/'worker-data'/workspace;run=self.root/'worker-run'/workspace
  home.mkdir(mode=0o700,parents=True,exist_ok=True);run.mkdir(mode=0o700,parents=True,exist_ok=True)
  os.environ['HOME']=str(home);os.environ['ZUCKER_DATA_ROOT']=str(home);os.environ['MONTARA_SESSION_TOKEN']='private-test';os.environ['NUMBA_CACHE_DIR']=str(home/'numba')
  app=montara.create_montara_app(home,samples=False);app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=home)
  server,_=create_private_jm_wsgi_server(app,run);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.workers[workspace]=(home,run,server,thread);self.addCleanup(self.stop_worker,workspace)
def cmd(*v):return subprocess.check_output(v,stderr=subprocess.STDOUT)
h=Real(methodName='runTest');h.setUp();report={}
try:
 a={**h.user(h.a),'X-Montara-Engine-Generation':'1'};assert h.ensure(a).status_code==200
 def rpc(method,path,body=None,**kwargs):
  r=h.rpc(method,path,kwargs.pop('headers',a),**({'json':body}if body is not None else{}),**kwargs);assert r.status_code<300,(path,r.status_code,r.data[:1000]);return r
 def upload(name,raw):
  key=rpc('POST','montara/uploads',{'name':name,'size':len(raw),'fingerprint':hashlib.sha256(raw[:65536]+raw[max(0,len(raw)-65536):]).hexdigest()}).json['id']
  rpc('PUT','montara/uploads/'+key,data=raw,content_type='application/octet-stream',headers={**a,'Upload-Offset':'0'})
  doc=rpc('POST','montara/uploads/'+key+'/finish',{}).json
  return next(x['path']for values in doc.values()if isinstance(values,list)for x in values if isinstance(x,dict)and x.get('path'))
 def wait(path,ready=('ready','done'),limit=150):
  until=time.monotonic()+limit
  while time.monotonic()<until:
   assert shutil.disk_usage('/').free>768*1024**2
   v=rpc('GET',path).json
   if v['status']in ready:return v
   assert v['status']not in ('failed','cancelled'),v
   time.sleep(.25)
  raise AssertionError(('timeout',path,v))
 media=h.root/'media';media.mkdir();paths=[]
 for name,hz in [('Kick.wav',65),('Bass.wav',130),('Vox.wav',440)]:
  wav=media/name;cmd('ffmpeg','-v','error','-f','lavfi','-i',f'sine=frequency={hz}:sample_rate=24000:duration=8','-c:a','pcm_s16le',str(wav))
  lossless=media/(name+'.wv');cmd('ffmpeg','-v','error','-i',str(wav),'-c:a','wavpack',str(lossless))
  paths.append(upload(lossless.name,lossless.read_bytes()))
 report['restored_uploads']=all(Path(p).name in ('Kick.wav','Bass.wav','Vox.wav')for p in paths)
 types={'kick':{'type':'kick','chosen':True},'bass':{'type':'bass','chosen':True},'vox':{'type':'vocal','chosen':True}}
 job=rpc('POST','montara/mix',{'tracks':paths,'track_types':types}).json;key=job['id'];ready=wait('montara/mix/'+key);assert len(ready['plan']['tracks'])==3
 report['analysis']=True
 for track in ready['plan']['tracks']:
  preview=rpc('GET','montara/mix/'+key+'/track/'+track['file']);assert preview.mimetype in ('audio/webm','audio/x-wav','audio/wav')
 report['independent_previews']=True
 tracks=ready['plan']['tracks'];controls={t['file']:{'fader_db':-4.5,'pan':-.25,'mute':False,'fx':{'reverb':{'enabled':False,'amount':35},'delay':{'enabled':False,'amount':35}}}for t in tracks}
 saved=rpc('POST','montara/mix/projects',{'name':'Synthetic Music QA','sources':paths,'track_types':types,'controls':controls}).json
 assert rpc('GET','montara/mix/projects/'+saved['id']).json['controls']==controls
 rpc('POST','montara/mix/'+key+'/render',{'faders':dict.fromkeys(controls,-4.5),'mutes':dict.fromkeys(controls,False),'pans':dict.fromkeys(controls,-.25),'effects':{}})
 finished=wait('montara/mix/'+key,('done',));mp3=rpc('GET','montara/mix/'+key+'/result').data;(OUT/'mix.mp3').write_bytes(mp3)
 report['mix_render']=True
 # Restart only the isolated fixture worker; keep its Owner-local files.
 workspace=h.registry.get('owner-a').workspace_id;h.stop_worker(workspace);h.create_worker('owner-a',workspace)
 assert rpc('GET','montara/mix/projects/'+saved['id']).json['controls']==controls
 report['audio_project_reopen']=True
 master_source=upload('Finished mix.mp3',mp3)
 mastered=rpc('POST','montara/master',{'tracks':[master_source]}).json;mastered=wait('montara/master/'+mastered['id'],('done',));final=rpc('GET','montara/master/'+mastered['id']+'/result').data;(OUT/'master.mp3').write_bytes(final)
 report['mastering']=True;report['master_lufs']=mastered['after']['lufs'];report['master_peak_db']=mastered['after']['true_peak_db']
 imported=rpc('POST','montara/music/import',data={'file':(io.BytesIO(final),'QA music.mp3')},content_type='multipart/form-data').json
 file=rpc('GET','montara/music/file/'+imported['id'],headers={**a,'Range':'bytes=0-63'});assert file.status_code==206 and len(file.data)==64
 report['music_import_playback']=True
 # Verify new master can be associated with both existing video workflows.
 audio=upload('Stage Push master.mp3',final);video=media/'camera.mp4'
 cmd('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=24:d=8','-i',str(OUT/'master.mp3'),'-c:v','libx264','-threads','1','-preset','ultrafast','-c:a','aac','-shortest',str(video));source=upload('camera.mp4',video.read_bytes())
 for platform in ('youtube','reel'):
  rpc('POST','api/v1/wizard/projects/new',{});p=rpc('POST','api/v1/wizard/draft',{'name':'Audio integration '+platform,'platform':platform,'videos':[source],'master':audio,'audio_paths':[audio]}).json
  assert rpc('GET','api/v1/project').json['inputs']['master']['path']==audio
 report['stage_push_master_registration']=True
 report['files']=[]
 for name in ('mix.mp3','master.mp3'):
  p=OUT/name;probe=json.loads(cmd('ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)))
  cmd('ffmpeg','-v','error','-xerror','-i',str(p),'-f','null','-');report['files'].append({'name':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'duration':probe['format']['duration'],'decode':True})
 report['pass']=True;(OUT/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
except BaseException as e:(OUT/'failure.txt').write_text(repr(e));raise
finally:h.doCleanups()
