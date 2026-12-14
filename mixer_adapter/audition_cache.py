"""Bounded, lossless memoization of independent per-channel audition DSP.

Only used by the saved-mix listening worker. Cache keys cover the actual
input samples, effective parameters, complete incoming channel filter state
and pinned vendor implementation. The common buses and master still run
normally; final export and Companion never enter this adapter.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from zipfile import BadZipFile

LIMIT = 1024 * 1024**2
RESERVE = 4 * 1024**3
MAX_FILES = 4096


@contextmanager
def audition_dsp_cache(pipeline, root):
    import numpy as np
    root = Path(root)
    original = pipeline.process_track_streaming
    try:
        if root.is_symlink():
            raise OSError('linked audition cache')
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Only one audition owns the compute lock. Abandoned writes from an
        # interrupted audition are disposable, never registered source audio.
        for p in root.glob('.dsp-*'):
            if p.is_file() and not p.is_symlink():p.unlink()
        files = sorted((p for p in root.glob('*.npz') if not p.is_symlink()),
                       key=lambda p: p.stat().st_mtime_ns)
        sizes = {p: p.stat().st_size for p in files}
        total = sum(sizes.values())
        # Disposable, private scratch. Never evict original media.
        while files and (total > LIMIT or len(files)>MAX_FILES or shutil.disk_usage(root).free<RESERVE):
            p=files.pop(0);p.unlink();total-=sizes.pop(p)
        revision = hashlib.sha256(Path(pipeline.__file__).read_bytes()).hexdigest()
    except OSError:
        yield
        return
    lock = threading.Lock()
    hits = misses = 0

    def add_array(digest, value):
        arr = np.ascontiguousarray(value)
        if arr.dtype.kind not in 'fiu' or arr.nbytes > 64*1024*1024:
            raise ValueError('unsupported DSP state')
        digest.update(str(arr.dtype).encode())
        digest.update(str(arr.shape).encode())
        digest.update(memoryview(arr).cast('B'))

    def channel_state(state,key):
        return {k:v for k,v in list(state.items()) if k.startswith(key+':')}

    def cached(x, sr, role, makeup_gain_db, state, key, eq_overrides=None,
               preserve_vocal_speech=False):
        nonlocal total,hits,misses
        args=(x,sr,role,makeup_gain_db,state,key,eq_overrides,preserve_vocal_speech)
        try:
            before=channel_state(state,key)
            if sum(np.asarray(v).nbytes for v in before.values())>64*1024:
                return original(*args)
            name=key.rsplit(':',1)[0]
            metadata=[revision,sr,role,makeup_gain_db,key,eq_overrides,
                      preserve_vocal_speech,pipeline.role_eq_bands(role,eq_overrides,name),
                      pipeline.stem_instrument(name),
                      pipeline.ROLE_COMPRESSOR_PROFILES.get(role)]
            digest=hashlib.sha256(json.dumps(metadata,sort_keys=True,default=str).encode())
            add_array(digest,x)
            for k,v in sorted(before.items()):
                digest.update(k.encode());add_array(digest,v)
            path=root/(digest.hexdigest()+'.npz')
            if path.is_file() and not path.is_symlink() and path.stat().st_size<=x.nbytes+256*1024:
                try:
                    with np.load(path,allow_pickle=False) as record:
                        audio=record['audio']
                        keys=json.loads(record['keys'].tobytes().decode())
                        if (audio.shape!=x.shape or audio.dtype!=np.float32 or
                            not isinstance(keys,list) or len(keys)>100 or
                            any(not isinstance(k,str) or not k.startswith(key+':') for k in keys)):
                            raise ValueError('invalid cached DSP')
                        after={k:record['s'+str(i)] for i,k in enumerate(keys)}
                        if sum(v.nbytes for v in after.values())>64*1024 or any(v.dtype.kind not in 'fiu' for v in after.values()):
                            raise ValueError('invalid cached state')
                    for k in before:
                        if k not in after:state.pop(k,None)
                    state.update(after)
                    with lock:
                        hits+=1
                        try:os.utime(path,None)
                        except OSError:pass
                    return audio
                except (OSError,ValueError,KeyError,EOFError,BadZipFile):
                    pass
        except (OSError,ValueError,TypeError,AttributeError):
            return original(*args)
        audio=original(*args)
        with lock:misses+=1
        try:
            after=channel_state(state,key)
            if sum(np.asarray(v).nbytes for v in after.values())>64*1024:return audio
            keys=sorted(after)
            estimated=audio.nbytes+sum(np.asarray(v).nbytes for v in after.values())+16384
            with lock:
                # Do not let concurrent channel workers oversubscribe disk.
                while files and (len(sizes)>=MAX_FILES or total+estimated>LIMIT):
                    victim=files.pop(0)
                    if victim==path:continue
                    try:victim.unlink(missing_ok=True)
                    except OSError:continue
                    total-=sizes.pop(victim,0)
                if len(sizes)>=MAX_FILES or total+estimated>LIMIT or shutil.disk_usage(root).free<RESERVE+estimated:
                    return audio
                total+=estimated
                sizes[path]=estimated
            fd,tmp=tempfile.mkstemp(prefix='.dsp-',dir=root)
            try:
                with os.fdopen(fd,'wb')as out:
                    np.savez(out,audio=audio,keys=np.frombuffer(json.dumps(keys).encode(),dtype=np.uint8),
                             **{'s'+str(i):after[k] for i,k in enumerate(keys)})
                os.replace(tmp,path)
            finally:
                Path(tmp).unlink(missing_ok=True)
        except (OSError,ValueError,TypeError):
            pass
        return audio

    pipeline.process_track_streaming=cached
    try:
        yield
    finally:
        pipeline.process_track_streaming=original
        print(f'AUDITION_DSP_CACHE hits={hits} misses={misses}',flush=True)

# A stable source window lets the pinned vendor reuse its own independent
# song-analysis snapshot across fader revisions. This is at most ONE decoded
# song per Owner, not a second copy of an entire concert.
SOURCE_LIMIT = 768 * 1024**2


def audition_source_window(work, data, song, extract):
    """Return a verified reusable PCM directory, or None for normal extraction.

    extract(destination) runs the existing exact offset/padding extractor.
    The caller holds the Owner's compute.lock throughout rendering.
    """
    work=Path(work)
    root=work.parent/'.audition-source-cache'
    try:
        if root.is_symlink():
            return None
        tracks=[t for t in data.get('tracks',[]) if t['file'] not in (data.get('empty_tracks') or [])]
        duration=float(song['end'])-float(song['start'])
        estimate=sum(int(duration*t['samplerate']*min(t['channels'],2)*4)+4096 for t in tracks)
        if not tracks or estimate> SOURCE_LIMIT or shutil.disk_usage(work).free<RESERVE+estimate:
            return None
        source=[]
        for t in tracks:
            path=Path(t['path'])
            st=path.stat()
            source.append([t['file'],str(path),t['offset'],t['duration'],t['samplerate'],t['channels'],
                           st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns])
        revision=hashlib.sha256(Path(__file__).with_name('extract.py').read_bytes()).hexdigest()
        identity=hashlib.sha256(json.dumps([revision,work.name,song['id'],song['start'],song['end'],
                                            data.get('track_types'),source],sort_keys=True).encode()).hexdigest()
        folder=root/identity/'tracks'
        record=root/identity/'receipt.json'
        if root.exists():
            # A different song/window cannot inherit any vendor state or PCM.
            for item in root.iterdir():
                if item.name!=identity and item.is_dir() and not item.is_symlink() and len(item.name)==64 and all(c in '0123456789abcdef' for c in item.name):
                    shutil.rmtree(item)
        def inventory():
            result={}
            for t in tracks:
                target=folder/t['file']
                if target.is_symlink() or not target.is_file():
                    raise ValueError('Missing cached source')
                st=target.stat()
                result[t['file']]=[st.st_size,st.st_mtime_ns,st.st_ctime_ns]
            if set(p.name for p in folder.glob('*.wav'))!=set(result):
                raise ValueError('Unexpected cached source')
            return result
        if not folder.is_symlink() and not record.is_symlink() and record.is_file():
            try:
                if json.loads(record.read_text())==inventory():
                    return folder
            except (OSError,ValueError):
                pass
        if (root/identity).is_symlink():
            return None
        if (root/identity).exists():
            shutil.rmtree(root/identity)
        folder.mkdir(mode=0o700,parents=True)
        try:
            extract(folder)
            record.write_text(json.dumps(inventory(),sort_keys=True))
        except Exception:
            shutil.rmtree(root/identity,ignore_errors=True)
            raise
        return folder
    except (OSError,ValueError,TypeError,KeyError):
        return None


def trim_audition_source(work,folder):
    """Drop only the dedicated disposable source cache if it exceeds budget."""
    root=Path(work).parent/'.audition-source-cache'
    if folder is None or not Path(folder).is_relative_to(root) or root.is_symlink():
        return
    try:
        size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and not p.is_symlink())
        if size>SOURCE_LIMIT or shutil.disk_usage(root).free<RESERVE:
            shutil.rmtree(root)
    except OSError:
        pass
