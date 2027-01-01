"""Bridge the product worker API to the independent service."""
import sys
from contextlib import contextmanager
from pathlib import Path
SCRIPTS=Path("/opt/montara-main/runtime/production/scripts")
@contextmanager
def independent_worker(attempt):
    if not SCRIPTS.is_dir(): raise RuntimeError("Independent worker runtime missing")
    sys.path.insert(0,str(SCRIPTS))
    from worker_supervisor import supervised_worker,WorkerShutdownUnverified
    from urano.modular_product_worker import Worker,WorkerScopeUnverified
    try:
        with supervised_worker(attempt) as socket_path:
            peer=Worker("http://localhost",socket_path=socket_path)
            peer.request("/")
            yield peer
    except WorkerShutdownUnverified as exc:
        raise WorkerScopeUnverified("Independent worker termination unverified") from exc
