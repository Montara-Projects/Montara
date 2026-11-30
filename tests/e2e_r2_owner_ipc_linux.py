"""Explicit ROOT-only Linux QA using existing transient worker/Owner transport.
No public services are changed. Requires root-owned code/vendor, worker.py,
seed.mp4 and private host configuration. Uses fresh unprivileged client exec,
never forks a web client retaining S3 credentials in its address space.
Not a Stage UI E2E; the disposable worker fixture processes real media.
"""
import os,sys,json,time,uuid,socket,threading,subprocess,hashlib,pwd,shutil
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--code',type=Path,required=True)
parser.add_argument('--bundle',type=Path,required=True)
parser.add_argument('--engine',type=Path,required=True)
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
owner='r2-ipc-qa-'+uuid.uuid4().hex;ownerB='r2-denied-'+uuid.uuid4().hex;a=sessions.issue(owner);b=sessions.issue(ownerB);workspace=registry.reserve_new(owner).workspace_id
instance=H4Instance('jmlab');state=Path('/var/lib/private')/owner_state_directory(owner,instance=instance);state.mkdir(mode=0o700)
factory=broker_private_r2_factory('/etc/montara-jmlab/r2.json',instance=instance);store=factory().bind_workspace(state,workspace)
source=state/'Uploads'/('a'*32)/'camera.mp4';source.parent.mkdir(parents=True);shutil.copyfile(CODE/'seed.mp4',source)
(source.parent/'upload.json').write_text(json.dumps({'name':'camera.mp4','complete':True}))
project=state/'Projects/qa.zuckervid';project.mkdir(parents=True);edits=project/'project.json';edits.write_text(json.dumps({'inputs':{'videos':[{'path':str(source)}]},'cuts':[{'start':.5,'duration':1.5}],'captions':[{'text':'keep','start':1}]}));before=edits.read_bytes();(state/'config.json').write_text(json.dumps({'last_project_path':str(project)}))
store.checkpoint_workspace(idle=lambda:True);assert not source.exists()
model=DemoBroker.__new__(DemoBroker);model.private_media_factory=factory;model.ledger=JobRecoveryLedger(qa/'jobs.sqlite3',instance=instance);model.control=RestrictedTargetControl(model.ledger,SystemdDirect());model.bundle=ENGINE
lease=model.ledger.start_trusted(owner,workspace);unit=model.ledger.reserve_target_unit(lease)
report={};server=None
try:
 props=fixed_launch_properties(unit,ENGINE,jm_bundle=BASE,resources=WorkerResourceProfile(memory_mb=512,cpu_percent=100,tasks_max=64),owner_id=owner)
 command=['systemd-run','--system','--no-block','--collect','--quiet','--unit='+unit]
 for prop in props:command+=['-p',prop]
 command+=['/usr/bin/env','PYTHONPATH='+str(CODE)+':'+str(BASE)+':'+str(ENGINE/'site'),'QA_WORKSPACE='+workspace,str(ENGINE/'python/bin/python3'),str(CODE/'worker.py')]
 subprocess.run(command,check=True)
 marker=Path('/run')/unit/'ready.json'
 for _ in range(120):
  if marker.exists():break
  time.sleep(.25)
 else:raise RuntimeError('QA worker did not start')
 model.ledger.mark_running(lease)
 actual=subprocess.check_output(['systemctl','show',unit,'-p','PrivateNetwork','-p','DynamicUser','-p','MainPID'],text=True)
 assert 'PrivateNetwork=yes'in actual and'DynamicUser=yes'in actual
 server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock=qa/'control.sock';server.bind(str(sock));os.chown(sock,web.pw_uid,web.pw_gid);os.chmod(sock,0o600);server.listen(8)
 def serve():
  while True:
   try:conn,_=server.accept()
   except OSError:return
   with conn:
    conn.settimeout(180)
    try:result=dispatch_owner(conn,web.pw_uid,auth,model)
    except Exception as exc:result={'ok':False,'error':type(exc).__name__}
    if isinstance(result,EditorFdLease):
     try:send_editor_fd(conn,result)
     finally:result.close()
    else:conn.sendall(json.dumps(result).encode()+b'\n')
 threading.Thread(target=serve,daemon=True).start()
 client=CODE/'client-qa.py';client.write_text("import os,sys,json,hashlib\nfrom pathlib import Path\nfrom types import SimpleNamespace\nimport urano;urano.__path__.insert(0,str(Path(__file__).resolve().parent/'urano'))\nfrom urano.owner_private_http_client import authenticated_owner_media,authenticated_private_jm_connection\nfrom urano.owner_broker_preview import broker_request\npayload=json.loads(sys.stdin.read());a=SimpleNamespace(**payload['a']);b=SimpleNamespace(**payload['b']);workspace=payload['workspace'];lease=SimpleNamespace(generation=payload['generation']);sock=Path(payload['socket']);result={}\ntry:\n def media(action,refs,session=a,generation=lease.generation):return authenticated_owner_media(session.token,session.csrf,workspace,generation,action,refs,control_socket=sock)\n for session,generation,refs,label in ((b,lease.generation,['@active'],'other_owner_denied'),(a,lease.generation+1,['@active'],'stale_generation_denied'),(a,lease.generation,['/etc/passwd'],'foreign_reference_denied')):\n  try:media('hydrate',refs,session,generation)\n  except (RuntimeError,PermissionError):result[label]=True\n  else:raise AssertionError(label)\n media('hydrate',['@active']);result['hydrate_via_owner_ipc']=True\n def request(method,path,body=None):\n  c=authenticated_private_jm_connection(a.token,a.csrf,workspace,lease.generation,control_socket=sock,timeout=30)\n  try:\n   c.request(method,path,body=json.dumps(body)if body is not None else None,headers={'Content-Type':'application/json'});r=c.getresponse();return r.status,r.read()\n  finally:c.close()\n status,health=request('GET','/health');health=json.loads(health);assert status==200 and health['uid']>0 and not health['s3_credentials_present'] and not health['host_credentials_readable'];result['worker_no_s3_environment']=True\n status,_=request('POST','/process',{'fail':True});assert status==422;result['processing_error_handled']=True\n status,_=request('POST','/process',{'cancel':True});assert status==202;result['processing_cancellation_handled']=True\n status,processed=request('POST','/process',{});assert status==200\n media('archive',['Projects/qa.zuckervid/result.mp4']);result['worker_processed_host_archived']=True\n status,video=request('GET','/result');assert status==200 and len(video)>1000;os.write(payload['output_fd'],video);result['result_bytes']=len(video);result['result_sha256']=hashlib.sha256(video).hexdigest()\n closed=broker_request('close_owner',a.token,a.csrf,workspace,control_socket=str(sock));assert closed.get('state')=='stopped';result['close_confirmed']=True\n\n print(json.dumps({'pass':True,**result}))\nexcept BaseException as exc:print(json.dumps({'pass':False,'error':type(exc).__name__,**result}))\n");client.chmod(0o644)
 result_file=qa/'download.mp4'
 fd=os.open(result_file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  payload=dict(a=dict(token=a.token,csrf=a.csrf),b=dict(token=b.token,csrf=b.csrf),workspace=workspace,generation=lease.generation,socket=str(sock),output_fd=fd)
  completed=subprocess.run([str(ENGINE/'python/bin/python3'),str(client)],input=json.dumps(payload),capture_output=True,text=True,user=web.pw_uid,group=web.pw_gid,pass_fds=(fd,),env={'PATH':'/usr/bin:/bin','PYTHONPATH':str(CODE)+':'+str(BASE)+':'+str(ENGINE/'site')},timeout=240)
 finally:os.close(fd)
 report=json.loads(completed.stdout);assert report['pass'],report
 subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(result_file)],check=True,capture_output=True)
 subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(result_file),'-f','null','-'],check=True,capture_output=True)
 result_file.unlink();report['download_probe_decode']=True
 assert not source.exists()and not (project/'result.mp4').exists();assert edits.read_bytes()==before
 assert not list(state.glob('qa-operation-*'));report.update(private_network=True,dynamic_user=True,local_media_removed_after_cgroup_empty=True,edits_unchanged=True,error_scratch_cleaned=True)
 # No bucket secret may have entered the worker state tree.
 assert not any(p.name=='r2.json'for p in state.rglob('*'))
 (CODE/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
finally:
 subprocess.run(['systemctl','stop',unit+'.service'],capture_output=True)
 if server:server.close()
 # Remove only this QA workspace's remote objects, never user projects.
 try:
  for receipt in factory().bind_workspace(state,workspace)._catalogue()['files'].values():store.delete(receipt['key'])
 except Exception:pass
