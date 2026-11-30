"""ROOT-only isolated actual Montara API acceptance. Never targets user projects.
Requires code/vendor/media plus worker.py/client.py copied from sibling real-editor
acceptance scripts. This is API acceptance, not browser/Google validation.
Live long-transfer concurrency is NOT certified by this driver.
"""
import os,sys,json,time,uuid,socket,threading,subprocess,hashlib,pwd,shutil
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--code',type=Path,required=True)
parser.add_argument('--bundle',type=Path,required=True)
parser.add_argument('--engine',type=Path,required=True)
group=parser.add_mutually_exclusive_group()
group.add_argument('--stage-only',action='store_true')
group.add_argument('--push-only',action='store_true')
group.add_argument('--audio-only',action='store_true')
args=parser.parse_args()
CODE=args.code.resolve();BASE=args.bundle.resolve();ENGINE=args.engine.resolve()
sys.path[:0]=[str(CODE),str(CODE/'vendor'),str(BASE),str(ENGINE/'site')]
import urano;urano.__path__.insert(0,str(CODE/'urano'))
from urano.private_broker_service import DemoBroker,dispatch_owner,SystemdDirect
from urano.restricted_systemd_broker import fixed_launch_properties,WorkerResourceProfile,RestrictedTargetControl
from urano.job_recovery_ledger import JobRecoveryLedger
from urano.h4_instance import H4Instance
from urano.project_catalog import ProjectCatalog
from urano.session_auth import SessionStore
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.worker_state_policy import owner_state_directory
from urano.r2_private_s3 import broker_private_r2_factory
from urano.owner_private_http_client import authenticated_owner_media,authenticated_private_jm_connection
from urano.owner_broker_preview import broker_request
from urano.private_editor_fd_handoff import EditorFdLease,send_editor_fd
assert os.geteuid()==0
qa=Path('/run/montara-r2-ipc-qa-'+uuid.uuid4().hex[:12]);qa.mkdir(mode=0o755);auth=qa/'auth';auth.mkdir(mode=0o700)
web=pwd.getpwnam('jm');sessions=SessionStore(auth/'sessions.sqlite3');catalog=ProjectCatalog(auth/'projects.sqlite3');registry=NativeOwnerWorkspaceRegistry(catalog)
owner='r2-ipc-qa-'+uuid.uuid4().hex;ownerB='r2-denied-'+uuid.uuid4().hex;a=sessions.issue(owner);b=sessions.issue(ownerB);workspace=registry.reserve_new(owner).workspace_id;workspace_b=registry.reserve_new(ownerB).workspace_id
instance=H4Instance('jmlab');state=Path('/var/lib/private')/owner_state_directory(owner,instance=instance);state.mkdir(mode=0o700)
factory=broker_private_r2_factory('/etc/montara-jmlab/r2.json',instance=instance)
from urano.r2_private_s3 import PrivateR2S3Storage
store=factory().bind_workspace(state,workspace)
model=DemoBroker.__new__(DemoBroker);model.private_media_factory=factory;model.ledger=JobRecoveryLedger(qa/'jobs.sqlite3',instance=instance);model.control=RestrictedTargetControl(model.ledger,SystemdDirect());model.bundle=ENGINE
model.jm_bundle=BASE;model.worker_script=str(CODE/'worker.py');model.resources=WorkerResourceProfile(memory_mb=3072,cpu_percent=200,tasks_max=256);model.private_preview_limit_mib=256
unit=None
report={};server=None;closed_snapshots=[]
try:
 server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock=qa/'control.sock';server.bind(str(sock));os.chown(sock,web.pw_uid,web.pw_gid);os.chmod(sock,0o600);server.listen(8)
 from concurrent.futures import ThreadPoolExecutor
 pool=ThreadPoolExecutor(max_workers=4)
 def handle(conn):
  with conn:
   conn.settimeout(180)
   try:result=dispatch_owner(conn,web.pw_uid,auth,model)
   except Exception as exc:result={"ok":False,"error":type(exc).__name__}
   if isinstance(result,dict) and result.get('state')=='stopped':
    catalogue=factory().bind_workspace(state,workspace)._catalogue()['files']
    present=sum((state/r).is_file() for r in catalogue)
    closed_snapshots.append(dict(files=len(catalogue),local_remaining=present,bytes=sum(x['size']for x in catalogue.values())))
    (output/'closure-proof.json').write_text(json.dumps(closed_snapshots))
   if isinstance(result,EditorFdLease):
    try:send_editor_fd(conn,result)
    finally:result.close()
   else:conn.sendall(json.dumps(result).encode()+b"\n")
 def serve():
  while True:
   try:conn,_=server.accept()
   except OSError:return
   pool.submit(handle,conn)
 threading.Thread(target=serve,daemon=True).start()
 for f in auth.iterdir():os.chown(f,web.pw_uid,web.pw_gid)
 os.chown(auth,web.pw_uid,web.pw_gid)
 output=Path('/home/jm/.local/share/montara-r2-qa/editor-output-'+uuid.uuid4().hex[:8]);output.mkdir(mode=0o700);os.chown(output,web.pw_uid,web.pw_gid)
 payload=dict(stage_only=args.stage_only,push_only=args.push_only,audio_only=args.audio_only,a=dict(token=a.token,csrf=a.csrf),b=dict(token=b.token,csrf=b.csrf),workspace=workspace,workspace_b=workspace_b,slow_marker=str(qa/'slow-started'),socket=str(sock),auth=str(auth),output=str(output),code=str(CODE),base=str(BASE))
 completed=subprocess.run([str(ENGINE/'python/bin/python3'),str(CODE/'client.py')],input=json.dumps(payload),capture_output=True,text=True,user=web.pw_uid,group=web.pw_gid,env={'PATH':'/usr/bin:/bin','PYTHONPATH':str(CODE)+':'+str(BASE)+':'+str(ENGINE/'site')},timeout=480)
 (CODE/'client.log').write_text(completed.stdout+'\n'+completed.stderr)
 (output/'client.log').write_text(completed.stdout+'\n'+completed.stderr)
 print(completed.stdout[-3000:],flush=True)
 if completed.returncode:raise RuntimeError('Real editor acceptance failed; inspect client.log')
 report=json.loads((output/'report.json').read_text())
 for file in output.glob('*'):
  if file.suffix in ('.mp4','.mp3'):
   subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(file)],check=True,capture_output=True)
   subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(file),'-f','null','-'],check=True,capture_output=True)
 report['all_outputs_decode']=True
 report['closed_snapshots']=closed_snapshots
 assert closed_snapshots and all(s['files']>0 and s['local_remaining']==0 for s in closed_snapshots), 'verified media eviction not demonstrated'
 (CODE/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
finally:
 for j in model.ledger.unverified_for_owner(owner)+model.ledger.unverified_for_owner(ownerB):
  target=model.ledger.target_for_trusted(j)
  if target:subprocess.run(['systemctl','stop',target+'.service'],capture_output=True)
 if server:server.close()
 if 'pool' in locals():pool.shutdown(wait=True)
 # Remove only this QA workspace's remote objects, never user projects.
 try:
  for receipt in factory().bind_workspace(state,workspace)._catalogue()['files'].values():factory().delete(receipt['key'])
 except Exception:pass
