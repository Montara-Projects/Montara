"""Session boundaries, isolation and real bounded audio extraction."""
import json
import math
import os
import sys
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import full_session
from mixer_adapter.session import prepare_tracks, read, save, validate_songs


@pytest.mark.parametrize('songs', [[], [{'start': 0, 'end': math.nan}], [{'start': True, 'end': 3}],
    [{'start': -1, 'end': 3}], [{'start': 0, 'end': 11}],
    [{'start': 0, 'end': 5}, {'start': 4, 'end': 8}], [{'start': 0, 'end': 5, 'selected': False}]])
def test_reject_invalid_song_windows(songs):
    with pytest.raises(ValueError):
        validate_songs(songs, 10)


def test_extract_window_aligns_offsets_and_pads_missing_audio(tmp_path):
    source = tmp_path / 'keys.wav'
    sf.write(source, np.ones(8000 * 4) * .1, 8000, subtype='FLOAT')
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'tracks': [dict(file='keys.wav', path=str(source), samplerate=8000,
                                               channels=1, offset=2, duration=4)]})
    folder = prepare_tracks(work, {'id': 1, 'start': 1, 'end': 8})
    audio, sr = sf.read(folder / 'keys.wav')
    assert sr == 8000 and len(audio) == 7 * 8000
    np.testing.assert_allclose(audio[:8000], 0, atol=1e-6)
    np.testing.assert_allclose(audio[8000:40000], .1, atol=1e-6)
    np.testing.assert_allclose(audio[40000:], 0, atol=1e-6)


def test_browser_preview_is_limited_to_one_minute(tmp_path):
    source = tmp_path / 'bass.wav'
    sf.write(source, np.zeros(8000 * 65), 8000)
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'tracks': [dict(file='bass.wav', path=str(source), samplerate=8000,
                                               channels=1, offset=0, duration=65)]})
    folder = prepare_tracks(work, {'id': 1, 'start': 0, 'end': 65}, preview=True)
    assert sf.info(folder / 'bass.wav').duration == 60
    assert not (work / 'songs').exists()


def client(tmp_path):
    app = Flask(__name__)
    full_session.register_full_session(app, tmp_path / 'data', tmp_path / 'fixtures')
    return app.test_client()


def test_reject_foreign_sources_and_duplicate_track_names(tmp_path, monkeypatch):
    outside = tmp_path / 'private.wav'; outside.write_bytes(b'private')
    c = client(tmp_path)
    assert c.post('/montara/session', json={'tracks': [str(outside)]}).status_code == 400
    root = tmp_path / 'data'; root.mkdir()
    source = root / 'track.wav'; source.write_bytes(b'audio')
    assert c.post('/montara/session', json={'tracks': [str(source), str(source)]}).status_code == 400


def test_review_persists_and_busy_jobs_cannot_be_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr(full_session, 'launch', lambda *_: None)
    source = tmp_path / 'data' / 'keys.wav'; source.parent.mkdir(); source.write_bytes(b'audio')
    c = client(tmp_path)
    result = c.post('/montara/session', json={'tracks': [str(source)]})
    assert result.status_code == 202
    job = result.json['id']; work = source.parent / 'Sessions' / job
    assert (work / 'tracks' / source.name).is_symlink()
    assert c.post(f'/montara/session/{job}/prepare', json={'songs': []}).status_code == 409
    data = read(work); data.update(status='review', duration=20, songs=[dict(start=0,end=20)],ai_review={'status':'reviewed'})
    save(work / 'session.json', data)
    songs = [{'name': 'First', 'start': 0, 'end': 8}, {'name': 'Second', 'start': 12, 'end': 20}]
    assert c.post(f'/montara/session/{job}/prepare', json={'songs': songs}).status_code == 202
    assert read(work)['ai_review']['status'] == 'manual_revision'
    assert read(work)['previous_ai_review']['status'] == 'reviewed'
    # A new app instance recovers the same manifest, rather than an in-memory job dict.
    assert client(tmp_path).get(f'/montara/session/{job}').json['songs'][1]['start'] == 12
    assert c.post(f'/montara/session/{job}/cancel', json={}).status_code == 202
    assert (work / 'cancel').exists()
    data = read(work); data.update(status='rendering', started_at=0)
    save(work / 'session.json', data)
    assert c.get(f'/montara/session/{job}').json['status'] == 'failed'


def test_no_space_does_not_modify_original(tmp_path, monkeypatch):
    source = tmp_path / 'keys.wav'; source.write_bytes(b'original')
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'tracks': [dict(file='keys.wav', path=str(source), samplerate=48000,
                                               channels=2, offset=0, duration=3600)]})
    from types import SimpleNamespace
    monkeypatch.setattr('mixer_adapter.session.shutil.disk_usage', lambda _: SimpleNamespace(free=1))
    with pytest.raises(ValueError, match='working space'):
        prepare_tracks(work, dict(id=1, start=0, end=3600))
    assert source.read_bytes() == b'original'


def test_queued_worker_can_be_cancelled_without_starting_analysis(tmp_path):
    import fcntl
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', dict(id='test', status='detecting'))
    with (tmp_path / 'compute.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        process = subprocess.Popen([sys.executable, '-m', 'mixer_adapter.session', str(work), 'detect'],
                                   cwd=Path(__file__).resolve().parents[1], start_new_session=True,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            (work / 'cancel').touch()
            assert process.wait(timeout=10) == 1
            assert read(work)['status'] == 'cancelled'
            assert not (work / 'vendor-state').exists()
        finally:
            if process.poll() is None:
                process.terminate(); process.wait(timeout=5)


def test_preview_session_exports_from_received_original_ranges_only(tmp_path):
    from mixer_adapter.session import original_windows
    rate = 8000
    original = np.linspace(-.5, .5, rate * 20).astype('float32')       # the person's real track
    preview = tmp_path / 'keys.wav'; sf.write(preview, np.zeros(rate * 20), rate, subtype='FLOAT')  # stands in for the decoded preview
    work = tmp_path / 'job'; work.mkdir()
    song = dict(id=1, name='Song 01', start=6.0, end=10.0, selected=True)
    data = {'tracks': [dict(file='keys.wav', path=str(preview), samplerate=rate, channels=1, offset=2, duration=20)],
            'songs': [song, dict(id=2, name='Song 02', start=12.0, end=14.0, selected=False)],
            'previews': {'keys.wav': {'name': 'keys.wav', 'size': 1, 'fingerprint': 'a' * 64}}}
    save(work / 'session.json', data)
    [window] = original_windows(data, work)                             # unselected song needs nothing
    assert (window['song'], window['start'], window['duration'], window['received']) == (1, 3.5, 5.0, False)
    with pytest.raises(ValueError):                                     # never export the preview
        prepare_tracks(work, song)
    start = int(window['start'] * rate)
    segment = tmp_path / 'segment.wav'; sf.write(segment, original[start:start + int(window['duration'] * rate)], rate, subtype='FLOAT')
    from mixer_adapter.session import register_original
    register_original(work, window, segment)
    assert original_windows(data, work)[0]['received']
    moved = {**data, 'songs': [dict(song, end=11.0), data['songs'][1]]}
    assert not original_windows(moved, work)[0]['received']            # a range belongs to its exact window
    audio, _ = sf.read(prepare_tracks(work, song) / 'keys.wav', dtype='float32')
    np.testing.assert_allclose(audio, original[4 * rate:8 * rate], atol=1e-6)   # song 6–10 s = file 4–8 s (offset 2)
    audio, _ = sf.read(prepare_tracks(work, song, preview=True) / 'keys.wav', dtype='float32')
    np.testing.assert_allclose(audio, 0, atol=1e-6)                     # the browser preview stays on the preview


def test_waveform_and_listen_cover_offsets(tmp_path):
    from mixer_adapter.session import listen_range, session_waveform
    rate = 8000
    loud = tmp_path / 'drums.wav'; sf.write(loud, np.r_[np.zeros(rate * 2), np.ones(rate * 2) * .5], rate, subtype='FLOAT')
    late = tmp_path / 'sax.wav'; sf.write(late, np.ones(rate * 2) * .2, rate, subtype='FLOAT')
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'duration': 6.0, 'tracks': [
        dict(file='drums.wav', path=str(loud), samplerate=rate, channels=1, offset=0, duration=4),
        dict(file='sax.wav', path=str(late), samplerate=rate, channels=1, offset=4, duration=2)]})
    wave = session_waveform(work)
    assert wave['step'] == .25 and len(wave['peaks']) == 24
    assert max(wave['peaks'][:7]) == 0 and min(wave['peaks'][9:16]) > 200 and 0 < min(wave['peaks'][17:]) < 200  # silence, drums, quieter sax
    clip = listen_range(work, 3.0, 5.5)
    assert clip.is_file() and listen_range(work, 3.0, 5.5) == clip
    duration = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', str(clip)],
                                    capture_output=True, text=True).stdout)
    assert abs(duration - 2.5) < .1
    with pytest.raises(ValueError):
        listen_range(work, 1, 1.2)


def test_whole_session_listening_copy_is_seekable_webm(tmp_path):
    from mixer_adapter.session import session_listen
    rate = 8000
    a = tmp_path / 'a.wav'; sf.write(a, np.ones(rate * 3) * .3, rate, subtype='FLOAT')
    b = tmp_path / 'b.wav'; sf.write(b, np.ones(rate * 2) * .3, rate, subtype='FLOAT')
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'duration': 5.0, 'tracks': [
        dict(file='a.wav', path=str(a), samplerate=rate, channels=1, offset=0, duration=3),
        dict(file='b.wav', path=str(b), samplerate=rate, channels=1, offset=3, duration=2)]})
    copy = session_listen(work)
    assert copy.suffix == '.webm' and session_listen(work) == copy
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(copy)]))
    assert info['streams'][0]['codec_name'] == 'opus' and abs(float(info['format']['duration']) - 5) < .2


def test_listening_copy_places_each_track_at_its_offset(tmp_path):
    from mixer_adapter.session import listen_percent, session_listen
    rate = 8000
    tone = np.sin(np.arange(rate) * 2 * np.pi * 440 / rate) * .3
    a = tmp_path / 'a.wav'; sf.write(a, tone, rate, subtype='FLOAT')
    b = tmp_path / 'b.wav'; sf.write(b, tone, rate, subtype='FLOAT')
    work = tmp_path / 'job'; work.mkdir()
    # The second track starts more than one mixing block after the first has ended.
    save(work / 'session.json', {'duration': 13.0, 'tracks': [
        dict(file='a.wav', path=str(a), samplerate=rate, channels=1, offset=0, duration=1),
        dict(file='b.wav', path=str(b), samplerate=rate, channels=1, offset=12, duration=1)]})
    assert listen_percent(work) == 0
    copy = session_listen(work)
    assert listen_percent(work) == 100
    assert sorted(p.name for p in work.iterdir()) == ['listen-all.webm', 'session.json']
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(copy), '-f', 'f32le', '-ac', '1', '-ar', '8000', '-'], capture_output=True, check=True).stdout
    sound = np.frombuffer(raw, 'float32')
    level = lambda start, end: float(np.sqrt(np.mean(sound[int(start * 8000):int(end * 8000)] ** 2)))
    assert abs(len(sound) / 8000 - 13) < .2
    assert level(.2, .8) > .01 and level(12.2, 12.8) > .01 and level(4, 10) < .001


def test_listening_copy_failure_leaves_no_copy(tmp_path):
    from mixer_adapter.session import session_listen
    work = tmp_path / 'job'; work.mkdir()
    save(work / 'session.json', {'duration': 2.0, 'tracks': [
        dict(file='a.wav', path=str(tmp_path / 'missing.wav'), samplerate=8000, channels=1, offset=0, duration=2)]})
    with pytest.raises(subprocess.CalledProcessError):
        session_listen(work)
    assert sorted(p.name for p in work.iterdir()) == ['session.json']


def test_montara_start_does_not_open_a_second_connection(tmp_path):
    stubs = tmp_path / 'stubs'; stubs.mkdir()
    calls = tmp_path / 'calls'
    for name, code in {'gcloud': 'echo RUNNING', 'lsof': 'exit 0', 'open': 'exit 0'}.items():
        (stubs / name).write_text(f'#!/bin/bash\necho "{name} $*" >> "{calls}"\n{code}\n'); (stubs / name).chmod(0o755)
    home = tmp_path / 'home'; home.mkdir()
    env = {**os.environ, 'HOME': str(home), 'PATH': f"{stubs}:{os.environ['PATH']}", 'SHELL': '/bin/bash'}
    subprocess.run(['bash', str(Path(__file__).resolve().parents[1] / 'deploy' / 'vm' / 'mac-tools.sh')], env=env, check=True, capture_output=True)
    done = subprocess.run([str(home / '.montara-tools' / 'bin' / 'montara-start')], env=env, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0 and 'already connected' in done.stdout
    assert 'compute ssh' not in calls.read_text()


def test_original_ranges_are_accepted_while_an_export_runs(tmp_path):
    c = client(tmp_path)
    data_root = tmp_path / 'data'
    work = data_root / 'Sessions' / 'abcdefabcdef'; work.mkdir(parents=True)
    rate = 8000
    preview = tmp_path / 'keys.wav'; sf.write(preview, np.zeros(rate * 20), rate, subtype='FLOAT')
    song = dict(id=1, name='Song 01', start=6.0, end=10.0, selected=True)
    save(work / 'session.json', {'id': 'abcdefabcdef', 'status': 'rendering', 'started_at': time.time(), 'duration': 20.0, 'songs': [song],
                                 'tracks': [dict(file='keys.wav', path=str(preview), samplerate=rate, channels=1, offset=2, duration=20)],
                                 'previews': {'keys.wav': {'name': 'keys.wav', 'size': 1, 'fingerprint': 'a' * 64}}})
    upload = data_root / 'Uploads' / ('b' * 32); upload.mkdir(parents=True)
    sf.write(upload / 'keys.wav', np.ones(rate * 5) * .1, rate, subtype='FLOAT')
    (upload / 'upload.json').write_text(json.dumps({'name': 'keys.wav.flac', 'restored': 'keys.wav', 'complete': True}))
    windows = c.get('/montara/session/abcdefabcdef/originals?song=1').json['originals']
    assert len(windows) == 1 and not windows[0]['received']
    response = c.post('/montara/session/abcdefabcdef/originals', json={'song': 1, 'file': 'keys.wav', 'upload_id': 'b' * 32})
    assert response.status_code == 200 and response.json['originals'][0]['received']
    assert json.loads((work / 'session.json').read_text())['status'] == 'rendering'   # session.json untouched by the range


def test_waveform_from_detection_envelopes(tmp_path):
    from mixer_adapter.session import waveform_from_timelines
    env = np.r_[np.zeros(20), np.ones(20) * .5, np.ones(20) * .1]   # 0.1 s frames: silence, loud, quiet
    waveform_from_timelines(tmp_path, {'a.wav': env, 'b.wav': np.zeros(60)}, 6.0, 0.1)
    wave = json.loads((tmp_path / 'waveform.json').read_text())
    assert wave['step'] == .25 and len(wave['peaks']) == 24
    assert max(wave['peaks'][:7]) == 0 and min(wave['peaks'][9:15]) == 255 and 0 < max(wave['peaks'][17:]) < 100


def test_session_keeps_the_track_types(tmp_path, monkeypatch):
    monkeypatch.setattr(full_session, 'launch', lambda *_: None)
    source = tmp_path / 'data' / 'Robi.wav'; source.parent.mkdir(); source.write_bytes(b'audio')
    result = client(tmp_path).post('/montara/session', json={'tracks': [str(source)],
                                                         'track_types': {'Robi.wav': {'type': 'narration', 'chosen': True}, 'Other.wav': {'type': 'nope'}}})
    work = source.parent / 'Sessions' / result.json['id']
    assert read(work)['track_types'] == {'robi': {'type': 'narration', 'side': '', 'chosen': True}}


def test_a_range_belongs_to_its_window_not_to_a_song_number(tmp_path):
    """Confirm queues ranges by window; a later split renumbers songs and the upload still lands."""
    c = client(tmp_path)
    data_root = tmp_path / 'data'
    work = data_root / 'Sessions' / 'abcdefabcdef'; work.mkdir(parents=True)
    rate = 8000
    preview = tmp_path / 'keys.wav'; sf.write(preview, np.zeros(rate * 30), rate, subtype='FLOAT')
    songs = [dict(id=1, name='A', start=0.0, end=10.0, selected=True), dict(id=2, name='B', start=12.0, end=20.0, selected=True)]
    save(work / 'session.json', {'id': 'abcdefabcdef', 'status': 'review', 'duration': 30.0, 'songs': songs,
                                 'tracks': [dict(file='keys.wav', path=str(preview), samplerate=rate, channels=1, offset=0, duration=30)],
                                 'previews': {'keys.wav': {'name': 'keys.wav', 'size': 1, 'fingerprint': 'a' * 64}}})
    # The page confirms song 2 at 12-20 (unsaved edits are fine: no session write needed).
    windows = c.get('/montara/session/abcdefabcdef/originals?song=2&start=12&end=20').json['originals']
    assert windows[0]['window'] == [12.0, 20.0] and windows[0]['start'] == 11.5
    assert c.get('/montara/session/abcdefabcdef/originals?song=2&start=12&end=99').status_code >= 400
    # Song 1 is split meanwhile: 12-20 is now song 3.
    data = read(work); data['songs'] = [dict(id=1, name='A', start=0.0, end=5.0, selected=True), dict(id=2, name='A2', start=5.0, end=10.0, selected=True),
                                         dict(id=3, name='B', start=12.0, end=20.0, selected=True)]
    save(work / 'session.json', data)
    upload = data_root / 'Uploads' / ('c' * 32); upload.mkdir(parents=True)
    sf.write(upload / 'keys.wav', np.ones(rate * 9) * .1, rate, subtype='FLOAT')
    (upload / 'upload.json').write_text(json.dumps({'name': 'keys.wav.flac', 'restored': 'keys.wav', 'complete': True}))
    response = c.post('/montara/session/abcdefabcdef/originals', json={'song': 2, 'window': [12, 20], 'file': 'keys.wav', 'upload_id': 'c' * 32})
    assert response.status_code == 200 and response.json['originals'][0]['received']
    assert [w['received'] for w in c.get('/montara/session/abcdefabcdef/originals?song=3').json['originals']] == [True]


def test_empty_tracks_are_not_sent_or_mixed_and_can_be_brought_back(tmp_path):
    from types import SimpleNamespace
    from mixer_adapter.session import empty_tracks, song_windows, prepare_tracks
    stems = [SimpleNamespace(path=Path(f'/x/{n}.wav')) for n in ('Kick', 'Bass')]
    loud, hiss = np.r_[np.zeros(100), np.ones(100) * .3], np.ones(200) * 10 ** (-60 / 20)
    assert empty_tracks(stems, {'Kick.wav': loud, 'Bass.wav': hiss}, 0.1) == ['Bass.wav']
    assert empty_tracks(stems, {'Kick.wav': hiss, 'Bass.wav': hiss}, 0.1) == []   # never all of them
    c = client(tmp_path)
    work = tmp_path / 'data' / 'Sessions' / 'abcdefabcdef'; work.mkdir(parents=True)
    rate = 8000
    tracks = []
    for name in ('Kick', 'Bass'):
        path = tmp_path / f'{name}.wav'; sf.write(path, np.ones(rate * 20) * .1, rate, subtype='FLOAT')
        tracks.append(dict(file=f'{name}.wav', path=str(path), samplerate=rate, channels=1, offset=0, duration=20))
    data = {'id': 'abcdefabcdef', 'status': 'review', 'duration': 20.0, 'tracks': tracks, 'empty_tracks': ['Bass.wav'],
            'songs': [dict(id=1, name='A', start=2.0, end=8.0, selected=True)],
            'previews': {t['file']: {'name': t['file'], 'size': 1, 'fingerprint': 'a' * 64} for t in tracks}}
    save(work / 'session.json', data)
    assert [w['file'] for w in song_windows(data, data['songs'][0])] == ['Kick.wav']
    data.pop('previews'); save(work / 'session.json', data)
    assert sorted(p.name for p in prepare_tracks(work, data['songs'][0]).glob('*.wav')) == ['Kick.wav']
    assert c.post('/montara/session/abcdefabcdef/include', json={'file': 'Bass.wav'}).json['empty_tracks'] == []
    assert not (work / 'songs').exists()
    assert c.post('/montara/session/abcdefabcdef/include', json={'file': 'Bass.wav'}).status_code == 400


def test_latest_session_comes_from_server_not_old_browser_pointer(tmp_path):
    c=client(tmp_path)
    root=tmp_path/'data'/'Sessions'
    for name,stamp in [('a'*12,100),('b'*12,200)]:
        work=root/name;work.mkdir(parents=True)
        path=work/'session.json';path.write_text(json.dumps({'id':name,'status':'done','songs':[],'results':[]}));os.utime(path,(stamp,stamp))
    assert c.get('/montara/session/latest').json['id']=='b'*12
    (root/('b'*12)/'session.json').write_text('bad')
    assert c.get('/montara/session/latest').json['id']=='a'*12


def _new_saved_mix_fixture(tmp_path):
    """Two real PCM files in a private Owner session; no external uploads."""
    work = tmp_path/'data'/'Sessions'/('d'*12)
    work.mkdir(parents=True)
    source = tmp_path/'data'/'voice.wav'
    source.parent.mkdir(exist_ok=True)
    sr = 8000
    sf.write(source, .1*np.sin(2*np.pi*260*np.arange(sr*8)/sr), sr, subtype='FLOAT')
    raw = tmp_path/'data'/'kick.wav'
    sf.write(raw, .15*np.sin(2*np.pi*80*np.arange(sr*8)/sr), sr, subtype='FLOAT')
    songs = [dict(id=1,name='Test song',start=0.,end=8.,selected=True)]
    tracks = [dict(file=path.name,path=str(path),offset=0.,duration=8.,
                   samplerate=sr,channels=1) for path in (source,raw)]
    save(work/'session.json',dict(id='d'*12,status='ready',duration=8.,
                                  songs=songs,tracks=tracks,
                                  settings=dict(faders={},mutes={},per_song={})))
    return work,songs[0]


def test_save_mix_is_atomic_and_keeps_pan_effects_and_existing_songs(tmp_path,monkeypatch):
    from mixer_adapter.session import render_signature
    c=client(tmp_path)
    work,song=_new_saved_mix_fixture(tmp_path)
    uri='/montara/session/'+('d'*12)
    assert c.get(uri+'/mix-preview?song=1').status_code==409
    settings=dict(faders={'voice.wav':-14.},mutes={'kick.wav':True},
                  pans={'voice.wav':-1.,'kick.wav':.8},
                  effects={'voice.wav':{'reverb':.8,'delay':.3}},
                  eq={'voice.wav':{'eq_mid_gain_db':-3.}})
    bad=c.post(uri+'/save-mix',json=dict(song=1,window=[0.,8.],
                    mix=dict(settings,pans={'voice.wav':3})))
    assert bad.status_code==400
    assert c.post(uri+'/save-mix',json=dict(song=1,window=[.5,8.],mix=settings)).status_code==409
    result=c.post(uri+'/save-mix',json=dict(song=1,window=[0.,8.],mix=settings))
    assert result.status_code==200,result.json
    saved=read(work)
    assert saved['status']=='ready'
    assert saved['settings']['per_song']['1']==dict(settings,base_gains={})
    assert result.json['saved_song_mixes']['1']==dict(settings,base_gains={})
    # Raw guide is never falsely reported as the edited mix.
    fresh=c.get(uri+'/mix-preview?song=1')
    assert fresh.status_code==200 and fresh.json['status']=='not-started'
    token=render_signature(saved,song)
    (work/'results').mkdir()
    (work/'exports').mkdir()
    exported=work/'exports'/'song-001.mp3'
    exported.write_bytes(b'ID3'+b'X'*5000)
    save(work/'results'/'1.json',dict(id=1,signature=token,start=0.,end=8.,
                                     path=str(exported)))
    saved['results']=[dict(id=1,signature=token,start=0.,end=8.,
                           path=str(exported),name='Test song')]
    save(work/'session.json',saved)
    final=c.get(uri+'/mix-preview?song=1')
    assert final.status_code==200 and final.json['source']=='final'
    audio=c.get(uri+'/mix-preview/result/1')
    assert audio.status_code==200 and audio.data==exported.read_bytes()
    # A changed voice fader invalidates the old result by signature. Bytes
    # remain for rollback: no original or prior MP3 gets deleted.
    updated=dict(settings,faders={'voice.wav':-7.})
    again=c.post(uri+'/save-mix',json=dict(song=1,window=[0.,8.],mix=updated))
    assert again.status_code==200 and again.json['results']==[]
    assert exported.exists()
    assert c.get(uri+'/mix-preview/result/1').status_code==409
    assert c.get(uri+'/result/1').status_code==404
    assert read(work)['settings']['per_song']['1']['faders']['voice.wav']==-7.


def test_saved_mix_preview_starts_an_isolated_worker_and_refuses_stale_results(tmp_path,monkeypatch):
    from mixer_adapter.session import render_signature
    c=client(tmp_path)
    work,song=_new_saved_mix_fixture(tmp_path)
    uri='/montara/session/'+('d'*12)
    setting=dict(faders={'voice.wav':-15.},mutes={},
                 pans={'voice.wav':1.},effects={'voice.wav':{'reverb':1.,'delay':0.}})
    assert c.post(uri+'/save-mix',json=dict(song=1,window=[0.,8.],mix=setting)).status_code==200
    class Spawn:
        pid=781234
        def __init__(self,args,**kwargs):
            assert args[-4:-1]==[str(work),'preview-mix-song','1']
            assert len(args[-1])==64
    # Synthetic status/bytes in this worker-lifecycle test are not decodable audio.
    monkeypatch.setattr('mixer_adapter.session.saved_mix_waveform',lambda *args:None)
    monkeypatch.setattr(full_session.subprocess,'Popen',Spawn)
    started=c.post(uri+'/mix-preview',json=dict(song=1))
    assert started.status_code==202 and started.json['status']=='rendering',started.json
    doc=read(work);signature=render_signature(doc,song)
    from mixer_adapter.session import audition_folder
    cache=audition_folder(work,1,signature)
    (cache/'preview-mix.mp3').write_bytes(b'ID3'+b'X'*5000)
    save(cache/'status.json',dict(
        status='ready',song=1,signature=signature,
        path=str(cache/'preview-mix.mp3'),
        source='session-preview'))
    ready=c.get(uri+'/mix-preview?song=1')
    assert ready.status_code==200 and ready.json['source']=='session-preview'
    result=c.get(uri+'/mix-preview/result/1')
    assert result.status_code==200 and result.data==b'ID3'+b'X'*5000
    assert result.headers['X-Montara-Mix-Media']==ready.json['media_revision']
    doc['settings']['per_song']['1']['pans']={'voice.wav':-.8}
    save(work/'session.json',doc)
    assert c.get(uri+'/mix-preview?song=1').json['status']=='not-started'
    assert c.get(uri+'/mix-preview/result/1').status_code==409


def test_audition_uses_session_source_without_requiring_originals(tmp_path):
    from mixer_adapter.session import prepare_tracks
    c=client(tmp_path)
    work,song=_new_saved_mix_fixture(tmp_path)
    state=read(work)
    state['previews']={'voice.wav':{'original':'voice_original.wav'}}
    save(work/'session.json',state)
    with pytest.raises(ValueError,match='original'):
        prepare_tracks(work,song)
    from mixer_adapter.session import audition_folder,render_signature
    signature=render_signature(read(work),song)
    audio_dir=prepare_tracks(work,song,audition=True,audition_key=signature)
    assert audio_dir==audition_folder(work,1,signature)/'tracks'
    assert (audio_dir/'voice.wav').exists()
    with sf.SoundFile(audio_dir/'voice.wav') as f:
        assert f.channels==1 and f.frames==8*8000


def test_pan_validation_and_canonical_session_mix_signature():
    from mixer_adapter.single_song import validate_pans
    from mixer_adapter.session import render_signature
    assert validate_pans({'vocal.wav':-.8},['vocal.wav'])=={'vocal.wav':-.8}
    for invalid in (-1.1,1.1,True,float('nan'),None,'left'):
        with pytest.raises(ValueError):
            validate_pans({'vocal.wav':invalid},['vocal.wav'])
    with pytest.raises(ValueError):
        validate_pans({'other.wav':.8},['vocal.wav'])
    base=dict(tracks=[dict(file='vocal.wav',offset=0,duration=20)],
              settings=dict(per_song={'1':dict(faders={'vocal.wav':-3.},
                                               pans={'vocal.wav':-.4},
                                               effects={'vocal.wav':{'reverb':.3,'delay':0.}})}),
              track_types={'vocal':dict(type='vocal')})
    song=dict(id=1,start=1.,end=19.)
    a=render_signature(base,song)
    assert a!=render_signature(dict(base,settings=dict(per_song={
        '1':dict(base['settings']['per_song']['1'],pans={'vocal.wav':.4})})),song)
    assert a!=render_signature(dict(base,settings=dict(per_song={
        '1':dict(base['settings']['per_song']['1'],
                 effects={'vocal.wav':{'reverb':.7,'delay':0.}})})),song)

def test_apply_all_validates_all_windows_and_persists_once(tmp_path,monkeypatch):
    c=client(tmp_path)
    work,_=_new_saved_mix_fixture(tmp_path)
    uri='/montara/session/'+('d'*12)
    doc=read(work)
    doc['songs']=[dict(id=i+1,name=f'Song {i+1}',start=i*.5,end=(i+1)*.5,selected=True) for i in range(13)]
    doc['results']=[dict(id=i+1,name=f'Song {i+1}') for i in range(13)]
    save(work/'session.json',doc)
    calls=[]
    real_save=full_session.save
    def counted(path,value):
        calls.append(path)
        return real_save(path,value)
    monkeypatch.setattr(full_session,'save',counted)
    windows=[dict(song=s['id'],window=[s['start'],s['end']]) for s in doc['songs']]
    settings=dict(faders={'voice.wav':-7.},pans={'voice.wav':.5},base_gains={'kick.wav':-3.})
    before=(work/'session.json').read_bytes()
    bad=windows[:-1]+[dict(song=13,window=[0,1])]
    assert c.post(uri+'/save-mix',json=dict(windows=bad,mix=settings)).status_code==409
    assert c.post(uri+'/save-mix',json=dict(windows=windows+[windows[0]],mix=settings)).status_code==400
    assert (work/'session.json').read_bytes()==before and not calls
    result=c.post(uri+'/save-mix',json=dict(windows=windows,mix=settings))
    assert result.status_code==200 and len(calls)==1
    assert len(result.json['saved_song_mixes'])==13 and result.json['results']==[]
    assert all(m['pans']==settings['pans'] for m in result.json['saved_song_mixes'].values())
    assert c.post(uri+'/save-mix',json=dict(windows=windows,mix=settings)).status_code==200 and len(calls)==1


def test_save_resolves_current_reference_in_the_same_owner_request(tmp_path):
    work, _ = _new_saved_mix_fixture(tmp_path)
    root = tmp_path / 'data'
    job_id = 'a' * 12
    mix_work = root / 'Mixer' / job_id
    mix_work.mkdir(parents=True)
    job = dict(id=job_id, work_dir=mix_work, status='ready')
    app = Flask(__name__)
    full_session.register_full_session(app, root, tmp_path/'fixtures', mix_jobs={job_id: job})
    c = app.test_client()
    body = dict(song=1, window=[0., 8.], mix=dict(faders={'voice.wav':-3.}), mixer_job=job_id)
    uri = '/montara/session/'+('d'*12)+'/save-mix'
    assert c.post(uri, json=body).status_code == 200
    assert 'reference' not in read(work)['settings']['per_song']['1']
    reference = mix_work/'reference.wav'
    reference.write_bytes(b'owner reference')
    job['reference'] = str(reference)
    reply = c.post(uri, json=body)
    assert reply.status_code == 200
    assert 'reference' not in reply.json['saved_song_mixes']['1']
    assert reply.json['saved_song_mixes']['1']['has_reference'] is True
    assert read(work)['settings']['per_song']['1']['reference'] == str(reference)
    # Read the live job, not the previous browser's cached empty reference.
    before = (work/'session.json').read_bytes()
    job['reference_import'] = dict(status='importing')
    assert c.post(uri, json=body).status_code == 409
    assert (work/'session.json').read_bytes() == before
    job['reference_import'] = dict(status='ready')
    reference.unlink()
    assert c.post(uri, json=body).status_code == 400
    assert (work/'session.json').read_bytes() == before


@pytest.mark.parametrize('invalid', ['unknown', 'foreign', 'linked', 'malformed', 'conflict'])
def test_save_rejects_untrusted_or_stale_mixer_without_mutating_songs(tmp_path, invalid):
    work, _ = _new_saved_mix_fixture(tmp_path)
    root = tmp_path/'data'
    job_id = 'a'*12
    mix_work = root/'Mixer'/job_id
    mix_work.mkdir(parents=True)
    reference = mix_work/'reference.wav'
    reference.write_bytes(b'owner reference')
    job = dict(id=job_id, work_dir=mix_work, status='ready', reference=str(reference))
    jobs = {job_id:job}
    body = dict(song=1, window=[0.,8.], mix=dict(faders={'voice.wav':-3.}), mixer_job=job_id)
    if invalid == 'unknown':
        jobs.clear()
    elif invalid == 'foreign':
        job['work_dir'] = tmp_path/'another-owner'/'Mixer'/job_id
    elif invalid == 'linked':
        other = tmp_path/'another-owner'
        other.mkdir()
        link = root/'Mixer'/('b'*12)
        link.symlink_to(other, target_is_directory=True)
        job['work_dir'] = link
    elif invalid == 'malformed':
        body['mixer_job'] = '../private'
    else:
        body['mix']['reference'] = str(root/'another-reference.wav')
    app = Flask(__name__)
    full_session.register_full_session(app, root, tmp_path/'fixtures', mix_jobs=jobs)
    before = (work/'session.json').read_bytes()
    reply = app.test_client().post('/montara/session/'+('d'*12)+'/save-mix', json=body)
    assert reply.status_code in {400,409}
    assert (work/'session.json').read_bytes() == before

def test_saved_mix_waveform_actual_mp3(tmp_path,monkeypatch):
    import subprocess
    from mixer_adapter.session import saved_mix_waveform
    source=tmp_path/'a.wav'; output=tmp_path/'a.mp3'
    import numpy as np
    x=np.sin(2*np.pi*440*np.arange(16000)/8000)
    sf.write(source,np.concatenate([x[:8000]*.1,x[8000:]*.7]),8000)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(source),str(output)],check=True)
    signature='a'*64
    wave=saved_mix_waveform(tmp_path,1,signature,output)
    assert wave and 1.9<wave['duration']<2.1
    assert max(wave['peaks'][:4])<max(wave['peaks'][4:])/2
    def unexpected(*a,**k):raise AssertionError('unchanged MP3 was decoded again')
    monkeypatch.setattr(subprocess,'run',unexpected)
    assert saved_mix_waveform(tmp_path,1,signature,output)==wave

def test_background_audition_is_bounded_and_foreground_promotes(tmp_path,monkeypatch):
    c=client(tmp_path);work,song=_new_saved_mix_fixture(tmp_path)
    data=read(work)
    song2=dict(song,id=2,start=8.,end=16.)
    data['duration']=16.;data['songs']=[song,song2]
    data['settings']={'per_song':{'1':{'faders':{}},'2':{'faders':{}}}}
    save(work/'session.json',data)
    uri='/montara/session/'+('d'*12)+'/mix-preview'
    launched=[];stopped=[]
    class Spawn:
        def __init__(self,*args,**kwargs):
            self.pid=50000+len(launched);self.code=None;launched.append(self)
        def poll(self):return self.code
        def wait(self,timeout):return self.code
    def stop(pid,sig):
        stopped.append(pid);next(p for p in launched if p.pid==pid).code=-15
    monkeypatch.setattr(full_session.subprocess,'Popen',Spawn)
    monkeypatch.setattr(full_session.os,'killpg',stop)
    assert c.post(uri,json={'song':1,'background':True}).json['status']=='rendering'
    assert c.post(uri,json={'song':2,'background':True}).json['status']=='busy'
    assert len(launched)==1
    assert c.post(uri,json={'song':2}).json['status']=='rendering'
    assert stopped==[50000] and len(launched)==2
    assert c.post(uri,json={'song':1,'background':True}).json['status']=='busy'
    assert c.post(uri,json={'song':2}).json['status']=='rendering'
    assert len(launched)==2

def test_detection_status_reads_current_listening_progress(tmp_path):
    import time
    c=client(tmp_path);work,song=_new_saved_mix_fixture(tmp_path)
    data=read(work);data.update(status='detecting',started_at=time.time(),progress={'progress':0})
    save(work/'session.json',data)
    (work/'listen.progress').write_text('37')
    uri='/montara/session/'+('d'*12)
    response=c.get(uri)
    assert response.status_code==200
    assert response.json['listening_progress']==37
    (work/'listen.progress').write_text('72')
    assert c.get(uri).json['listening_progress']==72
