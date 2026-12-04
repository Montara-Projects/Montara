"""Focused real Montara/Engine handlers; no render, upload or user data."""
import json
from pathlib import Path
from app import create_montara_app
from core.project import create_project
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate


def test_real_video_and_audio_delete_do_not_need_sources_or_large_edit_plan(tmp_path,monkeypatch):
    root=tmp_path/'owner';root.mkdir(mode=0o700);home=tmp_path/'home';home.mkdir();monkeypatch.setenv('HOME',str(home));monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('MONTARA_SESSION_TOKEN','isolated-delete-acceptance')
    app=create_montara_app(root,samples=False)
    project=create_project('Delete acceptance',str(root/'Projects/legacy.zuckervid'))
    project.data['inputs']['master']={'path':str(root/'Uploads/missing.wav')};project.save()
    (project.folder/'edit_plan.json').write_text(json.dumps({'legacy':'x'*(8*1024**2+1)}))
    export=project.exports_dir/'kept.mp4';export.write_bytes(b'protected export fixture')
    audio=root/'Uploads'/('a'*32)/'source.wav';audio.parent.mkdir(parents=True);audio.write_bytes(b'protected original fixture')
    (audio.parent/'upload.json').write_text(json.dumps({'complete':True,'name':audio.name}))
    app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root)
    c=app.test_client()
    saved=c.post('/montara/mix/projects',json={'name':'Audio acceptance','sources':[str(audio)],'controls':{audio.name:{'fader_db':-5}}})
    assert saved.status_code==200,saved.data
    aid=saved.json['id'];moved=audio.with_suffix('.kept');audio.rename(moved)
    result=c.post('/api/v1/wizard/projects/delete',json={'path':str(project.folder),'keep_exports':True})
    assert result.status_code==200,result.data
    assert not project.folder.exists()
    assert (Path(result.json['trash_path'])/'edit_plan.json').is_file()
    assert len(result.json['kept_exports'])==1 and Path(result.json['kept_exports'][0]).read_bytes()==b'protected export fixture'
    reply=c.post('/montara/mix/projects/'+aid+'/delete',json={'revision':1,'keep_exports':True})
    assert reply.status_code==200,reply.data
    assert moved.read_bytes()==b'protected original fixture'
    assert c.get('/montara/mix/projects').json['projects']==[]
    assert all(p['path']!=str(project.folder)for p in c.get('/api/v1/wizard/projects').json['projects'])
    # Fresh app, same private metadata. No sources reimported, no render.
    again=create_montara_app(root,samples=False).test_client()
    assert again.get('/montara/mix/projects').json['projects']==[]
    assert all(p['path']!=str(project.folder)for p in again.get('/api/v1/wizard/projects').json['projects'])
