"""Isolated inspection of incoming media."""
import hashlib
import fcntl
import shutil
import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from urano.worker_media_execution import production_required
from urano.worker_media_transfer import stage_source

def inspect_media(path):
    from urano.modular_product_worker import probe
    path = Path(path)
    if not production_required():
        return probe(path)
    root = Path("/opt/montara-main/state/workers")
    fd = os.open(root / ".ingress-inspection.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "rb+") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        if shutil.disk_usage(root).free < path.stat().st_size + 10 * 1024**3:
            raise RuntimeError("Inspection disk budget exhausted")
        from urano.production_storage_guard import storage_write_guard
        with storage_write_guard(path.stat().st_size):
            return _inspect(path, root)

def _inspect(path, root):
    from urano.modular_product_worker import probe
    with TemporaryDirectory(prefix="ingress-", dir=root) as temporary:
        workspace = Path(temporary)
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ValueError("Invalid media source")
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        staged = stage_source(path, workspace, "input-1.bin", digest)
        return probe(staged, workspace=workspace)
