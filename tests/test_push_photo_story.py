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
    assert doc['photo_story']=={'speed':'fast','count':2,'conversation_loop':True,'conversation_anchor':0.}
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
