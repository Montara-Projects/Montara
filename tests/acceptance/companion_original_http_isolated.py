import hashlib,json,os,subprocess,time,uuid,urllib.request,urllib.error
from pathlib import Path
base=Path('/Users/macbookair/Documents/ChatGPT/Montara/work/a10')
root=base/'isolated-companion-20261223'
home=root/'home';project=root/'http-export-project';project.mkdir(exist_ok=True)
sha='9e0cd5b1389b10e6040ba1fe528dcbaeb1d01808'
source=project/f'montara-render-source-{uuid.uuid4().hex}.mp4'
subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=1280x720:rate=24:duration=4','-c:v','libx264','-preset','veryfast','-crf','15',str(source)],check=True)
master=project/f'montara-render-audio-{uuid.uuid4().hex}.audio'
subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=4','-f','wav',str(master)],check=True)
key='a'*16;(home/'projects.json').write_text(json.dumps({key:str(project)}))
with source.open('rb') as f:raw=f.read()
fingerprint=hashlib.sha256(raw[:65536]+raw[-65536:]).hexdigest()
recipe={'version':1,'engine':sha,'platform':'youtube','sources':[{'key':0,'path':'server-proxy.small.mp4'}],'segments':[{'source':0,'clip_start_sec':0,'duration_sec':4,'master_start_sec':0,'video_light':{'auto':False,'light':0,'shadows':0}}]}
body={'project':key,'master':master.name,'recipe':recipe,'originals':[{'source':0,'asset':source.name}],'branding':'none','name':'A10-Isolated-Original'}
port=47931;env={**os.environ,'MONTARA_COMPANION_HOME':str(home),'MONTARA_COMPANION_PORT':str(port),'MONTARA_COMPANION_ROOTS':str(project)}
process=subprocess.Popen(['/Users/macbookair/Documents/ChatGPT/Montara/work/edit-plan-test-env/bin/python','-u',str(base/'integrated-local-20261223/companion/companion.py')],env=env,stdout=(root/'real-http.log').open('w'),stderr=subprocess.STDOUT)
origin='http://127.0.0.1:8131'
def get(path):
 req=urllib.request.Request(f'http://127.0.0.1:{port}{path}',headers={'Origin':origin});return json.load(urllib.request.urlopen(req,timeout=8))
try:
 for i in range(60):
  try:
   health=get('/health');break
  except Exception:time.sleep(.2)
 else:raise RuntimeError('Companion not listening')
 assert health['local_video']['engine']==sha,health
 req=urllib.request.Request(f'http://127.0.0.1:{port}/video-renders',data=json.dumps(body).encode(),headers={'Origin':origin,'Content-Type':'application/json'},method='POST')
 try:response=json.load(urllib.request.urlopen(req,timeout=15))
 except urllib.error.HTTPError as e:raise RuntimeError(f'HTTP {e.code}: {e.read()}')
 token=response['id'];print('ACCEPTED',token,flush=True)
 for i in range(300):
  status=get('/video-renders/'+token)
  if status['status'] in ('ready','failed','cancelled'):break
  time.sleep(.5)
 print('FINAL',status,flush=True)
 assert status['status']=='ready',status
 url=f'http://127.0.0.1:{port}/video-renders/{token}/file?download=1'
 exported=root/'companion-original-http.mp4'
 exported.write_bytes(urllib.request.urlopen(url,timeout=30).read())
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(exported)]))
 v=next(x for x in info['streams'] if x['codec_type']=='video')
 assert (v['width'],v['height'])==(1920,1080),v
 manifest=json.loads((project/'.montara-renders'/token/'render.json').read_text())
 assert str(source.resolve()) in str(manifest.get('source_files',{})),manifest.get('source_files')
 assert any(x['codec_type']=='audio' for x in info['streams'])
 assert source.exists()
 print('PASS_HTTP_ORIGINAL_EXPORT',exported,exported.stat().st_size,v['codec_name'],info['format']['duration'],flush=True)
finally:
 process.terminate()
 try:process.wait(timeout=8)
 except subprocess.TimeoutExpired:process.kill();process.wait()
 print('ISOLATED_STOPPED',process.pid,flush=True)
