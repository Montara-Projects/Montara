"""Isolated real-editor API acceptance driver. Reads private harness configuration on stdin.
Not a browser/Google acceptance test; live concurrency remains a separate gate.
"""
import os,sys,json,time,hashlib,io,threading,concurrent.futures
from pathlib import Path
from functools import partial
p=json.loads(sys.stdin.read());CODE=Path(p['code']);BASE=Path(p['base']);sys.path[:0]=[str(CODE),str(BASE)];import urano;urano.__path__.insert(0,str(CODE/'urano'))
from flask import Flask
from urano.session_auth import SessionStore,SESSION_COOKIE
from urano.project_catalog import ProjectCatalog
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.native_owner_web_gateway import native_owner_gateway_blueprint
from urano.owner_broker_preview import broker_request
from urano.owner_private_http_client import authenticated_private_jm_connection,authenticated_owner_media
ORIGIN='https://montara-acceptance.test';app=Flask(__name__);app.config['MAX_CONTENT_LENGTH']=300000
sessions=SessionStore(Path(p['auth'])/'sessions.sqlite3');registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(Path(p['auth'])/'projects.sqlite3'))
app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin=ORIGIN,ensure_worker=partial(broker_request,control_socket=p['socket']),connect_worker=partial(authenticated_private_jm_connection,control_socket=Path(p['socket']),timeout=95),media_worker=partial(authenticated_owner_media,control_socket=Path(p['socket']))))
out=Path(p['output']);out.mkdir(mode=0o700,exist_ok=True);client=app.test_client();client.set_cookie(SESSION_COOKIE,p['a']['token'],domain='montara-acceptance.test');headers={'Origin':ORIGIN,'X-Urano-CSRF':p['a']['csrf']}
def ensure():
 r=client.post('/urano/v1/native/ensure',headers=headers,base_url=ORIGIN);assert r.status_code==200,(r.status_code,r.data);headers['X-Montara-Engine-Generation']=str(r.json['generation']);return r.json
ensure();report={};projects={};renders=0
def rpc(method,path,body=None,**kw):
 global renders
 if method=="POST" and (path.endswith("/render") or path.endswith("/compose")):renders+=1
 r=client.open('/urano/v1/native/rpc/'+path,method=method,headers=headers,base_url=ORIGIN,**({'json':body}if body is not None else{}),**kw)
 assert r.status_code<300,(method,path,r.status_code,r.data[:600]);return r

def wait(path='api/v1/wizard/status',stops=('waiting_review','done','completed'),limit=180):
 until=time.monotonic()+limit
 while time.monotonic()<until:
  s=rpc('GET',path).json
  if s.get('status')in stops:return s
  assert s.get('status')not in('failed','cancelled'),s
  time.sleep(.5)
 raise AssertionError(('timeout',path,s))
def upload(f):
 raw=f.read_bytes();r=rpc('POST','api/v1/wizard/upload',data=raw,content_type='application/octet-stream',headers_override=None) if False else None
 r=client.post('/urano/v1/native/rpc/api/v1/wizard/upload',headers={**headers,'X-Zucker-Filename':f.name},base_url=ORIGIN,data=raw,content_type='application/octet-stream');assert r.status_code==200,(r.status_code,r.data[:600])
 return next(x['path']for values in r.json.values()if isinstance(values,list)for x in values if isinstance(x,dict)and x.get('path'))
def resumable(f):
 raw=f.read_bytes();u=rpc('POST','montara/uploads',{'name':f.name,'size':len(raw),'fingerprint':hashlib.sha256(raw[:65536]+raw[max(0,len(raw)-65536):]).hexdigest()}).json['id']
 for offset in range(0,len(raw),200000):
  r=client.put('/urano/v1/native/rpc/montara/uploads/'+u,headers={**headers,'Upload-Offset':str(offset)},base_url=ORIGIN,data=raw[offset:offset+200000],content_type='application/octet-stream');assert r.status_code==200,(r.status_code,r.data[:300])
 doc=rpc('POST','montara/uploads/'+u+'/finish',{}).json
 return next(x['path']for values in doc.values()if isinstance(values,list)for x in values if isinstance(x,dict)and x.get('path'))
try:
 paths=[] if p.get('audio_only') else [upload(CODE/'media'/name)for name in ('camera-a.mp4','sphere.mp4','master.wav')]
 report['import_real_video_audio']=bool(paths)
 report['concurrency_live']='pending: transfer instrumentation did not identify archived upload'
 for mode,platform in ([] if p.get('audio_only') else [('push','reel')] if p.get('push_only') else [('stage','youtube')] if p.get('stage_only') else [('stage','youtube'),('push','reel')]):
  rpc('POST','api/v1/wizard/projects/new',{});data={'name':'R2 Real '+mode,'platform':platform,'master':paths[2],'songs':'','videos':paths[:2],'audio_paths':[paths[2]]};project=rpc('POST','api/v1/wizard/draft',data).json['project_id'];data['project_id']=project
  rpc('POST','montara/branding',{'mode':'none'});rpc('POST','api/v1/settings/camera-types',{'project_id':project,'camera_types':{paths[0]:'fixed',paths[1]:'360'}})
  if mode=='stage':rpc('POST','api/v1/wizard/prepare',data);wait(stops=('waiting_choice','waiting_review'));report['sync_real_audio']=True
  rpc('POST','api/v1/wizard/start',{**data,'reel_duration_sec':8,'reel_aspect':'9:16','trim_start_sec':0,'trim_end_sec':8 if mode=='push' else 12});wait()
  shot=rpc('GET','api/v1/edit/shot?index=0').json
  rpc('POST','api/v1/edit/shot/save',{'project_id':shot['project_id'],'revision':shot['revision'],'index':0,'choice':0,'edit_component':'framing','apply_to_source':False,'movement':False,'flat_framing':{'zoom':1.2,'x':.4,'y':.6}})
  rpc('POST','api/v1/wizard/review/render',{});wait(stops=('done','completed'))
  if mode=='push':
   cues=[{'lines':['R2 EDITOR QA'],'start':1,'end':3,'words':[],'style_override':{'horizontal':50,'vertical':70,'size':90,'color':'#FFFFFF','font':'Arial','animation_in':'none','animation_out':'none','fun_effect':'none'}}]
   rpc('POST','api/v1/wizard/compose',{'cues':cues,'style':'clean_bottom','lang':'en','texts':[],'images':[],'videos':[],'header':{'title_enabled':False,'title':'','logo_source':'none'},'letterbox':{'enabled':False}});wait(stops=('done','completed'));assert rpc('GET','api/v1/wizard/compose').json['cue_track']['cues']==cues
  result=rpc('GET','api/v1/wizard/result').data;(out/(mode+'.mp4')).write_bytes(result);meta=rpc('GET','api/v1/wizard/editor-state').json;rpc('POST','api/v1/wizard/editor-state',{'project_id':project,'revision':meta['revision'],'state':{'step':'result'}})
  projects[mode]={'path':project,'sha256':hashlib.sha256(result).hexdigest()};report[mode+'_render']=True;(out/'progress.json').write_text(json.dumps(report));print(mode+'_PASS',flush=True)
 if p.get('stage_only'):
  before=rpc('GET','api/v1/wizard/review?render=0').json
  rpc('POST','api/v1/wizard/projects/open',{'path':project})
  after=rpc('GET','api/v1/wizard/review?render=0').json
  assert before==after,'saved review changed on reopen'
  report['stage_persisted_review']=True
  (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
  sys.exit(0)
 if p.get('push_only'):
  review=rpc('GET','api/v1/wizard/review?render=0').json
  captions=rpc('GET','api/v1/wizard/compose').json
  saved_project=rpc('GET','api/v1/project').json
  saved_timeline=rpc('GET','api/v1/edit/timeline?kind=music').json
  saved_shot=rpc('GET','api/v1/edit/shot?index=0').json
  (out/'push-timeline-before.json').write_text(json.dumps(saved_timeline))
  (out/'push-shot-before.json').write_text(json.dumps(saved_shot))
  (out/'push-review-before.json').write_text(json.dumps(review))
  (out/'push-project-before.json').write_text(json.dumps(saved_project))
  (out/'push-captions-before.json').write_text(json.dumps(captions))
  render_count=renders
  try:
   closed=broker_request('close_owner',p['a']['token'],p['a']['csrf'],p['workspace'],control_socket=p['socket'])
   assert closed.get('ok') is True and closed['state']=='stopped' and closed['project_id']==p['workspace']
   report['close_confirmation']='close_owner'
  except TimeoutError:
   # R2 archival may outlive the bounded close reply. Do not repeat a
   # destructive stop or infer success from an HTTP disconnect: the broker
   # marks Owner off only AFTER verified cgroup-empty + archive/eviction.
   deadline=time.monotonic()+180
   while True:
    state=broker_request('status_owner',p['a']['token'],p['a']['csrf'],p['workspace'],control_socket=p['socket'])
    if state.get('ok') is True and state.get('state')=='off' and state.get('active_project_id') is None:break
    assert time.monotonic()<deadline,'broker did not confirm archived closure'
    time.sleep(.5)
   report['close_confirmation']='status_owner_after_reply_timeout'
  report['push_closed']=True;ensure()
  rpc('POST','api/v1/wizard/projects/open',{'path':project})
  reopened_review=rpc('GET','api/v1/wizard/review?render=0').json
  (out/'push-review-before.json').write_text(json.dumps(review))
  (out/'push-review-after.json').write_text(json.dumps(reopened_review))
  assert reopened_review==review,'push review differs; inspect saved before/after'
  restored_captions=rpc('GET','api/v1/wizard/compose').json
  restored_project=rpc('GET','api/v1/project').json
  (out/'push-project-after.json').write_text(json.dumps(restored_project))
  (out/'push-captions-after.json').write_text(json.dumps(restored_captions))
  assert restored_captions==captions
  assert restored_project['inputs']==saved_project['inputs']
  assert restored_project['settings']==saved_project['settings']
  assert restored_project['stages']==saved_project['stages']
  restored_timeline=rpc('GET','api/v1/edit/timeline?kind=music').json
  restored_shot=rpc('GET','api/v1/edit/shot?index=0').json
  (out/'push-timeline-after.json').write_text(json.dumps(restored_timeline))
  (out/'push-shot-after.json').write_text(json.dumps(restored_shot))
  assert restored_timeline==saved_timeline
  assert restored_shot==saved_shot
  download=rpc('GET','api/v1/wizard/result').data
  assert hashlib.sha256(download).hexdigest()==projects['push']['sha256'] and renders==render_count
  report.update(push_cold_download_no_render=True,push_cuts_captions_framing_restored=True)
  (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True);sys.exit(0)
 # Real Music/Mixer via original handlers.
 # The original two 12 s TuneUp stem excerpts were digital silence.
 # Reuse the audible existing master, keeping those original excerpts intact.
 import subprocess
 stereo=[]
 for n in range(2):
  channel=out/f'mix-channel-{n}.wav'
  subprocess.run(['ffmpeg','-v','error','-i',str(CODE/'media/master.wav'),'-af',f'pan=mono|c0=c{n}','-c:a','pcm_s16le',str(channel)],check=True)
  stereo.append(channel)
 tracks=[resumable(channel)for channel in stereo]
 report['mixer_sources']='two channels of existing TuneUp master, not independent instrument recordings'
 job=rpc('POST','montara/mix',{'tracks':tracks,'track_types':{}}).json;key=job['id'];ready=wait('montara/mix/'+key,('ready',));controls={t['file']:{'fader_db':-4.5,'pan':-.25,'mute':False,'fx':{}}for t in ready['plan']['tracks']}
 saved=rpc('POST','montara/mix/projects',{'name':'R2 Real Mix','sources':tracks,'track_types':{},'controls':controls}).json
 rpc('POST','montara/mix/'+key+'/render',{'faders':dict.fromkeys(controls,-4.5),'mutes':dict.fromkeys(controls,False),'pans':dict.fromkeys(controls,-.25),'effects':{}});finished_mix=wait('montara/mix/'+key,('done',));mixed=rpc('GET','montara/mix/'+key+'/result').data;(out/'mix.mp3').write_bytes(mixed);report['mixer']=True
 saved=rpc('POST','montara/mix/projects',{'project_id':saved['id'],'revision':saved['revision'],'name':'R2 Real Mix','sources':tracks,'track_types':{},'controls':controls,'master_path':finished_mix['master_path']}).json
 audio_project=rpc('GET','montara/mix/projects/'+saved['id']).json
 mix_digest=hashlib.sha256(mixed).hexdigest()
 master_src=resumable(out/'mix.mp3');m=rpc('POST','montara/master',{'tracks':[master_src]}).json;wait('montara/master/'+m['id'],('done',));final=rpc('GET','montara/master/'+m['id']+'/result').data;(out/'master.mp3').write_bytes(final)
 music=rpc('POST','montara/music/import',data={'file':(io.BytesIO(final),'R2 music.mp3')},content_type='multipart/form-data').json;assert rpc('GET','montara/music/file/'+music['id']).data;report['music_mastering']=True
 render_count=renders
 music_bytes=rpc('GET','montara/music/file/'+music['id']).data
 # Close through authenticated existing path; each subsequent access must restore.
 closed=broker_request('close_owner',p['a']['token'],p['a']['csrf'],p['workspace'],control_socket=p['socket']);assert closed['state']=='stopped';report['closed']=True;ensure()
 for mode,item in projects.items():
  rpc('POST','api/v1/wizard/projects/open',{'path':item['path']});assert rpc('GET','api/v1/wizard/status').json['status']in('done','completed');download=rpc('GET','api/v1/wizard/result').data;assert hashlib.sha256(download).hexdigest()==item['sha256'];report[mode+'_cold_download_no_render']=True
 restored=rpc('GET','montara/mix/projects/'+saved['id']).json
 assert restored==audio_project and restored['controls']==controls
 from urllib.parse import urlencode
 assert rpc('GET','montara/master/'+m['id']+'/result').data==final
 assert rpc('GET','montara/music/file/'+music['id']).data==music_bytes
 assert renders==render_count
 recovered_mix=rpc('GET','montara/audio?'+urlencode({'path':restored['master_path']})).data
 assert hashlib.sha256(recovered_mix).hexdigest()==mix_digest
 report.update(mix_controls_recovered=True,mix_result_cold_download_no_render=True,music_cold_playback=True,master_cold_download_no_render=True)
 (out/'progress.json').write_text(json.dumps(report))
 (out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
except Exception as e:
 (out/'failure.txt').write_text(repr(e));raise
finally:
 try:broker_request('close_owner',p['a']['token'],p['a']['csrf'],p['workspace'],control_socket=p['socket'])
 except Exception:pass
