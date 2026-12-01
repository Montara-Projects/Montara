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
