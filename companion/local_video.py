#!/usr/bin/env python3
"""Render a reviewed Stage plan with verified local originals, in isolation."""
import hashlib,json,os,re,shutil,sys,time,threading
from pathlib import Path


GIB = 1024**3
SPHERICAL_CACHE_LIMIT = 16 * GIB
SPHERICAL_FREE_RESERVE = 8 * GIB


def retain_spherical_cache(shared, targets, *, restore=False):
    """Link completed engine-keyed intermediates, never partial files or copies."""
    if not shared or not targets:
        return 0
    shared = Path(shared)
    if restore and not shared.is_dir():
        return 0
    if not restore:
        shared.mkdir(parents=True, exist_ok=True)
    if shared.is_symlink():
        return 0
    retained = sum(p.stat().st_size for p in shared.glob('equirect-*.mp4')
                   if p.is_file() and not p.is_symlink())
    count = 0
    for target in targets:
        if not re.fullmatch(r'equirect-[a-f0-9]{24}\.mp4', target.name):
            continue
        cached = shared / target.name
        src, dst = (cached, target) if restore else (target, cached)
        try:
            if dst.exists() or src.is_symlink() or not src.is_file():
                continue
            size = src.stat().st_size
            if not size or (not restore and (retained + size > SPHERICAL_CACHE_LIMIT
                                            or shutil.disk_usage(shared).free < SPHERICAL_FREE_RESERVE)):
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dst)
            count += 1
            if not restore:
                retained += size
        except OSError:
            # Different volumes, permissions or a concurrent link: keep the
            # ordinary per-job cache. Do not copy large data or evict anything.
            continue
    return count


def write_render_progress(writer, path, payload, *, windows=None):
    """Keep the native render alive if Windows briefly locks its status JSON.

    Only the observer/status file is best-effort. Engine plans, segment files
    and final MP4 still use their original strict atomic-write semantics.
    """
    if windows is None:
        windows = os.name == 'nt'
    for attempt in range(5):
        try:
            writer(path, payload)
            return True
        except PermissionError:
            if not windows:
                raise
            if attempt < 4:
                time.sleep(0.05 * (attempt + 1))
                continue
            # The status is advisory; video rendering must not be cancelled
            # merely because Windows Defender/indexing/another reader holds
            # the destination at the instant of os.replace.
            print('[Montara native timing] progress snapshot locked; '
                  'continuing export without this update', flush=True)
            return False


def timing(**data):
    print('[Montara native timing] '+json.dumps(data,sort_keys=True),flush=True)


def segment_workers_for_sources(paths, *, platform=None, cpu_count=None, memory_bytes=None, flat_parallel=False):
    """Three encoders for capable local machines; unknown USB remains serial.

    Prior real Mac disk test showed two independent external reads slower
    than one. Do not treat every USB/exFAT device as an SSD.
    """
    platform=sys.platform if platform is None else platform
    external=platform=='darwin' and any(str(path).startswith('/Volumes/') for path in paths)
    if external and not flat_parallel:return 1
    cpu_count=int(cpu_count if cpu_count is not None else (os.cpu_count() or 2))
    if memory_bytes is None:
        try:memory_bytes=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES')
        except (ValueError,OSError,AttributeError):memory_bytes=0
    return 3 if cpu_count>=8 and memory_bytes>=16*GIB else (1 if external else 2)


def trim_render_cache(cache, *, limit=SPHERICAL_CACHE_LIMIT, reserve=SPHERICAL_FREE_RESERVE):
    """Only evict exact completed generated objects inside our versioned cache."""
    cache=Path(cache)
    rows=[]
    for area,pattern in [('segments',r'[a-f0-9]{24}\.mp4'),('spherical_export',r'equirect-[a-f0-9]{24}\.mp4')]:
        folder=cache/area
        if folder.is_symlink() or not folder.is_dir():continue
        for path in folder.iterdir():
            if path.is_symlink() or not path.is_file() or not re.fullmatch(pattern,path.name):continue
            stat=path.stat()
            stamp=path.with_suffix('.mp4.json')
            if area=='segments' and (stamp.is_symlink() or not stamp.is_file()):continue
            rows.append((stat.st_mtime_ns,stat.st_size,path,stamp if area=='segments' else None))
    total=sum(row[1] for row in rows)
    for _,size,path,stamp in sorted(rows):
        if total<=limit and shutil.disk_usage(cache).free>=reserve:break
        path.unlink(missing_ok=True)
        if stamp is not None:stamp.unlink(missing_ok=True)
        total-=size
    return total


def acquire_render_cache(root, recipe, requested):
    """Lock a dedicated project+Engine cache. Failure falls back to per-job."""
    if not requested or os.name!='posix':return None,None
    candidate=Path(requested)
    expected=root.parent.parent/'.montara-render-cache'/recipe['engine']
    if candidate!=expected or not re.fullmatch('[a-f0-9]{40}',candidate.name):return None,None
    handle=None
    try:
        import fcntl
        if candidate.is_symlink() or candidate.parent.is_symlink():return None,None
        candidate.mkdir(mode=0o700,parents=True,exist_ok=True)
        for area in ('segments','spherical_export'):
            if (candidate/area).is_symlink():return None,None
        lock=candidate/'cache.lock'
        if lock.is_symlink():return None,None
        handle=lock.open('a+b')
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        trim_render_cache(candidate)
        if shutil.disk_usage(candidate).free<SPHERICAL_FREE_RESERVE:
            handle.close();return None,None
        return candidate,handle
    except (OSError,ValueError):
        if handle:handle.close()
        return None,None


def _copy_exclusive_verified(source, destination):
    """Copy without overwriting; verify before reporting success."""
    source = Path(source)
    destination = Path(destination)
    created = False

    def digest(path):
        import hashlib
        h = hashlib.sha256()
        with path.open("rb") as stream:
            while True:
                chunk = stream.read(8 * 1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
        return h.digest()

    try:
        with destination.open("xb") as target:
            created = True
            with source.open("rb") as original:
                shutil.copyfileobj(
                    original, target, 8 * 1024 * 1024
                )
            target.flush()
            os.fsync(target.fileno())

        if source.stat().st_size != destination.stat().st_size:
            raise RuntimeError("Export size mismatch")

        if digest(source) != digest(destination):
            raise RuntimeError("Export checksum mismatch")

    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise


def _publish_no_replace(source, destination):
    import errno

    unsupported = {
        errno.EXDEV,
        errno.ENOTSUP,
        errno.EOPNOTSUPP,
        errno.ENOSYS,
    }

    try:
        os.link(source, destination)
        return
    except FileExistsError:
        raise
    except OSError as exc:
        if exc.errno not in unsupported:
            raise

    if sys.platform == "darwin":
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        rename = libc.renamex_np
        rename.argtypes = [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename.restype = ctypes.c_int

        result = rename(
            os.fsencode(source),
            os.fsencode(destination),
            0x00000004,
        )

        if result == 0:
            return

        code = ctypes.get_errno()
        if code not in unsupported:
            raise OSError(
                code, os.strerror(code),
                str(destination)
            )

    elif os.name == "nt":
        try:
            os.rename(source, destination)
            return
        except FileExistsError:
            raise
        except OSError as exc:
            if exc.errno not in unsupported:
                raise

    _copy_exclusive_verified(source, destination)


def publish_completed_export(source, requested):
    """Publish a complete MP4 without replacing an existing file."""
    import tempfile
    source = Path(source)
    requested = Path(requested)
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError("Missing completed video")

    fd, temporary = tempfile.mkstemp(
        prefix=".montara-export-",
        suffix=".partial",
        dir=requested.parent
    )
    temporary = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as target:
            with source.open("rb") as original:
                shutil.copyfileobj(original, target)
            target.flush()
            os.fsync(target.fileno())

        destination = requested
        counter = 2
        while True:
            try:
                _publish_no_replace(temporary, destination)
                return destination
            except FileExistsError:
                destination = requested.with_name(
                    f"{requested.stem} ({counter}){requested.suffix}"
                )
                counter += 1
    finally:
        temporary.unlink(missing_ok=True)


def run(manifest):
    body=json.loads(Path(manifest).read_text())
    from video_recipe import validate
    recipe=validate(body['recipe'])
    root=Path(body['work']);root.mkdir(parents=True,exist_ok=True)
    os.environ['ZUCKER_DATA_ROOT']=str(root/'state')
    render_cache,cache_lock=acquire_render_cache(root,recipe,root.parent.parent/'.montara-render-cache'/recipe['engine'])
    os.environ['ZUCKER_GLOBAL_CACHE']=str(render_cache or root/'state'/'Cache')
    timing(phase='render cache',persistent=bool(render_cache))
    engine=Path(__file__).parent/'engine'
    sys.path.insert(0,str(engine))
    from core.project import create_project,file_record,atomic_write_json
    from core.ffmpeg import ffprobe
    from core.media_validation import validate_camera_video_metadata
    # The native Mac output uses a higher-resolution 360 intermediate than
    # the lightweight server preview; cache profiles are keyed separately.
    os.environ['MONTARA_360_EXPORT_QUALITY']='high'
    from core.stages.export import ExportStage, _spherical_sources_to_prepare, _spherical_export_proxy_target
    progress=Path(body['progress']);started=time.monotonic();progress_lock=threading.Lock();last_progress_write=0.
    tasks={f'segment-{i+1}':{'id':f'segment-{i+1}','label':f'Shot {i+1}/{len(recipe["segments"])}','percent':0} for i in range(len(recipe['segments']))}
    def update(value,message):
        nonlocal last_progress_write
        with progress_lock:
            task=getattr(message,'task',None)
            if task and task['id'].startswith('segment-'):tasks[task['id']]=dict(task)
            now=time.monotonic()
            if now-last_progress_write<.2 and value<100 and (not task or task.get('percent')!=100):return
            last_progress_write=now
            write_render_progress(atomic_write_json,progress,{
                'status':'rendering',
                'progress':min(.99,max(0,float(value)/100)),
                'message':str(message)[:200],
                'tasks':list(tasks.values())})
    update(0,'Preparing original-quality video')
    timing(phase='locate originals',seconds=body.get('source_lookup_sec'),sources=len(body['source_files']))
    probe_started=time.monotonic()
    p=create_project('Montara original quality',str(root/'edit.zuckervid'))
    sources={int(k):Path(v) for k,v in body['source_files'].items()}
    records=[]
    probes={}
    for source_index,(key,path) in enumerate(sources.items(),1):
        update(0,f'Checking local camera metadata {source_index}/{len(sources)}')
        expected=body.get('verified_originals',{}).get(str(key))
        if expected:
            with path.open('rb') as handle:
                first=handle.read(65536);handle.seek(max(0,path.stat().st_size-65536));last=handle.read(65536)
            if path.stat().st_size!=expected['size'] or hashlib.sha256(first+last).hexdigest()!=expected['fingerprint']:
                raise ValueError('Original changed while queued: '+expected['name'])
        if path not in probes:
            probes[path]=validate_camera_video_metadata(ffprobe(str(path))).summary
        r=file_record(str(path));r['probe']=dict(probes[path])
        r['camera_role']='handheld';r['camera_id']=str(key);records.append(r)
    timing(phase='check metadata',seconds=round(time.monotonic()-probe_started,3),sources=len(records),probes=len(probes))
    plan_started=time.monotonic()
    p.data['inputs']['videos']=records
    p.data['inputs']['master']=file_record(body['master'])
    p.data['settings']['wizard']={'platform':'youtube'}
    p.data['settings']['edit']['video_light']={'enabled':False}
    external=sys.platform=='darwin' and any(str(v).startswith('/Volumes/') for v in sources.values())
    workers=segment_workers_for_sources(sources.values(),flat_parallel=True)
    p.data['settings']['export'].update(segment_workers=workers,external_mixed_policy=external and workers>1)
    timing(phase='render concurrency',workers=workers,external_camera=external,
           flat_parallel=workers>1,heavy_360_serial=external)
    brand=Path(__file__).parent/'brand'
    state=root/'state';state.mkdir(exist_ok=True)
    config={'branding':{'mode':'none' if body['branding']=='none' else 'custom' if body['branding']=='mine' else 'default','logo_path':str(brand/'montara-logo.png'),'watermark_path':str(brand/'montara-watermark.png'),'intro_card':False,'bookends':'within-content'}}
    if body.get('personal_logo'):config['personal_logo_path']=body['personal_logo']
    atomic_write_json(state/'config.json',config)
    segments=[]
    for raw in recipe['segments']:
        if raw.get('placeholder')=='black':
            segments.append(dict(raw));continue
        key=raw['source'];path=str(sources[key]);r=next(r for r in records if r['path']==path)
        s={k:v for k,v in raw.items() if k!='source'}
        s.update(clip_path=path,source_path=path,probe=r['probe'])
        from core.stages.edit import _camera_id_from_render_path
        s['camera_id']=_camera_id_from_render_path(s)
        if s['clip_start_sec']+s['duration_sec']*s.get('playback_speed',1.0)>float(r['probe']['duration'])+.15:raise ValueError('The original does not cover the shot at this playback speed')
        segments.append(s)
    update(0,'Preparing reviewed shot plan for original-quality export')
    p.save();atomic_write_json(p.artifacts_dir/'edit_plan.json',{'platform':'youtube','segments':segments})
    atomic_write_json(p.artifacts_dir/'coverage.json',{'platform':'youtube','sources':[],'segments':segments})
    timing(phase='prepare plan',seconds=round(time.monotonic()-plan_started,3),shots=len(segments))
    targets=set()
    for info, segment in _spherical_sources_to_prepare(p,segments).values():
        target=_spherical_export_proxy_target(p,info,segment)
        if target is not None:
            targets.add(target)
    cache_started=time.monotonic()
    try:
        restored=retain_spherical_cache(body.get('spherical_cache'),targets,restore=True)
    except OSError:
        restored=0
    timing(phase='restore 360 cache',seconds=round(time.monotonic()-cache_started,3),expected=len(targets),reused=restored)
    update(0,'Starting export engine')
    export_started=time.monotonic()
    timing(phase='export engine start',elapsed=round(export_started-started,3))
    try:
        result=ExportStage().run(p,update)
    except Exception as exc:
        timing(phase='export failed',seconds=round(time.monotonic()-export_started,3),error_type=type(exc).__name__)
        raise
    try:
        perf=json.loads(Path(result['export_manifest']).read_text()).get('performance') or {}
    except (OSError, ValueError, KeyError, TypeError):
        perf={}
    phases=perf.get('phases',{})
    timing(phase='360 preparation',seconds=phases.get('source_prepare_sec'),sources=phases.get('source_proxy_count'),reused=restored)
    timing(phase='render segments',seconds=perf.get('wall_sec'),segments=perf.get('segment_count'))
    timing(phase='assemble final',concat_sec=phases.get('concat_sec'),cadence_sec=phases.get('cadence_sec'),mux_sec=phases.get('mux_sec'))
    cache_started=time.monotonic()
    try:
        retained=retain_spherical_cache(body.get('spherical_cache'),targets)
    except OSError:
        retained=0
    timing(phase='retain 360 cache',seconds=round(time.monotonic()-cache_started,3),retained=retained)
    outputs=sorted(p.exports_dir.glob('*.mp4'),key=lambda v:v.stat().st_mtime)
    if not outputs:raise RuntimeError('No final video was produced')
    destination = publish_completed_export(
        outputs[-1], Path(body['output'])
    )
    atomic_write_json(
        root/'completed-output.json',
        {'output': str(destination)}
    )

    write_render_progress(atomic_write_json,progress,{
        'status':'ready','output':str(destination),'progress':1.,'seconds':round(time.monotonic()-started,1)})
    # Segment caches are reproducible; keep the final result, plan and diagnostics.
    shutil.rmtree(state/'Cache',ignore_errors=True)
    if render_cache is not None:
        try:trim_render_cache(render_cache)
        except OSError:pass
    if cache_lock is not None:cache_lock.close()
    return destination


if __name__=='__main__':
    try:run(sys.argv[1])
    except Exception as exc:
        print(str(exc),file=sys.stderr);raise
