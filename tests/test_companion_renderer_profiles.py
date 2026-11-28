"""A lab-specific renderer must not replace or be selected by MAIN/Work."""
import json,os,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'companion'))
from video_jobs import VideoJobs
JM='https://montara-lab-jm.memoriainvalida001.workers.dev'
WORK='https://multisong.35-242-225-127.sslip.io'
BASE='9af275b18535005e36bd289a68ceb4a1d2f6c506'
NEW='2afcb03983fb1717eca135bf541e2385ab8d7cc6'
def runtime(root,sha):
 (root/'venv/bin').mkdir(parents=True)
 (root/'venv/bin/python').write_text('#!/bin/sh\n');(root/'venv/bin/python').chmod(0o700)
 (root/'local_video.py').write_text('# renderer')
 (root/'engine/core/stages').mkdir(parents=True)
 (root/'engine/core/stages/export.py').write_text('# pinned engine')
 (root/'ENGINE_COMMIT').write_text(sha)

def setup(tmp_path):
 runtime(tmp_path/'video',BASE);runtime(tmp_path/'video-runtimes'/NEW,NEW)
 (tmp_path/'video-renderer-profiles.json').write_text(json.dumps({JM:NEW}))
 return VideoJobs(tmp_path)

def recipe(sha):
 return {'version':1,'platform':'youtube','engine':sha,'sources':[{'key':0}],
 'segments':[{'source':0,'clip_start_sec':0,'duration_sec':1,'master_start_sec':0}]}

def test_origin_profile_preserves_default_and_work(tmp_path):
 manager=setup(tmp_path)
 for origin in (None,WORK,'https://montara-owner-h4.memoriainvalida001.workers.dev'):
  assert manager.runtime(origin=origin)=={'engine':BASE}
  assert manager.runtime_home(origin)==tmp_path/'video'
 assert manager.runtime(origin=JM)=={'engine':NEW}
 assert manager.runtime_home(JM)==tmp_path/'video-runtimes'/NEW

def test_wrong_origin_cannot_choose_jm_engine_or_filesystem(tmp_path):
 manager=setup(tmp_path)
 with pytest.raises(ValueError,match='Update the companion'):
  manager.start({'recipe':recipe(NEW)}, {},lambda _:pytest.fail('Must not locate originals'),origin=WORK)
 with pytest.raises(ValueError,match='Update the companion'):
  manager.start({'recipe':recipe(BASE)}, {},lambda _:pytest.fail('Must not locate originals'),origin=JM)

@pytest.mark.parametrize('invalid',['../../video',42,'not-a-sha'])
def test_arbitrary_profile_path_rejected(tmp_path,invalid):
 manager=setup(tmp_path);(tmp_path/'video-renderer-profiles.json').write_text(json.dumps({JM:invalid}))
 assert manager.runtime(origin=JM) is None
 assert manager.runtime(origin=WORK)=={'engine':BASE}

def test_profile_symlink_or_wrong_marker_fails_closed(tmp_path):
 manager=setup(tmp_path);p=tmp_path/'video-runtimes'/NEW
 (p/'ENGINE_COMMIT').write_text(BASE)
 assert manager.runtime(origin=JM) is None
 (p/'ENGINE_COMMIT').write_text(NEW)
 (p/'INSTALLING').touch();assert manager.runtime(origin=JM) is None
 (p/'INSTALLING').unlink()
 p.rename(tmp_path/'external');p.symlink_to(tmp_path/'external')
 assert manager.runtime(origin=JM) is None
 assert manager.runtime()=={'engine':BASE}
