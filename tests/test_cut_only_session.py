"""A finished concert mix can be reviewed and cut without any Mixer DSP."""
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
import pytest
from flask import Flask

import full_session
from mixer_adapter import session

def test_finished_mix_route_and_real_stereo_export(tmp_path, monkeypatch):
    root=tmp_path/'data';root.mkdir()
    rate=48000
    t=np.arange(rate*12)/rate
    source=root/'Finished mix.wav'
    audio=np.column_stack((.12*np.sin(2*np.pi*440*t),.035*np.sin(2*np.pi*660*t)))
    sf.write(source,audio,rate,subtype='FLOAT')
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    app=Flask(__name__)
    full_session.register_full_session(app,root,tmp_path/'fixtures')
    client=app.test_client()
    monkeypatch.setattr(full_session,'launch',lambda *_: None)
    reply=client.post('/montara/session',json={'tracks':[str(source)]})
    assert reply.status_code==202 and reply.json['cut_only'] is True
    work=root/'Sessions'/reply.json['id']
    data=session.read(work)
    data.update(status='review',duration=12,tracks=[dict(file='Finished mix.wav',path=str(source),samplerate=rate,channels=2,offset=0,duration=12)])
    data['songs']=session.validate_songs([dict(start=1,end=5,name='First'),dict(start=6,end=11,name='Second')],12)
    session.save(work/'session.json',data)
    assert client.post('/montara/session/'+data['id']+'/render',json={'songs':data['songs'],'per_song':{}}).status_code==202
    def no_mixer(*a,**k):
        raise AssertionError('No DSP allowed in Cut Only')
    monkeypatch.setattr('mixer_adapter.single_song.SingleSongMix',no_mixer)
    monkeypatch.setattr('mixer_adapter.single_song._load_mixer',no_mixer)
    for song in data['songs']:
        session.render_song(work,song['id'])
        result=json.loads((work/'results'/f"{song['id']}.json").read_text())
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',result['path'],'-f','f32le','-'])
        decoded=np.frombuffer(raw,dtype='<f4').reshape(-1,2)
        assert abs(len(decoded)/rate-(song['end']-song['start']))<.05
        np.testing.assert_allclose(np.sqrt(np.mean(decoded**2,axis=0)),np.sqrt(np.mean(audio**2,axis=0)),rtol=.08)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
    assert not (work/'vendor-state').exists()
    assert not (work/'songs').exists()
    assert client.get(f"/montara/session/{data['id']}/local-plan?song=1&start=1&end=5").status_code==409

def test_single_mix_silence_detection():
    from types import SimpleNamespace
    env=np.r_[np.full(40,.1),np.zeros(4),np.full(40,.1)]
    cuts=session.silence_candidates([SimpleNamespace(role='mix',path=Path('mix.wav'))],{'mix.wav':env},84,1,minimum_rest=2.5,minimum_song=30)
    assert [c['end'] for c in cuts]==[42,84]

def test_proxy_cut_requires_and_uses_original_window(tmp_path):
    rate=48000
    work=tmp_path/'job';work.mkdir()
    preview=tmp_path/'preview.wav';original=tmp_path/'original.wav'
    t=np.arange(rate*8)/rate
    sf.write(preview,np.zeros((len(t),2)),rate)
    sf.write(original,np.column_stack((.1*np.sin(2*np.pi*320*t),.03*np.sin(2*np.pi*410*t))),rate)
    song=dict(id=1,start=2.,end=6.,name='Cut',selected=True)
    data=dict(cut_only=True,duration=8,tracks=[dict(file='mix.wav',path=str(preview),samplerate=rate,channels=2,offset=0,duration=8)],
              songs=[song],settings={},previews={'mix.wav':{'name':'mix.wav'}})
    session.save(work/'session.json',data)
    with pytest.raises(ValueError,match='original range'):
        session.render_song(work,1)
    window=session.original_windows(data,work,1)[0]
    session.register_original(work,window,original)
    session.render_song(work,1)
    out=work/'exports/song-001.mp3'
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-f','f32le','-'])
    decoded=np.frombuffer(raw,dtype='<f4').reshape(-1,2)
    assert abs(len(decoded)/rate-4)<.05 and np.max(np.abs(decoded))>.09


def test_real_detection_two_songs_in_one_finished_stereo_mix(tmp_path):
    import os,sys
    root=tmp_path/'data';root.mkdir()
    work=root/'Sessions'/'cut';(work/'tracks').mkdir(parents=True)
    rate=48000
    t=np.arange(rate*85)/rate
    active=(t<40)|(t>=45)
    sf.write(work/'tracks'/'mix.wav',np.column_stack((.12*np.sin(2*np.pi*440*t)*active,.04*np.sin(2*np.pi*660*t)*active)),rate)
    session.save(work/'session.json',dict(id='cut',status='detecting',cut_only=True,started_at=0))
    subprocess.run([sys.executable,'-m','mixer_adapter.session',str(work),'detect'],check=True,timeout=120,cwd=Path(session.__file__).resolve().parents[1])
    data=session.read(work)
    assert data['status']=='review' and data['cut_only']
    assert len(data['songs'])==2 and 40<=data['songs'][0]['end']<=45
    assert (work/'listen-all.webm').is_file()


def test_many_pauses_keep_entire_recording_reviewable():
    from types import SimpleNamespace
    env=np.tile(np.r_[np.full(35,.1),np.zeros(4)],80)
    duration=len(env)
    proposals=session.silence_candidates([SimpleNamespace(role='mix',path=Path('mix.wav'))],{'mix.wav':env},duration,1,minimum_rest=2.5,minimum_song=30)
    assert len(proposals)==30
    songs=session.validate_songs(proposals,duration)
    assert songs[0]['start']==0 and songs[-1]['end']==duration
    assert all(a['end']==b['start'] for a,b in zip(songs,songs[1:]))
