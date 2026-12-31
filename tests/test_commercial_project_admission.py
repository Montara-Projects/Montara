from pathlib import Path
from types import SimpleNamespace
import pytest
from urano.commercial_gateway_policy import selected_project_sources,Denied,is_render_start
from urano.commercial_r2_usage import selected_bytes

def test_select_paths_only():
    p='/var/lib/private/owner/Uploads/id/a.mp4'
    assert selected_project_sources('/api/v1/wizard/draft',{'videos':[p,p],'master':p,'project_id':'/untrusted'})==[p]
    assert selected_project_sources('/montara/other',{'videos':[p]})==[]
    with pytest.raises(Denied):selected_project_sources('/api/v1/wizard/start',{'videos':['/etc/passwd']})
    assert is_render_start('POST','/montara/push/packs/'+'a'*32+'/export')
    assert not is_render_start('GET','/api/v1/wizard/result')

def test_selection_cold_and_local_unique(tmp_path):
    a=tmp_path/'a.mp4';a.write_bytes(b'1234')
    b=tmp_path/'b.mp4'
    checked=[]
    m=SimpleNamespace(_root=tmp_path,_catalogue=lambda:{'files':{'b.mp4':{'size':10,'key':'k','sha256':'s'}}}, referenced_media_path=lambda rel:tmp_path/rel,_verify_head=lambda *args:checked.append(args))
    assert selected_bytes(m,[str(a),str(a),str(b)])==14
    assert checked==[('k',10,'s')]
    with pytest.raises(ValueError):selected_bytes(m,['/etc/passwd'])
