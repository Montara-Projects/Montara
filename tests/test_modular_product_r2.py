"""Core's real S3 transport adapter with deterministic isolated fault injection."""
from pathlib import Path
from uuid import uuid4
import io,hashlib
import pytest
from montara_core.adapters.sqlite_product import SQLiteProductStore,ProductStoragePending
from montara_core.application.ports import StorageError
from montara_core.domain.projects import Project
from montara_core.domain.jobs import TransitionError,JobNotFound
from urano.modular_product_r2 import CoreR2Storage,BUCKET
from urano.modular_product_worker import commercial_policy,storage_policy

class S3:
    def __init__(self):self.uploads={};self.objects={};self.fail=False
    def create_multipart_upload(self,**kw):
        id=str(uuid4());self.uploads[id]=(kw["Key"],kw["Metadata"],{});return {"UploadId":id}
    def list_parts(self,**kw):
        return {"Parts":[{"PartNumber":n,"ETag":str(n)} for n in self.uploads[kw["UploadId"]][2]]}
    def upload_part(self,**kw):
        if self.fail:raise ConnectionError("test disconnect")
        self.uploads[kw["UploadId"]][2][kw["PartNumber"]]=kw["Body"];return {"ETag":str(kw["PartNumber"])}
    def complete_multipart_upload(self,**kw):
        key,meta,parts=self.uploads[kw["UploadId"]];self.objects[key]=(b"".join(parts[i] for i in sorted(parts)),meta)
    def head_object(self,**kw):
        data,meta=self.objects[kw["Key"]];return {"ContentLength":len(data),"Metadata":meta}
    def get_object(self,**kw):return {"Body":io.BytesIO(self.objects[kw["Key"]][0])}

def test_remote_reservation_restore_and_recovery(tmp_path):
    src=tmp_path/"sources";out=tmp_path/"artifacts";src.mkdir();out.mkdir()
    db=tmp_path/"core.sqlite";client=S3()
    remote=CoreR2Storage(client,"a"*32,BUCKET,tmp_path/"journal")
    def open_store(remote):
        return SQLiteProductStore(db,source_root=src,artifact_root=out,policy=commercial_policy,storage_policy=storage_policy,remote_storage=remote)
    store=open_store(remote)
    owner=store.resolve_identity("https://idp.test","owner");project=str(uuid4())
    store.add_project(Project(project,owner,"R2"));store.set_product_entitlement(owner,"pro","test")
    def media(kind,data):
        id=str(uuid4());d=src/project/id;d.mkdir(parents=True);p=d/"source.bin";p.write_bytes(data)
        return id,p
    a,ap=media("audio",b"audio");p,pp=media("photo",b"photo")
    client.fail=True
    with pytest.raises(ProductStoragePending):store.register_product_source(owner,project,a,"source.bin","audio",90000)
    assert ap.exists() and store.list_product_sources(owner,project)==[]
    assert len(store.pending_remote_objects())==1
    store._storage_policy=lambda plan,size,p,a:p+size<=5 and a+size<=5
    with pytest.raises(TransitionError):store.check_product_upload(owner,project,1)
    store._storage_policy=storage_policy
    client.fail=False
    assert store.recover_pending_source(f"{project}/{a}/source.bin")==a
    store.register_product_source(owner,project,p,"source.bin","photo",0)
    assert not store.pending_remote_objects()
    with pytest.raises(StorageError):open_store(None)
    store=open_store(remote)
    recipe=dict(visuals=[p],audio=[a],duration_ms=20000,start_ms=0,quality=1080,aspect="9:16")
    job=store.submit_product(owner,project,"export","push",recipe)
    claim=store.claim_product()
    ap.unlink()
    assert store.locate_source(claim,claim.document["sources"][1]).read_bytes()==b"audio"
    result=store.output_path(claim);result.write_bytes(b"export")
    client.fail=True
    with pytest.raises(ProductStoragePending):store.finish_product(claim,duration_ms=20000)
    assert store.running_attempt()==claim.attempt
    client.fail=False
    done=store.recover_pending_artifact(str(result.relative_to(out)))
    assert done.id==job.id and not store.pending_remote_objects()
    result.unlink()
    assert store.product_artifact(owner,job.id).read_bytes()==b"export"
    foreign=store.resolve_identity("https://idp.test","foreign")
    with pytest.raises(JobNotFound):store.product_artifact(foreign,job.id)
    # Corrupt remote bytes cannot become a restored source.
    result.unlink()
    key=next(k for k,v in client.objects.items() if v[0]==b"export")
    client.objects[key]=(b"xxxxxx",client.objects[key][1])
    with pytest.raises(StorageError):store.product_artifact(owner,job.id)
    assert not result.exists()

def test_native_snapshot_is_cloned_not_replanned(tmp_path):
    import json
    from urano.modular_product_worker import native_snapshot_digest,clone_native_review
    original=tmp_path/"prepared";base=original/"data"
    source=base/"WizardUploads"/"input-1.jpg";source.parent.mkdir(parents=True);source.write_bytes(b"photo")
    project=base/"Projects"/"test.zuckervid";project.mkdir(parents=True)
    plan=project/"project.json";plan.write_text(json.dumps({"source":str(source),"timing":[0,20000]}))
    (original/"native-review.json").write_text(json.dumps({"project":str(project.relative_to(base)),"paths":[str(source.relative_to(base))]}))
    receipt=native_snapshot_digest(original)
    new=tmp_path/"render"
    target,inputs=clone_native_review(new,original,receipt)
    assert json.loads((Path(target)/"project.json").read_text())=={"source":inputs[0],"timing":[0,20000]}
    assert native_snapshot_digest(original)==receipt
    source.write_bytes(b"changed")
    with pytest.raises(RuntimeError,match="changed"):clone_native_review(tmp_path/"invalid",original,receipt)


def test_provision_probe_uses_native_key_and_removes_only_probe(tmp_path):
    from tools.provision_main_sandbox import verify_r2_transport
    class ProbeS3(S3):
        def complete_multipart_upload(self,**kw):
            super().complete_multipart_upload(**kw)
            del self.uploads[kw["UploadId"]]
        def delete_object(self,**kw):
            self.objects.pop(kw["Key"],None)
        def abort_multipart_upload(self,**kw):
            del self.uploads[kw["UploadId"]]
    client=ProbeS3()
    client.objects["unrelated"]=(b"preserve",{})
    verify_r2_transport(client,tmp_path)
    assert client.objects=={"unrelated":(b"preserve",{})}
    assert not client.uploads
    client.fail=True
    with pytest.raises(ConnectionError,match="test disconnect"):
        verify_r2_transport(client,tmp_path)
    assert not client.uploads
    assert client.objects=={"unrelated":(b"preserve",{})}
