"""Owner-local reuse of automatic analysis for identical bounded Session PCM.

No credentials, user controls or media receipts live here. Actual sources must
already have passed registration and R2 integrity checks before calling this.
"""
import hashlib
import json
import os
import tempfile
from pathlib import Path


def source_key(files, track_types, code_root):
    from mixer_adapter.session import deployed_mixer_revision
    root=Path(code_root)
    digest=hashlib.sha256()
    for name in ('mixer_adapter/single_song.py','track_types.py'):
        digest.update((root/name).read_bytes())
    sources=[]
    total=0
    for path in sorted(files):
        before=path.stat();total+=before.st_size
        if total>128*1024**2:
            raise ValueError('Prepared Mixer preview exceeds its bounded cache budget.')
        sha=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024**2),b''):sha.update(chunk)
        after=path.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError('Mixer source changed during verification. Retry.')
        sources.append((str(path),sha.hexdigest()))
    context=dict(schema=1,sources=sources,types=track_types,mixer=deployed_mixer_revision(),adapter=digest.hexdigest())
    return hashlib.sha256(json.dumps(context,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def load_plan(work, key, tracks_dir, names):
    path=work/'automatic-plan.json'
    if not path.exists():return None
    if path.is_symlink() or path.stat().st_size>2*1024**2:
        raise ValueError('Unsafe automatic Mixer cache.')
    data=json.loads(path.read_text())
    if data.get('key')!=key:raise ValueError('Automatic Mixer cache identity mismatch.')
    plan=data['plan']
    if (not isinstance(plan.get('tracks'),list) or sorted(t['file'] for t in plan['tracks'])!=sorted(names)
            ):
        raise ValueError('Automatic Mixer cache source mismatch.')
    for track in plan['tracks']:track['path']=str(tracks_dir/track['file'])
    return plan


def save_plan(work,key,plan):
    fd,name=tempfile.mkstemp(prefix='.auto-plan-',dir=work)
    try:
        with os.fdopen(fd,'w') as stream:
            clean={**plan,'tracks':[{k:v for k,v in t.items() if k!='path'} for t in plan['tracks']]}
            json.dump(dict(key=key,plan=clean),stream,allow_nan=False)
            stream.flush();os.fsync(stream.fileno())
        os.replace(name,work/'automatic-plan.json')
    finally:
        if os.path.exists(name):os.unlink(name)
