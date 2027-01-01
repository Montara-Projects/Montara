"""Private, separately scoped R2 backend for Core product sources and exports."""
import hashlib
import json
import stat
import os
from pathlib import Path
from uuid import UUID
from urano.r2_private_s3 import PrivateR2S3Storage,build_private_r2_s3_client

BUCKET="montara-main-core-eu"

class CoreR2Storage:
    def __init__(self,client,account,bucket,journals):
        if bucket!=BUCKET:raise ValueError("dedicated MAIN R2 bucket required")
        self.identity=f"r2:eu:{account}:{bucket}"
        self.storage=PrivateR2S3Storage(client,bucket)
        self.journals=Path(journals).resolve()
        self.journals.mkdir(mode=0o700,parents=True,exist_ok=True)

    @staticmethod
    def key(role,owner,project,locator,digest):
        o=UUID(owner).hex;p=UUID(project).hex
        if role not in ("source","artifact") or not locator.startswith(project+"/"):raise ValueError("invalid Core object identity")
        tag=hashlib.sha256(("core-v1:"+o+":"+p+":"+role+":"+locator+":"+digest).encode()).hexdigest()
        return f"workspaces/{p}/{tag}"

    def persist(self,role,owner,project,locator,path,*,sha256,size):
        key=self.key(role,owner,project,locator,sha256)
        journal=self.journals/(key.rsplit("/",1)[-1]+".json")
        receipt=self.storage.put_file(key,path,journal)
        if receipt["sha256"]!=sha256 or receipt["size"]!=size:raise ValueError("R2 receipt differs from Core")
        self.storage.verify_remote_file(key,sha256=sha256,size=size)

    def restore(self,role,owner,project,locator,path,*,sha256,size):
        from urano.production_storage_guard import storage_write_guard
        with storage_write_guard(size):
            self.storage.download_file(self.key(role,owner,project,locator,sha256),path,sha256=sha256,size=size)


def remote_from_env(root):
    names=("MONTARA_CORE_R2_ACCOUNT","MONTARA_CORE_R2_ACCESS_KEY","MONTARA_CORE_R2_SECRET_KEY","MONTARA_CORE_R2_BUCKET")
    values=[os.getenv(k) for k in names]
    config=os.getenv("MONTARA_CORE_R2_CONFIG")
    if config:
        if any(values):raise ValueError("ambiguous R2 configuration")
        path=Path(config)
        if not path.is_absolute() or path.resolve()!=path:raise ValueError("absolute R2 config required")
        st=path.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid not in (0,os.getuid()) or st.st_mode&0o077 or not 0<st.st_size<16384:
            raise ValueError("private R2 config required")
        data=json.loads(path.read_text())
        if set(data)!={"account","access","secret","bucket"}:raise ValueError("invalid R2 config")
        values=[data[k] for k in ("account","access","secret","bucket")]
    if not any(values):return None
    if not all(values) or values[3]!=BUCKET:raise ValueError("complete dedicated MAIN R2 configuration required")
    account,access,secret,bucket=values
    client=build_private_r2_s3_client(account_id=account,access_key_id=access,secret_access_key=secret,jurisdiction="eu")
    return CoreR2Storage(client,account,bucket,Path(root)/"r2-journals")


def open_product_store(root,**kwargs):
    from montara_core.adapters.sqlite_product import SQLiteProductStore
    from urano.modular_product_worker import commercial_policy,storage_policy
    root=Path(root).resolve(strict=True)
    return SQLiteProductStore(root/"core.sqlite",source_root=root/"sources",artifact_root=root/"artifacts",
        policy=commercial_policy,storage_policy=storage_policy,remote_storage=remote_from_env(root),**kwargs)
