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
 with pytest.raises(ConnectionError):b.stop_owner('owner','workspace')
 assert events==['stopping','cgroup-empty','archive']

def test_cgroup_still_active_prevents_archive():
 b,events=broker(stopped=False)
 with pytest.raises(Exception):b.stop_owner('owner','workspace')
 assert events==['stopping','cgroup-empty']

def test_factory_cannot_enable_r2_in_other_laboratories():
 with pytest.raises(ValueError):DemoBroker('/ignored',instance=H4Instance('fer'),private_media_factory=lambda:None)
