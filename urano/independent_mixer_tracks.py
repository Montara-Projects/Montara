"""Receive prepared tracks over the private worker channel."""
import sys
from pathlib import Path
SCRIPTS=Path("/opt/montara-main/runtime/production/scripts")
def prepared_tracks(worker,claim):
    if claim.kind!="mixer":raise ValueError("Invalid job kind")
    if not SCRIPTS.is_dir():raise RuntimeError("Missing worker runtime")
    sys.path.insert(0,str(SCRIPTS))
    from worker_mixer_registered_tracks import validate_registered_tracks
    response=worker.json("/internal/worker/mixer-tracks")
    if type(response) is not dict or set(response)!={"tracks"}:raise RuntimeError("Invalid worker response")
    return validate_registered_tracks(claim.attempt.id,len(claim.document["sources"]),response["tracks"])
