"""Controlled transfer of authorized media into a worker."""
import hashlib
import os
import re
import shutil
import stat
from pathlib import Path

def stage_source(source, workspace, name, expected_sha256):
    if not re.fullmatch(r"input-[0-9]+\.[a-zA-Z0-9]+", name):
        raise ValueError("Invalid input name")
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("Invalid source digest")
    workspace = Path(workspace).resolve(strict=True)
    directory = workspace / "authorized-inputs"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink():
        raise RuntimeError("Invalid input directory")
    target = directory / name
    with os.fdopen(os.open(source, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK), "rb") as original:
        if not stat.S_ISREG(os.fstat(original.fileno()).st_mode):
            raise ValueError("Source is not a regular file")
        with target.open("xb") as output:
            try:
                shutil.copyfileobj(original, output, 1024 * 1024)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    with target.open("rb") as copied:
        digest = hashlib.file_digest(copied, "sha256").hexdigest()
    if digest != expected_sha256:
        target.unlink(missing_ok=True)
        raise RuntimeError("Source integrity mismatch")
    target.chmod(0o400)
    return target


def deliver_output(source, target, workspace):
    """Copy a regular worker result after worker shutdown."""
    workspace = Path(workspace).resolve(strict=True)
    source, target = Path(source), Path(target)
    if source.parent.resolve(strict=True) != workspace:
        raise RuntimeError("Unexpected output directory")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(source, flags), "rb") as original:
        info = os.fstat(original.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size <= 0:
            raise RuntimeError("Invalid output")
        with target.open("xb") as output:
            try:
                shutil.copyfileobj(original, output, 1024 * 1024)
                output.flush()
                os.fsync(output.fileno())
                if output.tell() != info.st_size:
                    raise RuntimeError("Incomplete output")
            except BaseException:
                target.unlink(missing_ok=True)
                raise
    return target
