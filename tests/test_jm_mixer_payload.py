import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from urano.jm_bundle_manifest import verify_jm_bundle_files
from tools.stage_pinned_mixer import stage_mixer
from mixer_adapter.session import pinned_child_env


def _bundle(tmp_path):
    root=tmp_path/'new-bundle';(root/'web').mkdir(parents=True)
    for name in ('app.py','web/montara.js','resumable_upload.py'):
        (root/name).write_text('fixture')
    manifest={'mixer_commit':'f15ff91c1b80fc5f157099dcd9451d958d553ae6',
              'patched_resumable_sha256':hashlib.sha256(b'fixture').hexdigest()}
    return root,manifest


def test_missing_mixer_payload_fails_before_private_worker_launch(tmp_path):
    root,manifest=_bundle(tmp_path)
    with pytest.raises(ValueError,match='Mixer payload missing'):
        verify_jm_bundle_files(root,manifest)


def test_stage_exact_pinned_mixer_and_verify(tmp_path):
    root,manifest=_bundle(tmp_path)
    source=Path(__file__).resolve().parents[1]/'mixer'
    stage_mixer(source,root,manifest)
    verify_jm_bundle_files(root,manifest)
    with pytest.raises(ValueError,match='no Mixer payload'):
        stage_mixer(source,root,manifest)
    (root/'mixer'/'jam_app.py').unlink()
    with pytest.raises(ValueError,match='Mixer payload missing'):
        verify_jm_bundle_files(root,manifest)


def test_wrong_mixer_revision_rejected(tmp_path):
    root,manifest=_bundle(tmp_path)
    manifest['mixer_commit']='0'*40
    with pytest.raises(ValueError,match='does not match'):
        stage_mixer(Path(__file__).resolve().parents[1]/'mixer',root,manifest)


def test_python_safe_path_child_imports_only_reviewed_package_root(tmp_path):
    import mixer_adapter.session as session
    root=Path(session.__file__).resolve().parents[1]
    result=subprocess.run([sys.executable,'-P','-c','import mixer_adapter.session as s; print(s.__file__)'],
                          cwd=tmp_path,env=pinned_child_env(),check=True,capture_output=True,text=True)
    assert Path(result.stdout.strip()).resolve()==(root/'mixer_adapter'/'session.py').resolve()
