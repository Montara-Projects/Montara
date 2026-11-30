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
 b.owner_media=lambda *a:(_ for _ in ()).throw(AssertionError('storage must not be reached'))
 with pytest.raises(PermissionError):b.media_owner('a',str(uuid.uuid4()),2,'hydrate',['@active'])


def test_active_project_reference_fenced_before_directory_scan(tmp_path):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 root=tmp_path/'owner';root.mkdir();(root/'config.json').write_text(json.dumps({'last_project_path':'/etc'}))
 b=DemoBroker.__new__(DemoBroker);b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args:SimpleNamespace(_root=root,_media_path=lambda p:(_ for _ in ()).throw(AssertionError('foreign root must fail before lookup')))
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
 root=tmp_path/'owner';root.mkdir()
 def rejected(paths):raise RuntimeError('sensitive-identity-and-signed-token')
 b=DemoBroker.__new__(DemoBroker)
 b.editor_connect_owner=lambda *args:SimpleNamespace(close=lambda:None)
 b.owner_media=lambda *args:SimpleNamespace(_root=root,hydrate_workspace=rejected)
 with pytest.raises(RuntimeError,match='Private cloud media unavailable'):
  b.media_owner('owner',str(uuid.uuid4()),1,'hydrate',['@active'])
 assert 'PRIVATE_MEDIA_FAILURE action=hydrate category=RuntimeError' in caplog.text
 assert 'sensitive-identity' not in caplog.text and 'signed-token' not in caplog.text
