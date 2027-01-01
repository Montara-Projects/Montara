"""Shared production storage admission."""
import sys
from pathlib import Path
from contextlib import contextmanager
from urano.worker_media_execution import production_required
SCRIPTS=Path("/opt/montara-main/runtime/production/scripts")
from montara_core.application.ports import StorageError

class InsufficientStorage(StorageError):
    """Production storage capacity exhausted."""

@contextmanager
def storage_write_guard(required):
    if not production_required():
        yield
        return
    if not SCRIPTS.is_dir():raise RuntimeError("Storage runtime unavailable")
    sys.path.insert(0,str(SCRIPTS))
    from worker_storage_admission import production_ledger
    from storage_reservations import StorageCapacityError
    from montara_core.application.ports import StorageError
    try:
        with production_ledger().guarded_write(required):
            yield
    except StorageCapacityError as exc:
        raise InsufficientStorage("Insufficient storage capacity") from exc
