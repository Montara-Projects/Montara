"""The actual JM worker selects the consolidated modules; MAIN is unchanged."""
from pathlib import Path
from types import SimpleNamespace
import sys
from urano import native_owner_systemd_entry as entry

def test_jm_loads_only_bound_release_modules(tmp_path,monkeypatch):
    modules={'track_types':'track_types.py','mixer_adapter.session':'mixer_adapter/session.py',
             'mixer_adapter.single_song':'mixer_adapter/single_song.py','full_session':'full_session.py','recovery':'recovery.py'}
    for rel in modules.values():
        p=tmp_path/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# fixture');p.chmod(0o644)
    # Simulate immutable, operator-owned files, without modifying system ownership.
    import os
    original=Path.stat
    def stat(p,*a,**kw):
        r=original(p,*a,**kw)
        if p in [tmp_path/rel for rel in modules.values()]:
            return SimpleNamespace(st_uid=0,st_mode=r.st_mode)
        return r
    for name in modules:monkeypatch.delitem(sys.modules,name,raising=False)
    monkeypatch.setattr(Path,'stat',stat)
    monkeypatch.setattr(entry.importlib,'import_module',lambda name:SimpleNamespace(__file__=str(tmp_path/modules[name])))
    monkeypatch.setattr(entry,'install_reviewed_main_song_transition_source',lambda: (_ for _ in ()).throw(AssertionError('legacy overlay invoked')))
    monkeypatch.setenv('PYTHONPATH','/reviewed/vendor')
    monkeypatch.delenv('MONTARA_VERIFIED_JM_ROOT',raising=False)
    entry.install_effective_session_modules('montara-h4-jmlab-job-'+'a'*32,tmp_path)
    assert os.environ['MONTARA_VERIFIED_JM_ROOT']==str(tmp_path.resolve())
    assert str(tmp_path.resolve()) in os.environ['PYTHONPATH'].split(os.pathsep)
    assert 'main-recovery-childpath-overlay' not in os.environ['PYTHONPATH']

def test_main_retains_verified_overlay(tmp_path,monkeypatch):
    calls=[]
    monkeypatch.setattr(entry,'install_reviewed_main_song_transition_source',lambda:calls.append(True))
    entry.install_effective_session_modules('montara-h4-main-job-'+'a'*32,tmp_path)
    assert calls==[True]
