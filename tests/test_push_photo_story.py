import subprocess,time
from pathlib import Path
import pytest
from push_pack import PushPacks,FFMPEG


def fixtures(tmp_path):
    photos=[]
    for i,color in enumerate(('red','blue')):
        photo=tmp_path/f'{i}.png'
        subprocess.run([FFMPEG,'-v','error','-y','-f','lavfi','-i',f'color=c={color}:s=320x240','-frames:v','1','-update','1',str(photo)],check=True)
        photos.append(str(photo))
    audio=tmp_path/'master.wav'
    subprocess.run([FFMPEG,'-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=24','-c:a','pcm_s16le',str(audio)],check=True)
    return photos,str(audio)


def test_photo_story_fast_with_master_and_editable_push(tmp_path):
    photos,audio=fixtures(tmp_path)
    store=PushPacks(tmp_path,tmp_path/'fixtures')
    doc=store.create_photo_story({'photos':photos,'audio':audio,'photo_speed':'fast','conversation_loop':True,'duration':20,'length':5})
    assert doc['photo_story']=={'speed':'fast','count':2,'conversation_loop':True,'conversation_anchor':0.,'voice_loop':False,'voice_end':None}
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        doc=store.public(doc['id'])
        if doc['status'] in {'ready','failed'}:break
        time.sleep(.1)
    assert doc['status']=='ready',doc['message']
    assert len(doc['reels'])==4
    assert (store.folder(doc['id'])/'pack.json').is_file()
    assert doc['source_url'].endswith('/media')
    media=Path(store.load(doc['id'])['source'])
    assert media.exists() and media.stat().st_size>10000


def test_photo_story_rejects_untrusted_sources_and_invalid_options(tmp_path):
    store=PushPacks(tmp_path,tmp_path/'fixtures')
    with pytest.raises(ValueError):store.create_photo_story({'photos':['/etc/passwd'],'audio':'/etc/passwd'})
    with pytest.raises(ValueError):store.create_photo_story({'photos':[],'audio':'test.wav'})
    with pytest.raises(ValueError):store.create_photo_story({'photos':['a.jpg'],'audio':'b.wav','photo_speed':'extreme'})


def test_voice_fragment_repeats_without_audio_master_running_out(tmp_path):
    photos,audio=fixtures(tmp_path)
    store=PushPacks(tmp_path,tmp_path/'fixtures')
    doc=store.create_photo_story({'photos':photos,'audio':audio,'photo_speed':'slow','conversation_loop':True,'duration':20,'voice_loop':True,'conversation_anchor':2,'voice_end':5,'length':5})
    assert doc['photo_story']['voice_loop'] is True
    assert doc['photo_story']['voice_end']==5
    assert not (store.folder(doc['id'])/'voice-loop.wav').exists()
    assert Path(store.load(doc['id'])['source']).stat().st_size>10000
    with pytest.raises(ValueError,match='voice fragment'):
        store.create_photo_story({'photos':photos,'audio':audio,'voice_loop':True,'conversation_anchor':3,'voice_end':3.1})


def test_photo_upload_route_creates_pack_and_removes_uploaded_originals(tmp_path):
    from flask import Flask
    from push_pack import register_push_pack
    photos,audio=fixtures(tmp_path)
    app=Flask(__name__)
    register_push_pack(app,tmp_path,tmp_path/'fixtures')
    with open(photos[0],'rb') as p,open(audio,'rb') as a:
        result=app.test_client().post('/montara/push/photo-stories/upload',data={
            'photos':(p,'image.png'),'audio':(a,'master.wav'),
            'duration':'20','length':'5','photo_speed':'fast','conversation_loop':'true',
            'voice_loop':'true','conversation_anchor':'2','voice_end':'4',
        },content_type='multipart/form-data')
    assert result.status_code==200,result.json
    assert result.json['photo_story']['voice_loop'] is True
    assert not list((tmp_path/'PushPacks').glob('push-photos-*'))


def test_export_photo_voice_loop_is_vertical_with_audio_and_two_distinct_frames(tmp_path):
    import json
    from push_pack import run
    photos,audio=fixtures(tmp_path)
    store=PushPacks(tmp_path,tmp_path/'fixtures')
    doc=store.create_photo_story({'photos':photos,'audio':audio,'photo_speed':'fast','conversation_loop':True,'duration':20,'voice_loop':True,'conversation_anchor':2,'voice_end':4,'length':5})
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        doc=store.public(doc['id'])
        if doc['status'] in {'ready','failed'}:break
        time.sleep(.1)
    assert doc['status']=='ready',doc['message']
    data=store.load(doc['id']);reel=data['reels'][0]
    store.render_one(data,reel)
    exported=store.folder(doc['id'])/'reel-1.mp4'
    info=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(exported)]).stdout)
    video=next(s for s in info['streams'] if s['codec_type']=='video')
    assert (video['width'],video['height'])==(720,1280)
    assert any(s['codec_type']=='audio' for s in info['streams'])
    source=Path(data['source'])
    # Decode two samples from the composed source: red and blue photos should differ.
    def sample(at):
        return run([FFMPEG,'-v','error','-ss',str(at),'-i',str(source),'-frames:v','1','-vf','scale=1:1','-f','rawvideo','-pix_fmt','rgb24','-']).stdout
    first,second=sample(.5),sample(2)
    assert len(first)==len(second)==3
    assert first[0]>first[2]+40 and second[2]>second[0]+40,(first,second)
