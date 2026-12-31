from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest

from montara_core.adapters.sqlite_product import SQLiteProductStore
from montara_core.adapters.sqlite_core import SQLiteCoreStore
from montara_core.application.ports import StorageError
from montara_core.domain.jobs import TransitionError, JobState, JobNotFound
from montara_core.domain.projects import ProjectNotFound
from urano.modular_product_worker import commercial_policy,storage_policy

def setup(tmp_path):
    sources=tmp_path/"sources";sources.mkdir()
    outputs=tmp_path/"outputs";outputs.mkdir()
    now=[1000]
    store=SQLiteProductStore(tmp_path/"core.db",source_root=sources,artifact_root=outputs,policy=commercial_policy,storage_policy=storage_policy,clock=lambda:now[0])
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
    with pytest.raises(StorageError):SQLiteProductStore(tmp_path/"legacy.db",source_root=tmp_path/"sources",artifact_root=tmp_path/"outputs",policy=commercial_policy,storage_policy=storage_policy)

def test_atomic_upload_quota_and_interrupted_retry(tmp_path):
    store,now,account=setup(tmp_path)
    owner,project,ids=account("pro")
    # Same transactional check for every registered object. Tiny test quota
    # exercises the edge without allocating real multi-gigabyte objects.
    store._storage_policy=lambda plan,size,p,a: p+size<=16 and a+size<=16
    assert sum(s["size"] for s in store.list_product_sources(owner,project))==15
    def upload(_):
        ident=str(uuid4());folder=store.source_root/project/ident;folder.mkdir()
        (folder/"source.bin").write_bytes(b"x")
        try:
            store.register_product_source(owner,project,ident,"source.bin","photo",0)
            return True
        except TransitionError:return False
    with ThreadPoolExecutor(2) as pool: verdict=list(pool.map(upload,range(2)))
    assert sorted(verdict)==[False,True]
    assert sum(s["size"] for s in store.list_product_sources(owner,project))==16
    with pytest.raises(TransitionError):store.check_product_upload(owner,project,1)
    first=store.submit_product(owner,project,"retry","push",payload(ids,1080))
    old=store.claim_product()
    # A trusted supervisor confirms the worker is stopped before interruption.
    store.interrupt_product(old.attempt)
    assert store.get(owner,first.id).state==JobState.FAILED
    assert store.retry_product(owner,first.id,old.attempt.generation).state==JobState.QUEUED
    new=store.claim_product()
    assert new.attempt.generation==old.attempt.generation+1
    with pytest.raises(TransitionError):store.interrupt_product(old.attempt)
    store.fail_product(new)


def test_advanced_review_entitlements_and_revision(tmp_path):
    from montara_core.domain.projects import InvalidValue
    store,now,account=setup(tmp_path)
    owner,project,ids=account("pro")
    free,fp,fi=account("free")
    recipe=payload(ids,1080)
    base=store.submit_product(owner,project,"base","push",recipe)
    claim=store.claim_product()
    store.output_path(claim).write_bytes(b"test-only")
    review={"shots":[dict(index=0,source=ids[0],clip_ms=0,start_ms=0,duration_ms=30000)]}
    store.finish_product(claim,duration_ms=30000,review=review)
    ref=store.product_review(owner,base.id)
    assert ref["review"]==review
    with pytest.raises(JobNotFound):store.product_review(free,base.id)
    change={"review":{"job":base.id,"sha256":ref["sha256"]},"shots":[{"index":0,"framing":{"zoom":1.2,"x":.5,"y":.5},"movement":False}]}
    with pytest.raises(TransitionError):
        store.submit_product(owner,project,"bad-ref","push",{**recipe,"edit":{**change,"review":{"job":base.id,"sha256":"0"*64}}})
    with pytest.raises(InvalidValue):
        store.submit_product(owner,project,"bad-shot","push",{**recipe,"edit":{**change,"shots":[{"index":10,"swap":True}]}})
    with pytest.raises(TransitionError):
        store.submit_product(free,fp,"caption","push",{**payload(fi),"edit":{"captions":{"style":"clean_bottom","cues":[{"start_ms":0,"end_ms":500,"lines":["QA"]}]}}})
    edit=store.submit_product(owner,project,"edit","push",{**recipe,"edit":change})
    next_claim=store.claim_product()
    assert next_claim.attempt.job_id==edit.id and next_claim.document["review_base"]==review
    store.fail_product(next_claim)
