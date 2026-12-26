"""Local acceptance: multipart -> asynchronous Photo Reel -> MP4 -> cold R2."""
import io
import json
import subprocess
import time
import wave
from pathlib import Path

import pytest
from flask import Flask
from werkzeug.datastructures import MultiDict, FileStorage
from urano.native_owner_product_http import valid_photo_story_upload
from test_r2_workspace_lifecycle import setup

def test_private_photo_contract():
    def files():
        return MultiDict([('photos', FileStorage(io.BytesIO(b'x'), 'photo.webp')),
                          ('audio', FileStorage(io.BytesIO(b'x'), 'master.wav'))])
    form=MultiDict([('photo_speed','normal'),('conversation_anchor','0'),
                    ('conversation_loop','true'),('duration','25'),('voice_loop','false')])
    assert valid_photo_story_upload(files(),form)
    for extra in [('project_id','/other'),('photo_speed','slow'),('owner','other'),('voice_start','0')]:
        assert not valid_photo_story_upload(files(),MultiDict(list(form.items())+[extra]))
    assert not valid_photo_story_upload(files(),MultiDict([('duration','nan')]))
    assert not valid_photo_story_upload(files(),MultiDict([('photo_speed','unknown')]))

def test_private_photo_r2_checkpoint(tmp_path):
    root=tmp_path/'owner';storage=setup(root)
    folder=root/'PushPacks'/('b'*32);inputs=folder/'inputs';inputs.mkdir(parents=True)
    (inputs/'photo-000.webp').write_bytes(b'photo')
    (inputs/'audio.aac').write_bytes(b'audio')
    source=folder/'photo-story.mp4';source.write_bytes(b'source')
    preview=folder/'preview.mp4';preview.write_bytes(b'preview')
    result=folder/'reel-1.mp4';result.write_bytes(b'result')
    manifest=folder/'pack.json';manifest.write_text(json.dumps({'id':'b'*32,'source':str(source),'status':'ready'}))
    not_manifest=folder/'secret.json';not_manifest.write_bytes(b'{}')
    report=storage.checkpoint_workspace(idle=lambda:True)
    assert report['files']==6
    assert manifest.exists() and not_manifest.exists()
    assert not result.exists() and not source.exists()
    assert storage.hydrate_workspace([folder])['files']==5
    assert result.read_bytes()==b'result' and (inputs/'audio.aac').read_bytes()==b'audio'
    assert (inputs/'photo-000.webp').read_bytes()==b'photo'
    # Another owner, even on the same backing bucket, cannot find the pack.
    other=tmp_path/'other';other_storage=setup(other,storage._client)
    assert other_storage.hydrate_workspace([other/'PushPacks'/('b'*32)])['files']==0
    assert not (other/'PushPacks'/('b'*32)/'reel-1.mp4').exists()

def test_private_photo_real_ffmpeg(tmp_path):
    from PIL import Image
    from push_pack import register_push_pack
    root=tmp_path/'owner';root.mkdir()
    app=Flask(__name__);register_push_pack(app,root,tmp_path)
    store=app.extensions['montara_push_packs'];store.private_mode=True
    client=app.test_client()
    photos=[]
    for idx in range(7):
        b=io.BytesIO()
        fmt=('JPEG','PNG','WEBP')[idx%3]
        Image.new('RGB',(640+idx*20,400+idx*40),(35+idx*21,110,180)).save(b,fmt)
        b.seek(0); photos.append((b,'photo-%d.%s'%(idx,{'JPEG':'jpg','PNG':'png','WEBP':'webp'}[fmt])))
    audio=io.BytesIO()
    with wave.open(audio,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\x00\x00'*(24*8000))
    audio.seek(0)
    resp=client.post('/montara/push/photo-stories/upload',data={'photos':photos,'audio':(audio,'audio.wav'),
                  'photo_speed':'normal','conversation_loop':'false','voice_loop':'false','format':'9:16','conversation_anchor':'0'})
    assert resp.status_code==200,resp.get_json()
    pack=resp.json;assert pack['private_photo'] and pack['status'] in ('preparing','ready')
    base='/montara/push/packs/'+pack['id']
    def wait_ready(render=False):
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            doc=client.get(base).json
            if doc['status']=='failed':pytest.fail(doc['message'])
            if doc['status']=='ready':
                if not render:return doc
                status=doc['reels'][0]['render']['status']
                if status=='failed':pytest.fail(doc['reels'][0]['render']['message'])
                if status=='ready':return doc
            time.sleep(.15)
        pytest.fail('Photo reel timed out')
    doc=wait_ready()
    assert len(doc['reels'])==1 and doc['captions_status']=='unavailable'
    assert doc['reels'][0]['end']>=20.9
    response=client.get(base+'/media');assert response.status_code==200 and len(response.data)>1000
    response.close()
    assert client.post(base+'/export',json={'ids':['2']}).status_code==400
    assert client.post(base+'/export',json={'ids':['1']}).status_code==200
    doc=wait_ready(True)
    result=client.get(base+'/reels/1/file')
    assert result.status_code==200 and len(result.data)>1000
    target=tmp_path/'result.mp4';target.write_bytes(result.data);result.close()
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)]))
    assert {s['codec_type'] for s in streams['streams']}=={'video','audio'}
    video=next(s for s in streams['streams'] if s['codec_type']=='video')
    assert (video['width'],video['height'])==(720,1280)
    assert 20.8<float(streams['format']['duration'])<21.3
    print('PHOTO_MP4=PASS',streams['format']['duration'],target.stat().st_size)

def test_photo_gateway_authenticated_contract_without_linux_socket():
    """Use the real gateway/session registry and an isolated transport double.
    Linux SO_PEERCRED itself is deliberately not mocked in the native suite."""
    from test_native_owner_h3_authenticated_gateway import NativeOwnerH3AuthenticatedGatewayTests, ORIGIN
    from urano.native_owner_web_gateway import native_owner_gateway_blueprint
    h=NativeOwnerH3AuthenticatedGatewayTests(methodName='runTest');h.setUp()
    calls=[]; archives=[]; packid='f'*32
    try:
        h.registry.reserve_new('owner-a');h.registry.reserve_new('owner-b')
        class Connection:
            sock=None;timeout=6
            def __init__(self,owner):self.owner=owner
            def close(self):pass
            def request(self,method,path,body=None,headers=None):
                calls.append((self.owner,method,path,body,headers))
                self.path=path
            def getresponse(self):
                from types import SimpleNamespace
                value={'id':packid,'private_photo':True,'status':'ready','reels':[{'id':'1','render':{'status':'idle'}}]}
                code=200 if self.owner=='owner-a' else 404
                if self.path.endswith('/upload'):value.update(status='preparing',reels=[])
                content=json.dumps(value if code==200 else {'error':'Not found'}).encode()
                stream=io.BytesIO(content)
                return SimpleNamespace(status=code,read=stream.read,getheader=lambda key,default=None:'application/json' if key=='Content-Type' else default)
        def connect(token,csrf,workspace,generation):
            session=h.sessions.verify(token)
            if not session or not session.matches_csrf(csrf) or generation!=1 or h.registry.get(session.owner_id).workspace_id!=workspace:
                raise PermissionError('Wrong owner or generation')
            return Connection(session.owner_id)
        def media(token,csrf,workspace,generation,action,refs):
            session=h.sessions.verify(token)
            assert session.matches_csrf(csrf) and h.registry.get(session.owner_id).workspace_id==workspace and generation==1
            archives.append((session.owner_id,action,refs))
            return {'ok':True}
        app=Flask('photo-gateway')
        app.register_blueprint(native_owner_gateway_blueprint(h.sessions,h.registry,https_origin=ORIGIN,connect_worker=connect,media_worker=media))
        h.client=app.test_client()
        auth=h.user(h.a);scope={**auth,'X-Montara-Engine-Generation':'1'}
        def payload():
            return {'photos':(io.BytesIO(b'jpeg'),'photo.jpg'),'audio':(io.BytesIO(b'wav'),'song.wav'),'photo_speed':'normal','conversation_anchor':'0','beat_sync':'true','music_loop':'true'}
        route='montara/push/photo-stories/upload'
        assert h.rpc('POST',route,{**scope,'X-Urano-CSRF':'0'*64},data=payload()).status_code==403
        assert h.rpc('POST',route,scope,data={**payload(),'project_id':'/other'}).status_code==400
        assert not calls
        response=h.rpc('POST',route,scope,data=payload())
        assert response.status_code==200,response.data
        assert response.json['status']=='preparing' and calls[-1][0:3]==('owner-a','POST','/'+route)
        assert b'name="beat_sync"' in calls[-1][3] and b'name="music_loop"' in calls[-1][3]
        response=h.rpc('GET','montara/push/packs/'+packid,scope)
        assert response.status_code==200,response.data
        assert archives[-1][0:2]==('owner-a','archive')
        assert 'PushPacks/'+packid+'/pack.json' in archives[-1][2]
        auth=h.user(h.b)
        assert h.rpc('GET','montara/push/packs/'+packid,{**auth,'X-Montara-Engine-Generation':'1'}).status_code==404
        assert all(row[0]=='owner-a' for row in archives)
    finally:h.doCleanups()
