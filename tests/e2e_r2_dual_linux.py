"""ROOT-only isolated actual Montara API acceptance. Never targets user projects.
Requires code/vendor/media plus worker.py/client.py copied from sibling real-editor
acceptance scripts. This is API acceptance, not browser/Google validation.
Two actual multipart transfers plus a third Owner; no browser/Google acceptance.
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
ownerC='r2-control-'+uuid.uuid4().hex;c=sessions.issue(ownerC);workspace_c=registry.reserve_new(ownerC).workspace_id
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
  start=time.monotonic();(qa/('part-'+kw['Key'].split('/')[1])).touch()
  try:return real_client.upload_part(**kw)
  finally:
   intervals.append((start,time.monotonic(),len(kw['Body']),kw['Key'].split('/')[1]));(qa/('part-'+kw['Key'].split('/')[1])).unlink(missing_ok=True)
observed=ObservedClient();factory=lambda:PrivateR2S3Storage(observed,bucket);model.private_media_factory=factory
server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);sock=qa/'control.sock';server.bind(str(sock));os.chown(sock,web.pw_uid,web.pw_gid);os.chmod(sock,0o600);server.listen(8)
from concurrent.futures import Future
def handle(conn,listener,media_submit):
 conn.settimeout(6)
 def reply(r):
  with conn:
   try:
    if isinstance(r,EditorFdLease):send_editor_fd(conn,r)
    else:conn.sendall(json.dumps(r).encode()+b'\n')
   except OSError:pass
 try:r=dispatch_owner(conn,web.pw_uid,auth,model,media_submit=media_submit)
 except Exception as e:r={'ok':False,'error':type(e).__name__}
 if isinstance(r,Future):
  def done(f):
   try:result=f.result()
   except Exception as e:result={'ok':False,'error':type(e).__name__}
   reply(result)
  r.add_done_callback(done);return r
 reply(r)
thread=threading.Thread(target=serve_broker_connections,args=([server],handle),kwargs={'stop_event':stop,'metrics':metrics,'defer_media':True});thread.start()
def monitor():
 while not stop.wait(.1):
  rss=next(int(x.split()[1])*1024 for x in Path('/proc/self/status').read_text().splitlines()if x.startswith('VmRSS:'))
  mem={a:int(b.split()[0])*1024 for a,b in (x.split(':',1)for x in Path('/proc/meminfo').read_text().splitlines())}
  samples.append(dict(t=time.monotonic(),rss=rss,cpu=time.process_time(),system_cpu=[int(n)for n in Path('/proc/stat').read_text().splitlines()[0].split()[1:]],available=mem['MemAvailable'],disk=shutil.disk_usage(state).free,io=Path('/proc/self/io').read_text()))
threading.Thread(target=monitor,daemon=True).start()
try:
 for principal,ws in ((owner,workspace),(ownerB,workspace_b),(ownerC,workspace_c)):
  model.demo_start(principal,ws)
  j=model.ledger.unverified_for_owner(principal)[0];unit=model.ledger.target_for_trusted(j);units.append(unit)
  props=subprocess.check_output(['systemctl','show',unit,'-p','PrivateNetwork','-p','DynamicUser'],text=True);assert 'PrivateNetwork=yes'in props and'DynamicUser=yes'in props
 rootA=Path('/var/lib/private')/owner_state_directory(owner,instance=instance)
 source=rootA/'Uploads'/('a'*32)/'real-media.mp4';source.parent.mkdir(parents=True);shutil.copyfile(args.source,source)
 uid=rootA.stat().st_uid;os.chown(source.parent,uid,uid);os.chown(source,uid,uid)
 (source.parent/'upload.json').write_text(json.dumps({'name':source.name,'complete':True}));os.chown(source.parent/'upload.json',uid,uid)
 rootB=Path('/var/lib/private')/owner_state_directory(ownerB,instance=instance)
 source_b=rootB/'Uploads'/('b'*32)/'real-media.mp4';source_b.parent.mkdir(parents=True);shutil.copyfile(args.source,source_b)
 uid_b=rootB.stat().st_uid;os.chown(source_b.parent,uid_b,uid_b);os.chown(source_b,uid_b,uid_b)
 (source_b.parent/'upload.json').write_text(json.dumps({'name':source_b.name,'complete':True}));os.chown(source_b.parent/'upload.json',uid_b,uid_b)
 for f in auth.iterdir():os.chown(f,web.pw_uid,web.pw_gid)
 os.chown(auth,web.pw_uid,web.pw_gid)
 payload=dict(a=dict(token=a.token,csrf=a.csrf),b=dict(token=b.token,csrf=b.csrf),c=dict(token=c.token,csrf=c.csrf),workspace=workspace,workspace_b=workspace_b,workspace_c=workspace_c,socket=str(sock),source=str(source),source_b=str(source_b),marker_a=str(qa/('part-'+uuid.UUID(workspace).hex)),marker_b=str(qa/('part-'+uuid.UUID(workspace_b).hex)))
 begin=time.monotonic();cpu=time.process_time()
 run=subprocess.run([str(ENGINE/'python/bin/python3'),str(CODE/'dual-client.py')],input=json.dumps(payload),capture_output=True,text=True,user=web.pw_uid,group=web.pw_gid,env={'PATH':'/usr/bin:/bin','PYTHONPATH':str(CODE)+':'+str(BASE)+':'+str(ENGINE/'site')},timeout=240)
 (CODE/'dual-client.log').write_text(run.stdout+'\n'+run.stderr)
 assert run.returncode==0, 'client failed, inspect private log'
 report=json.loads(run.stdout);elapsed=time.monotonic()-begin
 report.update(bytes=source.stat().st_size,archive_seconds=elapsed,archive_mib_s=source.stat().st_size/1024**2/elapsed,aggregate_mib_s=2*source.stat().st_size/1024**2/elapsed,cpu_seconds=time.process_time()-cpu)
 groups={name:[(s,e)for s,e,n,w in intervals if w==uuid.UUID(ws).hex]for name,ws in (('a',workspace),('b',workspace_b))}
 both=[x['seconds']for x in report['operations']if all(any(x['start']<e and x['end']>s for s,e in group)for group in groups.values())]
 assert len(both)>=2,'control requests did not overlap both real multipart streams'
 report.update(overlapping_both=len(both),control_max_seconds=max(both),parts=len(intervals),bytes_total=2*source.stat().st_size)
 sha=hashlib.file_digest(source.open('rb'),'sha256').hexdigest()
 # Existing close verifies remote readback before eviction.
 for principal,ws in ((owner,workspace),(ownerB,workspace_b),(ownerC,workspace_c)):model.stop_owner(principal,ws)
 assert not source.exists()and not source_b.exists();report['safe_eviction']=True
 # A rollback retains the proven R2 adapter, not a VM-only data path.
 import importlib.util
 spec=importlib.util.spec_from_file_location('rollback_r2',CODE/'rollback-r2.py');rollback=importlib.util.module_from_spec(spec);spec.loader.exec_module(rollback)
 old=rollback.PrivateR2S3Storage(real_client,bucket).bind_workspace(rootA,workspace)
 old.hydrate_workspace([source]);assert hashlib.file_digest(source.open('rb'),'sha256').hexdigest()==sha
 report['rollback_r2_only_recovery']=True
 class FailRead:
  def __getattr__(self,n):return getattr(real_client,n)
  def get_object(self,**kw):raise ConnectionError('deliberate failed readback')
 bad=PrivateR2S3Storage(FailRead(),bucket).bind_workspace(rootA,workspace)
 try:bad.checkpoint_workspace(idle=lambda:True)
 except ConnectionError:pass
 else:raise AssertionError('failed readback was accepted')
 assert source.is_file();report['failed_readback_preserves_local']=True
 old.checkpoint_workspace(idle=lambda:True);assert not source.exists()
 report['private_network_dynamic_user']=True
 ticks=[b-a for a,b in zip(samples[0]['system_cpu'],samples[-1]['system_cpu'])];report['system_cpu_busy_percent']=100*(sum(ticks)-ticks[3]-ticks[4])/sum(ticks)
 report['broker_cpu_percent_one_core']=100*(samples[-1]['cpu']-samples[0]['cpu'])/(samples[-1]['t']-samples[0]['t'])
 report['metrics']=metrics.copy();report['peak_broker_rss']=max(s['rss']for s in samples);report['min_system_available']=min(s['available']for s in samples);report['scratch_growth_bytes']=max(s['disk']for s in samples)-min(s['disk']for s in samples)

 report['pass']=True
 (CODE/'dual-report.json').write_text(json.dumps(report,indent=2));(CODE/'dual-samples.json').write_text(json.dumps(samples));print(json.dumps(report))
finally:
 observed.interrupt=False
 stop.set();thread.join(timeout=60);server.close()
 for principal in (owner,ownerB,ownerC):
  for j in model.ledger.unverified_for_owner(principal):
   u=model.ledger.target_for_trusted(j)
   if u:subprocess.run(['systemctl','stop',u+'.service'],capture_output=True)
 for key in cleanup:factory().delete(key)
 try:
  for root,ws in ((rootA,workspace),(rootB,workspace_b)):
   for r in factory().bind_workspace(root,ws)._catalogue()['files'].values():factory().delete(r['key'])
 except Exception:pass
