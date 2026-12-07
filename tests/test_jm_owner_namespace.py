"""Operator-selected JM-only namespace, legacy compatibility and path fencing."""
import os
from pathlib import Path
from urllib.parse import urlencode
import pytest
from urano.h4_instance import H4Instance
from urano.worker_state_policy import owner_state_directory,JM_OWNER_NAMESPACE,JM_LEGACY_ENV,require_writable_owner_state
from urano.native_owner_stage_http import native_stage_route
from urano.native_owner_systemd_entry import trusted_native_worker_args,NativeSystemdOwnerError
from urano.restricted_systemd_broker import fixed_launch_properties

JM=H4Instance("jmlab")
UNIT="montara-h4-jmlab-job-"+"a"*32
WORKSPACE="f3d5c945-2f14-49bf-b074-ff9ba1deacb7"

def test_only_new_jm_owners_are_nested(monkeypatch):
    monkeypatch.delenv(JM_LEGACY_ENV,raising=False)
    old=owner_state_directory("old",instance=JM)
    new=owner_state_directory("new",instance=JM)
    main=owner_state_directory("new",instance=H4Instance("main"))
    monkeypatch.setenv(JM_LEGACY_ENV,old)
    assert owner_state_directory("old",instance=JM)==old
    assert owner_state_directory("new",instance=JM)==JM_OWNER_NAMESPACE+"/"+new
    assert owner_state_directory("new",instance=H4Instance("main"))==main
    props=fixed_launch_properties(UNIT,Path("/opt/montara/bundles/engine-"+"a"*40),jm_bundle=Path("/opt/montara/bundles/jm-"+"b"*40),owner_id="new")
    assert "StateDirectory="+JM_OWNER_NAMESPACE+"/"+new in props
    assert "DynamicUser=yes" in props and "PrivateNetwork=yes" in props and "ProtectSystem=strict" in props
    assert "StateDirectoryMode=0700" in props

@pytest.mark.parametrize("value",["/tmp/x","montara-h4-main-owner-"+"a"*40,"../x","a,b"])
def test_malformed_legacy_set_rejected(monkeypatch,value):
    monkeypatch.setenv(JM_LEGACY_ENV,value)
    with pytest.raises(ValueError):owner_state_directory("new",instance=JM)

def test_namespace_must_exist_and_be_writable(tmp_path,monkeypatch):
    monkeypatch.setenv(JM_LEGACY_ENV,"")
    with pytest.raises(RuntimeError):require_writable_owner_state("new",instance=JM,private_base=tmp_path)
    parent=tmp_path/JM_OWNER_NAMESPACE;parent.mkdir(mode=0o700)
    real_stat=Path.stat
    # Production parent is root-owned; non-root tests emulate only uid metadata.
    from types import SimpleNamespace
    monkeypatch.setattr(Path,"stat",lambda self,*a,**k: SimpleNamespace(st_uid=0,st_mode=real_stat(self,*a,**k).st_mode) if self==parent else real_stat(self,*a,**k))
    monkeypatch.setattr(os,"statvfs",lambda p:SimpleNamespace(f_flag=os.ST_RDONLY))
    with pytest.raises(RuntimeError,match="read-only"):require_writable_owner_state("new",instance=JM,private_base=tmp_path)
    monkeypatch.setattr(os,"statvfs",lambda p:SimpleNamespace(f_flag=0))
    result=require_writable_owner_state("new",instance=JM,private_base=tmp_path)
    assert result.parent==parent and not result.exists()

def test_nested_systemd_link_exact_and_foreign_rejected(tmp_path):
    name=JM.state_prefix+"a"*40
    public=tmp_path/JM_OWNER_NAMESPACE;public.mkdir(mode=0o755)
    dest=tmp_path/"private"/JM_OWNER_NAMESPACE/name;dest.mkdir(parents=True,mode=0o700)
    link=public/name;link.symlink_to(Path("..")/"private"/JM_OWNER_NAMESPACE/name,target_is_directory=True)
    runtime=tmp_path/"run"/UNIT;runtime.mkdir(parents=True,mode=0o700)
    argv=["/opt/montara-engine",UNIT,WORKSPACE,"1","--jm-bundle","/opt/montara-jm"]
    def validate():return trusted_native_worker_args(argv,state_directory=str(link),runtime_root=runtime,runtime_base=runtime.parent,systemd_state_parent=tmp_path,systemd_link_uid=os.getuid())
    assert validate()[0]==dest
    link.unlink();link.symlink_to(dest)
    with pytest.raises(NativeSystemdOwnerError):validate()

def test_nested_spherical_route_has_exact_namespace():
    path="/var/lib/private/"+JM_OWNER_NAMESPACE+"/"+JM.state_prefix+"a"*40+"/Uploads/"+"b"*32+"/camera.mp4"
    assert native_stage_route("GET","/api/v1/wizard/spherical-source-frame",urlencode({"source":path}))
    for bad in (path.replace(JM_OWNER_NAMESPACE,"foreign"),path.replace(JM.state_prefix,"montara-h4-main-owner-"),path.replace("/Uploads/","/../Uploads/")):
        assert not native_stage_route("GET","/api/v1/wizard/spherical-source-frame",urlencode({"source":bad}))
