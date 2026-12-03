"""An explicit, verified native-renderer target for server-only Engine updates.

No compatibility range: the immutable build must prove every renderer/core
source and native recipe implementation identical to the approved revision.
Absent proof keeps the existing exact-Engine contract.
"""
from pathlib import Path
import ast,hashlib,json,os,re

def recipe_digest(source):
    tree=ast.parse(source)
    matches=[node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='native_recipe']
    if len(matches)!=1:raise ValueError('Native recipe implementation is ambiguous')
    # Existing protected proofs were built with Python 3.12. Python 3.11's
    # parser omits the trailing type_params=[] field on definitions, producing
    # a different dump for identical source in the isolated worker. Preserve
    # the approved 3.12 schema rather than replacing its digest or ignoring a
    # source mismatch. Nonempty type parameters and every other field remain
    # part of the comparison.
    for node in ast.walk(matches[0]):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and 'type_params' not in node._fields:
            node._fields=(*node._fields,'type_params')
            node.type_params=[]
    return hashlib.sha256(ast.dump(matches[0],include_attributes=False).encode()).hexdigest()

def native_renderer_revision(engine_root,server_revision,*,proof_path=None):
    proof_name=proof_path or os.environ.get('MONTARA_NATIVE_RENDERER_PROOF')
    if not proof_name:return server_revision
    root=Path(engine_root).resolve();proof=Path(proof_name)
    if (not proof.is_absolute() or proof.is_symlink() or
        proof.stat().st_uid!=root.stat().st_uid or proof.stat().st_mode & 0o022):
        raise ValueError('Native renderer proof must be protected with its Engine bundle')
    data=json.loads(proof.read_text())
    if data['server_revision']!=server_revision or not re.fullmatch(r'[a-f0-9]{40}',data['renderer_revision']):
        raise ValueError('Native renderer proof revision mismatch')
    actual={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (root/'core').rglob('*.py') if p.name!='review_previews.py'}
    if actual!=data['core_files'] or recipe_digest((root/'server/edit_timeline.py').read_text())!=data['recipe_sha256']:
        raise ValueError('Native renderer differs from the approved Companion')
    return data['renderer_revision']
