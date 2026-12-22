import hashlib
import json
import uuid

from test_r2_workspace_lifecycle import setup
from urano.r2_private_s3 import PrivateR2S3Storage


def test_only_versioned_stage_map_profile_is_checkpointed_and_restored(tmp_path):
    root=tmp_path/'owner';storage=setup(root)
    cache=root/'Cache'/'musician_evidence';cache.mkdir(parents=True)
    profile=cache/('stage-map-'+'a'*32+'.json')
    body={'version':'a10-stage-map-1','validated_for_stage':False,'observations':[]}
    profile.write_text(json.dumps(body))
    unrelated=cache/'other.json';unrelated.write_text('{}')
    project=root/'Projects'/'test.zuckervid';project.mkdir(parents=True)
    (project/'project.json').write_text(json.dumps({'settings':{'analysis':{'a10_stage_map':{'path':str(profile)}}}}))
    report=storage.checkpoint_workspace(idle=lambda:True)
    relative=str(profile.relative_to(root))
    assert report['files']==1 and profile.is_file()
    assert relative in storage._catalogue()['files']
    assert str(unrelated.relative_to(root)) not in storage._catalogue()['files']
    before=hashlib.sha256(profile.read_bytes()).hexdigest()
    profile.unlink()
    cold=PrivateR2S3Storage(storage._client,'private-bucket').bind_workspace(root,str(uuid.UUID(hex=storage._workspace)))
    assert cold.hydrate_workspace([project])['files']==1
    assert hashlib.sha256(profile.read_bytes()).hexdigest()==before
