"""Bounded read of the native editor timeline."""
import json,os,stat
from pathlib import Path
MAX_PLAN_BYTES=8*1024**2
def read_editor_plan(workspace,project):
    root=(Path(workspace)/"data").resolve(strict=True)
    project=Path(project).resolve(strict=True)
    if not project.is_relative_to(root):raise RuntimeError("Project outside worker")
    path=project/"artifacts/edit_plan.json"
    if path.resolve(strict=True)!=path:raise RuntimeError("Invalid editor plan path")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):raise RuntimeError("Invalid editor plan")
        raw=source.read(MAX_PLAN_BYTES+1)
    if len(raw)>MAX_PLAN_BYTES:raise RuntimeError("Editor plan too large")
    plan=json.loads(raw)
    if not isinstance(plan.get("segments"),list):raise RuntimeError("Invalid timeline")
    return plan
