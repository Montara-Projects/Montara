"""HTTP boundary for full musical sessions. No vendor state in Flask threads."""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import signal
import threading
import subprocess
import sys
import time
import uuid
from pathlib import Path

from flask import jsonify, request, send_file
from mixer_adapter.session import (listen_range, original_windows, read, received_originals, register_original, save, session_listen,
                                   session_waveform, song_windows, validate_songs, window_song, original_key,
                                   local_plan, window_key, local_mix_signature, listen_percent,
                                   instrument_transition_candidates, deployed_mixer_revision, mixer_adapter_revision, effective_local_mix, render_signature)
from resumable_upload import preview_original

# A reviewed MAIN worker overlay can load this module while the pinned JM
# release remains the cwd for spawned detection/render subprocesses.
ROOT = Path(os.environ.get('MONTARA_VERIFIED_JM_ROOT') or Path(__file__).resolve().parent)
BUSY = {'detecting', 'preparing', 'rendering'}


def launch(work, action):
    with (work / 'worker.log').open('ab') as log:
        subprocess.Popen([sys.executable, '-P', '-m', 'mixer_adapter.session', str(work), action],
                         cwd=ROOT, stdout=log, stderr=log, start_new_session=True)


def preview_identity(data):
    """Identity of the bounded server-created excerpt, not user faders.

    Completed upload identifiers are immutable. R2 still verifies source bytes
    on restoration; this key never grants access to a path or substitutes a receipt.
    """
    song = next((s for s in data.get('songs', []) if s['id'] == data.get('preview_song')), None)
    if song is None:
        song = next((s for s in data.get('songs', []) if s.get('selected', True)), None)
    if not song:
        return None
    value = dict(version=1, song=dict(id=song['id'],start=float(song['start']),end=float(song['end'])),
                 at=None if data.get('preview_at') is None else float(data['preview_at']), empty=data.get('empty_tracks', []),
                 tracks=[{k:t.get(k) for k in ('file','path','offset','duration','samplerate','channels')}
                         for t in data.get('tracks', [])], previews=data.get('previews', {}))
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def prepared_preview(data):
    key=data.get('preview_key')
    if (not key or key!=preview_identity(data) or not data.get('preview_tracks')
            or data.get('status') in BUSY):
        return None
    song=next((s for s in data['songs'] if s['id']==data.get('preview_song')), None)
    if song is None:
        return None
    return dict(key=key,song=song['id'],start=song['start'],end=song['end'],at=data.get('preview_at'))


def public(data):
    result = {k: data[k] for k in ('id', 'status', 'duration', 'songs', 'progress', 'error', 'preview_tracks', 'detection', 'ai_review', 'video_excerpt', 'cut_only') if k in data}
    result['results'] = [{k: v for k, v in r.items() if k != 'path'} for r in data.get('results', [])]
    # Recover private faders/mutes across refreshes without exposing paths for
    # reference masters or leaking source directories to the browser.
    settings = data.get('settings') or {}
    result['saved_song_mixes'] = {
        song: {**{k: v for k, v in config.items() if k in ('faders','mutes','effects','eq','pans','base_gains')},
               **({'has_reference': True} if config.get('reference') else {})}
        for song, config in ({} if data.get('cut_only') else settings.get('per_song') or {}).items()
        if isinstance(config, dict)}
    if data.get('render_errors'):
        result['render_errors'] = data['render_errors']
    result['prepared_preview'] = prepared_preview(data)
    result['uses_previews'] = bool(data.get('previews'))
    result['track_files'] = [t['file'] for t in data.get('tracks') or []]
    result['empty_tracks'] = list(data.get('empty_tracks') or [])
    return result


def extras_running(work):
    """The background listening-copy step started and has not finished."""
    return (work / 'extras.log').is_file() and not (work / 'extras.done').is_file()


def mix_settings(body, names):
    """Fader offsets, mutes and effects the person changed for one mix (validated)."""
    settings = {}
    for key in ('faders', 'mutes', 'base_gains'):
        values = body.get(key, {})
        if not isinstance(values, dict) or set(values) - names:
            raise ValueError('Unknown track settings.')
        for value in values.values():
            if key == 'mutes':
                if not isinstance(value, bool):
                    raise ValueError('Mute must be on or off.')
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not -100 <= value <= 100:
                raise ValueError('Invalid fader level.')
        settings[key] = values
    from mixer_adapter.single_song import validate_effects, validate_eq, validate_pans
    if 'effects' in body:
        settings['effects'] = validate_effects(body['effects'], names)
    if body.get('eq'):
        settings['eq'] = validate_eq(body['eq'], names)
    if 'pans' in body:
        settings['pans'] = validate_pans(body['pans'], names)
    return settings


def register_full_session(app, data_root, fixtures, *, mix_jobs=None):
    root = Path(data_root).resolve() / 'Sessions'
    allowed = (Path(data_root).resolve(), Path(fixtures).resolve())
    # One audition child per private Owner worker. Never spawn a waiting
    # process per song. Only a Popen created by THIS worker may be stopped.
    audition_guard = threading.RLock()
    audition_active = None

    def active_audition():
        nonlocal audition_active
        if audition_active is not None and audition_active['process'].poll() is not None:
            audition_active = None
        return audition_active

    def stop_audition(*, background_only=False, work=None):
        nonlocal audition_active
        with audition_guard:
            current=active_audition()
            if current is None or (background_only and not current['background']) or (work is not None and current['work']!=work):
                return True
            process=current['process']
            try:
                # Own child, isolated process group; no browser or persisted PID.
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    process.wait(timeout=.8)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                return False
            from mixer_adapter.session import audition_folder
            record=audition_folder(current['work'],current['song'],current['signature'])/'status.json'
            try:
                state=json.loads(record.read_text())
                if state.get('status')=='rendering' and state.get('signature')==current['signature'] and state.get('pid')==process.pid:
                    save(record,dict(status='not-started',song=current['song'],signature=current['signature']))
            except (OSError,ValueError):
                pass
            audition_active=None
            return True

    def folder(job_id):
        if not re.fullmatch('[a-f0-9]{12}', job_id):
            raise ValueError('Unknown session.')
        work = root / job_id
        if not (work / 'session.json').is_file():
            raise ValueError('Unknown session.')
        return work

    def error(exc, status=400):
        return jsonify(error={'message': str(exc)}), status

    @app.post('/montara/session')
    def session_start():
        body = request.get_json(silent=True) or {}
        if not isinstance(body.get('for_video', False), bool):
            return error('Invalid video session mode.')
        paths = body.get('tracks')
        if not isinstance(paths, list) or not 1 <= len(paths) <= 128:
            return error('Add between 1 and 128 audio tracks.')
        files = []
        for raw in paths:
            if not isinstance(raw, str):
                return error('Invalid audio track.')
            path = Path(raw).resolve()
            if not any(path.is_relative_to(a) for a in allowed) or not path.is_file() or path.suffix.lower() not in {'.wav', '.mp3', '.flac', '.aif', '.aiff', '.m4a', '.ogg'}:
                return error('Choose audio from your own session.')
            files.append(path)
        if len(set(files)) != len(files) or len({p.stem.casefold() for p in files}) != len(files):
            return error('Use a different name for each audio track.')
        if not stop_audition():
            return error('Stopping the listening preview. Retry opening the session.',409)
        job_id = uuid.uuid4().hex[:12]
        work = root / job_id
        (work / 'tracks').mkdir(parents=True)
        try:
            for path in files:
                # Never duplicate multi-GB source tracks just to register a folder.
                (work / 'tracks' / path.name).symlink_to(path)
            data = dict(id=job_id, ai_data_root=str(Path(data_root).resolve()), status='detecting', started_at=time.time(), progress={'current_stage': 'Inspecting session', 'progress': 0})
            data['video_excerpt'] = body.get('for_video', False)
            data['cut_only'] = len(files) == 1 and not data['video_excerpt']
            # Light previews from the companion: the export asks for the original song ranges.
            previews = {p.stem + '.wav': o for p in files if (o := preview_original(p))}
            if previews:
                data['previews'] = previews
            import track_types
            if types := track_types.validate(body.get('track_types')):
                data['track_types'] = types
            save(work / 'session.json', data)
            launch(work, 'detect')
        except Exception:
            shutil.rmtree(work)
            raise
        return jsonify(public(data)), 202

    @app.get('/montara/session/latest')
    def latest_session():
        # Server-owned chronology, not a stale id from one browser/device.
        candidates = sorted(root.glob('*/session.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        for path in candidates:
            if not re.fullmatch('[a-f0-9]{12}', path.parent.name) or path.parent.is_symlink():
                continue
            try:
                data = read(path.parent)
                if data.get('id') == path.parent.name:
                    return jsonify(public(data))
            except (OSError, ValueError, KeyError):
                continue
        return error('No saved session.', 404)

    @app.get('/montara/session/<job_id>/video-source')
    def video_sync_source(job_id):
        """Existing light session sum, solely as a guide for the engine's sync."""
        try:
            work = folder(job_id)
            data = read(work)
            if data.get('status') in BUSY or extras_running(work):
                return error('The session listening copy is not ready.', 409)
            return jsonify(master=str(session_listen(work)))
        except ValueError as exc:
            return error(exc)

    @app.post('/montara/session/<job_id>/video-master')
    def video_song_master(job_id):
        """Adopt only a finished session song; never a preview or camera track."""
        try:
            work = folder(job_id)
            data = read(work)
            song_id = (request.get_json(silent=True) or {}).get('song')
            if isinstance(song_id, bool) or not isinstance(song_id, int):
                raise ValueError('Choose a finished song.')
            result = next((r for r in data.get('results', []) if r['id'] == song_id), None)
            if not result:
                return error('The song master is not ready.', 409)
            path = Path(result['path']).resolve()
            if not path.is_relative_to(work.resolve()) or not path.is_file():
                raise ValueError('The song master is unavailable.')
            return jsonify(master=str(path), name=result['name'])
        except ValueError as exc:
            return error(exc)

    @app.get('/montara/session/<job_id>')
    def session_status(job_id):
        try:
            work = folder(job_id)
            with (work / 'request.lock').open('a') as control:
                fcntl.flock(control, fcntl.LOCK_EX)
                data = read(work)
                if data['status'] in BUSY and time.time() - data.get('started_at', 0) > 10:
                    with (work / 'worker.lock').open('a') as lock:
                        try:
                            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            pass  # Child process still owns the job, even after a web restart.
                        else:
                            data.update(status='failed', error='The session worker stopped. Your originals and reviewed cuts are preserved.')
                            save(work / 'session.json', data)
                result = public(data)
                if data['status'] == 'detecting':
                    # The listening subprocess updates this file independently
                    # of detection callbacks. Read its real progress on polls.
                    result['listening_progress'] = listen_percent(work)
                    if data.get('video_excerpt'):
                        result['progress'] = {**result.get('progress', {}), 'progress':result['listening_progress']}
                result['render_progress'] = {}
                if data['status'] in {'rendering', 'done'}:
                    for path in (work / 'render_progress').glob('*.json'):
                        try:
                            result['render_progress'][path.stem] = json.loads(path.read_text())
                        except (OSError, ValueError):
                            pass
                return jsonify(result)
        except ValueError as exc:
            return error(exc, 404)

    @app.post('/montara/session/<job_id>/<action>')
    def session_action(job_id, action):
        try:
            work = folder(job_id)
            with (work / 'request.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                data = read(work)
                if action == 'cancel':
                    stop_audition(work=work)
                    if data['status'] in BUSY:
                        (work / 'cancel').touch()
                    return jsonify(public(data)), 202
                if action == 'save-mix':
                    # A mixer Save must persist immediately. Previously faders
                    # lived only in the current browser until a batch export.
                    if data['status'] in BUSY:
                        return error('Finish the current session operation first.', 409)
                    body = request.get_json(silent=True) or {}
                    # One bounded atomic save for every reviewed window. Validate
                    # the entire set before mutating anything; single-song clients
                    # retain their original request and response contract.
                    windows = body.get('windows') if 'windows' in body else [
                        {'song': body.get('song'), 'window': body.get('window')}]
                    if not isinstance(windows, list) or not 1 <= len(windows) <= 30:
                        raise ValueError('Choose reviewed songs.')
                    known = {song['id']: song for song in data.get('songs', [])}
                    ids = set()
                    for entry in windows:
                        if not isinstance(entry, dict) or set(entry) != {'song', 'window'}:
                            raise ValueError('Choose a reviewed song.')
                        song_id = entry['song']
                        if type(song_id) is not int or song_id in ids:
                            raise ValueError('Choose distinct reviewed songs.')
                        song = known.get(song_id)
                        if song is None or entry['window'] != [song['start'], song['end']]:
                            return error('These song boundaries changed. Review the current selection.', 409)
                        ids.add(song_id)
                    if not isinstance(body.get('mix'), dict):
                        raise ValueError('Save a valid song mix.')
                    values = mix_settings(body['mix'], {t['file'] for t in data['tracks']})
                    reference = body['mix'].get('reference')
                    if 'mixer_job' in body:
                        # Read the current reference from the existing Owner's
                        # job table in this save request, not a preceding browser
                        # GET. Never infer "no reference" from a missing job.
                        job_id = body['mixer_job']
                        if not isinstance(job_id, str) or not re.fullmatch('[a-f0-9]{12}', job_id):
                            raise ValueError('Reopen the song Mixer before saving.')
                        job = mix_jobs.get(job_id) if mix_jobs is not None else None
                        if not job:
                            return error('Reopen the song Mixer before saving.', 409)
                        expected = allowed[0] / 'Mixer' / job_id
                        if not isinstance(job.get('work_dir'), (str, Path)):
                            raise ValueError('Invalid Mixer for this owner.')
                        work_dir = Path(job['work_dir'])
                        if (job.get('id') != job_id or work_dir.is_symlink() or
                                work_dir.resolve() != expected or not expected.is_relative_to(allowed[0])):
                            raise ValueError('Invalid Mixer for this owner.')
                        if (job.get('status') not in {'ready', 'done', 'failed'} or
                                job.get('reference_import', {}).get('status') == 'importing'):
                            return error('Wait for the current mix or reference to finish.', 409)
                        current_reference = job.get('reference')
                        if reference and reference != current_reference:
                            return error('The reference changed. Reopen the song Mixer.', 409)
                        reference = current_reference
                    if reference:
                        ref = Path(str(reference)).resolve()
                        if not any(ref.is_relative_to(a) for a in allowed) or not ref.is_file():
                            raise ValueError('Invalid reference for this owner.')
                        values['reference'] = str(ref)
                    settings = data.setdefault('settings', {})
                    per_song = settings.setdefault('per_song', {})
                    changed = {song_id for song_id in ids
                               if per_song.get(str(song_id)) != values}
                    if changed:
                        for song_id in sorted(changed):
                            per_song[str(song_id)] = values
                        # Invalidate only changed results, preserve all media.
                        data['results'] = [r for r in data.get('results', [])
                                           if r['id'] not in changed]
                        save(work / 'session.json', data)
                    return jsonify(public(data))
                if data['status'] in BUSY:
                    return error('Wait for this session to finish or cancel it.', 409)
                body = request.get_json(silent=True) or {}
                if action == 'suggest':
                    # Proposal only: never modify a song, mix, window, result,
                    # or original file. A human can apply the draft via /songs.
                    if data['status'] not in {'review', 'ready', 'done'}:
                        return error('Finish the current analysis first.', 409)
                    selected = validate_songs(body.get('songs', data.get('songs')), data['duration'])
                    if not any(song['end']-song['start'] > 600 for song in selected):
                        return jsonify(songs=selected, transitions=[], needs_review=False)
                    import numpy as np
                    from types import SimpleNamespace
                    cache_dir = work / 'cache'
                    caches = sorted(cache_dir.glob('jam_detection_envelopes_*.npz'))
                    if not caches or len(caches) > 4:
                        return error('The original instrument analysis is unavailable. Reanalyze the session.', 409)
                    cache = caches[-1]
                    if cache.is_symlink() or cache.stat().st_size > 64 * 1024 * 1024:
                        return error('Untrusted or oversized instrument cache.', 409)
                    try:
                        with np.load(cache, allow_pickle=False) as archive:
                            names = archive['names']
                            if not 2 <= len(names) <= 64:
                                raise ValueError('Instrument analysis has no usable tracks.')
                            stems, timelines = [], {}
                            from track_types import TYPES, for_files, validate
                            user_types = for_files(validate(data.get('track_types')),
                                                   [str(name) for name in names])
                            for i, name in enumerate(names):
                                safe_name = str(name)
                                file_name = Path(safe_name).name
                                if not file_name or len(file_name) > 255:
                                    raise ValueError('Invalid instrument cache name.')
                                values = archive[f'env_{i}']
                                if values.ndim != 1 or len(values) > 24 * 3600 * 5:
                                    raise ValueError('Invalid instrument envelopes.')
                                identified = user_types.get(file_name, {})
                                role = TYPES[identified['type']][1] if identified else 'other'
                                stems.append(SimpleNamespace(path=Path(file_name), role=role))
                                timelines[file_name] = values
                            refined, evidence = instrument_transition_candidates(
                                selected, stems, timelines, data['duration'], 1., renumber=False)
                    except (OSError, KeyError, ValueError, TypeError) as exc:
                        return error('Could not read the instrument analysis. '+str(exc)[:80], 409)
                    return jsonify(songs=validate_songs(refined, data['duration']),
                                   transitions=evidence, needs_review=bool(evidence),
                                   source='instrument-transition-draft')
                if action == 'include':  # the person brings back a track detection found empty
                    if body.get('file') not in (data.get('empty_tracks') or []):
                        raise ValueError('This track is already used.')
                    data['empty_tracks'] = [f for f in data['empty_tracks'] if f != body['file']]
                    shutil.rmtree(work / 'songs', ignore_errors=True)
                    shutil.rmtree(work / 'preview', ignore_errors=True)
                    data.pop('preview_tracks', None)
                    save(work / 'session.json', data)
                    return jsonify(public(data))
                if action in ('prepare', 'render', 'songs') and body.get('songs') is not None:
                    songs = validate_songs(body.get('songs'), data['duration'])
                    key = lambda items: [(s.get('id'), s.get('start'), s.get('end'), s.get('selected', True)) for s in items]
                    if [(s['start'], s['end']) for s in songs] != [(s['start'], s['end']) for s in data.get('songs', [])]:
                        data['previous_ai_review'] = data.get('ai_review')
                        data['ai_review'] = {'status': 'manual_revision'}
                    if key(songs) != key(data.get('songs', [])):
                        # Changed boundaries invalidate extracted PCM and mixes. Received original
                        # ranges stay: each one belongs to the exact window it was cut for.
                        shutil.rmtree(work / 'songs', ignore_errors=True)
                    data['songs'] = songs
                elif action in ('prepare', 'songs'):
                    raise ValueError('Send the songs.')
                if action == 'songs':  # boundaries saved; nothing to run
                    save(work / 'session.json', data)
                    return jsonify(public(data))
                if action == 'prepare':
                    # Interactive Mixer preparation must never wait minutes
                    # behind a speculative full-song audition.
                    if not stop_audition():
                        return error('Stopping the listening preview. Retry opening the Mixer.',409)
                    data['preview_song'] = body.get('song') if isinstance(body.get('song'), int) else None
                    data['preview_at'] = None
                    if body.get('preview_at') is not None:
                        preview_at=body['preview_at']
                        song=next((s for s in data['songs'] if s['id']==data['preview_song']),None)
                        if (isinstance(preview_at,bool) or not isinstance(preview_at,(int,float))
                                or not math.isfinite(preview_at) or song is None
                                or not song['start']<=preview_at<song['end']):
                            raise ValueError('Choose a time inside the selected song.')
                        data['preview_at']=float(preview_at)
                    key=preview_identity(data)
                    if (key and data.get('preview_key')==key and data.get('preview_tracks')
                            and all(Path(p).is_file() for p in data['preview_tracks'])):
                        data['status']='ready'
                        save(work / 'session.json', data)
                        return jsonify(public(data))
                    data['preview_key']=key
                    shutil.rmtree(work / 'preview', ignore_errors=True)
                    data.pop('preview_tracks', None)
                    # Preparing a different Mixer excerpt is non-destructive.
                    # An earlier master must not disappear from the result
                    # index merely because the user wants another section.
                    data['status'] = 'preparing'
                elif action == 'render':
                    if not stop_audition():
                        return error('Stopping the listening preview. Retry export.',409)
                    if not data.get('songs') or not data.get('tracks'):
                        return error('Review the song boundaries first.', 409)
                    # The long-song confirmation is intentional, not a max
                    # duration: legitimate jams and medleys remain possible.
                    long_selected = [song for song in data['songs']
                                     if song.get('selected', True) and
                                     song['end'] - song['start'] >= 8 * 60]
                    if long_selected and body.get('long_songs_reviewed') is not True:
                        return error('Review long song boundaries before export. '
                                     'Split merged songs, or explicitly confirm this long selection.', 409)
                    names = {t['file'] for t in data['tracks']}
                    settings = mix_settings(body, names)
                    per_song = body.get('per_song') or {}
                    ids = {str(s['id']) for s in data['songs']}
                    if not isinstance(per_song, dict) or set(per_song) - ids:
                        raise ValueError('Unknown song mix.')
                    reviewed={key: mix_settings(value, names) for key,value in per_song.items() if isinstance(value,dict)}
                    # A reference validated at Save-mix time belongs to this
                    # exact Owner. Its private path must not be sent back to
                    # the browser after a refresh; preserve it server-side.
                    preserved=(data.get('settings') or {}).get('per_song') or {}
                    for key,config in reviewed.items():
                        reference=(preserved.get(key) or {}).get('reference')
                        if reference and not config.get('reference'):
                            ref=Path(str(reference)).resolve()
                            if any(ref.is_relative_to(a) for a in allowed) and ref.is_file():
                                config['reference']=str(ref)
                    settings['per_song']=reviewed
                    if body.get('reference'):
                        reference = Path(str(body['reference'])).resolve()
                        if not any(reference.is_relative_to(a) for a in allowed) or not reference.is_file():
                            raise ValueError('Choose a reference from this session.')
                        settings['reference'] = str(reference)
                    data['settings'] = {} if data.get('cut_only') else settings
                    data['status'] = 'rendering'
                else:
                    return error('Unknown session action.', 404)
                (work / 'cancel').unlink(missing_ok=True)
                data.pop('error', None)
                data['progress'] = {'current_stage': data['status'], 'progress': 0}
                data['started_at'] = time.time()
                save(work / 'session.json', data)
                try:
                    launch(work, action)
                except Exception:
                    data.update(status='failed', error='Could not start the session worker. Please retry.')
                    save(work / 'session.json', data)
                    raise
                return jsonify(public(data)), 202
        except ValueError as exc:
            return error(exc)

    def preview_worker_alive(pid):
        """A dead subprocess can stay as a zombie until its parent reaps it.

        os.kill(pid, 0) succeeds for zombies, which previously made the song
        player spin forever. /proc is available in the isolated Linux worker.
        """
        if not isinstance(pid, int) or pid <= 1:
            return False
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        try:
            status = Path(f'/proc/{pid}/stat').read_text()
            state = status.rsplit(')', 1)[1].strip().split()[0]
            if state in {'Z', 'X', 'x'}:
                return False
        except (OSError, IndexError):
            pass
        return True

    def current_song_mix(work, song_id):
        from mixer_adapter.session import render_signature
        data=read(work)
        song=next((s for s in data.get('songs', []) if s['id']==song_id),None)
        if song is None:
            raise ValueError('Unknown reviewed song.')
        if str(song_id) not in ((data.get('settings') or {}).get('per_song') or {}):
            raise ValueError('Save the song mix first.')
        signature=render_signature(data,song)
        from mixer_adapter.session import audition_folder
        folder_mix=audition_folder(work,song_id,signature)
        record=folder_mix/'status.json'
        status={}
        if record.is_file() and not record.is_symlink():
            try:
                status=json.loads(record.read_text())
            except (OSError,ValueError):
                status={}
        if status.get('signature')!=signature:
            status={}
        if status.get('status')=='rendering' and time.time()-float(status.get('started_at',0))>2:
            if not preview_worker_alive(status.get('pid')):
                status={'status':'failed',
                        'error':'The saved mix process stopped. Press Play to retry.'}
        # A valid final master from the exact same source settings is
        # authoritative and can be played directly, without a second encode.
        final=next((r for r in data.get('results', [])
                    if r['id']==song_id and r.get('signature')==signature
                    and r.get('start')==song['start'] and r.get('end')==song['end']),None)
        if final:
            path=Path(final['path']).resolve()
            if path.is_file() and path.is_relative_to(work.resolve()):
                return dict(status='ready',source='final',song=song_id,signature=signature),path
        path=folder_mix / 'preview-mix.mp3'
        if (status.get('status')=='ready' and status.get('path')==str(path)
                and path.is_file() and not path.is_symlink()
                and path.stat().st_size > 4096):
            return dict(status='ready',source='session-preview',song=song_id,
                        elapsed_seconds=status.get('elapsed_seconds'),signature=signature),path
        # A receipt without its actual media is not playable. Exact R2
        # recovery runs before this handler; if no media exists, retry DSP.
        if status.get('status')=='ready':status={'status':'not-started'}
        return dict(status=status.get('status','not-started'),song=song_id,
                    error=status.get('error')),None

    def audition_media_revision(signature,path):
        # Opaque identity of the exact server-owned result revision. No
        # private paths or source metadata leave the worker.
        stamp=path.stat()
        return hashlib.sha256(f'{signature}:{path.name}:{stamp.st_size}:{stamp.st_mtime_ns}'.encode()).hexdigest()

    @app.route('/montara/session/<job_id>/mix-preview',methods=['GET','POST'])
    def session_mix_preview(job_id):
        nonlocal audition_active
        try:
            work=folder(job_id)
            body=(request.get_json(silent=True) or {}) if request.method=='POST' else {}
            if not isinstance(body,dict) or set(body)-{'song','background'} or type(body.get('background',False)) is not bool:
                raise ValueError('Invalid listening preview request.')
            song_id=body.get('song') if request.method=='POST' else request.args.get('song',type=int)
            if isinstance(song_id,bool) or not isinstance(song_id,int):
                raise ValueError('Choose a saved song to preview.')
            if request.method=='GET':
                result,path=current_song_mix(work,song_id)
                if result['status']=='ready' and path is not None:
                    # This waveform describes the actual heard MP3, not the
                    # original multi-track detection envelope. Cache only the
                    # exact signature/size/mtime and don't block playback on
                    # a failed optional drawing.
                    result['media_revision']=audition_media_revision(result['signature'],path)
                    from mixer_adapter.session import saved_mix_waveform
                    wave=saved_mix_waveform(work,song_id,result['signature'],path)
                    if wave is not None:result['waveform']=wave
                return jsonify(result)
            with (work / 'request.lock').open('a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                data=read(work)
                if data.get('status') in BUSY:
                    return error('Finish the running session job before auditioning.',409)
                result,_=current_song_mix(work,song_id)
                if result['status']=='ready':
                    return jsonify(result)
                from mixer_adapter.session import render_signature,audition_folder
                song=next(s for s in data['songs'] if s['id']==song_id)
                signature=render_signature(data,song)
                destination=audition_folder(work,song_id,signature)
                destination.mkdir(parents=True,exist_ok=True)
                record=destination/'status.json'
                background=body.get('background',False)
                with audition_guard:
                    current=active_audition()
                    if current is not None:
                        if (current['work'],current['song'],current['signature'])==(work,song_id,signature):
                            if not background:current['background']=False
                            return jsonify(status='rendering',song=song_id),202
                        if background or not current['background'] or not stop_audition(background_only=True):
                            return jsonify(status='busy',song=song_id),202
                    previous=json.loads(record.read_text()) if record.is_file() else {}
                    if previous.get('status')=='rendering' and previous.get('signature')==signature:
                        if preview_worker_alive(previous.get('pid')):
                            return jsonify(result),202
                    with (work/'mix-preview-worker.log').open('ab') as log:
                        process=subprocess.Popen([sys.executable,'-P','-m','mixer_adapter.session',
                                                 str(work),'preview-mix-song',str(song_id),signature],
                                                 cwd=ROOT,stdout=log,stderr=log,start_new_session=True)
                    audition_active=dict(work=work,song=song_id,signature=signature,process=process,background=background)
                    save(record,dict(status='rendering',song=song_id,
                                     signature=signature,pid=process.pid,started_at=time.time()))
                    return jsonify(status='rendering',song=song_id),202
        except ValueError as exc:
            return error(exc,409)

    @app.get('/montara/session/<job_id>/mix-preview/result/<int:song_id>')
    def session_mix_preview_result(job_id,song_id):
        try:
            work=folder(job_id)
            status,path=current_song_mix(work,song_id)
            if status['status']!='ready' or path is None:
                return error('The personalized audio is still preparing.',409)
            response=send_file(path,mimetype='audio/mpeg',conditional=True,max_age=0)
            response.headers['X-Montara-Mix-Media']=audition_media_revision(status['signature'],path)
            return response
        except ValueError as exc:
            return error(exc,404)

    @app.get('/montara/session/<job_id>/waveform')
    def session_wave_route(job_id):
        try:
            work = folder(job_id)
            data = read(work)
            if data['status'] in BUSY or not data.get('tracks'):
                return error('Not ready yet.', 409)
            if not (work / 'waveform.json').is_file() and extras_running(work):
                return jsonify(pending=True), 202  # being drawn in the background; the page asks again
            return jsonify(session_waveform(work))
        except ValueError as exc:
            return error(exc, 404)

    @app.get('/montara/session/<job_id>/listen')
    def session_listen_route(job_id):
        try:
            work = folder(job_id)
            if not read(work).get('tracks'):
                return error('Not ready yet.', 409)
            if 'start' not in request.args:  # the whole session, seekable (HTTP ranges)
                if not (work / 'listen-all.webm').is_file():
                    if extras_running(work):
                        return error('The listening copy is being prepared. Try again in a minute.', 409)
                    if read(work)['status'] in BUSY:
                        return error('Not ready yet.', 409)
                return send_file(session_listen(work), mimetype='audio/webm', conditional=True, max_age=3600)
            start, end = float(request.args.get('start', 'nan')), float(request.args.get('end', 'nan'))
            if not (math.isfinite(start) and math.isfinite(end)):
                raise ValueError('Invalid range.')
            return send_file(listen_range(work, start, end), mimetype='audio/ogg', conditional=True)
        except (ValueError, subprocess.CalledProcessError) as exc:
            return error(exc if isinstance(exc, ValueError) else 'Could not prepare this range.')

    @app.get('/montara/session/<job_id>/originals')
    def session_originals(job_id):
        """Song ranges of the originals the export still needs (only when the tracks are previews)."""
        try:
            work = folder(job_id)
            song = request.args.get('song', type=int)
            data = read(work)
            if request.args.get('start') is not None:  # a window the page has not saved yet (Confirm)
                target = window_song(data, [request.args.get('start', type=float), request.args.get('end', type=float)], song,
                                     request.args.get('name', ''))
                return jsonify(originals=song_windows(data, target, received_originals(work)))
            return jsonify(originals=original_windows(data, work, song))
        except ValueError as exc:
            return error(exc, 404)

    def mixer_commit():
        """The mixer the server renders with; the companion mixes locally only with the same one."""
        return deployed_mixer_revision(ROOT)

    @app.get('/montara/session/<job_id>/local-plan')
    def session_local_plan(job_id):
        """One song window, as the companion mixes it on the person's computer (same cuts, same mixer)."""
        try:
            work = folder(job_id)
            data = read(work)
            song = window_song(data, [request.args.get('start', type=float), request.args.get('end', type=float)],
                               request.args.get('song', type=int), request.args.get('name', ''))
            if data.get('cut_only'):
                return error('This session only cuts the original audio; no Mixer is needed.', 409)
            plan = local_plan(data, song)
            if plan is None:
                return error('These tracks were uploaded whole: this song is mixed on the server.', 409)
            revision = mixer_commit()
            if (ROOT / 'montara-jm-bundle.json').exists():
                adapter = mixer_adapter_revision(ROOT)
                if not revision or not adapter:
                    return error('Local Mixer identity unavailable.', 409)
                return jsonify({**plan, 'mixer': revision, 'adapter': adapter,
                                'base_gains': effective_local_mix(data, song).get('base_gains') or {},
                                'pans': effective_local_mix(data, song).get('pans') or {}})
            return jsonify({**plan, 'mixer': revision})
        except ValueError as exc:
            return error(exc)

    @app.post('/montara/session/<job_id>/local-result')
    def session_local_result(job_id):
        """The MP3 of a song the companion mixed: kept for that window; the export then skips it."""
        try:
            work = folder(job_id)
            data = read(work)
            if data.get('cut_only'):
                return error('This session only cuts the original audio; no mixed result is accepted.', 409)
            body = request.get_json(silent=True) or {}
            song = window_song(data, body.get('window'), body.get('song'))
            # The accepted window must belong to a saved song; take its chosen name
            # from the session, not from the anonymous window used during Confirm.
            saved_song = next((s for s in data.get('songs', []) if s['id'] == song['id']
                               and abs(s['start'] - song['start']) < .001 and abs(s['end'] - song['end']) < .001), None)
            if not saved_song:
                raise ValueError('Save these song boundaries before exporting.')
            song['name'] = saved_song['name']
            local_mix = mix_settings(body.get('mix') or {}, {t['file'] for t in data.get('tracks') or []})
            revision = mixer_commit()
            if not revision or body.get('mixer') != revision:
                return error('Local Mixer revision does not match this release.', 409)
            adapter = mixer_adapter_revision(ROOT) if (ROOT / 'montara-jm-bundle.json').exists() else None
            if adapter is not None and (not adapter or body.get('adapter') != adapter):
                return error('Local Mixer adapter does not match this release.', 409)
            uploads = (Path(data_root).resolve() / 'Uploads').resolve()
            upload_id = str(body.get('upload_id') or '')
            if not re.fullmatch('[a-f0-9]{32}', upload_id):
                raise ValueError('Unknown upload.')
            record = json.loads((uploads / upload_id / 'upload.json').read_text()) if (uploads / upload_id / 'upload.json').is_file() else {}
            if not record.get('complete'):
                raise ValueError('Finish this upload first.')
            source = (uploads / upload_id / record.get('restored', record['name'])).resolve()
            if not source.is_relative_to(uploads) or not source.is_file() or source.suffix.lower() != '.mp3':
                raise ValueError('Send the song as MP3.')
            # The saved mix and sources may change while Companion renders.
            # Never mark a stale local MP3 as the current signed result.
            with (work / 'request.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                latest = read(work)
                current = next((x for x in latest['songs'] if x['id']==song['id']), None)
                if not current or render_signature(latest,current)!=render_signature(data,saved_song):
                    return error('Song or saved mix changed while mixing locally.', 409)
                expected = effective_local_mix(latest,current)
                if expected.get('reference') or ((expected.get('base_gains') or expected.get('pans')) and not adapter):
                    return error('These saved controls require the server Mixer.', 409)
                signature = local_mix_signature(latest,local_mix)
                if signature != local_mix_signature(latest,expected):
                    return error('Local result does not match the saved mix.', 409)
                key = window_key([song['start'], song['end']])
                target = work / 'exports' / f'local-{key}.mp3'
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), target)
                from mixer_adapter.single_song import clean_song_export
                clean_song_export(target)
                (work / 'local_results').mkdir(exist_ok=True)
                save(work / 'local_results' / f'{key}.json', dict(window=[song['start'], song['end']], path=str(target),
                    mixer=revision, adapter=adapter, seconds=body.get('seconds'), mix_signature=signature))
                latest['results'] = [r for r in latest.get('results', []) if r['id'] != song['id']]
                latest['results'].append(dict(id=song['id'], name=song['name'], start=song['start'], end=song['end'],
                                              path=str(target), local=True,signature=render_signature(latest,current)))
                save(work / 'session.json', latest)
            shutil.rmtree(uploads / upload_id, ignore_errors=True)
            return jsonify(ok=True, window=[song['start'], song['end']])
        except ValueError as exc:
            return error(exc)

    @app.post('/montara/session/<job_id>/originals')
    def session_original_received(job_id):
        try:
            work = folder(job_id)
            body = request.get_json(silent=True) or {}
            uploads = (Path(data_root).resolve() / 'Uploads').resolve()
            upload_id = str(body.get('upload_id') or '')
            if not re.fullmatch('[a-f0-9]{32}', upload_id):
                raise ValueError('Unknown upload.')
            record = json.loads((uploads / upload_id / 'upload.json').read_text()) if (uploads / upload_id / 'upload.json').is_file() else {}
            if not record.get('complete'):
                raise ValueError('Finish this upload first.')
            path = (uploads / upload_id / record.get('restored', record['name'])).resolve()
            if not path.is_relative_to(uploads) or not path.is_file() or path.suffix.lower() != '.wav':
                raise ValueError('Send the original as lossless audio.')
            # Accepted while an export runs: ranges are separate files, not session.json.
            data = read(work)
            # The range belongs to the window it was cut for, not to a song number: songs may
            # have been split, removed or renumbered since it was queued.
            if body.get('window') is not None:
                needed = song_windows(data, window_song(data, body['window'], body.get('song')))
            else:
                needed = original_windows(data, work, body.get('song'))
            window = next((w for w in needed if w['file'] == body.get('file')), None)
            if not window:
                raise ValueError('This song range is not needed.')
            # Server-side window (never the browser's numbers) decides where the range starts.
            register_original(work, window, path)
            received = received_originals(work)
            return jsonify(originals=[dict(w, received=bool(received.get(original_key(w['file'], w['window'])))) for w in needed])
        except ValueError as exc:
            return error(exc)

    @app.get('/montara/session/<job_id>/results.zip')
    def session_results_zip(job_id):
        """Every exported song in one download (MP3s are already compressed: stored, not deflated)."""
        import zipfile
        try:
            work = folder(job_id)
            data = read(work)
            results = [r for r in data.get('results', []) if Path(r['path']).resolve().is_relative_to(work.resolve()) and Path(r['path']).is_file()]
            if not results:
                return error('No exported songs yet.', 404)
            target = work / 'exports' / 'songs.zip'
            pending = target.with_suffix('.part')
            used = set()
            with zipfile.ZipFile(pending, 'w', zipfile.ZIP_STORED) as archive:
                for index, result in enumerate(results, 1):
                    title = re.sub(r'[^\w .-]', '_', result['name']).strip() or 'Song'  # no backslash inside f-strings (Python 3.11)
                    name = f'{index:02d} - {title}.mp3'
                    while name in used:
                        name = name[:-4] + ' (2).mp3'
                    used.add(name)
                    from mixer_adapter.single_song import clean_song_export
                    clean_song_export(Path(result['path']))
                    archive.write(result['path'], name)
            pending.replace(target)
            return send_file(target, mimetype='application/zip', as_attachment=True, download_name='Montara session.zip')
        except ValueError as exc:
            return error(exc, 404)

    @app.get('/montara/session/<job_id>/result/<int:song_id>')
    def session_result(job_id, song_id):
        try:
            work = folder(job_id)
            data = read(work)
            result = next((r for r in data.get('results', []) if r['id'] == song_id), None)
            if result:
                from mixer_adapter.session import render_signature
                song = next((s for s in data.get('songs', []) if s['id'] == song_id), None)
                if song and result.get('signature') != render_signature(data,song):
                    result=None
            if not result:
                return error('This song has not been exported with its current mix yet.', 404)
            path = Path(result['path']).resolve()
            if not path.is_relative_to(work.resolve()) or not path.is_file():
                return error('This export is unavailable.', 404)
            from mixer_adapter.single_song import clean_song_export
            clean_song_export(path)  # Includes exports made before the metadata policy changed.
            return send_file(path, mimetype='audio/mpeg', as_attachment=request.args.get('download') == '1',
                             download_name=re.sub(r'[^\w .-]', '_', result['name']) + '.mp3')
        except ValueError as exc:
            return error(exc, 404)
