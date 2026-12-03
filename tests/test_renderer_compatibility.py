import ast,hashlib,json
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
    (tmp_path/'core/extra.py').unlink()
    recipe.write_text('def native_recipe():\n return 2\n')
    with pytest.raises(ValueError,match='differs'):native_renderer_revision(tmp_path,'b'*40)

def test_recipe_digest_preserves_approved_python312_schema_on_python311(monkeypatch):
    source='''def native_recipe():
    async def source():
        return 1
    class Recipe:
        pass
    return 1
'''
    # Recorded with the actual Python 3.12 ast.dump used by existing proofs.
    expected='3c31878edd9178e4fd43d2cdae78a48048cb8294c90931078b90c792853ebd23'
    assert recipe_digest(source)==expected
    parse=ast.parse
    def legacy_parse(text):
        tree=parse(text)
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and 'type_params' in node._fields:
                node._fields=tuple(field for field in node._fields if field!='type_params')
                del node.type_params
        return tree
    monkeypatch.setattr(ast,'parse',legacy_parse)
    assert recipe_digest(source)==expected
    assert recipe_digest(source.replace('return 1','return 2'))!=expected

def test_recipe_digest_rejects_ambiguous_recipe():
    with pytest.raises(ValueError,match='ambiguous'):
        recipe_digest('def native_recipe(): pass\ndef native_recipe(): pass\n')
