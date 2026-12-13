import json
from pathlib import Path
import pytest
from flask import Flask
import full_session
from mixer_preview_cache import source_key,load_plan,save_plan


def fixture(root):
 work=root/'Sessions'/('a'*12);(work/'preview/1/tracks').mkdir(parents=True)
 track=work/'preview/1/tracks/Bass.wav';track.write_bytes(b'bounded PCM')
 data=dict(id='a'*12,status='ready',duration=30,songs=[dict(id=1,start=0,end=30,selected=True)],
  preview_song=1,preview_at=None,tracks=[dict(file='Bass.wav',path=str(root/'Uploads/source.opus'),offset=0,duration=30,samplerate=48000,channels=1)],preview_tracks=[str(track)])
 data['preview_key']=full_session.preview_identity(data)
 (work/'session.json').write_text(json.dumps(data))
 return work,track,data


def test_preview_reuses_valid_pcm_and_invalidates_changed_audio_window(tmp_path,monkeypatch):
 root=tmp_path/'owner';work,track,data=fixture(root);before=track.stat().st_ino
 launches=[];monkeypatch.setattr(full_session,'launch',lambda *a:launches.append(a))
 app=Flask(__name__);full_session.register_full_session(app,root,tmp_path/'fixtures');c=app.test_client()
 reply=c.post('/montara/session/'+data['id']+'/prepare',json={'songs':data['songs'],'song':1})
 assert reply.status_code==200 and not launches and track.stat().st_ino==before
 assert reply.json['prepared_preview']['key']==data['preview_key']
 changed=[dict(data['songs'][0],end=25)]
 reply=c.post('/montara/session/'+data['id']+'/prepare',json={'songs':changed,'song':1})
 assert reply.status_code==202 and len(launches)==1 and not track.exists()
 assert reply.json['prepared_preview'] is None


@pytest.mark.parametrize('field,value',[('offset',2),('samplerate',44100),('path','other-source')])
def test_preview_identity_invalidates_source_changes(tmp_path,field,value):
 _,_,data=fixture(tmp_path);data['tracks'][0][field]=value
 assert full_session.prepared_preview(data) is None


def test_automatic_plan_is_exact_audio_and_types_scoped_and_job_independent(tmp_path,monkeypatch):
 _,track,_=fixture(tmp_path)
 import mixer_adapter.session as session
 monkeypatch.setattr(session,'deployed_mixer_revision',lambda:'pinned-mixer')
 root=Path(__file__).resolve().parents[1]
 key=source_key([track],{},root)
 cache=tmp_path/'analysis';cache.mkdir()
 plan=dict(duration=30,tracks=[dict(file=track.name,path='old-job/Bass.wav',pan=.2,fader_db=-3)])
 save_plan(cache,key,plan)
 new=tmp_path/'new-job/tracks'
 got=load_plan(cache,key,new,[track.name])
 assert got['tracks'][0]==dict(plan['tracks'][0],path=str(new/track.name))
 assert plan['tracks'][0]['path']=='old-job/Bass.wav'
 assert source_key([track],{'Bass.wav':{'type':'bass'}},root)!=key
 track.write_bytes(b'changed PCM')
 assert source_key([track],{},root)!=key
 with pytest.raises(ValueError):load_plan(cache,'wrong',new,[track.name])
 with pytest.raises(ValueError):load_plan(cache,key,new,['foreign.wav'])
 cache.joinpath('automatic-plan.json').unlink();cache.joinpath('automatic-plan.json').symlink_to(track)
 with pytest.raises(ValueError):load_plan(cache,key,new,[track.name])
