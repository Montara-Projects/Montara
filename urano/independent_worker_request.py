"""Create worker requests using Core-authorized sources."""
import sys
from pathlib import Path
SCRIPTS=Path("/opt/montara-main/runtime/production/scripts")
REQUESTS=Path("/opt/montara-main/exchange/requests")
def build_request(store,claim):
    files=[];sources={}
    for index,source in enumerate(claim.document["sources"],1):
        path=Path(store.locate_source(claim,source))
        suffix=path.suffix.lower()
        if not suffix: raise ValueError("Missing media extension")
        name=f"input-{index}{suffix}"
        files.append(dict(name=name,size=path.stat().st_size,sha256=source["sha256"]))
        sources[name]=path
    manifest=dict(attempt=claim.attempt.id,kind=claim.kind,files=files)
    if claim.kind=="mixer":
        recipe=claim.document["request"]
        manifest["recipe"]={k:recipe[k] for k in ("start_ms","duration_ms")}
    return manifest,sources
def publish_authorized_request(store,claim):
    if not SCRIPTS.is_dir(): raise RuntimeError("Independent worker runtime missing")
    sys.path.insert(0,str(SCRIPTS))
    from core_exchange_publish import publish_request
    manifest,sources=build_request(store,claim)
    if manifest["kind"]=="mixer":
        from worker_storage_admission import production_ledger,reserve_mixer
        reserve_mixer(manifest,production_ledger())
    else:
        from worker_storage_admission import production_ledger,reserve_native
        reserve_native(manifest,production_ledger())
    native = claim.document.get("native_snapshot")

    if native is not None:
        if claim.kind not in ("stage", "push"):
            raise RuntimeError("Unexpected native snapshot")

        native = {
            "original": Path(
                "/opt/montara-main/state/workers"
            ) / native["attempt"],
            "attempt": native["attempt"],
            "sha256": native["sha256"]
        }

    return publish_request(
        REQUESTS, manifest, sources, native=native
    )
