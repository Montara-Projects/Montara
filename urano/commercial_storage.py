"""Conservative local/VM upload admission; enabled only by trusted server plan.
Not a distributed R2 quota ledger. Never infer entitlement from request JSON.
"""
import fcntl
import json
import os
from pathlib import Path
from flask import g, jsonify, request
from urano.commercial_catalog import PLANS

LEGACY = frozenset({
    '/api/v1/wizard/upload', '/api/v1/inputs/upload',
    '/api/v1/wizard/logo', '/api/v1/wizard/reel-overlay',
    '/api/v1/wizard/reel-video-overlay', '/montara/push/photo-stories/upload',
    '/api/v1/show/voice/upload',
})
SELECT = frozenset({
    '/api/v1/wizard/start', '/api/v1/wizard/draft', '/api/v1/wizard/prepare',
    '/api/v1/inputs/select', '/montara/push/photo-stories', '/montara/push/packs',
})

def current_plan(app):
    plan_id = app.config.get('MONTARA_COMMERCIAL_PLAN')
    return PLANS[plan_id] if plan_id is not None else None

def _physical(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(directory)/d).is_symlink()]
        for name in files:
            p=Path(directory)/name
            try:
                if not p.is_symlink() and p.is_file():
                    total += p.stat().st_size
            except FileNotFoundError:
                pass
    return total

def occupied(root):
    """Count physical files and full declared bytes of every resumable allocation.
    Called while holding Uploads/allocation.lock; retries do not reserve twice.
    Cold records retain declared bytes even if their original was evicted.
    """
    root=Path(root); uploads=root/'Uploads'
    total=0
    for entry in root.iterdir():
        if entry.is_symlink(): continue
        if entry == uploads: continue
        if entry.is_dir(): total += _physical(entry)
        elif entry.is_file(): total += entry.stat().st_size
    if uploads.is_dir():
        for entry in uploads.iterdir():
            if entry.is_symlink(): continue
            if entry.is_dir():
                physical=_physical(entry)
                try:
                    data=json.loads((entry/'upload.json').read_text())
                except FileNotFoundError:
                    total += physical
                    continue
                # Invalid allocation data is an error, not free space.
                declared=data.get('size')
                if type(declared) is not int or declared <= 0:
                    raise ValueError('Invalid upload reservation')
                total += max(physical,declared)
            elif entry.is_file(): total += entry.stat().st_size
    return total

def admit(root, plan, size):
    if type(size) is not int or size <= 0 or size > plan.cloud_file_bytes:
        return 'File exceeds your plan upload limit.'
    if occupied(root)+size > plan.storage_bytes:
        return 'Your account storage is full. Remove unused media or choose another plan.'
    return None

def _selected_bytes(root, body):
    # Only count server-resident inputs. Access to paths is still the existing
    # authenticated engine's responsibility; we never open arbitrary paths.
    paths=[]
    for key in ('master','songs','audio','source','video'):
        if isinstance(body.get(key),str): paths.append(body[key])
    for key in ('videos','audio_paths','photos','tracks'):
        if isinstance(body.get(key),list): paths.extend(p for p in body[key] if isinstance(p,str))
    unique=set()
    for path in paths:
        p=Path(path).resolve()
        if p.is_relative_to(root) and p.is_file(): unique.add(p)
    return sum(p.stat().st_size for p in unique)

def register_local_upload_policy(app, root, plan_id):
    if plan_id not in PLANS: raise ValueError('Unknown commercial plan')
    if app.config.get('MONTARA_STORAGE_BACKEND','vm') != 'vm':
        raise ValueError('Commercial quota requires a distributed R2 reservation ledger')
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    app.config['MONTARA_COMMERCIAL_PLAN']=plan_id
    (root/'Uploads').mkdir(exist_ok=True)
    def deny(message,code=413):
        return jsonify(error={'message':message}),code

    @app.before_request
    def commercial_guard():
        if request.method != 'POST': return
        plan=current_plan(app)
        if request.path in SELECT:
            body=request.get_json(silent=True) or {}
            if isinstance(body,dict) and _selected_bytes(root,body)>plan.cloud_project_bytes:
                return deny('Selected cloud media exceeds your project allowance.')
        if request.path not in LEGACY: return
        length=request.content_length
        if length is None or length <= 0: return deny('A known upload size is required.',411)
        # Lock until the legacy handler completes; same allocation lock as
        # resumable creation. Do not acquire again inside its route.
        lock=(root/'Uploads/allocation.lock').open('a')
        fcntl.flock(lock,fcntl.LOCK_EX)
        g.commercial_upload_lock=lock
        try:
            if request.mimetype=='application/octet-stream':
                sizes=[length]
            elif request.mimetype=='multipart/form-data':
                sizes=[]
                for _,storage in request.files.items(multi=True):
                    stream=storage.stream; pos=stream.tell(); stream.seek(0,2)
                    sizes.append(stream.tell()); stream.seek(pos)
            else:
                return
            if not sizes or any(s<=0 or s>plan.cloud_file_bytes for s in sizes):
                return deny('File exceeds your plan upload limit.')
            if sum(sizes)>plan.cloud_project_bytes:
                return deny('This upload exceeds your project allowance.')
            if occupied(root)+sum(sizes)>plan.storage_bytes:
                return deny('Your account storage is full. Remove unused media or choose another plan.')
        except (OSError,ValueError):
            return deny('Could not verify storage quota. Retry later.',503)

    @app.teardown_request
    def commercial_unlock(_exc):
        lock=g.pop('commercial_upload_lock',None)
        if lock is not None: lock.close()
