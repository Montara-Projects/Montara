from types import SimpleNamespace
import pytest
from urano.private_broker_service import DemoBroker
from urano.h4_instance import H4Instance

def broker(fail=False,stopped=True):
 events=[];b=DemoBroker.__new__(DemoBroker);job=SimpleNamespace(state='running',project_id='workspace')
 class Ledger:
  def unverified_for_owner(self,owner):return [job]
  def request_stop(self,j):j.state='stopping';events.append('stopping');return j
  def confirm_stopped(self,j,**kw):events.append('confirmed')
 class Store:
  def checkpoint_workspace(self,**kw):
   assert kw['idle']();events.append('archive')
   if fail:raise ConnectionError('R2 unavailable')
 b.ledger=Ledger();b.control=SimpleNamespace(stop_verified=lambda j:events.append('cgroup-empty')or stopped)
 b.owner_media=lambda owner,project:Store()
 return b,events

def test_r2_cleanup_occurs_after_os_stop_proof_before_slot_release():
 b,events=broker();assert b.stop_owner('owner','workspace')['state']=='stopped'
 assert events==['stopping','cgroup-empty','archive','confirmed']

def test_r2_failure_never_releases_owner_as_clean():
 b,events=broker(fail=True)
 with pytest.raises(RuntimeError):b.stop_owner('owner','workspace')
 assert events==['stopping','cgroup-empty','archive']

def test_cgroup_still_active_prevents_archive():
 b,events=broker(stopped=False)
 with pytest.raises(Exception):b.stop_owner('owner','workspace')
 assert events==['stopping','cgroup-empty']

def test_factory_cannot_enable_r2_in_other_laboratories():
 with pytest.raises(ValueError):DemoBroker('/ignored',instance=H4Instance('fer'),private_media_factory=lambda:None)


def test_cold_ensure_polls_one_real_future_scoped_to_owner_and_workspace():
 from concurrent.futures import Future
 b=DemoBroker.__new__(DemoBroker);b.ledger=SimpleNamespace(unverified_for_owner=lambda owner:[])
 submitted=[]
 def submit(fn,*args):
  future=Future();submitted.append((args,future));return future
 first=b.ensure_owner_progress('a','workspace-a',submit)
 assert first=={'ok':True,'project_id':'workspace-a','state':'preparing'}
 assert b.ensure_owner_progress('a','workspace-a',submit)==first and len(submitted)==1
 with pytest.raises(Exception):b.ensure_owner_progress('a','workspace-b',submit)
 assert b.ensure_owner_progress('b','workspace-b',submit)['state']=='preparing'and len(submitted)==2
 ready={'ok':True,'project_id':'workspace-a','state':'ready','generation':7}
 submitted[0][1].set_result(ready)
 b.ledger.unverified_for_owner=lambda owner:[SimpleNamespace(project_id='workspace-a',generation=7,state='running')]if owner=='a' else []
 b.ensure_owner=lambda owner,workspace:ready
 assert b.ensure_owner_progress('a','workspace-a',submit)==ready
 submitted[1][1].set_exception(RuntimeError('real recovery failure'))
 with pytest.raises(RuntimeError,match='real recovery failure'):b.ensure_owner_progress('b','workspace-b',submit)


def test_completed_recovery_never_reuses_a_closed_or_superseded_generation():
 from concurrent.futures import Future
 from urano.job_recovery_ledger import StaleJob
 b=DemoBroker.__new__(DemoBroker);b.ledger=SimpleNamespace(unverified_for_owner=lambda owner:[])
 future=Future();future.set_result({'ok':True,'project_id':'workspace','state':'ready','generation':3})
 b._owner_start_futures={'owner':('workspace',future)}
 with pytest.raises(StaleJob):b.ensure_owner_progress('owner','workspace',lambda *a:pytest.fail('must not admit another worker'))


def test_long_close_polls_one_future_per_owner_without_repeating_stop_or_hiding_cloud_error():
 from concurrent.futures import Future
 b=DemoBroker.__new__(DemoBroker);jobs={'a':[SimpleNamespace(project_id='workspace-a',state='running',generation=1)],
                                     'b':[SimpleNamespace(project_id='workspace-b',state='running',generation=1)]}
 latest={owner:values[0] for owner,values in jobs.items()}
 b.ledger=SimpleNamespace(unverified_for_owner=lambda owner:jobs[owner],latest_for_owner=lambda owner:latest[owner])
 submitted=[]
 def submit(fn,*args):
  f=Future();submitted.append((args,f));return f
 pending=b.stop_owner_progress('a','workspace-a',1,submit)
 assert pending=={'ok':True,'project_id':'workspace-a','state':'closing'}
 for _ in range(40):assert b.stop_owner_progress('a','workspace-a',1,submit)==pending
 assert len(submitted)==1
 with pytest.raises(Exception):b.stop_owner_progress('a','workspace-b',1,submit)
 assert b.stop_owner_progress('b','workspace-b',1,submit)['state']=='closing'
 assert len(submitted)==2
 jobs['a']=[];latest['a'].state='stopped';submitted[0][1].set_result({'ok':True,'project_id':'workspace-a','state':'stopped'})
 assert b.stop_owner_progress('a','workspace-a',1,submit)['state']=='stopped'
 submitted[1][1].set_exception(RuntimeError('Cloud archive failed'))
 with pytest.raises(RuntimeError,match='Cloud archive failed'):b.stop_owner_progress('b','workspace-b',1,submit)
 assert jobs['b']  # A failed archive never releases the Owner slot.


def test_close_completion_cannot_attest_a_reopened_owner():
 from concurrent.futures import Future
 from urano.job_recovery_ledger import StaleJob
 b=DemoBroker.__new__(DemoBroker);f=Future();f.set_result({'ok':True,'project_id':'workspace','state':'stopped'})
 b._owner_stop_futures={'owner':('workspace',1,f)}
 b.ledger=SimpleNamespace(latest_for_owner=lambda _:SimpleNamespace(project_id='workspace',state='running',generation=2))
 with pytest.raises(StaleJob):b.stop_owner_progress('owner','workspace',1,lambda *a:pytest.fail('No second stop'))

def test_queued_old_stop_cannot_stop_new_generation():
 from urano.job_recovery_ledger import StaleJob
 b,events=broker()
 b.ledger.unverified_for_owner('owner')[0].generation=2
 with pytest.raises(StaleJob):b.stop_owner('owner','workspace',1)
 assert events==[]


def test_first_owner_without_state_directory_can_reach_systemd_but_missing_existing_owner_cannot():
 b=DemoBroker.__new__(DemoBroker)
 b.owner_media=lambda *_:None
 b.ledger=SimpleNamespace(latest_for_owner=lambda owner:None)
 b.verify_owner_storage_before_start('brand-new','workspace')
 b.ledger=SimpleNamespace(latest_for_owner=lambda owner:SimpleNamespace(state='stopped'))
 with pytest.raises(RuntimeError,match='Previously used'):
  b.verify_owner_storage_before_start('existing','workspace')
 b.owner_media=lambda *_:object()
 b.verify_owner_storage_before_start('existing','workspace')
 def bad_namespace(*_):raise RuntimeError('Read-only namespace')
 b.owner_media=bad_namespace
 with pytest.raises(RuntimeError,match='Read-only'):
  b.verify_owner_storage_before_start('brand-new','workspace')
