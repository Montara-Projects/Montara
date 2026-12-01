import hashlib,json
from pathlib import Path
import pytest
from renderer_compatibility import native_renderer_revision,recipe_digest

def test_no_explicit_proof_retains_exact_engine(tmp_path,monkeypatch):
    monkeypatch.delenv('MONTARA_NATIVE_RENDERER_PROOF',raising=False)
    assert native_renderer_revision(tmp_path,'a'*40)=='a'*40

def test_explicit_proof_requires_complete_identical_renderer_and_recipe(tmp_path,monkeypatch):
    (tmp_path/'core').mkdir();(tmp_path/'server').mkdir()
    core=tmp_path/'core/export.py';core.write_text('renderer = 1\n')
    recipe=tmp_path/'server/edit_timeline.py';recipe.write_text('def native_recipe():\n return 1\n')
    proof=tmp_path/'proof.json'
    data=dict(server_revision='b'*40,renderer_revision='a'*40,
        core_files={'core/export.py':hashlib.sha256(core.read_bytes()).hexdigest()},
        recipe_sha256=recipe_digest(recipe.read_text()))
    proof.write_text(json.dumps(data));proof.chmod(0o444)
    monkeypatch.setenv('MONTARA_NATIVE_RENDERER_PROOF',str(proof))
    assert native_renderer_revision(tmp_path,'b'*40)=='a'*40
    with pytest.raises(ValueError):native_renderer_revision(tmp_path,'c'*40)
    core.write_text('renderer = 2\n')
    with pytest.raises(ValueError,match='differs'):native_renderer_revision(tmp_path,'b'*40)
    core.write_text('renderer = 1\n');(tmp_path/'core/extra.py').write_text('new renderer\n')
    with pytest.raises(ValueError,match='differs'):native_renderer_revision(tmp_path,'b'*40)
