"""Private native editor transport."""
from pathlib import PurePosixPath
def fetch_plan(worker,project):
    if not isinstance(project,str):raise ValueError("Invalid project")
    path=PurePosixPath(project)
    if not path.is_absolute() or ".." in path.parts:raise ValueError("Invalid project path")
    result=worker.json("/internal/worker/editor-plan","POST",{"project":project})
    if not isinstance(result,dict) or not isinstance(result.get("segments"),list):raise RuntimeError("Invalid editor timeline")
    return result


def load_editor_plan(work, project, *, worker=None):
    """Read the timeline through the appropriate transport."""
    if worker is not None:
        return fetch_plan(worker, str(project))
    from urano.native_editor_plan import read_editor_plan
    return read_editor_plan(work, str(project))
