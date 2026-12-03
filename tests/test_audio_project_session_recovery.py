import json,shutil
from pathlib import Path
import pytest
from flask import Flask
from audio_project_api import register_audio_project_api
from audio_project_store import AudioProjects,AudioProjectError


def session(tmp_path):
    root=tmp_path/'owner';root.mkdir(mode=0o700)
    work=root/'Sessions'/('a'*12);folder=work/'preview/6/tracks';folder.mkdir(parents=True)
    audio=folder/'Vócal stereo.wav';audio.write_bytes(b'original preview samples')
    manifest=work/'session.json';manifest.write_text(json.dumps(dict(id='a'*12,status='done',preview_song=6,preview_tracks=[str(audio)])))
    app=Flask(__name__);register_audio_project_api(app,root,tmp_path/'fixtures',remote=True)
    body={'name':'Existing song 6','sources':[str(audio)],'controls':{audio.name:{'fader_db':-7.5,'pan':.25,'mute':False,'fx':{'reverb':{'enabled':True,'amount':28}}}}}
    return app,audio,manifest,body,root


def test_save_detaches_mix_from_mutable_session_preview_and_preserves_controls(tmp_path):
    app,audio,manifest,body,root=session(tmp_path);client=app.test_client()
    first=client.post('/montara/mix/projects',json=body);assert first.status_code==200
    pid=first.json['id'];saved=client.get('/montara/mix/projects/'+pid).json
    stable=Path(saved['sources'][0]);assert stable!=audio and stable.is_relative_to(root/'Uploads')
    assert stable.read_bytes()==audio.read_bytes()and saved['controls']==body['controls']
    assert stable.name==audio.name and not stable.is_symlink()
    # Preparing a different song deletes/replaces the shared preview folder.
    shutil.rmtree(audio.parents[2]);manifest.write_text(json.dumps(dict(id='a'*12,status='ready',preview_song=7,preview_tracks=[])))
    reopened=client.get('/montara/mix/projects/'+pid);assert reopened.status_code==200
    assert reopened.json==saved and stable.read_bytes()==b'original preview samples'
    again=client.post('/montara/mix/projects',json={**body,'project_id':pid,'revision':1,'sources':saved['sources']})
    assert again.status_code==200 and again.json['id']==pid and again.json['revision']==2
    assert len(list((root/'AudioProjects').glob('*.json')))==1


def test_repeated_save_of_same_preview_reuses_one_registered_immutable_upload(tmp_path):
    app,audio,manifest,body,root=session(tmp_path);client=app.test_client()
    first=client.post('/montara/mix/projects',json=body);pid=first.json['id']
    before=client.get('/montara/mix/projects/'+pid).json
    second=client.post('/montara/mix/projects',json={**body,'project_id':pid,'revision':1})
    assert second.status_code==200
    after=client.get('/montara/mix/projects/'+pid).json
    assert after['sources']==before['sources']and after['controls']==before['controls']
    assert len(list((root/'Uploads').glob('*/upload.json')))==1
    assert not list((root/'Uploads').glob('.saved-audio-*'))
    # A new preview at the same Session path must not alter the earlier saved bytes.
    audio.write_bytes(b'different preview window')
    assert Path(before['sources'][0]).read_bytes()==b'original preview samples'
    stale=client.post('/montara/mix/projects',json={**body,'project_id':pid,'revision':1})
    assert stale.status_code==409 and len(list((root/'Uploads').glob('*/upload.json')))==1


def test_interrupted_snapshot_keeps_existing_mix_and_removes_only_its_temporary(tmp_path,monkeypatch):
    app,audio,manifest,body,root=session(tmp_path);client=app.test_client()
    first=client.post('/montara/mix/projects',json=body);pid=first.json['id'];before=(root/'AudioProjects'/(pid+'.json')).read_bytes()
    audio.write_bytes(b'a new independent preview')
    def fail(*args):raise OSError('interrupted copy')
    monkeypatch.setattr(shutil,'copyfileobj',fail)
    response=client.post('/montara/mix/projects',json={**body,'project_id':pid,'revision':1})
    assert response.status_code==400
    assert (root/'AudioProjects'/(pid+'.json')).read_bytes()==before
    assert not list((root/'Uploads').glob('.saved-audio-*'))
    assert len(list((root/'Uploads').glob('*/upload.json')))==1


def test_snapshot_rejects_linked_session_parent(tmp_path):
    root=tmp_path/'owner';root.mkdir();foreign=tmp_path/'foreign';foreign.mkdir()
    target=foreign/'preview/6/tracks';target.mkdir(parents=True);source=target/'kick.wav';source.write_bytes(b'private')
    (root/'Sessions').mkdir();(root/'Sessions'/('a'*12)).symlink_to(foreign,target_is_directory=True)
    with pytest.raises(AudioProjectError):
        AudioProjects(root).save(name='unsafe',sources=[str(root/'Sessions'/('a'*12)/'preview/6/tracks/kick.wav')],controls={})
    assert not list((root/'AudioProjects').glob('*.json'))
    assert source.read_bytes()==b'private'


def test_saved_snapshot_recovers_from_r2_after_session_preparation_changes(tmp_path):
    from test_r2_workspace_lifecycle import setup
    from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
    root=tmp_path/'owner';storage=setup(root)
    work=root/'Sessions'/('b'*12);folder=work/'preview/6/tracks';folder.mkdir(parents=True)
    source=folder/'kick.wav';source.write_bytes(b'recover this exact saved audio')
    manifest=work/'session.json';manifest.write_text(json.dumps(dict(id='b'*12,status='done',preview_song=6,preview_tracks=[str(source)])))
    app=Flask(__name__);register_audio_project_api(app,root,tmp_path/'fixtures',remote=True)
    app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=storage)
    client=app.test_client();body={'name':'cold saved mix','sources':[str(source)],'controls':{source.name:{'fader_db':-6,'pan':-.4}}}
    pid=client.post('/montara/mix/projects',json=body).json['id'];saved=client.get('/montara/mix/projects/'+pid).json
    stable=Path(saved['sources'][0]);metadata=(root/'AudioProjects'/(pid+'.json')).read_bytes()
    manifest.write_text(json.dumps(dict(id='b'*12,status='done',preview_song=7,preview_tracks=[])))
    storage.checkpoint_workspace(idle=lambda:True);assert not stable.exists()
    reopened=client.get('/montara/mix/projects/'+pid);assert reopened.status_code==200 and reopened.json==saved
    assert stable.read_bytes()==b'recover this exact saved audio'
    assert (root/'AudioProjects'/(pid+'.json')).read_bytes()==metadata
