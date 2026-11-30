"""Disposable DynamicUser/PrivateNetwork test fixture, never a public app."""
import os,json,subprocess,tempfile
from pathlib import Path
from flask import Flask,request,send_file,jsonify
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server
root=Path(os.environ['STATE_DIRECTORY']).resolve();runtime=Path(os.environ['RUNTIME_DIRECTORY']);workspace=os.environ['QA_WORKSPACE']
app=Flask(__name__)
@app.get('/health')
def health():
 try:Path('/etc/montara-jmlab/r2.json').read_bytes();readable=True
 except OSError:readable=False
 return jsonify(uid=os.getuid(),host_credentials_readable=readable,s3_credentials_present=any(k in os.environ for k in ('AWS_SECRET_ACCESS_KEY','AWS_ACCESS_KEY_ID','CLOUDFLARE_API_TOKEN')))
@app.post('/process')
def process():
 source=root/'Uploads'/('a'*32)/'camera.mp4';folder=root/'Projects/qa.zuckervid';folder.mkdir(exist_ok=True,parents=True)
 with tempfile.TemporaryDirectory(dir=root,prefix='qa-operation-')as tmp:
  target=Path(tmp)/'result.mp4'
  args=['ffmpeg','-v','error','-i',str(source),'-t','2','-c:v','libx264','-threads','1','-preset','ultrafast','-c:a','aac',str(target)]
  if (request.get_json(silent=True)or{}).get('fail'):args[1:1]=['-invalid-qa-option']
  if (request.get_json(silent=True)or{}).get('cancel'):
   import time
   args[1:1]=['-re']
   p=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
   time.sleep(.15);p.terminate();p.communicate(timeout=3)
   return jsonify(cancelled=True),202
  p=subprocess.run(args,capture_output=True)
  if p.returncode:return jsonify(error='QA processing failed'),422
  target.replace(folder/'result.mp4')
 return jsonify(path=str(folder/'result.mp4'))
@app.get('/result')
def result():return send_file(root/'Projects/qa.zuckervid/result.mp4')
server,path=create_private_jm_wsgi_server(app,runtime)
(runtime/'ready.json').write_text(json.dumps({'ready':True,'uid':os.getuid(),'folder':workspace}))
server.serve_forever()
