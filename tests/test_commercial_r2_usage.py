import hashlib,json
from urano.commercial_r2_inventory import RemoteInventory
from urano.commercial_r2_usage import allocated_bytes

def test_union_remote_local_pending(tmp_path):
    a=tmp_path/'Uploads'/'a';a.mkdir(parents=True)
    (a/'song.m4a').write_bytes(b'abc')
    sha=hashlib.sha256(b'abc').hexdigest()
    (a/'upload.json').write_text(json.dumps(dict(name='song.m4a',size=3,complete=True)))
    b=tmp_path/'Uploads'/'b';b.mkdir()
    (b/'source.part').write_bytes(b'1234')
    (b/'upload.json').write_text(json.dumps(dict(name='photo.jpg',size=10,complete=False)))
    c=tmp_path/'Uploads'/'c';c.mkdir()
    (c/'upload.json').write_text(json.dumps(dict(name='cold.mp4',size=20,complete=True)))
    remote=RemoteInventory(50,3,{},50,{'one':3,'two':20,'retired':27})
    cat={'files':{'Uploads/a/song.m4a':dict(key='one',size=3,sha256=sha),'Uploads/c/cold.mp4':dict(key='two',size=20)}}
    result=allocated_bytes(tmp_path,remote,cat)
    assert result['mirrored_bytes']==3 and result['pending_bytes']==6
    assert result['quota_bytes']==50+result['local_bytes']-3+6
    (a/'song.m4a').write_bytes(b'def')
    assert allocated_bytes(tmp_path,remote,cat)['mirrored_bytes']==0
    del cat['files']['Uploads/c/cold.mp4']
    assert allocated_bytes(tmp_path,remote,cat)['pending_bytes']==26
