"""Private resumable browser ingress. Core owns quota and source identity;
the filesystem holds only a bounded sequential spool and per-upload lock."""
from contextlib import contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

from montara_core.domain.projects import validate_id, InvalidValue
from montara_core.domain.jobs import TransitionError
from montara_core.application.ports import StorageError
from urano.worker_ingress_probe import inspect_media

CHUNK = 8 * 1024**2
RESERVE_FREE = 512 * 1024**2

def _commitment(path):
    whole=hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda:stream.read(CHUNK),b""):
            whole.update(hashlib.sha256(data).digest())
    return whole.hexdigest()

class Ingress:
    def __init__(self,store):
        self.store=store

    @contextmanager
    def lock(self,project,upload):
        validate_id(project);validate_id(upload)
        folder=self.store.source_root/".uploads"/project/upload
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        if folder.resolve()!=folder:raise StorageError("invalid ingress directory")
        fd=os.open(folder/"lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"rb+") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            yield folder/"upload.bin"

    def _target(self,project,upload):
        folder=self.store.source_root/project/upload
        if not folder.exists():return None
        if folder.resolve()!=folder:raise StorageError("invalid ingress target")
        files=list(folder.iterdir())
        if not files:return None
        if len(files)!=1 or not re.fullmatch(r"source\.[a-z0-9]{1,8}",files[0].name):
            raise StorageError("invalid ingress target")
        return self.store._safe_file(self.store.source_root,str(files[0].relative_to(self.store.source_root)))

    @staticmethod
    def _offset(path,size):
        if not path.exists():return 0
        length=path.stat().st_size
        if length>size:raise StorageError("invalid ingress length")
        # A crash during append may leave a partial chunk. Truncate only that
        # unacknowledged tail; acknowledged chunks were fsynced before reply.
        if length!=size and length%CHUNK:
            length-=length%CHUNK
            with path.open("r+b") as f:f.truncate(length);f.flush();os.fsync(f.fileno())
        return length

    def status(self,owner,project,upload):
        row=self.store.product_ingress(owner,project,upload)
        with self.lock(project,upload) as path:
            row=self.store.product_ingress(owner,project,upload)
            if row["state"]=="complete":return {**row,"offset":row["size"]}
            target=self._target(project,upload)
            offset=target.stat().st_size if target else self._offset(path,row["size"])
            return {**row,"offset":offset}

    def begin(self,owner,project,upload,size,commitment):
        self.store.reserve_product_ingress(owner,project,upload,size,commitment)
        return self.status(owner,project,upload)

    def append(self,owner,project,upload,offset,data,digest):
        self.store.product_ingress(owner,project,upload)
        with self.lock(project,upload) as path:
            row=self.store.product_ingress(owner,project,upload,admit=True)
            if row["state"]!="receiving" or self._target(project,upload):
                raise TransitionError("upload already finalizing")
            size=row["size"];current=self._offset(path,size)
            if (type(offset) is not int or not 0<=offset<size or offset%CHUNK
                    or len(data)!=min(CHUNK,size-offset)
                    or not isinstance(digest,str) or hashlib.sha256(data).hexdigest()!=digest):
                raise InvalidValue("invalid chunk offset, size or digest")
            if offset<current:
                if offset+len(data)>current:raise TransitionError("overlapping chunk")
                with path.open("rb") as f:f.seek(offset);prior=f.read(len(data))
                if prior!=data:raise TransitionError("replayed chunk differs")
                return {**row,"offset":current}
            if offset!=current:raise TransitionError("upload offset changed")
            # Serialize ingress disk admissions across accounts/processes.
            budget=os.open(self.store.source_root/".uploads"/"disk.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            with os.fdopen(budget,"rb+") as guard:
                fcntl.flock(guard,fcntl.LOCK_EX)
                if shutil.disk_usage(path.parent).free < len(data)+RESERVE_FREE:raise StorageError("ingress disk budget exhausted")
                from urano.production_storage_guard import storage_write_guard
                with storage_write_guard(len(data)):
                    fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW,0o600)
                    with os.fdopen(fd,"ab") as stream:
                        stream.write(data);stream.flush();os.fsync(stream.fileno())
            return {**row,"offset":current+len(data)}

    def finish(self,owner,project,upload):
        self.store.product_ingress(owner,project,upload)
        with self.lock(project,upload) as path:
            row=self.store.product_ingress(owner,project,upload,admit=True)
            if row["state"]=="complete":
                return self._receipt(owner,project,upload)
            target=self._target(project,upload)
            current=target or path
            if not current.is_file() or current.stat().st_size!=row["size"]:
                raise TransitionError("upload incomplete")
            if _commitment(current)!=row["commitment"]:raise InvalidValue("whole upload digest mismatch")
            try:kind,suffix,duration,*_=inspect_media(current)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:raise InvalidValue("unsupported media") from exc
            if target is None:
                folder=self.store.source_root/project/upload
                folder.mkdir(mode=0o700,parents=True,exist_ok=True)
                if folder.resolve()!=folder:raise StorageError("invalid source directory")
                target=folder/("source."+suffix)
                if target.exists():raise StorageError("source already exists")
                os.replace(path,target)
                # Preserve renamed bytes across a service/power interruption.
                for directory in (folder,folder.parent,path.parent):
                    fd=os.open(directory,os.O_RDONLY)
                    try:os.fsync(fd)
                    finally:os.close(fd)
            if target.name!="source."+suffix:raise StorageError("ingress media changed")
            self.store.register_product_source(owner,project,upload,target.name,kind,duration,ingress=True)
            return self._receipt(owner,project,upload)

    def _receipt(self,owner,project,upload):
        result=next((x for x in self.store.list_product_sources(owner,project) if x["id"]==upload),None)
        if result is None:raise StorageError("ingress receipt missing")
        return result

    def abort(self,owner,project,upload):
        self.store.product_ingress(owner,project,upload)
        with self.lock(project,upload) as path:
            row=self.store.product_ingress(owner,project,upload)
            if row["state"]!="receiving":raise TransitionError("remote or completed upload cannot be discarded")
            target=self._target(project,upload)
            if target:target.unlink()
            path.unlink(missing_ok=True)
            self.store.abort_product_ingress(owner,project,upload)
