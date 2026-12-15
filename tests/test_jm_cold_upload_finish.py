"""Replay of a completed compact upload after its local cache was evicted."""
import json,hashlib,subprocess
from pathlib import Path
from flask import Flask
import pytest
from resumable_upload import register_resumable_upload
from urano.native_owner_web_gateway import native_owner_gateway_blueprint
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.project_catalog import ProjectCatalog
from urano.session_auth import SESSION_COOKIE,SessionStore
from test_r2_workspace_lifecycle import setup

ORIGIN="https://montara.test"
@pytest.mark.parametrize('orphan',[False,True])
@pytest.mark.parametrize('video',[False,True])
def test_cold_finish_rehydrates_only_requested_owner_upload(tmp_path,orphan,video):
    root=tmp_path/'owner'
    storage=setup(root)
    worker=Flask("upload-worker")
    register_resumable_upload(worker,root,lambda paths:{"master":[{"path":paths[0]}]})
    original=tmp_path/('test.small.mp4' if video else 'test.wav.opus')
    if video:
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=160x90:rate=25:duration=2","-c:v","libx264","-pix_fmt","yuv420p",str(original)],check=True)
    else:
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=2","-c:a","libopus","-f","ogg",str(original)],check=True)
    raw=original.read_bytes()
    metadata={"name":original.name,"size":len(raw),"fingerprint":hashlib.sha256(raw[:65536]+raw[-65536:]).hexdigest(),"original":{"name":"test.mp4" if video else "test.wav","size":123456,"fingerprint":"a"*64},**({"video_preview":True} if video else {"compact_preview":True})}
    client=worker.test_client()
    job=client.post('/montara/uploads',json=metadata).json
    uid=job['id'];path='/montara/uploads/'+uid
    assert client.put(path,data=raw,headers={"Upload-Offset":"0"}).status_code==200
    first=client.post(path+'/finish',json={})
    assert first.status_code==200
    target=Path(first.json['master'][0]['path'])
    original_meta=(target.parent/'upload.json').read_bytes()
    other=root/'Uploads'/('c'*32)/'unrelated.ogg';other.parent.mkdir();other.write_bytes(raw)
    storage.checkpoint_workspace(idle=lambda:True)
    assert not target.exists() and not other.exists()
    if orphan:
        # Model a pre-R2 registration whose payload no longer exists.
        with storage.workspace_lock():
            catalogue=storage._catalogue()
            del catalogue['files'][str(target.relative_to(root))]
            storage._save_catalogue(catalogue)
    sessions=SessionStore(tmp_path/'sessions.sqlite3')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'))
    session=sessions.issue('owner-a')
    workspace=registry.reserve_new('owner-a')
    calls=[]
    cloud_error=False
    class Reply:
        def __init__(self,r):self.r=r;self.status=r.status_code
        def read(self,n):return self.r.data[:n]
        def getheader(self,n,default=None):return self.r.headers.get(n,default)
    class Connection:
        sock=None
        timeout=10
        def request(self,method,url,body=None,headers=None):
            self.response=Reply(worker.test_client().open(url,method=method,data=body,headers=headers))
        def getresponse(self):return self.response
        def close(self):pass
    def connect(token,csrf,work,generation):
        assert sessions.verify(token).owner_id=='owner-a'
        assert sessions.verify(token).matches_csrf(csrf)
        assert work==workspace.workspace_id and generation==1
        return Connection()
    def media(token,csrf,work,generation,action,refs):
        connect(token,csrf,work,generation)
        calls.append((action,refs))
        if action=='archive':
            for ref in refs:storage.archive_workspace_media(Path(ref))
            return {}
        assert action=='hydrate'
        if cloud_error and 'Uploads/'+uid in refs:raise RuntimeError('temporary storage failure')
        return storage.hydrate_workspace([root/ref for ref in refs if ref!='@active'])
    gateway=Flask("owner")
    gateway.register_blueprint(native_owner_gateway_blueprint(sessions,registry,https_origin=ORIGIN,connect_worker=connect,media_worker=media,private_media_root=lambda owner:root))
    browser=gateway.test_client()
    browser.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
    headers={"Origin":ORIGIN,"X-Urano-CSRF":session.csrf,"X-Montara-Engine-Generation":"1"}
    # Authorization still precedes all storage I/O.
    forbidden=browser.post('/urano/v1/native/rpc'+path+'/finish',base_url=ORIGIN,json={},headers={**headers,"X-Urano-CSRF":"0"*64})
    assert forbidden.status_code==403 and not calls and not target.exists()
    assert client.post('/montara/uploads',json=metadata).json['id']==uid
    missing=client.post(path+'/finish',json={})
    assert missing.status_code==409 and not target.exists()
    assert (target.parent/'upload.json').read_bytes()==original_meta
    # A browser cannot select a replacement ID itself.
    forged=browser.post('/urano/v1/native/rpc/montara/uploads',base_url=ORIGIN,json={**metadata,'recover_unavailable':uid},headers=headers)
    assert forged.status_code==400 and not calls
    # A transient R2 error must not be mistaken for an absent receipt.
    cloud_error=True
    before_ids=set(p.name for p in (root/'Uploads').iterdir() if p.is_dir())
    unavailable=browser.post('/urano/v1/native/rpc/montara/uploads',base_url=ORIGIN,json=metadata,headers=headers)
    assert unavailable.status_code==503
    assert set(p.name for p in (root/'Uploads').iterdir() if p.is_dir())==before_ids
    assert (target.parent/'upload.json').read_bytes()==original_meta
    cloud_error=False
    init=browser.post('/urano/v1/native/rpc/montara/uploads',base_url=ORIGIN,json=metadata,headers=headers)
    assert init.status_code in (200,201),(init.status_code,init.json)
    assert ('hydrate',['Uploads/'+uid]) in calls
    assert not other.exists()
    if orphan:
        assert init.json['id']!=uid and init.json['received']==0 and not init.json['complete']
        new=init.json['id'];new_path='/montara/uploads/'+new
        assert not target.exists() and (target.parent/'upload.json').read_bytes()==original_meta
        # A retry while uploading resumes the new ID, never the old orphan.
        assert browser.post('/urano/v1/native/rpc/montara/uploads',base_url=ORIGIN,json=metadata,headers=headers).json['id']==new
        assert client.put(new_path,data=raw,headers={'Upload-Offset':'0'}).status_code==200
        result=browser.post('/urano/v1/native/rpc'+new_path+'/finish',base_url=ORIGIN,json={},headers=headers)
        assert result.status_code==200,(result.status_code,result.json)
        assert Path(result.json['master'][0]['path']).read_bytes()==raw
        assert not target.exists()
        assert browser.post('/urano/v1/native/rpc/montara/uploads',base_url=ORIGIN,json=metadata,headers=headers).json['id']==new
    else:
        assert init.json['id']==uid and init.json['complete']
        result=browser.post('/urano/v1/native/rpc'+path+'/finish',base_url=ORIGIN,json={},headers=headers)
        assert result.status_code==200,(result.status_code,result.json)
        assert result.json==first.json
        assert target.read_bytes()==raw
    assert (target.parent/'upload.json').read_bytes()==original_meta
    assert not other.exists()
    assert all('Uploads/'+('c'*32) not in refs for _,refs in calls)
