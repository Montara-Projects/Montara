"""Bounded, resumable local/server uploads; originals stay on disk.

The small public preview keeps its existing 256 MiB per-file ceiling. A server
without that preview token may accept 30 GiB, subject to actual free space.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

from flask import jsonify, request
from mixer_adapter.session import save

CHUNK = 4 * 1024**2
PRIVATE_PROXY_CHUNK = 16 * 1024**2
RESERVE = 128 * 1024**2
COMPACT_RESERVE = 5 * 1024**3
LOSSLESS = ('.wav.flac', '.aif.flac', '.aiff.flac', '.wav.wv', '.aif.wv', '.aiff.wv')  # the companion's lossless copy of a WAV/AIFF original
PREVIEW = ('.wav.opus', '.aif.opus', '.aiff.opus')  # the companion's light preview of a full-session track
RANGE = ('.wav.hq.opus', '.aif.hq.opus', '.aiff.hq.opus')  # Fast export: one song range of an original, high-bitrate Opus
PCM = {'8': 'pcm_u8', '16': 'pcm_s16le', '24': 'pcm_s24le', '32': 'pcm_s32le'}
MEDIA = {'.mp4', '.mov', '.mkv', '.webm', '.mts', '.m2ts', '.wav', '.mp3', '.flac', '.aif', '.aiff', '.m4a', '.ogg', '.opus', '.wv'}


def ffmpeg_tool(name):
    return os.environ.get('MONTARA_' + name.upper()) or shutil.which(name) or name


def restore_lossless(path: Path) -> Path:
    """Turn the companion's FLAC back into the WAV the person recorded: same samples, same bit depth,
    same BWF time reference (the mixer aligns tracks with it). The mixer never sees the FLAC."""
    target = path.with_name(path.name[:-len(path.suffix)].rsplit('.', 1)[0] + '.wav')
    if target.is_file():
        return target
    info = subprocess.run([ffmpeg_tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_fmt,bits_per_raw_sample',
                           '-of', 'default=nw=1:nk=1', str(path)], capture_output=True, text=True, timeout=60).stdout.split()
    fmt, bits = (info + ['', ''])[:2]
    codec = 'pcm_f64le' if fmt.startswith('dbl') else 'pcm_f32le' if fmt.startswith('flt') else PCM.get(bits)
    if not codec:
        raise ValueError(f'Unsupported lossless audio ({bits or "unknown"} bit). Upload the original WAV.')
    pending = target.with_name(target.stem + '.partial.wav')
    done = subprocess.run([ffmpeg_tool('ffmpeg'), '-v', 'error', '-nostdin', '-y', '-i', str(path), '-map', '0:a:0', '-c:a', codec,
                           '-write_bext', '1', '-rf64', 'auto', str(pending)], capture_output=True, text=True, timeout=3600)
    if done.returncode != 0:
        pending.unlink(missing_ok=True)
        raise ValueError('Could not restore the WAV from its lossless copy: ' + (done.stderr.strip().splitlines() or ['FFmpeg failed'])[-1])
    pending.replace(target)
    path.unlink()
    return target


def restore_preview(path: Path) -> Path:
    """Decode the companion's Opus preview to a WAV at the original rate, keeping the BWF time
    reference, so song detection and the browser mixer work as with the original. Never exported:
    the session asks for the original song ranges before it renders."""
    target = path.with_name(path.name[:-len('.opus')].rsplit('.', 1)[0] + '.wav')
    if target.is_file():
        return target
    tags = subprocess.run([ffmpeg_tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                           'stream_tags=montara_sample_rate', '-of', 'default=nw=1:nk=1', str(path)],
                          capture_output=True, text=True, timeout=60).stdout.split()
    rate = tags[0] if tags and tags[0].isdigit() and 8000 <= int(tags[0]) <= 384000 else '48000'
    pending = target.with_name(target.stem + '.partial.wav')
    done = subprocess.run([ffmpeg_tool('ffmpeg'), '-v', 'error', '-nostdin', '-y', '-i', str(path), '-map', '0:a:0', '-map_metadata', '0:s:a:0',
                           '-ar', rate, '-c:a', 'pcm_s24le', '-write_bext', '1', '-rf64', 'auto', str(pending)],
                          capture_output=True, text=True, timeout=3600)
    if done.returncode != 0:
        pending.unlink(missing_ok=True)
        raise ValueError('Could not read the audio preview: ' + (done.stderr.strip().splitlines() or ['FFmpeg failed'])[-1])
    pending.replace(target)
    path.unlink()
    return target


def keep_compact_preview(path: Path) -> Path:
    """Register the existing Opus for camera analysis without expanding hours of PCM.

    libsndfile reads Ogg directly. Preserve its recorder tags: session inspection
    converts time_reference with the ORIGINAL rate, not Opus's 48 kHz rate.
    """
    import soundfile as sf
    info = sf.info(str(path))
    if info.format != 'OGG' or info.subtype != 'OPUS' or info.frames <= 0:
        raise ValueError('Could not read this audio preview.')
    target = path.with_name(path.name[:-len('.opus')].rsplit('.', 1)[0] + '.ogg')
    path.replace(target)
    return target


def compact_preview_metadata(path: Path) -> dict:
    """Bounded header probe; no audio samples decoded or full-file scan."""
    info = json.loads(subprocess.check_output([ffmpeg_tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'stream_tags:format_tags', '-of', 'json', str(path)], timeout=60))
    tags = {k.lower(): v for item in [info.get('format', {}), *info.get('streams', [])]
            for k, v in item.get('tags', {}).items()}
    rate = int(tags.get('montara_sample_rate', 48000))
    if not 8000 <= rate <= 384000:
        raise ValueError('Invalid preview sample rate.')
    reference = int(tags.get('time_reference', 0))
    if reference < 0:
        raise ValueError('Invalid recorder time reference.')
    return dict(samplerate=rate, offset=reference / rate)


def restore_range(path: Path) -> Path:
    """Decode a Fast song range (high-bitrate Opus) to a WAV at the original rate for the mixer."""
    target = path.with_name(path.name[:-len('.hq.opus')].rsplit('.', 1)[0] + '.wav')
    if target.is_file():
        return target
    tags = subprocess.run([ffmpeg_tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                           'stream_tags=montara_sample_rate:format_tags=montara_sample_rate', '-of', 'default=nw=1:nk=1', str(path)],
                          capture_output=True, text=True, timeout=60).stdout.split()
    rate = next((t for t in tags if t.isdigit() and 8000 <= int(t) <= 384000), '48000')
    pending = target.with_name(target.stem + '.partial.wav')
    done = subprocess.run([ffmpeg_tool('ffmpeg'), '-v', 'error', '-nostdin', '-y', '-i', str(path), '-map', '0:a:0',
                           '-ar', rate, '-c:a', 'pcm_f32le', '-rf64', 'auto', str(pending)], capture_output=True, text=True, timeout=3600)
    if done.returncode != 0:
        pending.unlink(missing_ok=True)
        raise ValueError('Could not read this song range: ' + (done.stderr.strip().splitlines() or ['FFmpeg failed'])[-1])
    pending.replace(target)
    path.unlink()
    return target


def preview_original(path) -> dict | None:
    """The original a decoded preview stands for ({name, size, fingerprint}), or None for a real file."""
    try:
        data = json.loads((Path(path).parent / 'upload.json').read_text())
    except (OSError, ValueError):
        return None
    return data.get('preview_of') if (data.get('complete') or data.get('restored')) and data.get('restored', data.get('name')) == Path(path).name else None



def reconnect_preview_original(path, uploads_root) -> dict | None:
    """Recover legacy associations only from one byte-identical uploaded proxy.

    Never identify an original by basename or by a lossy visual/audio similarity.
    Multiple original identities producing the same proxy remain ambiguous.
    """
    direct = preview_original(path)
    if direct:
        return direct
    path = Path(path)
    if not path.name.lower().endswith('.small.mp4') or not path.is_file():
        return None
    records = list(Path(uploads_root).glob('*/upload.json'))
    if len(records) > 5000:
        return None
    size = path.stat().st_size
    if size > 512 * 1024**2:
        return None
    with path.open('rb') as handle:
        first=handle.read(65536);handle.seek(max(0,size-65536));last=handle.read(65536)
    edge = hashlib.sha256(first+last).hexdigest()
    def digest(target):
        hasher=hashlib.sha256()
        with target.open('rb') as handle:
            for block in iter(lambda:handle.read(1024*1024),b''):
                hasher.update(block)
        return hasher.hexdigest()
    matches={}; full=None
    for record in records:
        try:
            data=json.loads(record.read_text())
            if not data.get('complete') or not data.get('video_preview') or data.get('size')!=size or data.get('fingerprint')!=edge:
                continue
            target=record.parent/str(data.get('name') or '')
            if target.resolve().parent != record.parent.resolve():
                continue
            original=preview_original(target)
            if not original or not target.is_file() or target.stat().st_size!=size:
                continue
            full=full or digest(path)
            if digest(target)==full:
                matches[json.dumps(original,sort_keys=True)]=original
        except (OSError,ValueError,TypeError):
            continue
    return next(iter(matches.values())) if len(matches)==1 else None

def register_resumable_upload(app, data_root, classify):
    if app.config.get('MONTARA_STORAGE_BACKEND', 'vm') not in ('vm', 'r2'):
        raise ValueError('Unknown media storage backend; refusing local fallback')
    root = Path(data_root).resolve() / 'Uploads'
    limit = 256 * 1024**2 if os.environ.get('MONTARA_SESSION_TOKEN') else 30 * 1024**3
    # MONTARA_PRIVATE_PROXY_LIMIT_MIB is set ONLY inside an isolated Owner
    # worker; no token or config means the untouched Chema behavior.
    _proxy_mib = os.environ.get("MONTARA_PRIVATE_PROXY_LIMIT_MIB")
    proxy_limit = limit
    if os.environ.get('MONTARA_SESSION_TOKEN') and _proxy_mib is not None:
        if (not re.fullmatch(r"[0-9]{3,4}", _proxy_mib)
                or not 256 <= int(_proxy_mib) <= 4096):
            raise ValueError("Invalid private Owner proxy quota")
        proxy_limit = int(_proxy_mib) * 1024**2

    def failure(message, code=400):
        return jsonify(error={'message': message}), code

    def lookup(upload_id):
        if not re.fullmatch('[a-f0-9]{32}', upload_id):
            raise ValueError('Unknown upload.')
        work = root / upload_id
        if not (work / 'upload.json').is_file():
            raise ValueError('Unknown upload.')
        return work

    def load(work):
        return json.loads((work / 'upload.json').read_text())

    def chunk_size(data):
        return PRIVATE_PROXY_CHUNK if data.get("video_preview") and proxy_limit > 256 * 1024**2 else CHUNK

    def public(work, data):
        # Allocation scans run concurrently with finish's atomic rename.
        # A missing part is not a lost upload or an internal server error.
        received = data['size'] if data.get('complete') else 0
        if not data.get('complete'):
            staged = work / data['name']
            candidates = [work / 'source.part', staged]
            if data.get('compact_preview') and staged.name.lower().endswith(PREVIEW):
                candidates.append(staged.with_name(staged.name[:-len('.opus')].rsplit('.', 1)[0] + '.ogg'))
            for candidate in candidates:
                try:
                    received = min(data['size'], candidate.stat().st_size)
                    break
                except FileNotFoundError:
                    continue
        target = work / data.get('restored', data['name'])
        return dict(id=work.name, received=received, size=data['size'], complete=bool(data.get('complete') and (data.get('storage_backend') != 'r2' or data.get('r2'))), chunk_size=chunk_size(data),
                    registered=bool(data.get('complete')), media_available=bool(data.get('complete') and target.is_file() and not target.is_symlink()))

    @app.get('/montara/uploads')
    def upload_limits():
        root.mkdir(parents=True, exist_ok=True)
        from urano.commercial_storage import current_plan, occupied
        plan = current_plan(app)
        file_limit = min(proxy_limit, plan.cloud_file_bytes) if plan else proxy_limit
        original_limit = min(limit, plan.cloud_file_bytes) if plan else limit
        extra = {}
        if plan:
            extra = dict(account_storage_bytes=plan.storage_bytes, account_used_bytes=occupied(root.parent),
                         max_project_bytes=plan.cloud_project_bytes)
        return jsonify(max_file_bytes=file_limit, max_original_file_bytes=original_limit, chunk_bytes=CHUNK, free_bytes=shutil.disk_usage(root).free, **extra)

    @app.post('/montara/uploads')
    def upload_create():
        if app.config.get('MONTARA_STORAGE_BACKEND') == 'r2' and (
                app.extensions.get('montara_r2_storage') is None or
                not (app.config.get('MONTARA_R2_OWNER_SCOPE') in ('amehc', 't4t', 'fergardel') or getattr(app.extensions.get('montara_r2_storage'), '_workspace', None) == str(app.config.get('MONTARA_R2_OWNER_SCOPE', '')).replace('-', ''))):
            return failure('Private cloud storage is not configured. No upload started.', 503)
        body = request.get_json(silent=True) or {}
        name, size, fingerprint = body.get('name'), body.get('size'), body.get('fingerprint')
        if not isinstance(name, str) or not name or Path(name).name != name or '\\' in name or len(name) > 200:
            return failure('Choose a valid file name.')
        if Path(name).suffix.lower() in {'.insv', '.msv'}:
            return failure('Export a stitched 360 MP4 from your camera application first.')
        if Path(name).suffix.lower() not in MEDIA:
            return failure('Choose a video or audio file.')
        # Large files are admitted only when they are Companion previews.
        # Manual original uploads keep the standard JM remote 256 MiB limit.
        # A Companion lossless derivative keeps the source audio extension
        # (e.g. song.mp3.flac / song.wav.wv). This is audio, not an
        # original video; only the reviewed remote proxy ceiling increases.
        # Do not trust an arbitrary video_preview=true on a raw video.
        lossless_audio = bool(isinstance(name, str) and re.search(
            r"\.(?:wav|aif|aiff|mp3|m4a|flac|ogg|opus|wv)\.(?:flac|wv)\Z",
            name, re.IGNORECASE))
        video_proxy = bool(body.get('video_preview') is True
            and isinstance(name, str) and name.lower().endswith('.small.mp4'))
        audio_preview = bool(isinstance(name, str)
            and name.lower().endswith(PREVIEW))
        admitted_limit = proxy_limit if (video_proxy or
            lossless_audio or audio_preview) else limit
        from urano.commercial_storage import current_plan, admit
        plan = current_plan(app)
        if plan:
            admitted_limit = min(admitted_limit, plan.cloud_file_bytes)
        if isinstance(size, bool) or not isinstance(size, int) or not 0 < size <= admitted_limit:
            if plan and admitted_limit == plan.cloud_file_bytes:
                unit = f'{admitted_limit/1e9:g} GB' if admitted_limit >= 1e9 else f'{admitted_limit/1e6:g} MB'
                return failure(f'Your {plan.name} plan accepts files up to {unit}.', 413)
            return failure(f'This environment accepts files up to {admitted_limit / 1024**2:.0f} MiB.', 413)
        if not isinstance(fingerprint, str) or not re.fullmatch('[a-f0-9]{64}', fingerprint):
            return failure('Invalid file fingerprint.')
        record = dict(name=name, size=size, fingerprint=fingerprint, complete=False)
        if app.config.get('MONTARA_STORAGE_BACKEND') == 'r2':
            record['storage_backend'] = 'r2'
        video_preview = body.get('video_preview', False)
        if not isinstance(video_preview, bool):
            return failure('Invalid video preview mode.')
        if video_preview and not name.lower().endswith('.small.mp4'):
            return failure('A video preview must be a Companion small MP4.')
        if name.lower().endswith(PREVIEW) or video_preview:
            original = body.get('original')
            if (not isinstance(original, dict) or not isinstance(original.get('name'), str)
                    or not original['name'] or len(original['name']) > 200
                    or Path(original['name']).name != original['name'] or '\\' in original['name']
                    or isinstance(original.get('size'), bool) or not isinstance(original.get('size'), int) or original['size'] <= 0
                    or not re.fullmatch('[a-f0-9]{64}', str(original.get('fingerprint')))):
                return failure('A preview must name its original.')
            record['preview_of'] = dict(name=original['name'], size=original['size'], fingerprint=original['fingerprint'])
            if video_preview:
                record['video_preview'] = True
            else:
                if not isinstance(body.get('compact_preview', False), bool):
                    return failure('Invalid preview mode.')
                record['compact_preview'] = body.get('compact_preview', False)
        # The private gateway may request a new allocation only AFTER an
        # exact completed upload could not be hydrated from its Owner store.
        # Never rewrite/delete the historical upload: projects may reference it.
        recover = body.get('recover_unavailable')
        if recover is not None and (not isinstance(recover, str) or not re.fullmatch('[a-f0-9]{32}', recover)):
            return failure('Invalid unavailable upload identity.')
        def same_upload(item):
            return (item['name'] == name and item['size'] == size and item['fingerprint'] == fingerprint
                    and item.get('preview_of') == record.get('preview_of')
                    and item.get('video_preview', False) == record.get('video_preview', False)
                    and item.get('compact_preview', False) == record.get('compact_preview', False))
        root.mkdir(parents=True, exist_ok=True)
        with (root / 'allocation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if recover:
                try:
                    old = lookup(recover)
                    previous = load(old)
                except (ValueError, OSError):
                    return failure('Unavailable upload identity not found.', 404)
                if not previous.get('complete') or not same_upload(previous):
                    return failure('Unavailable upload identity differs.', 409)
                if public(old, previous)['media_available']:
                    # A concurrent authorized recovery may have succeeded.
                    return jsonify(public(old, previous))
            reserved = 0
            candidates = []
            for path in root.glob('*/upload.json'):
                try:
                    item = load(path.parent)
                    stamp = path.stat().st_mtime_ns
                except FileNotFoundError:
                    continue  # An unfinished upload was cancelled during allocation.
                state = public(path.parent, item)
                if same_upload(item):
                    if not recover or not state['registered'] or state['media_available']:
                        # Prefer available media, then a resumable transfer,
                        # then the newest cold registration. After a proved
                        # unavailable match, skip all cold duplicates rather
                        # than repeatedly trying the same stale records.
                        rank = 2 if state['media_available'] else 1 if not state['registered'] else 0
                        candidates.append((rank, stamp, state['id'], state))
                if not item.get('complete'):
                    reserved += max(0, item['size'] - state['received'])
            if candidates:
                return jsonify(max(candidates, key=lambda item: item[:3])[3])
            if plan:
                try:
                    denial = admit(root.parent, plan, size)
                except (OSError, ValueError):
                    return failure('Could not verify storage quota. Retry later.', 503)
                if denial:
                    return failure(denial, 413)
            if shutil.disk_usage(root).free < size + reserved + (COMPACT_RESERVE if record.get('compact_preview') else RESERVE):
                return failure('Not enough storage for this file. Remove an unfinished upload or use a smaller file.', 507)
            work = root / uuid.uuid4().hex
            work.mkdir()
            save(work / 'upload.json', record)
            (work / 'source.part').touch()
            return jsonify(public(work, load(work))), 201

    def missing_chunk(upload_id):
        if request.method == 'DELETE' and re.fullmatch('[a-f0-9]{32}', upload_id):
            return jsonify(deleted=True)
        return failure('Unknown upload.', 404)

    @app.route('/montara/uploads/<upload_id>', methods=['GET', 'PUT', 'DELETE'])
    def upload_chunk(upload_id):
        try:
            work = lookup(upload_id)
            with (work / 'upload.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    data = load(work)
                    if data.get('storage_backend') == 'r2' and app.config.get('MONTARA_STORAGE_BACKEND') != 'r2':
                        return failure('Private cloud storage must be restored before retrying.', 503)
                except FileNotFoundError:
                    return missing_chunk(upload_id)
                if request.method == 'GET':
                    return jsonify(public(work, data))
                if request.method == 'DELETE':
                    if data.get('complete'):
                        return failure('A registered file may already be used by a project.', 409)
                    shutil.rmtree(work)
                    return jsonify(deleted=True)
                if data.get('complete'):
                    return jsonify(public(work, data))
                try:
                    offset = int(request.headers.get('Upload-Offset', '-1'))
                except ValueError:
                    return failure('Invalid upload offset.')
                length = request.content_length
                if length is None or not 0 < length <= chunk_size(data) or offset < 0 or offset + length > data['size']:
                    return failure('Invalid upload chunk.')
                part = work / 'source.part'
                if not part.is_file():
                    staged = work / data['name']
                    if staged.is_file() and staged.stat().st_size == data['size']:
                        part = staged
                    else:
                        return failure('Finish the previously received upload before sending another chunk.', 409)
                received = part.stat().st_size
                if offset > received or offset < received and offset + length > received:
                    return jsonify(**public(work, data), error={'message': 'Resume at the confirmed upload offset.'}), 409
                if shutil.disk_usage(root).free < length + (COMPACT_RESERVE if data.get('compact_preview') else RESERVE):
                    return failure('Not enough working space to continue this upload.', 507)
                # Reads are bounded by the negotiated chunk size; a disconnected retry never duplicates bytes.
                payload = request.stream.read(length + 1)
                if len(payload) != length:
                    return failure('Incomplete chunk. Retry this part.')
                with part.open('r+b') as handle:
                    handle.seek(offset)
                    if offset < received:
                        if handle.read(length) != payload:
                            return failure('The selected file differs from the unfinished upload.', 409)
                    else:
                        handle.write(payload); handle.flush(); os.fsync(handle.fileno())
                return jsonify(public(work, data))
        except (ValueError, FileNotFoundError):
            return missing_chunk(upload_id)

    @app.post('/montara/uploads/<upload_id>/finish')
    def upload_finish(upload_id):
        try:
            work = lookup(upload_id)
            with (work / 'upload.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = load(work)
                if data.get('storage_backend') == 'r2' and app.config.get('MONTARA_STORAGE_BACKEND') != 'r2':
                    return failure('Private cloud storage must be restored before retrying.', 503)
                if not data.get('complete'):
                    source = work / 'source.part'
                    staged = work / data['name']
                    compact = (staged.with_name(staged.name[:-len('.opus')].rsplit('.', 1)[0] + '.ogg')
                               if data.get('compact_preview') and staged.name.lower().endswith(PREVIEW) else None)
                    # If finalization was interrupted after rename, re-verify
                    # the same received bytes, not a new upload.
                    if not source.is_file():
                        source = staged if staged.is_file() else compact
                    if source is None or not source.is_file():
                        return failure('Uploaded bytes unavailable; original is unchanged. Resume or select the original again.', 409)
                    if source.stat().st_size != data['size']:
                        return failure('Wait for all file parts to arrive.', 409)
                    # Browser fingerprint covers the first and last 64 KiB plus metadata.
                    digest = hashlib.sha256()
                    with source.open('rb') as handle:
                        digest.update(handle.read(65536))
                        handle.seek(max(0, data['size'] - 65536)); digest.update(handle.read(65536))
                    if digest.hexdigest() != data['fingerprint']:
                        return failure('The uploaded file does not match. Remove the unfinished upload and retry.', 409)
                    # The compact rename is byte preserving: after a crash
                    # between rename and commit, the same fingerprint proves
                    # that the compact target is the uploaded source.
                    already_compact = compact is not None and source == compact
                    if not already_compact and source != staged:
                        source.replace(staged)
                    if already_compact:
                        import soundfile as sf
                        info = sf.info(str(compact))
                        if info.format != 'OGG' or info.subtype != 'OPUS' or info.frames <= 0:
                            return failure('Could not read this audio preview.', 409)
                        data['restored'] = compact.name
                    elif data['name'].lower().endswith(LOSSLESS):
                        data['restored'] = restore_lossless(work / data['name']).name
                    elif data['name'].lower().endswith(RANGE):
                        data['restored'] = restore_range(work / data['name']).name
                    elif data['name'].lower().endswith(PREVIEW):
                        data['restored'] = (keep_compact_preview if data.get('compact_preview') else restore_preview)(work / data['name']).name
                    data['complete'] = True
                    save(work / 'upload.json', data)
                path = work / data.get('restored', data['name'])
                # A complete record is not proof that the local media cache
                # is warm. The private gateway hydrates the exact upload
                # before this call. If bytes remain unavailable, retain the
                # record and return a retryable error, not a decoder 500.
                if not path.is_file():
                    return failure('Completed upload media is unavailable. Retry recovery; your original is unchanged.', 409)
                if app.config.get('MONTARA_STORAGE_BACKEND') == 'r2':
                    # Set only by the trusted per-owner worker bootstrap. Never
                    # take bucket, credentials or tenant scope from request JSON.
                    storage = app.extensions.get('montara_r2_storage')
                    scope = app.config.get('MONTARA_R2_OWNER_SCOPE')
                    if storage is None or not (scope in ('amehc', 't4t', 'fergardel') or getattr(storage, '_workspace', None) == str(scope).replace('-', '')):
                        return failure('Private cloud storage is not configured. Upload not published.', 503)
                    try:
                        receipt = (storage.archive_workspace_media(path) if getattr(storage, '_workspace', None) else
                            storage.put_file('pilot/' + scope + '/' + upload_id, path, work / 'r2-upload.json'))
                    except Exception:
                        # Retain bytes for an explicit retry, never report local
                        # persistence as a successful R2 upload or log credentials.
                        return failure('Private cloud upload failed. Retry; your original is unchanged.', 503)
                    data['r2'] = receipt
                    save(work / 'upload.json', data)
                if data.get('compact_preview'):
                    import soundfile as sf
                    try:
                        info = sf.info(str(path))
                    except (OSError, RuntimeError):
                        return failure('Could not read this audio preview. Retry recovery; your original is unchanged.', 409)
                    if info.format != 'OGG' or info.subtype != 'OPUS' or info.frames <= 0:
                        return failure('Could not read this audio preview.', 409)
                    return jsonify(master=[dict(path=str(path), name=path.name, kind='master',
                        duration=info.duration)], videos=[], songs=[], ignored=[])
                return jsonify(classify([str(path)]))
        except ValueError as exc:
            return failure(str(exc), 404)
