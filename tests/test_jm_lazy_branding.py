"""Cold startup must not turn an archived logo into a settings change."""
from types import SimpleNamespace
from unittest.mock import Mock
import sys
import pytest
import app

@pytest.mark.parametrize('lazy,configured,applied',[('1',True,False),('1',False,True),('',True,True)])
def test_branding_initialization_preserves_existing_cold_settings(monkeypatch,tmp_path,lazy,configured,applied):
    settings={'montara_branding_mode':'mine','personal_logo_path':str(tmp_path/'Branding/my-logo.png')}
    if configured:settings['branding']={'mode':'custom'}
    before=dict(settings);apply=Mock()
    monkeypatch.setitem(sys.modules,'server.inbox',SimpleNamespace(load_global_config=lambda:settings))
    monkeypatch.setenv('MONTARA_JM_DEFER_VIDEO_RECOVERY',lazy)
    monkeypatch.setattr(app,'_apply_branding',apply)
    app._initialize_branding(tmp_path)
    assert apply.called is applied and settings==before
    if applied:apply.assert_called_once_with('mine',tmp_path)
