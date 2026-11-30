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
parser.add_argument('--source',type=Path,required=True)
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
from urano.private_broker_service import serve_broker_connections
import resource
report={};intervals=[];stop=threading.Event();metrics={};samples=[];cleanup=[];units=[]
real_client=factory()._client;bucket=factory()._bucket
class ObservedClient:
 interrupt=False
 def __getattr__(self,n):return getattr(real_client,n)
 def upload_part(self,**kw):
  if self.interrupt and kw['PartNumber']==2:raise InterruptedError('deliberate local interruption after a real part')
  start=time.monotonic();(qa/'active-part').touch()
  try:return real_client.upload_part(**kw)
  finally:
   intervals.append((start,time.monotonic(),len(kw['Body'])));(qa/'active-part').unlink(missing_ok=True)
observed=ObservedClient();factory=lambda:PrivateR2S3Storage(observed,bucket);model.private_media_factory=factory
server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock=qa/'control.sock';server.bind(str(sock));os.chown(sock,web.pw_uid,web.pw_gid);os.chmod(sock,0o600);server.listen(8)
def handle(conn,listener):
 with conn:
  conn.settimeout(6)
  try:r=dispatch_owner(conn,web.pw_uid,auth,model)
  except Exception as e:r={'ok':False,'error':type(e).__name__}
  try:
   if isinstance(r,EditorFdLease):
    try:send_editor_fd(conn,r)
    finally:r.close()
   else:conn.sendall(json.dumps(r).encode()+b'\n')
  except OSError:pass
thread=threading.Thread(target=serve_broker_connections,args=([server],handle),kwargs={'stop_event':stop,'metrics':metrics});thread.start()
def monitor():
 while not stop.wait(.1):
  rss=next(int(x.split()[1])*1024 for x in Path('/proc/self/status').read_text().splitlines()if x.startswith('VmRSS:'))
  mem={a:int(b.split()[0])*1024 for a,b in (x.split(':',1)for x in Path('/proc/meminfo').read_text().splitlines())}
  samples.append(dict(t=time.monotonic(),rss=rss,cpu=time.process_time(),system_cpu=[int(n)for n in Path('/proc/stat').read_text().splitlines()[0].split()[1:]],available=mem['MemAvailable'],disk=shutil.disk_usage(state).free,io=Path('/proc/self/io').read_text()))
threading.Thread(target=monitor,daemon=True).start()
try:
 for principal,ws in ((owner,workspace),(ownerB,workspace_b)):
  model.demo_start(principal,ws)
  j=model.ledger.unverified_for_owner(principal)[0];unit=model.ledger.target_for_trusted(j);units.append(unit)
  props=subprocess.check_output(['systemctl','show',unit,'-p','PrivateNetwork','-p','DynamicUser'],text=True);assert 'PrivateNetwork=yes'in props and'DynamicUser=yes'in props
 rootA=Path('/var/lib/private')/owner_state_directory(owner,instance=instance)
 source=rootA/'Uploads'/('a'*32)/'real-media.mp4';source.parent.mkdir(parents=True);shutil.copyfile(args.source,source)
 uid=rootA.stat().st_uid;os.chown(source.parent,uid,uid);os.chown(source,uid,uid)
 (source.parent/'upload.json').write_text(json.dumps({'name':source.name,'complete':True}));os.chown(source.parent/'upload.json',uid,uid)
 for f in auth.iterdir():os.chown(f,web.pw_uid,web.pw_gid)
 os.chown(auth,web.pw_uid,web.pw_gid)
 payload=dict(a=dict(token=a.token,csrf=a.csrf),b=dict(token=b.token,csrf=b.csrf),workspace=workspace,workspace_b=workspace_b,socket=str(sock),source=str(source),marker=str(qa/'active-part'))
 begin=time.monotonic();cpu=time.process_time()
 run=subprocess.run([str(ENGINE/'python/bin/python3'),str(CODE/'concurrent-client.py')],input=json.dumps(payload),capture_output=True,text=True,user=web.pw_uid,group=web.pw_gid,env={'PATH':'/usr/bin:/bin','PYTHONPATH':str(CODE)+':'+str(BASE)+':'+str(ENGINE/'site')},timeout=240)
 (CODE/'concurrent-client.log').write_text(run.stdout+'\n'+run.stderr)
 assert run.returncode==0, 'client failed, inspect private log'
 report=json.loads(run.stdout);elapsed=time.monotonic()-begin
 report.update(bytes=source.stat().st_size,archive_seconds=elapsed,archive_mib_s=source.stat().st_size/1024**2/elapsed,cpu_seconds=time.process_time()-cpu)
 during=[x['seconds']for x in report['operations']if any(x['start']<e and x['end']>s for s,e,n in intervals)]
 assert len(during)>=2,'No two control operations overlapped actual S3 requests'
 report.update(overlapping_operations=len(during),overlap_max_seconds=max(during),part_count=len(intervals),network_mib_s=sum(n for s,e,n in intervals)/1024**2/(intervals[-1][1]-intervals[0][0]))
 store=factory().bind_workspace(rootA,workspace);sha=hashlib.file_digest(source.open('rb'),'sha256').hexdigest()
 # Deliberately interrupt locally before part 2; part 1 went to real R2.
 for action in ('resume','cancel'):
  key=store._object_key('Uploads/'+('c'*32)+'/'+action+'.mp4',sha);cleanup.append(key);journal=rootA/'.r2-journals'/action
  observed.interrupt=True
  try:store.put_file(key,source,journal)
  except InterruptedError:pass
  else:raise AssertionError('local interruption did not occur')
  recorded=json.loads(journal.read_text());assert len(recorded['parts'])==1
  observed.interrupt=False
  if action=='resume':
   count=len(intervals);receipt=store.put_file(key,source,journal);assert len(intervals)-count==8
   with store.processing_file(key,sha256=sha,size=source.stat().st_size,scratch=rootA)as restored:assert hashlib.file_digest(restored.open('rb'),'sha256').hexdigest()==sha
   assert not restored.exists();report['resume_verified']=True
  else:
   store.abort_upload(key,journal)
   try:real_client.list_parts(Bucket=bucket,Key=key,UploadId=recorded['upload_id'])
   except Exception as e:assert e.response['Error']['Code']=='NoSuchUpload'
   else:raise AssertionError('multipart still exists')
   report['cancel_real_r2_verified']=True
  journal.unlink();journal.with_name(journal.name+'.lock').unlink()
 ticks=[b-a for a,b in zip(samples[0]['system_cpu'],samples[-1]['system_cpu'])];report['system_cpu_busy_percent']=100*(sum(ticks)-ticks[3]-ticks[4])/sum(ticks)
 report['broker_cpu_percent_one_core']=100*(samples[-1]['cpu']-samples[0]['cpu'])/(samples[-1]['t']-samples[0]['t'])
 report['metrics']=metrics.copy();report['peak_broker_rss']=max(s['rss']for s in samples);report['min_system_available']=min(s['available']for s in samples);report['scratch_growth_bytes']=max(s['disk']for s in samples)-min(s['disk']for s in samples)
 for principal,ws in ((owner,workspace),(ownerB,workspace_b)):model.stop_owner(principal,ws)
 assert not source.exists();report['safe_eviction']=True;report['private_network_dynamic_user']=True
 report['pass']=True
 (CODE/'concurrent-report.json').write_text(json.dumps(report,indent=2));(CODE/'concurrent-samples.json').write_text(json.dumps(samples));print(json.dumps(report))
finally:
 observed.interrupt=False
 stop.set();thread.join(timeout=60);server.close()
 for principal in (owner,ownerB):
  for j in model.ledger.unverified_for_owner(principal):
   u=model.ledger.target_for_trusted(j)
   if u:subprocess.run(['systemctl','stop',u+'.service'],capture_output=True)
 for key in cleanup:factory().delete(key)
 try:
  for r in factory().bind_workspace(rootA,workspace)._catalogue()['files'].values():factory().delete(r['key'])
 except Exception:pass
