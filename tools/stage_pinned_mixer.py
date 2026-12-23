"""Stage the reviewed Mixer gitlink into a *new* JM bundle, never a live one."""
from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path


def stage_mixer(repository: Path, bundle: Path, manifest: dict) -> Path:
    repository = Path(repository).resolve(strict=True)
    bundle = Path(bundle)
    destination = bundle / "mixer"
    if bundle.is_symlink() or not bundle.is_dir() or destination.exists() or destination.is_symlink():
        raise ValueError("New bundle with no Mixer payload required")
    commit = str(manifest.get("mixer_commit") or "")
    pinned = subprocess.check_output(["git", "-C", str(repository), "rev-parse", "HEAD"], text=True).strip()
    if pinned != commit:
        raise ValueError("Mixer submodule does not match reviewed manifest")
    archive = subprocess.check_output(["git", "-C", str(repository), "archive", "--format=tar", commit])
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        members = tar.getmembers()
        if any(not (member.isfile() or member.isdir()) or Path(member.name).is_absolute()
               or ".." in Path(member.name).parts for member in members):
            raise ValueError("Unsafe Mixer archive")
        names = {member.name for member in members if member.isfile()}
        if not {"jam_app.py", "jam_mix_pipeline.py"} <= names:
            raise ValueError("Reviewed Mixer archive lacks required modules")
        destination.mkdir()
        for member in members:
            target=destination/member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mixer-repo", required=True, type=Path)
    parser.add_argument("--new-bundle", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.new_bundle / "montara-jm-bundle.json").read_text())
    print(stage_mixer(args.mixer_repo, args.new_bundle, manifest))


if __name__ == "__main__":
    main()
