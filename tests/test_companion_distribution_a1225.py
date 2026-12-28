import hashlib,json
from pathlib import Path
from flask import Flask
from urano.companion_distribution import install_companion_distribution

def test_stable_links_and_exact_engine(tmp_path):
    engine='a'*40
    root=tmp_path/engine;root.mkdir()
    app=Flask(__name__);install_companion_distribution(app,release_root=tmp_path,engine_sha=lambda:engine)
    client=app.test_client()
    assert client.get('/urano/v1/companion/releases').json['releases']==[]
    assert client.get('/urano/v1/companion/download/mac').status_code==503
    assert client.get('/urano/v1/companion/download/windows').status_code==503
    entries=[]
    for os,arch,ext in [('macos','x64','pkg'),('macos','arm64','pkg'),('windows','x64','msix')]:
        name=f'Montara-Companion-{os}-{arch}.{ext}'; data=(os+arch).encode()*400
        (root/name).write_bytes(data)
        entries.append(dict(os=os,arch=arch,filename=name,version='0.6.16',sha256=hashlib.sha256(data).hexdigest(),signed=True,notarized=True,signing_identity='TEST FIXTURE'))
    manifest=root/'companion-releases.json'
    manifest.write_text(json.dumps(dict(schema=1,engine=engine,releases=entries)))
    catalog=client.get('/urano/v1/companion/releases').json
    assert len(catalog['releases'])==3
    assert client.get('/urano/v1/companion/download/mac').status_code==300
    for row in catalog['releases']:
        with client.get(row['download']) as response:
            assert response.status_code==200
            assert response.headers['Content-Disposition'].startswith('attachment')
            assert hashlib.sha256(response.data).hexdigest()==row['sha256']
    assert client.get('/montara/companion/releases').status_code==200
    assert client.get('/urano/v1/companion/download/windows?arch=x64&arch=arm64').status_code==400
    assert client.get('/urano/v1/companion/download/other').status_code==400
    entries[0]['notarized']=False;entries[2]['signed']=False
    manifest.write_text(json.dumps(dict(schema=1,engine=engine,releases=entries)))
    assert client.get('/urano/v1/companion/download/windows').status_code==503
    assert client.get('/urano/v1/companion/download/mac?arch=x64').status_code==503
    (root/entries[1]['filename']).write_bytes(b'broken'*500)
    assert client.get('/urano/v1/companion/download/mac?arch=arm64').status_code==503

def test_no_wrong_engine_manifest(tmp_path):
    app=Flask(__name__);install_companion_distribution(app,release_root=tmp_path,engine_sha=lambda:'b'*40)
    assert app.test_client().get('/urano/v1/companion/releases').json['releases']==[]
