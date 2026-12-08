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
def test_cold_finish_rehydrates_only_requested_owner_upload(tmp_path):
    root=tmp_path/'owner'
    storage=setup(root)
    worker=Flask("upload-worker")
    register_resumable_upload(worker,root,lambda paths:{"master":[{"path":paths[0]}]})
    original=tmp_path/'test.wav.opus'
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=frequency=440:duration=2","-c:a","libopus","-f","ogg",str(original)],check=True)
    raw=original.read_bytes()
    metadata={"name":original.name,"size":len(raw),"fingerprint":hashlib.sha256(raw[:65536]+raw[-65536:]).hexdigest(),"original":{"name":"test.wav","size":123456,"fingerprint":"a"*64},"compact_preview":True}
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
    sessions=SessionStore(tmp_path/'sessions.sqlite3')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'))
    session=sessions.issue('owner-a')
    workspace=registry.reserve_new('owner-a')
    calls=[]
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
        assert action=='hydrate'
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
    result=browser.post('/urano/v1/native/rpc'+path+'/finish',base_url=ORIGIN,json={},headers=headers)
    assert result.status_code==200,(result.status_code,result.json)
    assert result.json==first.json
    assert target.read_bytes()==raw and not other.exists()
    assert (target.parent/'upload.json').read_bytes()==original_meta
    assert ('hydrate',['@active','Uploads/'+uid]) in calls
    assert all('Uploads/'+('c'*32) not in refs for _,refs in calls)
