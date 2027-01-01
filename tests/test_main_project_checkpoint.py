import hashlib,json,sqlite3
from pathlib import Path
import pytest
from montara_core.domain.jobs import TransitionError
from test_modular_product_authority import setup,payload
from urano.modular_product_worker import native_snapshot_digest,clone_native_review
from tools.core_project_checkpoint import create,verify,restore

def test_verified_checkpoint_restores_approved_review_and_media(tmp_path):
    root=tmp_path/"main";root.mkdir(mode=0o700)
    store,now,account=setup(root)
    # The operator CLI convention is core.sqlite / sources / artifacts.
    # Freeze this isolated test DB; no other API or worker exists.
    owner,project,ids=account("pro")
    request={**payload(ids,1080),"prepare":True}
    job=store.submit_product(owner,project,"review","push",request)
    claim=store.claim_product()
    work=root/"workers"/claim.attempt.id;data=work/"data"
    project_path=data/"Projects"/"test.zuckervid";project_path.mkdir(parents=True)
    media=data/"WizardUploads"/"input-1.jpg";media.parent.mkdir();media.write_bytes(b"photo")
    (project_path/"project.json").write_text(json.dumps({"source":str(media)}))
    (work/"native-review.json").write_text(json.dumps({"project":str(project_path.relative_to(data)),"paths":[str(media.relative_to(data))],"data_origin":str(data)}))
    receipt=native_snapshot_digest(work)
    review={"shots":[{"index":0,"source":ids[0],"clip_ms":0,"start_ms":0,"duration_ms":30000}],"native_snapshot":receipt}
    store.finish_preparation(claim,review)
    with sqlite3.connect(root/"core.db") as src,sqlite3.connect(root/"core.sqlite") as out:src.backup(out)
    (root/"outputs").rename(root/"artifacts")
    (root/"private-config.json").write_text('{"secret":"must never copy"}')
    with pytest.raises(ValueError):create(root,tmp_path/"unclean",stopped=False)
    checkpoint=tmp_path/"backup"
    sha=create(root,checkpoint,stopped=True)
    assert not (checkpoint/"private-config.json").exists()
    assert verify(checkpoint,sha)["root"]==str(root)
    restored=tmp_path/"restored";restore(checkpoint,restored,sha)
    old=restored/"workers"/claim.attempt.id
    assert native_snapshot_digest(old)==receipt
    new=tmp_path/"next"
    target,paths=clone_native_review(new,old,receipt)
    assert json.loads((Path(target)/"project.json").read_text())["source"]==paths[0]
    assert Path(paths[0]).read_bytes()==b"photo"
    with pytest.raises(ValueError):restore(checkpoint,restored,sha)
    sample=next((checkpoint/"sources").rglob("source.bin"));sample.write_bytes(b"tamper")
    with pytest.raises(ValueError,match="content mismatch"):verify(checkpoint,sha)
