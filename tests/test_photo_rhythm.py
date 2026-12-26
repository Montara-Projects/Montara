import math
import subprocess
import wave
from pathlib import Path
import numpy as np
from photo_rhythm import analyze_audio,cut_plan,find_music_loop,render_circular_audio,RATE,HOP
from push_pack import FFMPEG
from werkzeug.datastructures import MultiDict,FileStorage
from urano.native_owner_product_http import valid_photo_story_upload
import io


def test_real_beat_positions_and_no_repeat_count():
    beats=[.46,1.01,1.51,2.07,2.55,3.02,3.49,4.02,4.57,5.08,5.60,6.08,6.59,7.13,7.60,8.1,8.62,9.11,9.63,10.16,10.64,11.14,11.65,12.17,12.69,13.2,13.7,14.22,14.73,15.25,15.77,16.30,16.80,17.33,17.84,18.35,18.87,19.38]
    edges,matched=cut_plan(20.,3.,7,beats)
    assert len(edges)==8 and edges[0]==0 and edges[-1]==20
    assert len(matched)==6
    assert all(abs(x['cut']-x['beat'])<=1/30 for x in matched)
    assert all(b-a>0 for a,b in zip(edges,edges[1:]))


def test_whole_phrase_loop_from_matching_features():
    duration=60
    n=math.ceil(duration*RATE/HOP)
    a=dict(beats=np.arange(.5,duration-.5,.5),period=.5,tempo=120.,
           chroma=np.ones((12,n)),rms=np.ones(n),onset=np.ones(n),duration=duration)
    p=find_music_loop(a,20)
    assert p and p['beats']%4==0 and 20<=p['end']-p['start']<=23
    a['duration']=19.99
    assert find_music_loop(a,20) is None


def test_no_fake_beats_on_silence(tmp_path):
    path=tmp_path/'silence.wav'
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(bytes(8000*3*2))
    assert analyze_audio(path,FFMPEG,0,3,20) is None


def test_circular_audio_duration_and_continuity(tmp_path):
    src=tmp_path/'tone.wav';dest=tmp_path/'loop.wav'
    sr=48000
    t=np.arange(sr*24)/sr
    y=(np.sin(2*np.pi*233.123*t)*15000).astype('<i2')
    with wave.open(str(src),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes(y.tobytes())
    render_circular_audio(src,dest,FFMPEG,1.2,20.)
    with wave.open(str(dest),'rb') as f:
        result=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)
    assert abs(len(result)-sr*20)<=2
    assert abs(result[0]-result[-1])<=np.percentile(np.abs(np.diff(result)),99)+20


def test_gateway_beat_loop_boolean_fields():
    def files():return MultiDict([('photos',FileStorage(io.BytesIO(b'x'),'photo.jpg')),('audio',FileStorage(io.BytesIO(b'x'),'song.m4a'))])
    assert valid_photo_story_upload(files(),MultiDict([('beat_sync','true'),('music_loop','true')]))
    assert not valid_photo_story_upload(files(),MultiDict([('beat_sync','yes')]))
    assert not valid_photo_story_upload(files(),MultiDict([('music_loop','true'),('music_loop','false')]))
