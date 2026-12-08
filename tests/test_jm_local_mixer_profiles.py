"""Profile selection stays local, bound to the already authorized origin."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'companion'))
import companion
from mixer_adapter.session import mixer_adapter_revision

JM="https://montara-lab-jm.memoriainvalida001.workers.dev"
MAIN="https://montara-main.example.invalid"
PIN="f15ff91c1b80fc5f157099dcd9451d958d553ae6"
FILES=("local_mix.py","mixer_adapter/single_song.py","mixer_adapter/extract.py",
       "mixer_adapter/render_progress.py","track_types.py")

def layout(root, legacy=False):
    (root/'mixer').mkdir(parents=True)
    (root/'venv/bin').mkdir(parents=True)
    (root/'venv/bin/python').write_text('fixture')
    (root/'MIXER_COMMIT').write_text(PIN)
    for name in FILES:
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        original=ROOT/('companion/local_mix.py' if name=='local_mix.py' else name)
        path.write_bytes(original.read_bytes()+(b'\n# older adapter' if legacy and name=='track_types.py' else b''))

def test_jm_profile_keeps_default_and_fails_closed(tmp_path,monkeypatch):
    monkeypatch.setattr(companion,"HOME",tmp_path)
    default=tmp_path/'mixer';layout(default,legacy=True)
    monkeypatch.setattr(companion,"MIXER_HOME",default)
    expected=mixer_adapter_revision(ROOT)
    profile=tmp_path/'mixer-runtimes'/expected;layout(profile)
    config=tmp_path/'mixer-profiles.json'
    config.write_text(json.dumps({JM:expected}))
    assert companion.mixer_runtime_home(JM)==profile
    assert companion.local_mixer(JM)=={"mixer":PIN,"adapter":expected}
    assert companion.mixer_runtime_home(MAIN)==default
    assert companion.local_mixer(MAIN)["adapter"]!=expected
    (profile/'track_types.py').write_text("changed")
    assert companion.local_mixer(JM) is None
    assert companion.local_mixer(MAIN)["mixer"]==PIN
    config.write_text(json.dumps({JM:"../../mixer"}))
    assert companion.local_mixer(JM) is None
