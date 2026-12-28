"""Stable installer transport, independently usable by modular Core or Owner."""
import importlib.util
import os
from pathlib import Path

def renderer_pin():
    from renderer_compatibility import native_renderer_revision
    pin=os.environ.get("MONTARA_JM_ENGINE_PIN","")
    bundle=os.environ.get("MONTARA_JM_BUNDLE")
    if not bundle:return pin
    engine=(Path(bundle)/"engine").resolve()
    proof=engine.parent/"native-renderer-compatibility.json"
    return native_renderer_revision(engine,pin,proof_path=proof) if proof.exists() else pin

def install_companion_distribution(app, *, release_root=None, engine_sha=renderer_pin):
    # Explicit injection supports the future Core without changing route names.
    root=Path(release_root or os.environ.get("MONTARA_COMPANION_RELEASE_ROOT","/opt/montara/companion-releases"))
    source=Path(__file__).resolve().parents[1]/"companion"/"release_catalog.py"
    spec=importlib.util.spec_from_file_location("montara_shared_release_catalog",source)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    app.register_blueprint(module.companion_releases_blueprint(root,engine_sha,stable=True,engine_scoped=True))
    # Retain the existing Windows read-only update feed contract as an alias.
    app.register_blueprint(module.companion_releases_blueprint(root,engine_sha,engine_scoped=True))
