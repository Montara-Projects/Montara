"""Controlled migration to independent worker execution."""
import os
from contextlib import contextmanager
def independent_enabled(claim):
    from urano.worker_media_execution import production_required
    flags = {"mixer":"MONTARA_INDEPENDENT_MIXER",
             "stage":"MONTARA_INDEPENDENT_STAGE",
             "push":"MONTARA_INDEPENDENT_PUSH"}
    flag=flags.get(claim.kind)
    return production_required() and flag is not None and os.environ.get(flag)=="1"
@contextmanager
def dispatch_worker(store,claim,work):
    from urano.modular_product_worker import isolated_worker
    if not independent_enabled(claim):
        with isolated_worker(work) as worker:
            yield worker
        return
    if claim.kind not in ("mixer", "stage", "push"):
        raise RuntimeError("Unsupported independent worker kind")

    from urano.independent_worker_request import publish_authorized_request
    from urano.independent_worker_adapter import independent_worker
    work.mkdir(mode=0o700,parents=True,exist_ok=False)
    publish_authorized_request(store,claim)
    with independent_worker(claim.attempt.id) as worker:
        yield worker
