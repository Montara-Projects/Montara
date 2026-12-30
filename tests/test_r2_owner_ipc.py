import json,uuid
from unittest.mock import patch
import pytest
from urano.private_editor_connect_admission import verify_owner_media_request
from urano.private_owner_admission import OwnerAdmissionDenied
from urano.project_catalog import ProjectCatalog
from urano.session_auth import SessionStore

def fixture(tmp_path):
 catalog=ProjectCatalog(tmp_path/'projects.sqlite3');sessions=SessionStore(tmp_path/'sessions.sqlite3')
 from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
 registry=NativeOwnerWorkspaceRegistry(catalog);a=sessions.issue('a');b=sessions.issue('b');work=registry.reserve_new('a').workspace_id
 return a,b,work

def frame(a,work,**kw):return json.dumps(dict(op='media_owner',session=a.token,csrf=a.csrf,project_id=work,generation=1,action='hydrate',references=['@active'],**kw)).encode()

def test_real_session_csrf_and_workspace_verified(tmp_path):
 a,b,work=fixture(tmp_path)
 assert verify_owner_media_request(frame(a,work),owner_db_root=tmp_path)==('a',work,1,'hydrate',['@active'])
 with pytest.raises(OwnerAdmissionDenied):verify_owner_media_request(frame(b,work),owner_db_root=tmp_path)
 p=json.loads(frame(a,work));p['csrf']='invalid'
 with pytest.raises((ValueError,OwnerAdmissionDenied)):verify_owner_media_request(json.dumps(p).encode(),owner_db_root=tmp_path)

@pytest.mark.parametrize('change',[{'bucket':'arbitrary'},{'action':'delete'},{'generation':True},{'references':['x']*33},{'references':['bad\x00path']}])
def test_exact_bounded_schema(tmp_path,change):
 a,b,work=fixture(tmp_path);p=json.loads(frame(a,work));p.update(change)
 with pytest.raises((ValueError,OwnerAdmissionDenied)):verify_owner_media_request(json.dumps(p).encode(),owner_db_root=tmp_path)

def test_worker_generation_checked_before_storage():
 from urano.private_broker_service import DemoBroker
 b=DemoBroker.__new__(DemoBroker);b.editor_connect_owner=lambda *a:(_ for _ in ()).throw(PermissionError('stale generation'))
 b.owner_media=lambda *a,**kw:(_ for _ in ()).throw(AssertionError('storage must not be reached'))
 with pytest.raises(PermissionError):b.media_owner('a',str(uuid.uuid4()),2,'hydrate',['@active'])


def test_active_project_reference_fenced_before_directory_scan(tmp_path):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 from pathlib import Path
 root=tmp_path/'owner';root.mkdir();(root/'config.json').write_text(json.dumps({'last_project_path':'/etc'}))
 b=DemoBroker.__new__(DemoBroker);b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args,**kw:SimpleNamespace(_root=root,_media_path=lambda p:(_ for _ in ()).throw(AssertionError('foreign root must fail before lookup')))
 with pytest.raises(RuntimeError):b.media_owner('a',str(uuid.uuid4()),1,'archive',['@active'])

def test_slow_owner_does_not_block_two_other_owner_operations():
 import threading,concurrent.futures,time
 from urano.private_broker_service import serialized_owner_operation
 entered=threading.Event();release=threading.Event()
 class Broker:
  @serialized_owner_operation
  def operation(self,owner,slow=False):
   if slow:entered.set();assert release.wait(2)
   return owner
 broker=Broker()
 with concurrent.futures.ThreadPoolExecutor(max_workers=3)as pool:
  first=pool.submit(broker.operation,'slow-owner',True);assert entered.wait(1)
  a=pool.submit(broker.operation,'owner-b');b=pool.submit(broker.operation,'owner-c')
  try:assert a.result(timeout=.5)=='owner-b'and b.result(timeout=.5)=='owner-c'and not first.done()
  finally:release.set()


def test_media_diagnostics_never_echo_sdk_exception_details(tmp_path, caplog):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 from pathlib import Path
 root=tmp_path/'owner';root.mkdir()
 def rejected(paths):raise RuntimeError('sensitive-identity-and-signed-token')
 b=DemoBroker.__new__(DemoBroker)
 b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args,**kw:SimpleNamespace(_root=root,hydrate_workspace=rejected)
 with pytest.raises(RuntimeError,match='Private cloud media unavailable'):
  b.media_owner('owner',str(uuid.uuid4()),1,'hydrate',['@active'])
 assert 'PRIVATE_MEDIA_FAILURE action=hydrate category=RuntimeError' in caplog.text
 assert 'sensitive-identity' not in caplog.text and 'signed-token' not in caplog.text


def test_existing_listener_bounds_running_and_queued_connections(tmp_path):
 import socket,threading,time
 from urano.private_broker_service import serve_broker_connections
 server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);path=str(tmp_path/'queue.sock');server.bind(path);server.listen(16)
 stop=threading.Event();metrics={};connections=[]
 def handler(conn,listener):
  with conn:conn.settimeout(2);conn.recv(1)
 runner=threading.Thread(target=serve_broker_connections,args=([server],handler),kwargs={'stop_event':stop,'metrics':metrics});runner.start()
 try:
  for _ in range(8):
   c=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);c.connect(path);connections.append(c)
  until=time.monotonic()+1
  while metrics.get('peak',0)<8 and time.monotonic()<until:time.sleep(.01)
  assert metrics['peak']==8
  extra=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);extra.settimeout(1);extra.connect(path);assert extra.recv(1)==b'';extra.close();assert metrics['rejected']==1
 finally:
  for c in connections:c.close()
  stop.set();runner.join(3);server.close()
 assert not runner.is_alive()and metrics['inflight']==0


def test_media_lane_reserves_control_capacity_and_bounds_queue(tmp_path):
 import socket,threading,time
 from urano.private_broker_service import serve_broker_connections,BusyOwner
 server=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);path=str(tmp_path/'media.sock');server.bind(path);server.listen(16)
 stop=threading.Event();release=threading.Event();metrics={};clients=[];active=[];lock=threading.Lock()
 def work():
  with lock:active.append(1)
  assert release.wait(3)
  return b'D'
 def handler(conn,listener,submit):
  kind=conn.recv(1)
  if kind==b'M':
   try:future=submit(work)
   except BusyOwner:conn.sendall(b'B');conn.close();return
   def done(f):
    try:conn.sendall(f.result())
    finally:conn.close()
   future.add_done_callback(done);return future
  with conn:conn.sendall(b'C')
 thread=threading.Thread(target=serve_broker_connections,args=([server],handler),kwargs={'stop_event':stop,'metrics':metrics,'defer_media':True});thread.start()
 def client(kind):
  c=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);c.settimeout(1);c.connect(path);c.sendall(kind);clients.append(c);return c
 try:
  for _ in range(4):client(b'M')
  until=time.monotonic()+1
  while (metrics.get('media_inflight',0)<4 or len(active)<2) and time.monotonic()<until:time.sleep(.005)
  assert metrics['media_inflight']==4 and len(active)==2
  assert client(b'M').recv(1)==b'B'
  # Even a full transfer queue leaves the existing control executors available.
  for _ in range(4):assert client(b'C').recv(1)==b'C'
  assert metrics['media_rejected']==1 and metrics['media_peak']==4
 finally:
  release.set();stop.set();thread.join(4)
  for c in clients:c.close()
  server.close()
 assert not thread.is_alive()and metrics['inflight']==metrics['media_inflight']==0


def test_archive_remote_receipt_after_idle_cleanup(tmp_path):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 from pathlib import Path
 import hashlib
 root=tmp_path/'owner';target=root/'Projects'/'edit.zuckervid'/'export.mp4'
 target.parent.mkdir(parents=True);sha=hashlib.sha256(b'persisted-export').hexdigest()
 class Store:
  _root=root;_MEDIA_SUFFIXES={'.mp4'}
  def archivable_workspace_file(self,path):
   from urano.r2_private_s3 import PrivateR2S3Storage
   return PrivateR2S3Storage.archivable_workspace_file(self,path)
  def _media_path(self,relative):
   p=Path(relative)
   if p.is_absolute() or '..' in p.parts:raise ValueError('outside owner')
   out=root/p
   if any(v.is_symlink() for v in [out,*out.parents] if v!=root.parent):raise ValueError('linked')
   return out
  def referenced_media_path(self,relative):return self._media_path(relative)
  def _catalogue(self):return {'files':{'Projects/edit.zuckervid/export.mp4':{'key':'workspaces/test/'+sha,'size':16,'sha256':sha}}}
  def _verify_head(self,key,size,claimed):assert (key,size,claimed)==('workspaces/test/'+sha,16,sha)
  def archive_workspace_media(self,path):raise AssertionError('no new upload')
 store=Store();b=DemoBroker.__new__(DemoBroker)
 b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args,**kw:store
 result=b.media_owner('a',str(uuid.uuid4()),1,'archive',[str(target)])
 assert result=={'ok':True,'files':0}


def test_archive_remote_receipt_rejects_missing_unregistered_and_linked(tmp_path):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 from pathlib import Path
 root=tmp_path/'owner';folder=root/'Projects'/'edit.zuckervid';folder.mkdir(parents=True)
 class Store:
  _root=root;_MEDIA_SUFFIXES={'.mp4'}
  def archivable_workspace_file(self,path):
   from urano.r2_private_s3 import PrivateR2S3Storage
   return PrivateR2S3Storage.archivable_workspace_file(self,path)
  def _media_path(self,relative):
   p=root/relative
   if p.is_symlink():raise ValueError('linked')
   return p
  def referenced_media_path(self,relative):return self._media_path(relative)
  def _catalogue(self):return {'files':{}}
  def archive_workspace_media(self,path):raise AssertionError('never archive invalid')
 b=DemoBroker.__new__(DemoBroker);b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args,**kw:Store()
 missing=folder/'missing.mp4'
 with pytest.raises(RuntimeError,match='Private cloud media unavailable'):
  b.media_owner('a',str(uuid.uuid4()),1,'archive',[str(missing)])
 missing.symlink_to('/etc/passwd')
 with pytest.raises(RuntimeError,match='Private cloud media unavailable'):
  b.media_owner('a',str(uuid.uuid4()),1,'archive',[str(missing)])

def test_commercial_inventory_owner_proof(tmp_path):
 a,b,work=fixture(tmp_path)
 packet=json.loads(frame(a,work));packet.update(action='quota-inventory',references=[])
 assert verify_owner_media_request(json.dumps(packet).encode(),owner_db_root=tmp_path)==('a',work,1,'quota-inventory',[])
 packet['references']=['@active']
 with pytest.raises(ValueError):verify_owner_media_request(json.dumps(packet).encode(),owner_db_root=tmp_path)
 packet.update(references=[],session=b.token,csrf=b.csrf)
 with pytest.raises(OwnerAdmissionDenied):verify_owner_media_request(json.dumps(packet).encode(),owner_db_root=tmp_path)

def test_commercial_inventory_broker_reports_separate_counts(tmp_path):
 from contextlib import nullcontext
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 from urano.commercial_r2_inventory import RemoteInventory
 b=DemoBroker.__new__(DemoBroker);b.ledger=SimpleNamespace(instance=SimpleNamespace(name='jmlab'))
 b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args,**kw:SimpleNamespace(_root=tmp_path,_client=object(),_bucket='bucket',workspace_lock=nullcontext)
 with patch('urano.commercial_r2_inventory.inventory_private_r2',return_value=RemoteInventory(70,3,{},70)),patch('urano.commercial_storage.occupied',return_value=20):
  result=b.media_owner('a',str(uuid.uuid4()),1,'quota-inventory',[])
  assert result==dict(ok=True,remote_bytes=70,remote_objects=3,local_reserved_bytes=20,reconciliation_required=True)
