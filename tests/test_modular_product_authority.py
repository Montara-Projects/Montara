from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest

from montara_core.adapters.sqlite_product import SQLiteProductStore
from montara_core.adapters.sqlite_core import SQLiteCoreStore
from montara_core.application.ports import StorageError
from montara_core.domain.jobs import TransitionError, JobState, JobNotFound
from montara_core.domain.projects import ProjectNotFound
from urano.modular_product_worker import commercial_policy

def setup(tmp_path):
    sources=tmp_path/"sources";sources.mkdir()
    outputs=tmp_path/"outputs";outputs.mkdir()
    now=[1000]
    store=SQLiteProductStore(tmp_path/"core.db",source_root=sources,artifact_root=outputs,policy=commercial_policy,clock=lambda:now[0])
    def account(plan):
        owner=store.resolve_identity("https://idp.test",plan)
        from montara_core.domain.projects import Project
        project=str(uuid4());store.add_project(Project(project,owner,plan))
        store.set_product_entitlement(owner,plan,"trial" if plan=="free" else "2026-12")
        ids=[]
        for kind in ("photo","video","audio"):
            ident=str(uuid4());folder=sources/project/ident;folder.mkdir(parents=True)
            (folder/"source.bin").write_bytes(kind.encode())
            ids.append(store.register_product_source(owner,project,ident,"source.bin",kind,0 if kind=="photo" else 90000))
        return owner,project,ids
    return store,now,account

def payload(ids,quality=400,duration=30000):
    return dict(visuals=ids[:2],audio=ids[2:],duration_ms=duration,start_ms=0,quality=quality,aspect="9:16")

def test_core_priority_idempotence_and_single_active(tmp_path):
    store,now,account=setup(tmp_path)
    a,p,ids=account("free");b,q,other=account("pro")
    low=store.submit_product(a,p,"low","push",payload(ids))
    assert store.submit_product(a,p,"low","push",payload(ids))==low
    with pytest.raises(TransitionError):store.submit_product(a,p,"second","push",payload(ids))
    with pytest.raises(TransitionError):store.submit_product(a,p,"low","push",payload(ids,duration=20000))
    high=store.submit_product(b,q,"high","push",payload(other,1080))
    with ThreadPoolExecutor(2) as pool:claims=list(pool.map(lambda _:store.claim_product(),range(2)))
    winner=next(c for c in claims if c)
    assert winner.attempt.job_id==high.id and claims.count(None)==1
    assert store.claim_product() is None
    store.fail_product(winner)
    assert store.claim_product() is None
    now[0]+=60
    claim=store.claim_product();assert claim.attempt.job_id==low.id
    assert store.get(a,low.id).state==JobState.RUNNING
    with pytest.raises(JobNotFound):store.get(b,low.id)
    with pytest.raises(TransitionError):store.cancel(a,low.id,1,claim.attempt.id)
    store.fail_product(claim)

def test_plan_change_and_foreign_media(tmp_path):
    store,now,account=setup(tmp_path)
    a,p,ids=account("free");b,q,other=account("pro")
    with pytest.raises(ProjectNotFound):store.submit_product(a,q,"no","push",payload(other))
    with pytest.raises(ProjectNotFound):store.submit_product(a,p,"no","push",payload(other))
    with pytest.raises(TransitionError):store.submit_product(a,p,"quality","push",payload(ids,1080))
    low=store.submit_product(a,p,"queued","push",payload(ids))
    store.set_product_entitlement(a,"starter","2026-12")
    now[0]+=70
    assert store.claim_product() is None
    assert store.get(a,low.id).state==JobState.CANCELLED

def test_legacy_profile_refuses_product_db_and_product_refuses_legacy(tmp_path):
    store,_,_=setup(tmp_path)
    with pytest.raises(StorageError):SQLiteCoreStore(tmp_path/"core.db")
    SQLiteCoreStore(tmp_path/"legacy.db")
    with pytest.raises(StorageError):SQLiteProductStore(tmp_path/"legacy.db",source_root=tmp_path/"sources",artifact_root=tmp_path/"outputs",policy=commercial_policy)
