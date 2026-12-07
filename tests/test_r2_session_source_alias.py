"""Server-created Session aliases to completed Owner uploads, including cold Opus."""
import json,uuid
from pathlib import Path
import pytest
from test_r2_workspace_lifecycle import setup


def session(root):
    media=root/'Uploads'/('a'*32)/'Original.wav.opus';media.parent.mkdir(parents=True);media.write_bytes(b'preserved compact preview')
    (media.parent/'upload.json').write_text(json.dumps({'name':media.name,'complete':True,'restored':media.name}))
    work=root/'Sessions'/('b'*12);links=work/'tracks';links.mkdir(parents=True)
    alias=links/'Original.wav';alias.symlink_to(media)
    (work/'session.json').write_text(json.dumps({'id':'b'*12,'status':'review','tracks':[{'file':alias.name,'path':str(alias)}]}))
    return media,alias,work


def test_session_alias_recovers_cold_compact_upload_without_uploading_original(tmp_path):
    root=tmp_path/'owner';r2=setup(root);media,alias,work=session(root)
    metadata=(work/'session.json').read_bytes();r2.archive_workspace_media(media);media.unlink()
    assert alias.is_symlink()and not alias.exists()
    assert r2.hydrate_workspace([work])=={'files':1,'bytes':len(b'preserved compact preview')}
    assert alias.read_bytes()==b'preserved compact preview'and media.name.endswith('.opus')
    assert (work/'session.json').read_bytes()==metadata
    cold=type(r2)(r2._client,'private-bucket').bind_workspace(root,str(uuid.UUID(hex=r2._workspace)))
    assert cold.referenced_media_path(str(alias.relative_to(root)))==media


@pytest.mark.parametrize('suffix',['.ogg','.mp3','.flac','.wav'])
def test_actual_session_inspection_uses_pcm_name_with_exact_compressed_source(tmp_path,suffix):
    root=tmp_path/'owner';r2=setup(root);media,alias,work=session(root)
    # Match mixer_adapter.session's real inspect result: file=<stem>.wav,
    # path=Sessions/.../tracks/<stem>.<source extension>.
    alias.unlink();alias=work/'tracks'/('Original'+suffix);alias.symlink_to(media)
    state=json.loads((work/'session.json').read_text())
    state['tracks']=[{'file':alias.stem+'.wav','path':str(alias)}]
    (work/'session.json').write_text(json.dumps(state))
    r2.archive_workspace_media(media);media.unlink()
    assert r2.hydrate_workspace([work])['files']==1
    assert alias.read_bytes()==b'preserved compact preview'


@pytest.mark.parametrize('invalid',['unlisted','wrong_id','incomplete','foreign','linked_manifest','different_alias'])
def test_session_alias_requires_same_owner_completed_upload_and_exact_manifest(tmp_path,invalid):
    root=tmp_path/'owner';r2=setup(root);media,alias,work=session(root);m=work/'session.json';state=json.loads(m.read_text())
    if invalid=='unlisted':state['tracks']=[]
    if invalid=='wrong_id':state['id']='c'*12
    if invalid=='different_alias':state['tracks'][0]['file']='other.wav'
    if invalid=='incomplete':(media.parent/'upload.json').write_text(json.dumps({'name':media.name,'complete':False}))
    if invalid=='foreign':
        foreign=tmp_path/'foreign.wav';foreign.write_bytes(b'private');alias.unlink();alias.symlink_to(foreign)
    m.write_text(json.dumps(state))
    if invalid=='linked_manifest':
        actual=tmp_path/'foreign-manifest.json';actual.write_bytes(m.read_bytes());m.unlink();m.symlink_to(actual)
    with pytest.raises(Exception):r2.referenced_media_path(str(alias.relative_to(root)))
