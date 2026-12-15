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

def mounted_renderer_server_revision(jm_root, bundle_root, *, trusted_uid=0):
    """The legacy systemd bootstrap can set a stale SHA. Read the same
    root-owned immutable release manifest the broker verified; check the
    actual engine inode and the full compatibility proof before accepting it.
    """
    jm, bundle = Path(jm_root), Path(bundle_root)
    manifest = jm/'montara-jm-bundle.json'
    proof = bundle/'native-renderer-compatibility.json'
    for path in (jm, bundle, manifest, proof):
        if path.is_symlink() or path.stat().st_uid != trusted_uid or path.stat().st_mode & 0o022:
            raise ValueError('Untrusted mounted renderer release')
    if not manifest.is_file() or manifest.stat().st_size > 8192 or not (jm/'engine').samefile(bundle/'engine'):
        raise ValueError('Untrusted mounted Engine identity')
    doc=json.loads(manifest.read_text())
    from urano.jm_bundle_manifest import verify_pinned_chema_manifest
    verify_pinned_chema_manifest(doc, expected_editor_commit=doc.get('editor_commit'),
        expected_engine_commit=doc.get('engine_commit'),
        expected_private_preview_limit_mib=int(os.environ.get('MONTARA_PRIVATE_PROXY_LIMIT_MIB','256')))
    native_renderer_revision(jm/'engine',doc['engine_commit'],proof_path=proof)
    return doc['engine_commit']
