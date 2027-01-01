"""Core ingress quota, crash/retry and isolation contracts."""
from hashlib import sha256
from uuid import uuid4
import sqlite3
import pytest
from montara_core.domain.jobs import TransitionError
from montara_core.domain.projects import ProjectNotFound,InvalidValue
from montara_core.adapters.sqlite_product import SQLiteProductStore,ProductStoragePending
from test_modular_product_authority import setup
from urano.modular_product_worker import commercial_policy,storage_policy
from urano.modular_product_ingress import Ingress,CHUNK,_commitment
from urano.modular_product_r2 import CoreR2Storage,BUCKET
from test_modular_product_r2 import S3

def test_ingress_quota_reopen_and_cancel(tmp_path,monkeypatch):
    store,_,account=setup(tmp_path)
    owner,project,_=account("pro");foreign,other,_=account("starter")
    data=b"a"*CHUNK+b"tail";file=tmp_path/"original";file.write_bytes(data)
    upload=str(uuid4());i=Ingress(store)
    # Account already owns 15 bytes; reservation counts before first chunk.
    store._storage_policy=lambda plan,size,p,a:a+size<=15+len(data)
    assert i.begin(owner,project,upload,len(data),_commitment(file))["offset"]==0
    with pytest.raises(TransitionError):store.check_product_upload(owner,project,1)
    with pytest.raises(ProjectNotFound):i.status(foreign,other,upload)
    with pytest.raises(TransitionError):i.begin(owner,project,str(uuid4()),1,"0"*64)
    first=data[:CHUNK];assert i.append(owner,project,upload,0,first,sha256(first).hexdigest())["offset"]==CHUNK
    assert i.append(owner,project,upload,0,first,sha256(first).hexdigest())["offset"]==CHUNK
    with pytest.raises(TransitionError):i.append(owner,project,upload,0,b"b"*CHUNK,sha256(b"b"*CHUNK).hexdigest())
    with pytest.raises(InvalidValue):i.append(owner,project,upload,CHUNK,b"tail","0"*64)
    with pytest.raises(TransitionError):i.finish(owner,project,upload)
    # Simulate a torn, unacknowledged append, then a brand-new store instance.
    with i.lock(project,upload) as path:
        with path.open("ab") as f:f.write(b"ta")
    store=SQLiteProductStore(tmp_path/"core.db",source_root=tmp_path/"sources",artifact_root=tmp_path/"outputs",policy=commercial_policy,storage_policy=lambda plan,size,p,a:a+size<=15+len(data))
    i=Ingress(store);assert i.status(owner,project,upload)["offset"]==CHUNK
    i.append(owner,project,upload,CHUNK,b"tail",sha256(b"tail").hexdigest())
    monkeypatch.setattr("urano.modular_product_ingress.inspect_media",lambda p:("video","mp4",20000,[],[]))
    result=i.finish(owner,project,upload)
    assert result["size"]==len(data) and result["id"]==upload
    assert i.finish(owner,project,upload)==result
    with pytest.raises(TransitionError):i.abort(owner,project,upload)
    with pytest.raises(TransitionError):store.check_product_upload(owner,project,1)
    # Fresh upload on another plan can be explicitly cancelled.
    store._storage_policy=storage_policy
    cancel=str(uuid4());i.begin(foreign,other,cancel,4,"0"*64);i.abort(foreign,other,cancel)
    assert store.active_product_ingress(foreign,other) is None

def test_remote_retry_does_not_double_reserve(tmp_path,monkeypatch):
    from montara_core.domain.projects import Project
    src=tmp_path/"sources";src.mkdir();out=tmp_path/"outputs";out.mkdir()
    client=S3();remote=CoreR2Storage(client,"a"*32,BUCKET,tmp_path/"journals")
    store=SQLiteProductStore(tmp_path/"core.db",source_root=src,artifact_root=out,policy=commercial_policy,storage_policy=lambda plan,size,p,a:a+size<=4,remote_storage=remote)
    owner=store.resolve_identity("https://idp.test","pending");project=str(uuid4())
    store.add_project(Project(project,owner,"retry"));store.set_product_entitlement(owner,"pro","month")
    body=b"data";commitment=sha256(sha256(body).digest()).hexdigest();upload=str(uuid4());i=Ingress(store)
    i.begin(owner,project,upload,4,commitment);i.append(owner,project,upload,0,body,sha256(body).hexdigest())
    monkeypatch.setattr("urano.modular_product_ingress.inspect_media",lambda p:("audio","m4a",20000,[],[]))
    client.fail=True
    with pytest.raises(ProductStoragePending):i.finish(owner,project,upload)
    assert i.status(owner,project,upload)["state"]=="finalizing"
    with pytest.raises(TransitionError):i.abort(owner,project,upload)
    with pytest.raises(TransitionError):store.check_product_upload(owner,project,1)
    client.fail=False
    assert i.finish(owner,project,upload)["id"]==upload
    assert len(store.list_product_sources(owner,project))==1
    assert len(client.objects)==1

def test_v15_migrates_without_losing_sources(tmp_path):
    store,_,account=setup(tmp_path);owner,project,_=account("pro")
    with sqlite3.connect(tmp_path/"core.db") as db:
        db.execute("DROP TABLE product_ingress");db.execute("PRAGMA user_version=15")
    new=SQLiteProductStore(tmp_path/"core.db",source_root=tmp_path/"sources",artifact_root=tmp_path/"outputs",policy=commercial_policy,storage_policy=storage_policy)
    assert len(new.list_product_sources(owner,project))==3
    with sqlite3.connect(tmp_path/"core.db") as db:assert db.execute("PRAGMA user_version").fetchone()==(16,)
