"""Actual Full Session -> Mixer preview alias contract observed in JM Brave."""
import json
import pytest
from test_r2_workspace_lifecycle import setup
from urano.r2_private_s3 import R2StorageConfigurationError

def prepared(root):
    storage=setup(root)
    session=root/'Sessions'/('a'*12)
    audio=session/'preview/1/tracks/Kick.wav';audio.parent.mkdir(parents=True);audio.write_bytes(b'compact-session-excerpt')
    manifest=session/'session.json'
    manifest.write_text(json.dumps({'id':'a'*12,'status':'ready','preview_song':1,'preview_tracks':[str(audio)]}))
    alias=root/'Mixer'/('b'*12)/'tracks/Kick.wav';alias.parent.mkdir(parents=True);alias.symlink_to(audio)
    (alias.parents[1]/'plan.json').write_text(json.dumps({'tracks':[{'path':str(alias)}]}))
    return storage,audio,alias,manifest

def test_mixer_recovers_exact_registered_session_preview(tmp_path):
    root=tmp_path/'owner';s,audio,alias,manifest=prepared(root)
    metadata=manifest.read_bytes();s.archive_workspace_media(audio);audio.unlink()
    result=s.hydrate_workspace([alias.parents[1]])
    assert result=={'files':1,'bytes':len(b'compact-session-excerpt')}
    assert alias.read_bytes()==b'compact-session-excerpt'
    assert s.referenced_media_path(str(alias.relative_to(root)))==audio
    assert manifest.read_bytes()==metadata

@pytest.mark.parametrize('invalid',['unlisted','wrong_session','wrong_song','wrong_name','linked_manifest','foreign','linked_parent'])
def test_mixer_session_preview_is_owner_and_manifest_bound(tmp_path,invalid):
    root=tmp_path/'owner';s,audio,alias,manifest=prepared(root)
    data=json.loads(manifest.read_text())
    if invalid=='unlisted':data['preview_tracks']=[]
    if invalid=='wrong_session':data['id']='c'*12
    if invalid=='wrong_song':data['preview_song']=2
    if invalid=='wrong_name':
        alias.unlink();alias=alias.with_name('Other.wav');alias.symlink_to(audio)
    if invalid=='foreign':
        foreign=tmp_path/'foreign.wav';foreign.write_bytes(b'private');alias.unlink();alias.symlink_to(foreign)
    manifest.write_text(json.dumps(data))
    if invalid=='linked_manifest':
        outside=tmp_path/'manifest.json';outside.write_bytes(manifest.read_bytes());manifest.unlink();manifest.symlink_to(outside)
    if invalid=='linked_parent':
        original=audio.parent;new=original.with_name('actual');original.rename(new);original.symlink_to(new,target_is_directory=True)
    with pytest.raises(R2StorageConfigurationError):s.referenced_media_path(str(alias.relative_to(root)))
