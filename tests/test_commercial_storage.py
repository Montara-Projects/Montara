import hashlib, io
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import pytest
from flask import Flask, request
from urano.commercial_catalog import PLANS
from urano import commercial_storage as storage
from resumable_upload import register_resumable_upload

def setup(root, monkeypatch, *, account=2400, file=1600, project=1600):
    monkeypatch.setattr(storage,'PLANS',{'free':replace(PLANS['free'],storage_bytes=account,cloud_file_bytes=file,cloud_project_bytes=project)})
    app=Flask(__name__)
    register_resumable_upload(app,root,lambda paths:{'videos':[{'path':paths[0]}]})
    @app.post('/api/v1/wizard/upload')
    def legacy():
        p=root/'WizardUploads';p.mkdir(exist_ok=True)
        (p/'legacy.mp4').write_bytes(request.get_data() if request.mimetype=='application/octet-stream' else request.files['files'].read())
        return {'ok':True}
    @app.post('/api/v1/wizard/start')
    def start():return {'ok':True}
    storage.register_local_upload_policy(app,root,'free')
    return app

def allocate(c,name,size,fp='a'):
    return c.post('/montara/uploads',json={'name':name,'size':size,'fingerprint':fp*64})

def test_reservation_retries_cancel_and_legacy(tmp_path,monkeypatch):
    app=setup(tmp_path,monkeypatch)
    with app.test_client() as c:
        assert c.get('/montara/uploads').json['max_file_bytes']==1600
        assert allocate(c,'oversize.mp4',1601).status_code==413
        first=allocate(c,'a.mp4',1500);assert first.status_code==201
        assert allocate(c,'a.mp4',1500).json['id']==first.json['id']
        assert allocate(c,'b.mp4',1000,'b').status_code==413
        assert c.post('/api/v1/wizard/upload',data=b'x'*1000,content_type='application/octet-stream').status_code==413
        assert c.delete('/montara/uploads/'+first.json['id']).status_code==200
        assert c.post('/api/v1/wizard/upload',data=b'x'*1000,content_type='application/octet-stream').status_code==200
        assert allocate(c,'b.mp4',1500,'b').status_code==413
        assert c.post('/api/v1/wizard/upload',data={'files':(io.BytesIO(b'x'*1601),'test.mp4')}).status_code==413

def test_simultaneous_allocation(tmp_path,monkeypatch):
    app=setup(tmp_path,monkeypatch)
    def task(i):
        with app.test_client() as c:return allocate(c,f'{i}.mp4',1500,hex(i+1)[-1]).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(task,range(2)))==[201,413]

def test_selected_project_limit_counts_unique_server_files(tmp_path,monkeypatch):
    app=setup(tmp_path,monkeypatch)
    a=tmp_path/'a.mp4';b=tmp_path/'b.mp3'
    a.write_bytes(b'a'*1000);b.write_bytes(b'b'*700)
    with app.test_client() as c:
        assert c.post('/api/v1/wizard/start',json={'videos':[str(a),str(a)]}).status_code==200
        assert c.post('/api/v1/wizard/start',json={'videos':[str(a)],'master':str(b)}).status_code==413

def test_r2_requires_real_distributed_ledger(tmp_path):
    app=Flask(__name__);app.config['MONTARA_STORAGE_BACKEND']='r2'
    with pytest.raises(ValueError):storage.register_local_upload_policy(app,tmp_path,'free')
