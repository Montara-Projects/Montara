"""Fail-closed multimedia execution for MAIN."""
import os
import subprocess
import sys
from pathlib import Path

def production_required():
    return (os.environ.get("MONTARA_MAIN_PRODUCTION") == "1"
        or Path(__file__).resolve().parents[1] == Path("/opt/montara-main/runtime/product"))

def run_media(arguments, *, workspace=None, timeout=120, capture=False):
    if not arguments or arguments[0] not in {"ffmpeg", "ffprobe"}:
        raise ValueError("Unsupported executable")
    if production_required():
        if workspace is None:
            raise RuntimeError("Production multimedia requires workspace")
        scripts = Path("/opt/montara-main/runtime/production/scripts")
        if not (scripts / "media_sandbox.py").is_file():
            raise RuntimeError("Mandatory media sandbox unavailable")
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))
        from media_sandbox import execute
        return execute(workspace, arguments, timeout=timeout, capture=capture)
    return subprocess.run(arguments, check=True, timeout=timeout,
        stdout=subprocess.PIPE if capture else None, stdin=subprocess.DEVNULL)
