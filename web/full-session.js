/* Optional Stage session flow; the single-song journey stays unchanged. */
const fullSession = { id: null, active: false, data: null, busy: false };
if(typeof api==='function')api('/montara/recovery/latest').then(()=>{$('#sessionResume').hidden=false;}).catch(()=>{});
$('#sessionResume').onclick = async () => {
  try {
    const recent=await api('/montara/recovery/latest');
    if(recent.kind==='project'){
      const current=await status();
      if(['running','cancelling'].includes(current.status))return toast('A video is still being made.');
      if(current.project_path!==recent.path)await api('/wizard/projects/open',{path:recent.path});
      location.assign('/?resume=footage');return;
    }
    const latest=recent;
    fullSession.id=latest.id;
    try {
      localStorage.setItem('montara-session',latest.id);
      const previous=JSON.parse(localStorage.getItem('montara-project-folder-'+latest.id)||'null');
      if(previous&&/^[a-f0-9]{16}$/.test(previous.id||''))state.localProject=previous;
    } catch {}
    fullSession.localProgress = {}; fullSession.localResults = [];
    fullSession.active = true;
    fullSession.forVideo = false;
    show('sessionReview'); $('#sessionSongs').hidden = false; clearSessionResults();
    const data = await waitSession(await api(`/montara/session/${fullSession.id}`));
    fullSession.mixes=data.saved_song_mixes || fullSession.mixes || {};
    fullSession.mixCache ||= {};
    if (data.songs) drawSessionSongs(data.songs);
    if (data.results?.length){
      drawSessionResults(data);
      void syncSessionMastersToProject(data);
    }
  } catch (error) {
    if(error.session?.saved_song_mixes)fullSession.mixes=error.session.saved_song_mixes;
    if (error.session?.songs) drawSessionSongs(error.session.songs);
    if (error.session?.results?.length) drawSessionResults(error.session);
    toast(error.message, true);
  }
};
$('#stageAudioOnly').addEventListener('change', renderFiles);
$('#fullSessionOn').addEventListener('change', renderFiles);
$('#sessionBack').onclick = () => {
  if (fullSession.busy || fullSession.cancelling) return toast('Cancel the session job first.');
  fullSession.active = false;
  show('footage');
};
$('#sessionCancel').onclick = async () => {
  if(fullSession.cancelling)return;
  fullSession.cancelling=true;
  fullSession.cancelRequested = true;
  fullSession.mixAbort?.abort();
  if (fullSession.videoMatching) {
    work.cancelled = true; work.generation++;
    await api('/wizard/cancel', {});
  }
  $('#sessionCancel').disabled=true;$('#sessionStatus').textContent='Cancelling…';
  try {
    if(fullSession.mixPromise)try{await fullSession.mixPromise;}catch(error){if(error.name!=='AbortError')throw error;}
    await Promise.allSettled([...sessionPending]);
    await api(`/montara/session/${fullSession.id}/cancel`, {});
    let data=await api(`/montara/session/${fullSession.id}`);
    while(['detecting','preparing','rendering'].includes(data.status)){
      await new Promise(resolve=>setTimeout(resolve,250));
      data=await api(`/montara/session/${fullSession.id}`);
    }
    showSessionProgress({...data,status:'cancelled'});
  }
  catch (error) { fullSession.busy=true;$('#sessionBack').disabled=true;$('#sessionCancel').hidden=false;toast('Could not confirm cancellation. '+error.message, true); }
  finally{fullSession.cancelling=false;$('#sessionCancel').disabled=false;}
};
const sessionPending=new Set();
function checkSessionCancel(){if(fullSession.cancelRequested)throw new DOMException('Session cancelled','AbortError');}
async function sessionRequest(path,body){
  checkSessionCancel();const request=api(path,body);sessionPending.add(request);
  try{const data=await request;checkSessionCancel();return data;}finally{sessionPending.delete(request);}
}

const SESSION_STAGE = {
  detecting: ['Finding the songs in your session', 'Listening to every track to find where each song starts and ends.'],
  preparing: ['Preparing the mixer preview', 'Cutting a short excerpt of the first selected song for the mixer.'],
  rendering: ['Mixing songs', ''],
};
const sessionClock = { status: null, started: 0 };

const minutesLeft = seconds => seconds < 50 ? 'less than a minute left' : `about ${Math.round(seconds / 60)} min left`;

function showSessionProgress(data) {
  fullSession.data = data;
  fullSession.busy = ['detecting', 'preparing', 'rendering'].includes(data.status);
  const now = performance.now() / 1000;
  if (sessionClock.status !== data.status) Object.assign(sessionClock, { status: data.status, started: now });
  const [title, hint] = fullSession.forVideo && ['detecting','rendering'].includes(data.status)
    ? [data.status==='detecting' ? 'Analysing your tracks' : 'Mixing and mastering your song', ''] : SESSION_STAGE[data.status] || [];
  $('#sessionHint').hidden = fullSession.forVideo || ['rendering','done','partial'].includes(data.status);
  $('#sessionHint').textContent = hint || 'Review the suggested boundaries and choose the songs. Each song gets its own automatic mix; your fader moves apply on top.';
  $('#sessionCancel').hidden = !fullSession.busy;
  $('#sessionBack').disabled = fullSession.busy;
  $('#sessionWorking').hidden = !fullSession.busy && !data.error;
  $('#sessionWorking').classList.toggle('done', !fullSession.busy);
  $('#sessionProgress').hidden = !fullSession.busy;
  const listening = data.status==='detecting' && Number.isFinite(data.listening_progress) ? data.listening_progress : null;
  const percent = Math.max(0, Math.min(100, Number(listening!==null&&listening<100 ? listening : data.progress?.progress || 0)));
  const bar=$('#sessionProgress');
  // An unknown fraction is indeterminate, never an empty or invented bar.
  if(fullSession.busy&&(percent===0||(percent===100&&data.status==='detecting')))bar.removeAttribute('value');
  else bar.value=percent;
  const detail = data.progress?.stage_detail || '';
  const guide=listening!==null&&listening<100?' · Listening copy '+listening+'%':listening===100?' · Listening copy ready':'';
  $('#sessionStatus').textContent = data.error || (fullSession.busy ? `${title}${detail && detail !== data.status ? ' · ' + detail : ''}${guide}…` : '');
  // Detection estimate; song progress comes from the workers below.
  let eta = '';
  if (fullSession.busy && data.status !== 'rendering' && listening===null && percent > 2) {
    const elapsed = now - sessionClock.started;
    eta = minutesLeft(elapsed * (100 - percent) / percent);
  }
  $('#sessionEta').textContent = fullSession.busy ? eta : '';
  paintSessionRender(data);
  paintAuditionSummary();
  if (data.results?.length) drawSessionResults(data);
}

async function waitSession(initial) {
  let data = initial;
  while (['detecting', 'preparing', 'rendering'].includes(data.status)) {
    showSessionProgress(data);
    await new Promise(resolve => setTimeout(resolve, 800));
    data = await api(`/montara/session/${fullSession.id}`);
  }
  showSessionProgress(data);
  if (data.status === 'failed' || data.status === 'cancelled') {
    const error = new Error(data.error || 'Session stopped.'); error.session = data; throw error;
  }
  return data;
}

async function openFullSession(forVideo = false) {
  if(fullSession.cancelling)return;
  fullSession.forVideo = forVideo === true;
  fullSession.cancelRequested=false;
  if (!audioTracks().length) return toast('Add the audio tracks of your session first.', true);
  // The Full Session path bypasses registerProject(). Ask at Continue as with
  // normal video projects. Companion creates Montara/<project-name> on the Mac.
  if(!state.localProject){
    await montaraCompanion.detect();
    if(montaraCompanion.info){
      const name=($('#videoName')?.value||'').trim()||'Concert session';
      toast('Choose where Montara should create your local project folder.');
      state.localProject=await montaraCompanion.projectFolder(name,
        state.files.filter(file=>file.original).map(file=>file.original));
      if(!state.localProject)
        return toast('Choose a folder on your Mac before continuing.',true);
      toast('Project folder: '+state.localProject.folder);
    }else{
      toast('Companion is needed to choose a project folder on your Mac. Open Companion and try Continue again.',true);
      return;
    }
  }
  fullSession.active = true;
  show('sessionReview');
  $('#sessionSongs').hidden = false;
  $('#sessionSongs').replaceChildren(); clearSessionResults();
  $('#sessionMix').hidden = true;
  try {
    const tracks = audioTracks().map(f => f.path);
    const job = await api('/montara/session', { tracks, track_types: TrackTypes.forFiles(tracks), for_video:forVideo });
    fullSession.id = job.id; fullSession.mixes = {}; fullSession.mixCache = {}; fullSession.mixSong = null;
    if(state.localProject)try{
      localStorage.setItem('montara-project-folder-'+job.id,JSON.stringify(state.localProject));
    }catch{}
    fullSession.localProgress = {}; fullSession.localResults = [];
    try { localStorage.setItem('montara-session', job.id); $('#sessionResume').hidden = false; } catch { /* optional */ }
    const data = await waitSession(job);
    if (forVideo) return await mixSessionForVideo(data);
    drawSessionSongs(data.songs);
    $('#sessionStatus').textContent = data.ai_review?.status === 'reviewed' ? `AI reviewed ${data.ai_review.submitted_cuts} of ${data.ai_review.total_cuts} cuts · ${data.ai_review.value.summary}` : 'Acoustic suggestions — check each song before continuing.';
  } catch (error) {
    if (forVideo && fullSession.data?.video_excerpt) fullSession.data.songs?.forEach(song => {song.selected=false;});
    if (forVideo && fullSession.data?.songs) drawSessionSongs(fullSession.data.songs);
    if (!fullSession.cancelRequested) {
      showSessionProgress({...fullSession.data,status:'failed',error:error.message});
      toast(error.message, true);
    }
  }
}

async function mixSessionForVideo(data) {
  // Reuse the engine's real onset/spectral sync, not a second matching algorithm.
  const generation = beginWork();
  fullSession.busy = true;
  fullSession.videoMatching = true;
  $('#sessionWorking').classList.remove('done');
  $('#sessionProgress').hidden=true;
  $('#sessionEta').textContent='';
  $('#sessionBack').disabled=true;
  $('#sessionStatus').textContent = 'Finding your song from the camera audio…';
  $('#sessionWorking').hidden = false;
  $('#sessionCancel').hidden = false;
  try {
    const guide = await api(`/montara/session/${fullSession.id}/video-source`);
    let input = {master:guide.master, songs:'', videos:inputs().videos};
    await api('/wizard/projects/new', {});
    const draft = await api('/wizard/draft', {name:$('#videoName').value.trim() || todayName(), platform:'youtube', ...input, audio_paths:[guide.master]});
    state.projectId = draft.project_id;
    const prepared = await prepareStageSources(generation,input,$('#videoName').value.trim() || todayName());
    input=prepared.input;
    const sync=prepared.sync;
    fullSession.videoMatching = false;
    checkSessionCancel();
    const song = data.video_excerpt ? SessionVideo.excerptForClips(data.duration, sync.clips)
      : SessionVideo.songForClips(data.songs, sync.clips);
    fullSession.data.songs = data.video_excerpt ? [song]
      : data.songs.map(s=>({...s, selected:s.id===song.id, confirmed:s.id===song.id}));
    drawSessionSongs();
    // Camera + stems: one automatic mix/master, without preparing a separate
    // browser mixer preview. Audio-only Full session still opens its song review.
    await renderFullSession(true);
  } finally { fullSession.busy = false; fullSession.videoMatching = false; }
}

// ---------- song list: waveform, handles, listen, per-song mixer ----------
// Songs live in fullSession.data.songs; the page edits that list directly.
const sessionWave = { id: null, data: null, loading: null };
const sessionPlayer = { audio: null, index: -1, raf: 0 };
fullSession.mixes = fullSession.mixes || {};   // song id -> changes made in that song's mixer

// clock() comes from montara.js (m:ss).
const songList = () => fullSession.data.songs;

function sessionSongFlow(data, mixes, forVideo) {
  const songs=data.songs || [];
  const oneSong=songs.length===1 && !forVideo;
  const needsReview=oneSong && (songs[0].needs_review || data.detection?.needs_review);
  return {
    oneSong,
    hint:oneSong ? (needsReview
      ? 'One possible song was found. Listen and confirm its boundaries; split it if it contains more songs. Its automatic mix can be adjusted in Mixer.'
      : 'One song was found. Listen and adjust its boundaries if needed, then open Mixer. Your fader moves are saved on top of the automatic mix.')
      : 'Review the suggested boundaries and choose the songs. Each song gets its own automatic mix; your fader moves apply on top.',
    button:forVideo ? 'Review this song’s mix' : data.cut_only ? (oneSong?'Export cut':'Export selected cuts') :
      oneSong ? (mixes[songs[0].id]?'Export song':'Mix One Song') : 'Export selected songs',
    openMixer:oneSong && !data.cut_only && !mixes[songs[0].id],
  };
}

async function loadSessionWave() {
  if (sessionWave.id === fullSession.id && (sessionWave.data || sessionWave.loading)) return sessionWave.loading || sessionWave.data;
  sessionWave.id = fullSession.id; sessionWave.data = null;
  // Drawn in the background after detection: ask again until it is there.
  const id = fullSession.id;
  sessionWave.loading = (async () => {
    for (let attempt = 0; attempt < 200 && fullSession.id === id; attempt++) {
      const data = await api(`/montara/session/${id}/waveform`).catch(() => null);
      if (data?.peaks) return (sessionWave.data = data);
      if (!data?.pending) return null;
      await new Promise(resolve => setTimeout(resolve, 3000));
    }
    return null;
  })().finally(() => { sessionWave.loading = null; });
  return sessionWave.loading;
}

// What each row shows: the song plus a margin, so a handle can be dragged outwards.
function songView(i) {
  const songs = songList(), song = songs[i], length = song.end - song.start;
  const pad = Math.min(90, Math.max(12, length * .15));
  return { from: Math.max(0, song.start - pad), to: Math.min(fullSession.data.duration, song.end + pad) };
}

// Long segments can be jams, medleys, or multiple songs joined by detection.
// Never split without listening: request an explicit human review before export.
const LONG_SONG_REVIEW_SECONDS = 8 * 60;
function longSongsNeedingReview(songs) {
  return songs.filter(song => song.selected && song.end - song.start >= LONG_SONG_REVIEW_SECONDS);
}
function parseConcertSplitTime(text) {
  const value = String(text || '').trim();
  if (!/^[0-9]+(?::[0-5][0-9]){0,2}$/.test(value)) return NaN;
  return value.split(':').map(Number).reduce((seconds, part) => seconds * 60 + part, 0);
}
function confirmLongSongReview(songs) {
  const long = longSongsNeedingReview(songs);
  if (!long.length) return true;
  const descriptions = long.map(song => '- ' + song.name + ': ' +
    clock(song.start) + '-' + clock(song.end) + ' (' + clock(song.end-song.start) + ')').join('\n');
  return window.confirm(
    'Review long song boundaries before exporting:\n\n' + descriptions +
    '\n\nMontara may have merged several songs. Use Play and Split at the concert timestamp, or confirm these are genuinely long songs or medleys. Continue?'
  );
}

function drawSessionSongs(songs) {
  if (songs) fullSession.data.songs = songs;
  stopSongPreview();
  const list = songList();
  const flow=sessionSongFlow(fullSession.data,fullSession.mixes,fullSession.forVideo);
  const oneSong = flow.oneSong;
  if(oneSong)list[0].selected=true;
  $('#sessionHint').textContent = flow.hint;
  let selection=document.querySelector('#sessionBulkSelection');
  if (!selection) {
    selection=document.createElement('div'); selection.id='sessionBulkSelection';
    selection.className='actions';
    selection.innerHTML='<button class="btn ghost small" type="button" data-select-all>Select all</button>'+
      '<button class="btn ghost small" type="button" data-select-none>Clear selection</button>'+
      '<span data-count></span>';
    $('#sessionSongs').before(selection);
    selection.addEventListener('click',event=>{
      const all=event.target.closest('[data-select-all]'),none=event.target.closest('[data-select-none]');
      if (!all&&!none)return;
      const songs=songList().map(song=>({...song,selected:!!all}));
      if(all&&songs.length>30)return toast('Maximum 30 songs.',true);
      drawSessionSongs(songs);
    });
  }
  selection.querySelector('[data-count]').textContent=
    list.filter(song=>song.selected).length+' / '+list.length+' selected · max 30';
  selection.hidden=oneSong;
  $('#sessionSongs').innerHTML = list.map((song, i) => `<div class="session-song" data-session-song="${i}">
    <div class="song-head">
      ${oneSong?'':`<input data-song-field="selected" type="checkbox" ${song.selected ? 'checked' : ''} aria-label="Export song ${i + 1}">`}
      <button class="song-play" type="button" data-song-play="${i}" aria-label="Listen to song ${i + 1}">▶</button>
      ${(fullSession.data.results || []).some(r=>r.id===song.id &&
        Math.abs(r.start-song.start)<.01 && Math.abs(r.end-song.end)<.01) ?
        `<button class="btn ghost small" type="button" data-song-master="${i}" title="Listen to the entire mastered song (not the raw boundary guide)">${fullSession.data.cut_only?'Play final cut':'Play final mix'}</button>` : ''}
      <span class="song-num">${String(i + 1).padStart(2, '0')}</span>
      <input aria-label="Song name" data-song-field="name" value="${escapeHtml(song.name)}" maxlength="80">
      ${fullSession.mixes[song.id] ? '<span class="song-tag">Own mix</span>' : ''}
      <span class="song-tag" data-audition-state="${i}" hidden></span>
      ${fullSession.data.uses_previews ? `<span class="song-tag confirm-state" data-confirm-state="${i}"></span>
      <button class="btn ghost small" data-song-confirm="${i}" type="button" ${song.confirmed ? 'hidden' : ''} title="These cuts are final: start sending this song's original audio now">Confirm</button>` : ''}
      ${fullSession.data.cut_only ? '' : `<button class="btn ghost small" data-song-mixer="${i}" type="button">Mixer</button>`}
      ${song.end - song.start >= LONG_SONG_REVIEW_SECONDS ? '<span class="song-tag" title="Check this cut: listen and split by concert timestamp before export">Review long cut</span>' : ''}
      <button class="btn ghost small" data-song-split="${i}" type="button">Split</button>
      <button class="btn ghost small" data-song-remove="${i}" type="button" ${list.length === 1 ? 'disabled' : ''}>Remove</button>
    </div>
    <div class="song-wave" data-song-wave="${i}">
      <canvas aria-hidden="true"></canvas>
      <i class="song-cut start" data-handle="start" role="slider" tabindex="0" aria-label="Start of song ${i + 1}" aria-valuetext="${clock(song.start)}"></i>
      <i class="song-cut end" data-handle="end" role="slider" tabindex="0" aria-label="End of song ${i + 1}" aria-valuetext="${clock(song.end)}"></i>
      <i class="song-playhead" hidden></i>
      <span class="song-time">${clock(song.start)} – ${clock(song.end)} · ${clock(song.end - song.start)}</span>
    </div>
    ${song.review_note ? `<p class="hint">${song.needs_review ? 'Review · ' : ''}${escapeHtml(song.review_note)}</p>` : ''}
  </div>`).join('');
  // Reprocess the cached instrument envelopes without re-upload or a
  // destructive change. The user reviews the returned suggestions first.
  let reanalyze = document.querySelector('#sessionFindSongSplits');
  if (!reanalyze) {
    reanalyze = document.createElement('button');
    reanalyze.id = 'sessionFindSongSplits';
    reanalyze.type = 'button';
    reanalyze.className = 'btn ghost small';
    reanalyze.textContent = 'Improve song boundaries';
    reanalyze.title = 'Find transitions inside long songs from recorded instruments; review before saving';
    $('#sessionSongs').before(reanalyze);
    reanalyze.addEventListener('click', async () => {
      if (!fullSession.id || fullSession.busy) return;
      if (!window.confirm('Montara will search for instrument changes inside long songs. These are suggestions, not confirmed song endings. Listen and review the splits. Continue?')) return;
      const previous = songList().map(song => ({...song}));
      reanalyze.disabled = true;
      try {
        const draft = await sessionRequest('/montara/session/' + fullSession.id + '/suggest', {songs: previous});
        if (!draft.transitions?.length) return toast('No new instrument transition suggestions were found.');
        // Only unchanged intervals inherit saved mixes. Each newly split
        // section needs its own Mixer; old source files remain untouched.
        const known = new Map(previous.map(song => [song.start + '-' + song.end, song]));
        const preserved = {};
        const revised = draft.songs.map((song, index) => {
          const original = known.get(song.start + '-' + song.end);
          if (original && fullSession.mixes[original.id]) preserved[index + 1] = fullSession.mixes[original.id];
          return {...song, confirmed: original?.confirmed || false};
        });
        fullSession.mixes = preserved;
        fullSession.mixCache = {};
        drawSessionSongs(revised);
        toast(draft.transitions.length + ' possible transitions added. Listen and confirm the cuts before exporting.');
      } catch (error) {
        toast(error.message || 'Could not improve the song boundaries.', true);
      } finally {
        reanalyze.disabled = false;
      }
    });
  }
  reanalyze.hidden = fullSession.data.cut_only || !list.some(song => song.end - song.start > 600);
  list.forEach((_, i) => paintSong(i));
  const empty = fullSession.data.empty_tracks || [];
  $('#sessionEmpty').hidden = !empty.length;
  $('#sessionEmpty').innerHTML = empty.length ? `Left out, no sound in the whole session (not sent, not mixed): ${empty.map(f => `${escapeHtml(f.replace(/\.wav$/i, ''))} <button class="link" type="button" data-include-track="${escapeHtml(f)}">use it anyway</button>`).join(' · ')}` : '';
  paintUploadState();
  loadSessionWave().then(() => list.forEach((_, i) => paintSong(i)));
  paintSessionOpusPolicy();
  warmSessionAudio();
  $('#sessionMix').hidden = false;
  $('#sessionMix').textContent = flow.button;
  list.forEach((song,i)=>paintAuditionState(song,i));
  if(!fullSession.busy&&!$('#sessionReview').hidden)queueSavedAuditions(list);
}

function paintSong(i) {
  const row = document.querySelector(`[data-song-wave="${i}"]`);
  if (!row) return;
  const song = songList()[i], view = songView(i), canvas = row.querySelector('canvas');
  const width = row.clientWidth || 600, height = row.clientHeight || 64, ratio = devicePixelRatio || 1;
  canvas.width = width * ratio; canvas.height = height * ratio;
  const g = canvas.getContext('2d'); g.scale(ratio, ratio); g.clearRect(0, 0, width, height);
  const x = t => (t - view.from) / Math.max(.001, view.to - view.from) * width;
  const wave = sessionWave.data, styles = getComputedStyle(document.documentElement);
  const heard=savedMixWaves.get(savedMixWaveKey(song));
  row.title=heard?'Waveform of your saved mix':'Session guide waveform · saved mix waveform appears after playback is prepared';
  const accent = styles.getPropertyValue('--accent').trim() || '#FF4F2E', muted = styles.getPropertyValue('--muted').trim() || '#8a8a8f';
  if (wave || heard) {
    for (let px = 0; px < width; px++) {
      const t0 = view.from + px / width * (view.to - view.from), t1 = view.from + (px + 1) / width * (view.to - view.from);
      const inside = t1 > song.start && t0 < song.end;
      const source=inside&&heard?heard:wave;
      const base=inside&&heard?song.start:0;
      let peak = 0;
      if(source)for (let c = Math.max(0,Math.floor((t0-base) / source.step)); c <= Math.floor((t1-base) / source.step); c++) peak = Math.max(peak, source.peaks[c] || 0);
      const h = Math.max(1, peak / 255 * (height - 8));
      g.fillStyle = inside ? accent : muted; g.globalAlpha = inside ? .9 : .35;
      g.fillRect(px, (height - h) / 2, 1, h);
    }
    g.globalAlpha = 1;
  } else {
    g.fillStyle = muted; g.globalAlpha = .25; g.fillRect(0, height / 2 - 1, width, 2); g.globalAlpha = 1;
    g.font = '12px Inter, system-ui, sans-serif'; g.fillStyle = muted; g.fillText('Drawing the waveform…', 10, 16);
  }
  row.querySelector('.start').style.left = `${x(song.start)}px`;
  row.querySelector('.end').style.left = `${x(song.end)}px`;
  row.querySelector('.song-time').textContent = `${clock(song.start)} – ${clock(song.end)} · ${clock(song.end - song.start)}`;
}

// Drag a handle: the start can not pass the previous song's end, nor the end the next song's start.
$('#sessionSongs').addEventListener('pointerdown', event => {
  const handle = event.target.closest('[data-handle]');
  if (!handle) return;
  const row = handle.closest('[data-song-wave]'), i = Number(row.dataset.songWave), view = songView(i);
  const songs = songList(), song = songs[i], rect = row.getBoundingClientRect();
  handle.setPointerCapture(event.pointerId);
  const move = e => {
    const t = view.from + Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) * (view.to - view.from);
    if (handle.dataset.handle === 'start') song.start = Math.max(i ? songs[i - 1].end : 0, Math.min(t, song.end - 1));
    else song.end = Math.min(i < songs.length - 1 ? songs[i + 1].start : fullSession.data.duration, Math.max(t, song.start + 1));
    song.start = Math.round(song.start * 10) / 10; song.end = Math.round(song.end * 10) / 10;
    if (song.confirmed) { song.confirmed = false; paintConfirm(i); }  // new cuts: confirm again
    handle.setAttribute('aria-valuetext', clock(song[handle.dataset.handle]));
    paintSong(i);
  };
  const up = () => { handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', up); paintSong(i); };
  handle.addEventListener('pointermove', move); handle.addEventListener('pointerup', up);
});
// Keyboard: arrows move a handle by one second (shift: ten).
$('#sessionSongs').addEventListener('keydown', event => {
  const handle = event.target.closest('[data-handle]');
  if (!handle || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
  event.preventDefault();
  const i = Number(handle.closest('[data-song-wave]').dataset.songWave), songs = songList(), song = songs[i];
  const step = (event.shiftKey ? 10 : 1) * (event.key === 'ArrowLeft' ? -1 : 1);
  if (handle.dataset.handle === 'start') song.start = Math.max(i ? songs[i - 1].end : 0, Math.min(song.start + step, song.end - 1));
  else song.end = Math.min(i < songs.length - 1 ? songs[i + 1].start : fullSession.data.duration, Math.max(song.end + step, song.start + 1));
  paintSong(i);
});
$('#sessionSongs').addEventListener('input', event => {
  const row = event.target.closest('[data-session-song]'), field = event.target.dataset.songField;
  if (!row || !field) return;
  songList()[Number(row.dataset.sessionSong)][field] = event.target.type === 'checkbox' ? event.target.checked : event.target.value;
});
addEventListener('resize', () => { if (!$('#sessionReview').hidden && fullSession.data?.songs) songList().forEach((_, i) => paintSong(i)); });

// The JM private beta reviews long concerts without forcing a 1-2 hour
// listen-all transcoding job in an HTTP HEAD request. The original owner-only
// Engine supports bounded Ogg excerpts from real tracks. Play them in
// consecutive short chunks; the entire song is still listenable, and clicking
// anywhere on its waveform loads that exact part without re-detecting songs.
const SONG_LISTEN_CHUNK_SECONDS = 45;
const SONG_LISTEN_MAX_BYTES = 12 * 1024 * 1024;

// Cache bounded, complete MP3s, never an unfinished range or a rough guide.
// The worker supplies an opaque revision validated again on every Play.
const savedMixBlobs=new Map();
const savedMixWaves=new Map();
const savedMixWaveKey=song=>JSON.stringify([fullSession.id,song.id,song.start,song.end,fullSession.mixes?.[song.id]]);
function cacheSavedMixBlob(key,blob){
  if(blob.size>96*1024*1024)return;
  savedMixBlobs.delete(key);savedMixBlobs.set(key,blob);
  let bytes=[...savedMixBlobs.values()].reduce((sum,item)=>sum+item.size,0);
  while(bytes>96*1024*1024 || savedMixBlobs.size>30){
    const first=savedMixBlobs.keys().next().value;
    bytes-=savedMixBlobs.get(first).size;savedMixBlobs.delete(first);
  }
}
function forgetSavedMixWave(song){
  for(const cache of [savedMixWaves,auditionStates]){
    for(const key of cache.keys()){
      const [id,n]=JSON.parse(key);
      if(id===fullSession.id&&n===song.id)cache.delete(key);
    }
  }
}
// One bounded speculative preparation at a time. No original uploads.
// Server-owned signatures remain authoritative. Do not download every
// song into RAM, and stop scheduling when leaving the review screen.
let auditionQueue=[],auditionQueueRunning=false,auditionCurrentKey=null;
const auditionStates=new Map();
function paintAuditionState(song,i){
  const tag=document.querySelector('[data-audition-state="'+i+'"]');
  if(!tag)return;
  const value=auditionStates.get(savedMixWaveKey(song));
  const label=({queued:'Preview queued',rendering:'Preparing preview',ready:'Ready to play',failed:'Preview · retry Play'})[value];
  tag.hidden=!label;tag.textContent=label||'';tag.classList.toggle('done',value==='ready');
}
function setAuditionState(song,value){
  if(value==='rendering'){
    for(const [key,status] of auditionStates){
      if(status==='rendering'&&key!==savedMixWaveKey(song)){
        auditionStates.set(key,'queued');
        const [session,n]=JSON.parse(key);
        const i=session===fullSession.id?songList().findIndex(s=>s.id===n):-1;
        if(i>=0)paintAuditionState(songList()[i],i);
      }
    }
  }
  auditionStates.set(savedMixWaveKey(song),value);
  while(auditionStates.size>60)auditionStates.delete(auditionStates.keys().next().value);
  const i=songList().findIndex(s=>s.id===song.id);if(i>=0)paintAuditionState(song,i);
  paintAuditionSummary();
}
function paintAuditionSummary(){
  const panel=$('#sessionAuditionSummary');
  if(!panel)return;
  const songs=fullSession.forVideo?[]:(fullSession.data?.songs||[]).filter(song=>fullSession.mixes?.[song.id]);
  panel.hidden=!songs.length;
  if(!songs.length)return;
  const ready=songs.filter(song=>auditionStates.get(savedMixWaveKey(song))==='ready').length;
  const active=!fullSession.busy&&songs.find(song=>auditionStates.get(savedMixWaveKey(song))==='rendering');
  const failures=songs.filter(song=>auditionStates.get(savedMixWaveKey(song))==='failed').length;
  panel.querySelector('progress').max=songs.length;
  panel.querySelector('progress').value=ready;
  panel.querySelector('span').textContent=ready+' / '+songs.length+' previews ready'+
    (active?' · Preparing '+(active.name||'Song '+active.id):'')+
    (failures?' · '+failures+' need a retry':'')+
    (!active&&ready<songs.length&&!failures?(fullSession.busy?' · Preview queue paused during session work':' · Preparing in order'):'');
}
function queueSavedAuditions(songs,priority=false){
  if(fullSession.forVideo||fullSession.data?.cut_only)return;
  // Export checkboxes do not define listening eligibility. Every saved mix
  // gets a listening preview, including songs not selected for export.
  const validKeys=new Set((fullSession.data?.songs||[]).filter(s=>fullSession.mixes?.[s.id]).map(savedMixWaveKey));
  auditionQueue=auditionQueue.filter(item=>item.session===fullSession.id&&validKeys.has(item.key));
  for(const song of songs){
    if(!fullSession.mixes?.[song.id])continue;
    const key=savedMixWaveKey(song);
    if(auditionStates.get(key)==='ready'||key===auditionCurrentKey)continue;
    const existing=auditionQueue.findIndex(item=>item.key===key);
    if(existing>=0){if(priority)auditionQueue.unshift(...auditionQueue.splice(existing,1));continue;}
    const item={session:fullSession.id,song:song.id,key};
    if(priority)auditionQueue.unshift(item);else auditionQueue.push(item);
    setAuditionState(song,'queued');
  }
  paintAuditionSummary();
  if(auditionQueue.length&&!auditionQueueRunning)void prepareSavedAuditions();
}
async function prepareSavedAuditions(){
  if(auditionQueueRunning)return;
  auditionQueueRunning=true;
  try{
    while(auditionQueue.length){
      await new Promise(resolve=>setTimeout(resolve,1000));
      if(!fullSession.active||fullSession.busy||$('#sessionReview').hidden)break;
      const item=auditionQueue.shift(),song=songList().find(s=>s.id===item.song);
      const sameRevision=()=>fullSession.id===item.session&&
        (fullSession.data?.songs||[]).some(s=>s.id===item.song&&fullSession.mixes?.[s.id]&&savedMixWaveKey(s)===item.key);
      const valid=()=>fullSession.active&&!fullSession.busy&&!$('#sessionReview').hidden&&sameRevision();
      if(!valid())continue;
      auditionCurrentKey=item.key;
      const endpoint='/montara/session/'+item.session+'/mix-preview';
      try{
        let result=await api(endpoint+'?song='+item.song);
        if(!valid())continue;
        if(result.status==='not-started'||result.status==='failed')
          result=await api(endpoint,{song:item.song,background:true});
        const started=Date.now();
        while(valid()&&['rendering','busy','not-started'].includes(result.status)&&Date.now()-started<45*60*1000){
          setAuditionState(song,result.status==='rendering'?'rendering':'queued');
          await new Promise(resolve=>setTimeout(resolve,5000));
          if(!valid())break;
          result=await api(endpoint+'?song='+item.song);
          if(valid()&&result.status==='not-started')result=await api(endpoint,{song:item.song,background:true});
        }
        if(valid()){
          if(result.status==='ready'){
            setAuditionState(song,'ready');
            if(result.waveform?.peaks){
              savedMixWaves.set(item.key,result.waveform);
              while(savedMixWaves.size>60)savedMixWaves.delete(savedMixWaves.keys().next().value);
              const i=songList().findIndex(s=>s.id===item.song);if(i>=0)paintSong(i);
            }
          }else setAuditionState(song,'failed');
        }
      }catch(error){if(valid())setAuditionState(song,'failed');console.info('Deferred listening preview unavailable',error?.message);}
      finally{
        auditionCurrentKey=null;
        // If the user left to edit, keep just this pending item; it will
        // resume on returning to review (unless its revision changed).
        if(!valid()&&sameRevision()&&!auditionQueue.some(x=>x.key===item.key))
          auditionQueue.unshift(item);
      }
    }
  }finally{auditionQueueRunning=false;auditionCurrentKey=null;
    if(auditionQueue.length&&fullSession.active&&!fullSession.busy&&!$('#sessionReview').hidden)void prepareSavedAuditions();
  }
}
async function playSavedSongMix(i,from=null){
  stopSongPreview();
  const song=songList()[i],id=fullSession.id;
  if(!song||!id)return;
  const generation=sessionPlayer.generation;
  const alive=()=>sessionPlayer.generation===generation &&
    fullSession.id===id && sessionPlayer.index===i;
  sessionPlayer.index=i;
  const button=document.querySelector('[data-song-play="'+i+'"]');
  button?.classList.add('on','loading');
  if(button)button.textContent='■';
  try{
    let state=await api('/montara/session/'+id+'/mix-preview?song='+song.id);
    if(state.status!=='ready'){
      if(!alive())return;
      // Explicit Play promotes this song ahead of speculative work.
      state=await api('/montara/session/'+id+'/mix-preview',{song:song.id});
    }
    const started=Date.now();
    while(['rendering','busy'].includes(state.status)){
      if(!alive())return;
      setAuditionState(song,state.status==='rendering'?'rendering':'queued');
      $('#sessionStatus').textContent=
        'Preparing the saved mix for the whole song (effects and panning included)…';
      // No rough fallback: that would make the saved mix sound different.
      await new Promise(resolve=>setTimeout(resolve,Date.now()-started<10000?1300:3000));
      const wasBusy=state.status==='busy';
      if(!alive())return;
      state=await api('/montara/session/'+id+'/mix-preview?song='+song.id);
      if(wasBusy&&alive()&&['not-started','failed'].includes(state.status))
        state=await api('/montara/session/'+id+'/mix-preview',{song:song.id});
      if(Date.now()-started>45*60*1000)throw new Error('The saved mix is taking too long. You can retry playback.');
    }
    if(!alive())return;
    if(state.status!=='ready')throw new Error(state.error||'Could not prepare your saved mix.');
    if(!state.media_revision)state=await api('/montara/session/'+id+'/mix-preview?song='+song.id);
    if(!alive())return;
    if(state.status!=='ready'||!/^[a-f0-9]{64}$/.test(state.media_revision||''))
      throw new Error('The saved mix revision could not be verified. Reload Montara.');
    setAuditionState(song,'ready');
    const cacheKey=id+':'+song.id+':'+state.media_revision;
    if(state.waveform?.peaks){
      savedMixWaves.set(savedMixWaveKey(song),state.waveform);
      while(savedMixWaves.size>60)savedMixWaves.delete(savedMixWaves.keys().next().value);
      paintSong(i);
    }
    let blob=savedMixBlobs.get(cacheKey);
    if(blob)cacheSavedMixBlob(cacheKey,blob);
    if(!blob){
    // MP3 MediaSource can signal decode errors after a few seconds when
    // appending fragments. Assemble the *complete verified MP3* before play.
    // Download bounded authenticated ranges concurrently instead of making
    // eight sequential round trips through the private HTTPS gateway.
    const controller=new AbortController();
    sessionPlayer.controllers.add(controller);
    const partBytes=2*1024*1024;
    const endpoint='/montara/session/'+id+'/mix-preview/result/'+song.id;
    const fetchPart=async(offset,total=null)=>{
      for(let attempt=0;attempt<3;attempt++){
        if(!alive()||controller.signal.aborted)return null;
        try{
          const response=await fetch(endpoint,{
            cache:'no-store',signal:controller.signal,
            headers:{Range:'bytes='+offset+'-'+(offset+partBytes-1)}
          });
          if(response.headers.get('X-Montara-Mix-Media')!==state.media_revision)
            throw new Error('The saved mix changed during playback preparation. Press Play again.');
          if(response.status!==206)
            throw new Error('Saved mix audio range unavailable (HTTP '+response.status+').');
          if(!(response.headers.get('Content-Type')||'').startsWith('audio/mpeg'))
            throw new Error('The private mixer returned an unexpected audio format.');
          const match=/^bytes (\d+)-(\d+)\/(\d+)$/.exec(
            response.headers.get('Content-Range')||'');
          if(!match||Number(match[1])!==offset)
            throw new Error('Saved mix audio returned an invalid byte range.');
          const size=Number(match[3]),last=Number(match[2]);
          if(size<=0||size>128*1024*1024||last<offset||last>=size||
              last-offset>=partBytes||(total!==null&&total!==size))
            throw new Error('Saved mix audio has inconsistent length.');
          const bytes=await response.arrayBuffer();
          if(bytes.byteLength!==last-offset+1)
            throw new Error('Saved mix audio chunk was incomplete.');
          return {bytes,total:size};
        }catch(error){
          if(controller.signal.aborted||attempt===2)throw error;
          await new Promise(resolve=>setTimeout(resolve,300*(attempt+1)));
        }
      }
    };
    try{
      const first=await fetchPart(0);
      if(!alive()||!first)return;
      const count=Math.ceil(first.total/partBytes);
      const parts=new Array(count);
      parts[0]=first.bytes;
      let next=1,finished=1;
      // At most three parallel gateway requests so other MAIN users retain
      // worker capacity. Every response is range-checked before playback.
      async function download(){
        while(next<count){
          const index=next++;
          const piece=await fetchPart(index*partBytes,first.total);
          if(!piece||!alive())return;
          parts[index]=piece.bytes;
          finished++;
          if(alive())$('#sessionStatus').textContent=
            'Downloading saved mix · '+Math.round(100*finished/count)+'%';
        }
      }
      try{
        await Promise.all(Array.from({length:Math.min(3,count-1)},()=>download()));
      }catch(error){
        controller.abort();
        throw error;
      }
      if(!alive())return;
      if(parts.some(part=>!part))throw new Error('Saved mix download incomplete.');
      blob=new Blob(parts,{type:'audio/mpeg'});
      if(blob.size!==first.total)
        throw new Error('Saved mix audio size did not match.');
      cacheSavedMixBlob(cacheKey,blob);
    }finally{
      sessionPlayer.controllers.delete(controller);
    }
    }
    if(!alive())return;
    const url=URL.createObjectURL(blob);
    sessionPlayer.urls.add(url);
    const audio=new Audio(url);
    audio.preload='metadata';
    sessionPlayer.audio=audio;
    audio.addEventListener('ended',()=>{if(alive())stopSongPreview();},{once:true});
    audio.addEventListener('error',()=>{
      savedMixBlobs.delete(cacheKey);
      if(alive())toast('The saved mix could not be decoded.',true);
    },{once:true});
    if(from!==null){
      const seek=()=>{
        if(alive())audio.currentTime=Math.max(0,Number(from)-song.start);
      };
      if(audio.readyState>=1)seek();
      else audio.addEventListener('loadedmetadata',seek,{once:true});
    }
    await audio.play();
    if(!alive()){audio.pause();return;}
    button?.classList.remove('loading');
    $('#sessionStatus').textContent=state.source==='final'?
      'Listening to your saved final mix.':
      'Listening to your saved mix (session audio; export uses your originals).';
    const tick=()=>{
      if(!alive()||sessionPlayer.audio!==audio)return;
      const row=document.querySelector('[data-song-wave="'+i+'"]');
      if(row){
        const view=songView(i),head=row.querySelector('.song-playhead');
        if(head){
          head.hidden=false;
          head.style.left=String((song.start+audio.currentTime-view.from)/
            Math.max(.001,view.to-view.from)*row.clientWidth)+'px';
        }
      }
      sessionPlayer.raf=requestAnimationFrame(tick);
    };
    tick();
  }catch(error){
    if(!alive())return;
    stopSongPreview();
    toast(error.message||'Saved mix preview failed.',true);
  }
}

// Show the actual Companion compression setting in the session panel only
// after the installed local Companion confirms that it uses that setting.
// Updating MAIN alone does not automatically upgrade a Mac Companion.
function paintSessionOpusPolicy(){
  const host=$('#sessionProgress');
  if(!host)return;
  let indicator=document.getElementById('sessionOpusPolicy');
  if(!indicator){
    indicator=document.createElement('small');
    indicator.id='sessionOpusPolicy';
    indicator.style.display='block';
    indicator.style.marginTop='6px';
    host.after(indicator);
  }
  const percent=montaraCompanion?.info?.opus_preview_percent;
  indicator.hidden=percent!==70;
  if(!indicator.hidden)
    indicator.textContent='Previews';
}

function warmSessionAudio() {
  // Deliberately no HEAD /listen: Flask would synchronously decode the whole
  // two-hour session even for HEAD, saturating the private worker's threads.
}

function stopSongPreview() {
  sessionPlayer.generation = (sessionPlayer.generation || 0) + 1;
  for (const controller of sessionPlayer.controllers || []) controller.abort();
  sessionPlayer.controllers = new Set();
  sessionPlayer.audio?.pause();
  sessionPlayer.audio = null;
  for (const url of sessionPlayer.urls || []) URL.revokeObjectURL(url);
  sessionPlayer.urls = new Set();
  cancelAnimationFrame(sessionPlayer.raf);
  document.querySelectorAll('.song-play.on, .song-play.loading').forEach(b => {
    b.classList.remove('on', 'loading'); b.textContent = '▶';
  });
  document.querySelectorAll('.song-playhead').forEach(p => { p.hidden = true; });
  const status = $('#sessionStatus');
  if (status.textContent.includes('listening excerpt')) status.textContent = '';
  sessionPlayer.index = -1;
}

async function playSong(i, from = null) {
  if (sessionPlayer.index === i && from === null) return stopSongPreview();
  stopSongPreview();
  const song = songList()[i], id = fullSession.id;
  if (!song || !id) return;
  // After a user mix exists, never silently fall back to the rough equal-
  // level boundary guide. The backend uses the same per-song DSP renderer
  // and effects as export, from already uploaded session audio.
  if(!fullSession.data.cut_only&&fullSession.mixes?.[song.id])return playSavedSongMix(i,from);
  const generation = sessionPlayer.generation;
  sessionPlayer.index = i;
  const button = document.querySelector(`[data-song-play="${i}"]`);
  button?.classList.add('on', 'loading');
  if (button) button.textContent = '■';
  const alive = () => sessionPlayer.generation === generation &&
    sessionPlayer.index === i && fullSession.id === id;
  const controllers = sessionPlayer.controllers;
  const urls = sessionPlayer.urls;
  let prefetched = null;

  const release = chunk => {
    if (!chunk) return;
    chunk.audio.pause();
    URL.revokeObjectURL(chunk.url);
    urls.delete(chunk.url);
  };
  const fail = error => {
    if (!alive()) return;
    stopSongPreview();
    toast(error?.message || 'Could not load this listening excerpt.', true);
  };
  const fetchChunk = async start => {
    const end = Math.min(Number(songList()[i].end),
                         Number((start + SONG_LISTEN_CHUNK_SECONDS).toFixed(2)));
    if (end - start < .5) return null;
    const controller = new AbortController();
    controllers.add(controller);
    try {
      const params = new URLSearchParams({
        start: start.toFixed(2), end: end.toFixed(2)
      });
      const response = await fetch(`/montara/session/${id}/listen?${params}`, {
        method: 'GET', cache: 'no-store', signal: controller.signal
      });
      if (!response.ok) throw new Error(
        `Could not prepare this listening excerpt (HTTP ${response.status}).`);
      if (!(response.headers.get('Content-Type') || '').startsWith('audio/ogg'))
        throw new Error('The server returned an unexpected listening format.');
      const size = Number(response.headers.get('Content-Length') || 0);
      if (size > SONG_LISTEN_MAX_BYTES)
        throw new Error('Listening excerpt is larger than the private limit.');
      const blob = await response.blob();
      if (blob.size > SONG_LISTEN_MAX_BYTES)
        throw new Error('Listening excerpt is larger than the private limit.');
      if (!alive()) return null;
      const url = URL.createObjectURL(blob);
      urls.add(url);
      const audio = new Audio(url);
      audio.preload = 'auto';
      audio.load();
      return {start, end, audio, url};
    } finally {
      controllers.delete(controller);
    }
  };

  const playChunk = async start => {
    if (!alive()) return;
    const current = prefetched?.start === start ?
      await prefetched.promise : await fetchChunk(start);
    prefetched = null;
    if (!alive()) { release(current); return; }
    if (!current) return stopSongPreview();
    const {audio} = current;
    sessionPlayer.audio = audio;
    audio.addEventListener('error', () => {
      if (alive() && sessionPlayer.audio === audio)
        fail(new Error('Could not decode the listening excerpt.'));
    }, {once: true});
    audio.addEventListener('ended', () => {
      if (!alive() || sessionPlayer.audio !== audio) return;
      release(current);
      sessionPlayer.audio = null;
      cancelAnimationFrame(sessionPlayer.raf);
      if (current.end >= songList()[i].end - .5) return stopSongPreview();
      button?.classList.add('loading');
      $('#sessionStatus').textContent = 'Loading the next listening excerpt…';
      playChunk(current.end).catch(fail);
    }, {once: true});
    try {
      await audio.play();
      if (!alive()) { release(current); return; }
      button?.classList.remove('loading');
      $('#sessionStatus').textContent = '';
      const tick = () => {
        if (!alive() || sessionPlayer.audio !== audio) return;
        const t = current.start + audio.currentTime;
        if (t >= songList()[i].end) return stopSongPreview();
        const row = document.querySelector(`[data-song-wave="${i}"]`);
        if (row) {
          const view = songView(i), head = row.querySelector('.song-playhead');
          if (head) {
            head.hidden = false;
            head.style.left =
              `${(t - view.from) / (view.to - view.from) * row.clientWidth}px`;
          }
        }
        sessionPlayer.raf = requestAnimationFrame(tick);
      };
      tick();
      if (current.end < songList()[i].end - .5) {
        // Fetch ahead while the current 45 seconds are playing; cap to one
        // extra segment and revoke it on any seek, pause or tab change.
        const promise = fetchChunk(current.end);
        promise.catch(() => {});
        prefetched = {start: current.end, promise};
      }
    } catch (error) { fail(error); }
  };
  const start = Math.max(song.start, Math.min(from ?? song.start, song.end - .5));
  $('#sessionStatus').textContent = 'Preparing a short listening excerpt…';
  try { await playChunk(start); } catch (error) { fail(error); }
}

// Click on a waveform (not on a handle): play from that point.
$('#sessionSongs').addEventListener('click', event => {
  const row = event.target.closest('[data-song-wave]');
  if (!row || event.target.closest('[data-handle]')) return;
  const i = Number(row.dataset.songWave), view = songView(i), rect = row.getBoundingClientRect();
  const t = view.from + (event.clientX - rect.left) / rect.width * (view.to - view.from);
  playSong(i, Math.max(0, Math.min(t, songList()[i].end - .2)));
});

// Mixer for one song. The first time it prepares an excerpt of the busiest part of that
// song; afterwards it reopens at once, with the changes the person saved.
fullSession.mixCache = fullSession.mixCache || {};
const songKey = song => `${fullSession.id}:${song.start}-${song.end}`;

function applySavedMix(changes) {
  if (!changes) return;
  const keys = { eq_low_cut_hz: ['low', 'hz'], eq_mid_gain_db: ['mid', 'db'], eq_air_gain_db: ['air', 'db'], eq_high_cut_hz: ['high', 'hz'] };
  for (const t of mix.plan.tracks) {
    t.auto_pan ??= Number(t.pan||0);
    t.auto_mute ??= Boolean(t.mute);
    if(t.eq&&!t.auto_eq)t.auto_eq=JSON.parse(JSON.stringify(t.eq));
    // Reopening the Mixer on a different section must not quietly use a
    // new automatic base balance beneath the user's saved fader offsets.
    if (changes.base_gains?.[t.file] !== undefined) {
      const saved=Number(changes.base_gains[t.file]);
      t.base_gain_db=saved;
      t.auto_fader_db=saved;
      t.fader_db=saved;
    }
    if (changes.faders?.[t.file] !== undefined)
      t.fader_db=Number(t.auto_fader_db)+Number(changes.faders[t.file]);
    if (changes.mutes?.[t.file] !== undefined) t.mute = changes.mutes[t.file];
    if (changes.pans?.[t.file] !== undefined) {t.pan=Number(changes.pans[t.file]);t.panEdited=true;}
    for (const [key, value] of Object.entries(changes.eq?.[t.file] || {})) {
      if(!keys[key])continue;
      const [slot, field] = keys[key];
      if (t.eq?.[slot]) { t.eq[slot][field] = value; (t.eqEdited ||= {})[slot]=true; }
    }
    for (const [effect, amount] of Object.entries(changes.effects?.[t.file] || {})) {
      t.fx ||= { reverb: { enabled: false, amount: 35 }, delay: { enabled: false, amount: 35 } };
      t.fx[effect] = { enabled: amount > 0, amount: amount > 0 ? Math.round(amount * 100) : t.fx[effect]?.amount ?? 35 };
    }
  }
}

async function openSongMixer(i,previewAt=null) {
  const song = songList()[i];
  if(fullSession.forVideo)fullSession.data.songs=fullSession.data.songs.map(s=>({...s,selected:s.id===song.id}));
  stopSongPreview();
  fullSession.mixSong = song.id;
  const cached = fullSession.mixCache[song.id];
  try {
    if (previewAt===null && cached && cached.key === songKey(song)) {
      Object.assign(mix, { job: cached.job, plan: JSON.parse(JSON.stringify(cached.plan)), buffers: cached.buffers, fxBuffers: cached.fxBuffers, offset: 0 });
      show('mix'); stopMix();
      applySavedMix(fullSession.mixes[song.id]);
      renderStrips();
      $$('#strips input, #strips button').forEach((el, index) => { el.disabled = false; });
      $$('#strips .strip').forEach((strip, index) => { if (mix.plan.tracks[index].active === false) strip.querySelectorAll('input,button').forEach(el => { el.disabled = true; }); });
      $('#mixStatus').classList.add('done'); $('#transport').hidden = false; $('#referenceRow').hidden = false;
      $('#useMix').disabled = false; $('#playMix').disabled = false; $('#resetMix').disabled = false; $('#mixBack').disabled = false;
    } else {
      // The mixer screen opens now; the excerpt is cut while its faders move.
      const stop = mixLoadingScreen(fullSession.data.track_files || [], `${song.name}: preparing the busiest part of the song…`);
      let prepared;
      fullSession.cancelRequested=false;
      try { const existing=fullSession.data.prepared_preview;
        const same=existing && existing.song===song.id && existing.start===song.start && existing.end===song.end && existing.at===previewAt;
        prepared = same ? fullSession.data : await waitSession(await sessionRequest(`/montara/session/${fullSession.id}/prepare`,
        {songs:songList(),song:song.id,...(previewAt===null?{}:{preview_at:previewAt})}));checkSessionCancel(); }
      finally { stop(); }
      fullSession.data.songs = prepared.songs.map((s, j) => ({ ...s, confirmed: songList()[j]?.confirmed }));
      fullSession.data.prepared_preview=prepared.prepared_preview;
      fullSession.data.preview_tracks=prepared.preview_tracks;
      await openMixer(prepared.preview_tracks, null, prepared.prepared_preview?.key);
      const automaticPlan=JSON.parse(JSON.stringify(mix.plan));
      applySavedMix(fullSession.mixes[song.id]);
      renderStrips();
      $$('#strips .strip').forEach((strip, index) => { if (mix.plan.tracks[index].active === false) strip.querySelectorAll('input,button').forEach(el => { el.disabled = true; }); });
      fullSession.mixCache[song.id] = { key: songKey(song), job: mix.job, plan: automaticPlan, buffers: mix.buffers, fxBuffers: mix.fxBuffers };
    }
    $('#useMix').textContent = fullSession.forVideo ? 'Use this mix for the video' : 'Save mix for this song';
    $('#mixAll').hidden = fullSession.forVideo; $('#mixAll').disabled = false;
    fullSession.mixPreviewAt ||= {};
    fullSession.mixPreviewAt[song.id]=previewAt;
    $('#mixAnotherSection').hidden=false;
    $('#mixStatusText').textContent = fullSession.forVideo ? 'Adjust your tracks, then use this mix as the audio for your video.' :
      `${song.name}: ${Math.ceil(mix.plan.duration)} s ${previewAt===null?'from the busiest part':'from '+clock(previewAt)}. Saved adjustments apply to this entire song.`;
  } catch (error) {
    // A failed or rejected preparation must not leave the front-end locked
    // on the Mixer/loading screen. Keep saved mix and reviewed song state.
    fullSession.busy=false;
    $('#sessionBack').disabled=false;
    $('#sessionCancel').hidden=true;
    $('#sessionWorking').hidden=true;
    toast(error.message, true);
    show('sessionReview');
  }
}

// Visual excerpt picker: only the highlighted, fixed-length window will
// be prepared when accepted. Scrubbing never launches a Mixer/render job.
function chooseMixerSection(song,duration,last){
  stopMix();
  const length=Math.min(song.end-song.start,Math.max(.25,Number(duration)||45));
  const limit=Math.max(song.start,song.end-length);
  let at=Math.min(limit,Math.max(song.start,last??song.start)), audio=null,url=null,request=null,serial=0;
  const dialog=document.createElement('dialog');
  dialog.className='show-effect-dialog mix-section-dialog';
  dialog.setAttribute('aria-label','Choose mixer preview section');
  dialog.innerHTML=`<h3>Choose another section</h3>
    <p class="hint">Move the highlighted preview window. Play the session guide to find the section you want.</p>
    <div class="mix-section-wave"><canvas aria-hidden="true"></canvas><div class="mix-section-window" aria-hidden="true"></div><i class="mix-section-head" hidden></i></div>
    <label>Preview window start<input type="range" aria-label="Preview window start" step=".1"></label>
    <p class="hint" data-section-time></p><p class="hint tiny" role="status" data-section-status></p>
    <div class="actions"><button class="btn ghost" type="button" data-listen>▶ Listen</button><button class="btn ghost" type="button" data-cancel>Cancel</button><button class="btn primary" type="button" data-use>Use this section</button></div>`;
  const wave=dialog.querySelector('.mix-section-wave'),canvas=wave.querySelector('canvas'),
    marker=wave.querySelector('.mix-section-window'),head=wave.querySelector('.mix-section-head'),
    slider=dialog.querySelector('input'),time=dialog.querySelector('[data-section-time]'),
    status=dialog.querySelector('[data-section-status]'),listen=dialog.querySelector('[data-listen]');
  const span=Math.max(.001,song.end-song.start);
  slider.min=String(song.start);slider.max=String(limit);slider.value=String(at);
  const stop=()=>{
    serial++;request?.abort();request=null;audio?.pause();audio=null;
    if(url)URL.revokeObjectURL(url);url=null;head.hidden=true;listen.textContent='▶ Listen';
  };
  const update=()=>{
    marker.style.left=100*(at-song.start)/span+'%';
    marker.style.width=100*length/span+'%';
    slider.value=String(at);
    slider.setAttribute('aria-valuetext',clock(at)+' – '+clock(at+length));
    time.textContent=clock(at)+' – '+clock(at+length)+' · '+clock(length);
  };
  const draw=()=>{
    if(!dialog.isConnected)return;
    const width=Math.max(1,wave.clientWidth),height=Math.max(1,wave.clientHeight),ratio=devicePixelRatio||1;
    canvas.width=width*ratio;canvas.height=height*ratio;
    const ctx=canvas.getContext('2d');ctx.scale(ratio,ratio);ctx.clearRect(0,0,width,height);
    const data=sessionWave.data;
    ctx.fillStyle='#a3a3aa';
    if(!data?.peaks){ctx.fillRect(0,height/2,width,1);return;}
    for(let x=0;x<width;x++){
      const start=song.start+x/width*span,end=song.start+(x+1)/width*span;
      let peak=0;
      for(let j=Math.floor(start/data.step);j<=Math.floor(end/data.step);j++)peak=Math.max(peak,data.peaks[j]||0);
      const h=Math.max(1,peak/255*(height-10));ctx.fillRect(x,(height-h)/2,1,h);
    }
  };
  const audition=async()=>{
    stop();const generation=serial;
    request=new AbortController();listen.textContent='■ Stop';status.textContent='Loading session guide…';
    try{
      const end=Math.min(song.end,at+Math.min(length,12));
      const q=new URLSearchParams({start:at.toFixed(2),end:end.toFixed(2)});
      const response=await fetch(`/montara/session/${fullSession.id}/listen?${q}`,{cache:'no-store',signal:request.signal});
      if(!response.ok||!(response.headers.get('Content-Type')||'').startsWith('audio/ogg'))throw Error('Could not load guide audio.');
      const blob=await response.blob();
      if(generation!==serial)return;
      if(blob.size>SONG_LISTEN_MAX_BYTES)throw Error('Guide audio is too large.');
      url=URL.createObjectURL(blob);audio=new Audio(url);head.hidden=false;
      const origin=at;audio.addEventListener('timeupdate',()=>{if(generation===serial)head.style.left=100*(origin+audio.currentTime-song.start)/span+'%';});
      audio.addEventListener('ended',()=>{if(generation===serial)stop();},{once:true});
      await audio.play();if(generation===serial)status.textContent='Listening to the session guide (not the mastered mix).';
    }catch(error){if(generation===serial){stop();status.textContent=error.message;}}
  };
  const select=event=>{
    const rect=wave.getBoundingClientRect();
    if(!rect.width)return;
    at=Math.min(limit,Math.max(song.start,song.start+(event.clientX-rect.left)/rect.width*span));
    at=Math.min(limit,Math.max(song.start,Math.round(at*10)/10));update();
  };
  let pointer=null;
  wave.addEventListener('pointerdown',event=>{
    if(event.button!==0)return;
    stop();pointer=event.pointerId;wave.setPointerCapture(pointer);select(event);
  });
  wave.addEventListener('pointermove',event=>{if(pointer===event.pointerId)select(event);});
  wave.addEventListener('pointerup',event=>{if(pointer!==event.pointerId)return;pointer=null;select(event);void audition();});
  wave.addEventListener('pointercancel',()=>{pointer=null;stop();});
  slider.addEventListener('input',()=>{stop();at=Number(slider.value);update();});
  listen.addEventListener('click',()=>{if(audio||request)stop();else void audition();});
  return new Promise(resolve=>{
    let selection=null;
    dialog.querySelector('[data-use]').addEventListener('click',()=>{selection=at;dialog.close();});
    dialog.querySelector('[data-cancel]').addEventListener('click',()=>dialog.close());
    dialog.addEventListener('close',()=>{stop();dialog.remove();resolve(selection);},{once:true});
    document.body.append(dialog);dialog.showModal();update();draw();
    void loadSessionWave().then(draw);
  });
}

// Audition a different moment of the song without resetting adjusted faders.
const nextMixSection=document.createElement('button');
nextMixSection.id='mixAnotherSection';
nextMixSection.type='button';
nextMixSection.className='btn ghost';
nextMixSection.textContent='Choose another section';
nextMixSection.hidden=true;
$('#mixBack').before(nextMixSection);
nextMixSection.addEventListener('click',async()=>{
  if(fullSession.busy || !fullSession.mixSong || !mix.plan?.tracks?.length)return;
  const songs=songList(),index=songs.findIndex(song=>song.id===fullSession.mixSong);
  if(index<0)return;
  const song=songs[index],last=fullSession.mixPreviewAt?.[song.id];
  const at=await chooseMixerSection(song,mix.plan.duration,last);
  if(at===null)return;
  fullSession.mixes[song.id]=mixChanges();
  delete fullSession.mixCache[song.id];
  stopMix();
  nextMixSection.disabled=true;
  try{await openSongMixer(index,at);}
  finally{nextMixSection.disabled=false;}
});

$('#sessionSongs').onclick = event => {
  const master = event.target.closest('[data-song-master]');
  if (master) {
    const song=songList()[Number(master.dataset.songMaster)];
    const result=fullSession.data.results?.find(r=>r.id===song.id &&
      Math.abs(r.start-song.start)<.01 && Math.abs(r.end-song.end)<.01);
    if(!result)return toast('This song has not been mastered yet.',true);
    stopSongPreview();
    if(fullSession.finalMaster)fullSession.finalMaster.pause();
    fullSession.finalMaster=new Audio('/montara/session/'+fullSession.id+'/result/'+song.id);
    fullSession.finalMaster.play().catch(err=>toast(err.message,true));
    return;
  }
  const play = event.target.closest('[data-song-play]');
  if (play) return playSong(Number(play.dataset.songPlay));
  const confirm = event.target.closest('[data-song-confirm]');
  if (confirm) return confirmSong(Number(confirm.dataset.songConfirm));
  const mixer = event.target.closest('[data-song-mixer]');
  if (mixer) return openSongMixer(Number(mixer.dataset.songMixer));
  const split = event.target.closest('[data-song-split]'), remove = event.target.closest('[data-song-remove]');
  if (!split && !remove) return;
  const songs = songList().map(s => ({...s})), index = Number((split || remove).dataset[split ? 'songSplit' : 'songRemove']);
  if (split) {
    const song = songs[index], middle = Math.round((song.start + song.end) / 2 * 10) / 10;
    if (song.end - song.start < 2) return toast('This song is too short to split.');
    const requested = window.prompt('Split ' + song.name +
      ' at concert time (mm:ss or hh:mm:ss). Listen first; not an automatic detection.',
      clock(middle));
    if (requested === null) return;
    const splitTime = parseConcertSplitTime(requested);
    if (!Number.isFinite(splitTime) || splitTime <= song.start + 1 || splitTime >= song.end - 1) {
      return toast('Choose a time between ' + clock(song.start + 1) +
        ' and ' + clock(song.end - 1) + '.', true);
    }
    songs.splice(index, 1, {...song, end: splitTime, confirmed: false}, {...song, id: undefined, start: splitTime, name: `${song.name} · 2`, confirmed: false});
  } else songs.splice(index, 1);
  // Songs are numbered by position on the server: keep each saved mix with its song.
  const mixes = {};
  songs.forEach((song, j) => { if (song.id !== undefined && fullSession.mixes[song.id]) mixes[j + 1] = fullSession.mixes[song.id]; song.id = j + 1; });
  fullSession.mixes = mixes;
  drawSessionSongs(songs);
};

$('#sessionMix').onclick = () => {
  if(!fullSession.forVideo){
    const songs=songList();
    if(sessionSongFlow(fullSession.data,fullSession.mixes,false).openMixer)return openSongMixer(0);
    return renderFullSession();
  }
  const selected=songList().filter(song=>song.selected);
  if(selected.length!==1)return toast('Choose one song for this video.',true);
  return openSongMixer(songList().findIndex(song=>song.id===selected[0].id));
};

// A track detection found empty can be brought back (the excerpts are cut again).
$('#sessionEmpty').addEventListener('click', async event => {
  const button = event.target.closest('[data-include-track]');
  if (!button) return;
  button.disabled = true;
  try {
    const data = await api(`/montara/session/${fullSession.id}/include`, { file: button.dataset.includeTrack });
    fullSession.data.empty_tracks = data.empty_tracks; fullSession.mixCache = {};
    drawSessionSongs();
  } catch (error) { button.disabled = false; toast(error.message, true); }
});

// The changes made in the mixer, relative to its automatic mix: nothing else travels.
function mixChanges() {
  const changes = {
    faders: Object.fromEntries(mix.plan.tracks.map(t => [t.file, Number(t.fader_db || 0) - Number(t.auto_fader_db ?? t.fader_db ?? 0)]).filter(([, v]) => Math.abs(v) > .05)),
    mutes: Object.fromEntries(mix.plan.tracks.filter(t => Boolean(t.mute) !== Boolean(t.auto_mute ?? t.mute)).map(t => [t.file, Boolean(t.mute)])),
  };
  // Store the EXACT automatic audible level (auto makeup + auto fader).
  // The render engine accepts a makeup baseline and a manual fader offset.
  // Omitting the second automatic level term made voices, bass and drums
  // drift even though the user's fader moves were applied correctly.
  // The new full-song DSP uses the effective automatic gain as its frozen
  // baseline, then applies only the manually changed fader difference.
  changes.base_gains=Object.fromEntries(mix.plan.tracks.map(t=>[
    t.file,Number(t.auto_fader_db||0)]));
  // Explicitly include OFF for every channel: the browser preview has no
  // hidden automatic reverb/delay. The final DSP must disable vendor sends
  // that the user never heard, and mix only the effects they switched ON.
  changes.effects=Object.fromEntries(mix.plan.tracks.map(t=>[
    t.file,Object.fromEntries(['reverb','delay'].map(key=>[key,
      t.fx?.[key]?.enabled?Number(t.fx[key].amount)/100:0]))]));
  const eq = eqChanges();
  if (Object.keys(eq).length) changes.eq = eq;
  const pans=panChanges();
  if(Object.keys(pans).length)changes.pans=pans;
  return changes;
}

// "Save mix for this song" in the mixer: keep the changes, back to the list.
// The same changes on every song (each keeps its own automatic mix underneath).
$('#mixAll').addEventListener('click',async()=>{
  if(fullSession.busy)return;
  stopMix();
  const changes=mixChanges(),songs=songList();
  const button=$('#mixAll'),label=button.textContent;button.disabled=true;$('#useMix').disabled=true;$('#mixBack').disabled=true;nextMixSection.disabled=true;button.textContent='Saving all '+songs.length+' songs…';
  try{
    const saved=await sessionRequest('/montara/session/'+fullSession.id+'/save-mix',
      {windows:songs.map(song=>({song:song.id,window:[song.start,song.end]})),mix:changes,mixer_job:mix.job});
    for(const song of songs){
      if(JSON.stringify(fullSession.mixes[song.id])!==JSON.stringify(saved.saved_song_mixes[String(song.id)]))forgetSavedMixWave(song);
      fullSession.mixes[song.id]=saved.saved_song_mixes[String(song.id)];
    }
    fullSession.data.results=saved.results||[];
    show('sessionReview');drawSessionSongs();
    queueSavedAuditions(songs);
    toast('Mix settings saved for all '+songs.length+' songs. Preparing every saved preview in the background.');
  }catch(error){toast('Could not save every song: '+error.message,true);}
  finally{button.disabled=false;$('#useMix').disabled=false;$('#mixBack').disabled=false;nextMixSection.disabled=false;button.textContent=label;}
});

async function saveSongMix(){
  if(!fullSession.mixSong||!mix.plan?.tracks)return;
  const song= songList().find(item=>item.id===fullSession.mixSong);
  if(!song)return toast('Song selection changed. Reopen its Mixer.',true);
  stopMix();
  const changes=mixChanges(),job=mix.job;
  const button=$('#useMix'),label=button.textContent;button.disabled=true;$('#mixAll').disabled=true;$('#mixBack').disabled=true;nextMixSection.disabled=true;button.textContent='Saving mix…';
  try{
    // Preserve the exact user settings on the server BEFORE leaving the
    // mixer. Neither Confirm nor Ready can silently revert to rough audio.
    const saved=await sessionRequest('/montara/session/'+fullSession.id+'/save-mix',
      {song:song.id,window:[song.start,song.end],mix:changes,mixer_job:job});
    if(JSON.stringify(fullSession.mixes[song.id])!==JSON.stringify(saved.saved_song_mixes[String(song.id)]))forgetSavedMixWave(song);
    fullSession.mixes[song.id]=saved.saved_song_mixes[String(song.id)];
    fullSession.data.results=saved.results||[];
    if(fullSession.forVideo){
      show('sessionReview');drawSessionSongs();
      return renderFullSession(true);
    }
    show('sessionReview');
    drawSessionSongs();
    // Persist first and leave the mixer; the private worker admits at most
    // one deferred audition. Interactive preparation can stop that child.
    queueSavedAuditions([song],true);
    toast('Mix saved. Preparing the exact listening preview in the background.');
  }catch(error){
    toast('Mix was not saved: '+error.message,true);
  }finally{button.disabled=false;$('#mixAll').disabled=false;$('#mixBack').disabled=false;nextMixSection.disabled=false;button.textContent=label;}
}

async function renderFullSession(forVideo = false) {
  if(fullSession.cancelling)return;
  stopSongPreview();
  let songs = songList();
  // Export precisely the songs the user selected: no coercive select-all prompt.
  if (!songs.some(s => s.selected)) return toast('Select at least one song.', true);
  if (songs.filter(s => s.selected).length > 30) return toast('Choose at most 30 songs.',true);
  if(forVideo && songs.filter(s=>s.selected).length!==1)return toast('Choose one song for this video.',true);
  if (!confirmLongSongReview(songs)) return;
  // Explicit export click is the appropriate moment to recheck browser
  // loopback permission. Never silently route reviewed mixes to originals
  // merely because a background health probe could not reach Companion.
  if(fullSession.data.uses_previews){
    if(fullSession.exportChecking)return;
    fullSession.exportChecking=true;
    $('#sessionMix').disabled=true;
    try{
      const connected=await montaraCompanion.detect({userInitiated:true});
      if(!connected?.audio_preview){
        toast('Companion is not accessible from this browser. Allow local network access and retry export. No original audio was transferred.',true);
        return;
      }
      const needsMixer=!fullSession.data.cut_only&&songs.some(song=>song.selected&&
        !(fullSession.mixes?.[song.id]?.reference||fullSession.mixes?.[song.id]?.has_reference));
      if(needsMixer&&!montaraCompanion.localMixer()){
        toast('The local Mixer is not available. Reconnect Companion and retry. No original audio was transferred.',true);
        return;
      }
    }finally{fullSession.exportChecking=false;$('#sessionMix').disabled=false;}
  }
  $('#sessionMix').hidden = true;
  fullSession.cancelRequested = false;
  fullSession.exportRun = (fullSession.exportRun || 0) + 1;
  const first=songs.find(s=>s.selected);
  fullSession.localProgress = {[first.id]:{status:'working',phase:'checking',progress:0,
    tracks:(fullSession.data.track_files||[]).map(file=>({file,progress:0,active:false}))}};
  fullSession.localResults = [];
  clearSessionResults();
  fullSession.data.results = [];
  showSessionProgress({...fullSession.data, status: 'rendering', results: [], render_progress: {}});
  if(!forVideo) $('#sessionRender').scrollIntoView({block:'start',behavior:'instant'});
  try {
    // Save the boundaries first: the original ranges and the per-song mixes follow them.
    const saved = await sessionRequest(`/montara/session/${fullSession.id}/songs`, { songs });
    fullSession.data.songs = saved.songs.map((s, j) => ({ ...s, confirmed: songs[j]?.confirmed }));
    const ids = new Set(saved.songs.map(s => String(s.id)));
    const per_song = fullSession.data.cut_only ? {} : Object.fromEntries(Object.entries(fullSession.mixes).filter(([id]) => ids.has(String(id))));
    // Mixing starts at once: each song begins on the server as soon as its original ranges
    // arrive, while this computer keeps sending the next ones.
    // With the companion's local mixer, songs are mixed on this computer and only the MP3
    // travels; any song it cannot do (reference, no original here, error) goes to the server.
    const selected = saved.songs.filter(s => s.selected);
    const serverSongs = await mixSongsLocally(selected, per_song);
    if (fullSession.cancelRequested) { showSessionProgress({...fullSession.data, status: 'cancelled'}); return; }
    // Queue ALL needed windows before starting the server render. Otherwise
    // a single dropped GET /originals halfway through the list leaves an
    // active render waiting for ranges that were never queued.
    // Fetch the entire reviewed selection in ONE owner-authenticated RPC,
    // rather than 22-30 GETs competing with hundreds of upload requests.
    // Group the windows by song, and let the existing uploader continue
    // asynchronously while the server mixes already-arrived songs.
    await queueAllSongOriginals(serverSongs);
    const started = await sessionRequest(`/montara/session/${fullSession.id}/render`, { songs: saved.songs, per_song, long_songs_reviewed: true });
    const data = await waitSession(started);
    checkSessionCancel();
    if (forVideo) {
      const song = data.songs.find(s=>s.selected);
      const master = await api(`/montara/session/${fullSession.id}/video-master`, {song:song.id});
      state.mixMaster = master.master;
      state.mixDownload=`/montara/session/${fullSession.id}/result/${song.id}?download=1`;
      fullSession.active = false;
      range.start = 0; range.end = null;
      await registerProject({mixed:true});
      return;
    }
    $('#sessionStatus').textContent = data.status==='partial' ?
      data.error || 'Some songs failed; completed masters are ready.' :
      'Your selected songs are ready.';
    if(data.status==='partial')toast($('#sessionStatus').textContent,true);
    drawSessionResults(data);
    drawSessionSongs();
    // Copy the finished MP3s to the folder selected on Continue. This runs
    // separately from Download, which always chooses its own destination.
    void syncSessionMastersToProject(data);
  } catch (error) {
    if(!fullSession.cancelRequested){
      showSessionProgress({...fullSession.data,status:'failed',error:error.message});
      toast(error.message,true);
    }
  }
  finally { fullSession.busy = false; $('#sessionBack').disabled = false; $('#sessionCancel').hidden = true; $('#sessionMix').hidden = false; }
}

// ---------- songs mixed on this computer (companion local mixer) ----------
// Returns the songs the server still has to mix.
async function mixSongsLocally(songs, perSong) {
  if (fullSession.data.cut_only || !fullSession.data.uses_previews) return songs;
  const first=songs[0];
  if(first && fullSession.localProgress[first.id]){
    fullSession.localProgress[first.id].phase='locating';paintSessionRender(fullSession.data);
  }
  // The export click already checked permission. Reuse verified capability;
  // do not overwrite it with a silent permission-unknown background probe.
  checkSessionCancel();
  const mixer = montaraCompanion.localMixer();
  if (!mixer) {
    if(songs.some(song=>!(perSong[song.id]?.reference||perSong[song.id]?.has_reference)))
      throw new Error('Local Mixer unavailable. Original transfers were not started. Reconnect Companion and retry.');
    return songs;
  }
  const left = [], uploads = [];
  let warned = false, compatibilityError = false, reviewedLocalError = null;
  for (const song of songs) {
    if (fullSession.cancelRequested) break;
    const mix = perSong[song.id] || {};
    // References still require the server. Pans and baseline are taken
    // from the pinned, server-owned plan passed through the installed helper.
    if (mix.reference || mix.has_reference) { left.push(song); continue; }
    const reviewed = Object.keys(mix.base_gains||{}).length > 0 || Object.keys(mix.pans||{}).length > 0;
    $('#sessionStatus').textContent = fullSession.forVideo ? 'Mixing and mastering your song…' : 'Mixing songs…';
    fullSession.localProgress[song.id] = {status: 'working', phase:'plan', progress: 0, tracks:(fullSession.data.track_files||[]).map(file=>({file,progress:0,active:false}))};
    paintSessionRender(fullSession.data);
    $('#sessionWorking').hidden = false;
    try {
      const query = new URLSearchParams({ song: song.id, start: song.start, end: song.end, name: song.name || '' });
      const plan = await api(`/montara/session/${fullSession.id}/local-plan?${query}`);
      checkSessionCancel();
      const baseline = plan.base_gains || {};
      const baselineMatches = Object.keys(baseline).length === Object.keys(mix.base_gains||{}).length &&
        Object.entries(baseline).every(([file, gain]) => mix.base_gains?.[file] === gain);
      const pans=plan.pans||{}, expectedPans=mix.pans||{};
      const pansMatch=Object.keys(pans).length===Object.keys(expectedPans).length &&
        Object.entries(pans).every(([file,value])=>expectedPans[file]===value);
      if (plan.mixer !== mixer || (reviewed && !plan.adapter) || !baselineMatches || !pansMatch ||
          (plan.adapter && plan.adapter !== montaraCompanion.localMixerAdapter())) {
        console.info('Companion Mixer or adapter differs; original transfers not started.');
        compatibilityError = true;
        delete fullSession.localProgress[song.id]; break;
      }
      fullSession.localProgress[song.id].tracks = plan.tracks.map(t => ({file: t.file, progress: 0, active: true}));
      paintSessionRender(fullSession.data);
      fullSession.mixAbort=new AbortController();
      fullSession.mixPromise=montaraCompanion.mixSong(plan, mix, progress => {
        if(fullSession.cancelRequested)return;
        fullSession.localProgress[song.id] = progress;
        paintSessionRender(fullSession.data);
      },fullSession.mixAbort.signal);
      const {blob,seconds}=await fullSession.mixPromise;
      checkSessionCancel();
      fullSession.localProgress[song.id]={status:'working',phase:'persisting',progress:0,media_verified:true,tracks:plan.tracks.map(t=>({file:t.file,progress:1,active:false}))};
      paintSessionRender(fullSession.data);
      const name = `${(song.name || 'Song').replace(/[^\w .-]/g, '_')}.mp3`;
      // The next song is mixed while this MP3 uploads.
      uploads.push((async () => {
        let uploadId = null;
        await sendResumableUpload(new File([blob], name, { type: 'audio/mpeg' }), () => {}, id => { uploadId = id; },()=>fullSession.cancelRequested);
        checkSessionCancel();
        await sessionRequest(`/montara/session/${fullSession.id}/local-result`, { song: song.id, window: plan.window, upload_id: uploadId, mixer: plan.mixer, adapter: plan.adapter, seconds, mix });
        fullSession.localProgress[song.id] = {status: 'ready', progress: 1, tracks: plan.tracks.map(t => ({file: t.file, progress: 1}))};
        fullSession.localResults.push(song);
        drawSessionResults({results: fullSession.localResults}, {[song.id]: blob});
        paintSessionRender(fullSession.data);
      })().catch(error => { if(!fullSession.cancelRequested){console.warn('local result upload failed', error); if(reviewed) reviewedLocalError=error; else left.push(song);} }));
    } catch (error) {
      if(fullSession.cancelRequested)break;
      console.warn('local mix failed', song.name, error);
      if (!warned) toast('Retrying the mix…');
      warned = true;
      if(reviewed) reviewedLocalError=error; else left.push(song);
      delete fullSession.localProgress[song.id];
    }
  }
  await Promise.all(uploads);
  if (compatibilityError) throw new Error('Local Mixer needs a compatible runtime. Original transfers were not started. Update the local Mixer and retry.');
  if(reviewedLocalError) throw new Error('Local reviewed mix failed. Original transfers were not started. Retry the local mix. '+(reviewedLocalError.message||''));
  return songs.filter(song => left.includes(song));
}

// ---------- original ranges, sent in the background ----------
// Tracks sent as light previews: the export uses the originals, but only the song ranges.
// A confirmed song starts sending at once, while the person keeps editing the others.
const uploader = { queue: [], seen: new Set(), running: false, done: 0, total: 0, bytes: 0, started: 0, byWindow: {}, byTrack: new Map(), failures: new Map() };
const windowKey = song => `${Number(song.start).toFixed(3)}-${Number(song.end).toFixed(3)}`;
const transferTrackKey=(window,file)=>fullSession.id+':'+window.map(v=>Number(v).toFixed(3)).join('-')+'@'+file;
function setTransferTrack(w,phase,progress=0){
  uploader.byTrack.set(transferTrackKey(w.window,w.file),{phase,progress,active:['preparing','sending','registering'].includes(phase)});
}
function transferTracksFor(song,files){
  const tracks=files.map(file=>({file,...(uploader.byTrack.get(transferTrackKey([song.start,song.end],file))||{})}));
  return tracks.some(t=>t.phase)?tracks:null;
}

// Queue the original ranges of one song window. Ranges belong to their window, never to a song
// number, so a split or a removed song never invalidates what is already queued or sent.
// GET is safe to retry: a long multi-song export must not collapse because
// one private Owner RPC is interrupted by a tunnel/worker transient.
async function fetchOriginalWindows(song, attempts=6){
  const query=new URLSearchParams({song:song.id,start:song.start,end:song.end,name:song.name||''});
  const path=`/montara/session/${fullSession.id}/originals?${query}`;
  let error;
  for(let attempt=0;attempt<attempts;attempt++){
    checkSessionCancel();
    try{
      const data=await api(path);
      if(!Array.isArray(data.originals))
        throw new Error('Montara returned invalid original ranges.');
      return data.originals;
    }catch(exc){
      error=exc;
      // Permanent validation errors are never cured by retries.
      if(/Request failed \(4(?:00|01|03|04|09|22)\)/.test(exc.message||''))throw exc;
      if(attempt===attempts-1)break;
      $('#sessionStatus').textContent='Reconnecting original audio for song '+song.id+
        ' · attempt '+(attempt+2)+'/'+attempts;
      await new Promise(resolve=>setTimeout(resolve,Math.min(8000,1000*2**attempt)));
    }
  }
  throw new Error('Could not retrieve original ranges for song '+song.id+
    ' after '+attempts+' attempts. Your completed uploads remain saved. '+
    (error?.message||''));
}

// The existing GET /originals route returns *all selected* song windows.
// One bounded request eliminates the per-song GET storm that was failing
// on the last song while 100+ upload chunks were already in progress.
async function queueAllSongOriginals(songs){
  if(!songs.length)return;
  let all,error;
  const path=`/montara/session/${fullSession.id}/originals`;
  for(let attempt=0;attempt<8;attempt++){
    checkSessionCancel();
    try{
      const response=await api(path);
      if(!Array.isArray(response.originals))
        throw new Error('Invalid original audio inventory.');
      all=response.originals;
      break;
    }catch(exc){
      error=exc;
      if(/Request failed \(4(?:00|01|03|04|09|22)\)/.test(exc.message||''))
        throw exc;
      if(attempt===7)break;
      $('#sessionStatus').textContent='Reconnecting original audio inventory · '+
        (attempt+2)+'/8';
      await new Promise(resolve=>setTimeout(resolve,Math.min(12000,1000*2**attempt)));
    }
  }
  if(!all)throw new Error('Could not retrieve the original audio inventory. '+
    'Already transferred song ranges remain saved. '+(error?.message||''));
  const selected=new Set(songs.map(s=>s.id));
  const grouped=new Map(songs.map(s=>[s.id,[]]));
  for(const item of all){
    if(!Number.isInteger(item.song)||!selected.has(item.song)||
       !Array.isArray(item.window)||item.window.length!==2)
      continue;
    grouped.get(item.song).push(item);
  }
  for(const song of songs){
    checkSessionCancel();
    queueSongOriginalsFromInventory(song,grouped.get(song.id));
  }
}

function queueSongOriginalsFromInventory(song,originals){
  const tally = uploader.byWindow[windowKey(song)] ||= { done: 0, total: 0 };
  for (const w of originals) {
    const key = `${w.file}@${w.window.join('-')}`;
    if (uploader.seen.has(key)) continue;
    uploader.seen.add(key); tally.total++;
    if (w.received) { tally.done++; setTransferTrack(w,"ready",1); continue; }
    setTransferTrack(w,"queued"); uploader.queue.push(w); uploader.total++;
  }
  paintUploadState();
  runUploader();
}

async function queueSongOriginals(song) {
  const originals=await fetchOriginalWindows(song);
  queueSongOriginalsFromInventory(song,originals);
}

async function registerSentOriginal(w,uploadId){
  const endpoint=`/montara/session/${fullSession.id}/originals`;
  const body={song:w.song,window:w.window,file:w.file,upload_id:uploadId};
  try{
    await api(endpoint,body);
    return;
  }catch(error){
    // A POST can have been committed even if the HTTPS response was lost.
    // Check that very range before retrying; never assume it was not saved.
    for(let attempt=0;attempt<3;attempt++){
      try{
        const ranges=await fetchOriginalWindows({
          id:w.song,start:w.window[0],end:w.window[1],
          name:w.song_name||''
        },3);
        if(ranges.some(row=>row.file===w.file&&
          row.window[0]===w.window[0]&&row.window[1]===w.window[1]&&row.received))
          return;
        await api(endpoint,body);
        return;
      }catch(retry){
        if(attempt===2)throw retry;
        await new Promise(resolve=>setTimeout(resolve,700*(attempt+1)));
      }
    }
    throw error;
  }
}

async function runUploader() {
  if (uploader.running) return;
  uploader.running = true; fullSession.sending = true;
  uploader.started ||= performance.now();
  const failed = [];
  try {
    while (uploader.queue.length) {
      const w = uploader.queue.shift();
      setTransferTrack(w,"preparing");
      paintUploadState(w);
      try {
        const fast = montaraCompanion.canFastSegments();
        const blob = await montaraCompanion.segment(w.original, w.start, w.duration, fast ? 'opus' : 'lossless');
        uploader.bytes += blob.size;
        // Fast: Opus; lossless: FLAC, or WavPack for float originals (FLAC has no float).
        const ext = blob.type === 'audio/ogg' ? '.wav.hq.opus' : blob.type === 'audio/x-wavpack' ? '.wav.wv' : '.wav.flac';
        const name = `${w.file.replace(/\.wav$/i, '')}${ext}`;
        let uploadId = null;
        setTransferTrack(w,"sending"); paintUploadState(w);
        await sendResumableUpload(new File([blob], name, { type: blob.type || 'audio/flac' }), (fraction,phase) => {
          setTransferTrack(w,phase?'registering':'sending',Math.min(.99,Math.max(0,fraction)));
          paintUploadState(w);
        }, id => { uploadId = id; });
        setTransferTrack(w,"registering",.99); paintUploadState(w);
        await registerSentOriginal(w,uploadId);
        setTransferTrack(w,"ready",1);
        uploader.done++;
        uploader.failures.delete(`${w.file}@${w.window.join('-')}`);
        const tally = uploader.byWindow[w.window.map(Number).map(v => v.toFixed(3)).join('-')];
        if (tally) tally.done++;
        paintUploadState();
      } catch (error) {
        // Do not discard the queue because three individual tracks fail:
        // retry each range up to five times with a bounded backoff.
        const key=`${w.file}@${w.window.join('-')}`;
        const tries=(uploader.failures.get(key)||0)+1;
        uploader.failures.set(key,tries);
        console.warn('original range failed', w.file, w.window, 'attempt',tries,error);
        if(tries<5&&!fullSession.cancelRequested){
          setTransferTrack(w,'queued');
          uploader.queue.push(w);
          $('#sessionUpload').textContent='Retrying original audio · attempt '+(tries+1)+'/5';
          await new Promise(resolve=>setTimeout(resolve,Math.min(10000,1000*2**(tries-1))));
        }else{
          setTransferTrack(w,'failed');
          failed.push(w);
          uploader.seen.delete(key);
          uploader.total--;
        }
      }
    }
    if(failed.length)
      toast(failed.length+' original audio range(s) could not be delivered. '+
        'Already completed songs are retained; retry export to resume.',true);
  } finally {
    uploader.running = false; fullSession.sending = false;
    paintUploadState();
  }
}

function paintUploadState(current = null) {
  const line = $('#sessionUpload');
  if (!line) return;
  line.textContent = uploader.total ?
    'Original audio: '+uploader.done+' / '+uploader.total+
    ' song-track ranges transferred'+(uploader.running?' · sending…':'') : '';
  (fullSession.data?.songs || []).forEach((song, i) => paintConfirm(i));
  if(fullSession.data?.status==='rendering')paintSessionRender(fullSession.data);
}

// The Confirm control of one song: Confirm → Confirming… → Confirmed · Sending n/m → Confirmed · Ready.
function paintConfirm(i) {
  const song = songList()[i], tag = document.querySelector(`[data-confirm-state="${i}"]`), button = document.querySelector(`[data-song-confirm="${i}"]`);
  if (!song || !tag || !button) return;
  const tally = uploader.byWindow[windowKey(song)];
  button.hidden = Boolean(song.confirmed || song.confirming);
  tag.classList.toggle('done', Boolean(song.confirmed));
  tag.textContent = song.confirming ? 'Confirming…' : !song.confirmed ? ''
    : !tally || !tally.total || tally.done >= tally.total ? (tally?.total ? 'Confirmed · ready' : 'Confirmed')
    : `Confirmed · sending ${tally.done}/${tally.total}`;
}

// Confirm fixes the window in the UI. Compact-preview originals are queued only
// once export has established that this song needs the server Mixer.
async function confirmSong(i) {
  const song = songList()[i];
  if (!song || song.confirming || song.confirmed) return;
  song.confirming = true; paintConfirm(i);
  try {
    // Decide the execution route at export, after the reviewed mix is known.
    // A compatible local mix must never queue speculative originals.
    if (!fullSession.data.uses_previews) await queueSongOriginals(song);
    song.confirmed = true;
    if(fullSession.mixes?.[song.id])queueSavedAuditions([song]);
  } catch (error) { toast(error.message, true); }
  finally { song.confirming = false; paintConfirm(i); }
}

// Compact Previews: one accessible row per song, with evenly distributed
// per-stem progress and an in-row MP3 action. The existing authenticated
// downloader and cached results are reused without altering export logic.
// A single MP3 audio element already exists for every completed song in the
// legacy result cache. These rows only CONTROL it: never decode/download twice.
function sessionPreviewEntry(song) {
  return sessionResultCache.get(`${fullSession.id}:${fullSession.exportRun || 0}:${song.id}:${song.start}:${song.end}`);
}
function sessionPreviewUpdatePlayer(song) {
  const row = $('#sessionBars')?.querySelector(`[data-preview-song="${song.id}"]`);
  if (!row) return;
  const entry = sessionPreviewEntry(song);
  const audio = entry?.audio;
  const play = row.querySelector('[data-preview-play]');
  const seek = row.querySelector('[data-preview-seek]');
  const time = row.querySelector('[data-preview-time]');
  if (!play || !seek || !time) return;
  const available = Boolean(entry?.loaded && audio?.src);
  const duration = Number.isFinite(audio?.duration) && audio.duration > 0 ? audio.duration : Math.max(0, song.end - song.start);
  const current = Math.min(duration, Math.max(0, Number(audio?.currentTime) || 0));
  const progress = duration > 0 ? current / duration : 0;
  play.disabled = !available;
  play.textContent = available && audio && !audio.paused ? 'Ⅱ' : available ? '▶' : '…';
  play.setAttribute('aria-label', `${audio && !audio.paused ? 'Pause' : 'Play'} ${song.name}`);
  seek.tabIndex = available ? 0 : -1;
  seek.setAttribute('aria-disabled', String(!available));
  seek.setAttribute('aria-valuenow', String(Math.round(progress * 100)));
  seek.setAttribute('aria-valuetext', `${clock(current)} of ${clock(duration)}`);
  seek.style.setProperty('--play-position', `${Math.round(progress * 1000) / 10}%`);
  time.textContent = available ? `${clock(current)} / ${clock(duration)}` : 'Loading preview…';
}
function sessionPreviewBindAudio(song) {
  const entry = sessionPreviewEntry(song);
  if (!entry?.audio || entry.previewBound) return;
  entry.previewBound = true;
  const audio = entry.audio;
  // Keep one musical preview playing at a time, but never disrupt exporting.
  audio.addEventListener('play', () => {
    for (const value of sessionResultCache.values()) {
      if (value.audio !== audio && !value.audio.paused) value.audio.pause();
    }
  });
  for (const type of ['timeupdate','durationchange','loadedmetadata','play','pause','ended']) {
    audio.addEventListener(type, () => sessionPreviewUpdatePlayer(song));
  }
}
async function sessionPreviewToggle(song) {
  const entry = sessionPreviewEntry(song);
  if (!entry?.loaded || !entry.audio?.src) return;
  const audio = entry.audio;
  if (!audio.paused) audio.pause();
  else try { await audio.play(); }
  catch (error) { toast('Could not play this MP3: ' + error.message, true); }
  sessionPreviewUpdatePlayer(song);
}
function sessionPreviewSeek(song, proportion) {
  const entry = sessionPreviewEntry(song), audio = entry?.audio;
  if (!entry?.loaded || !audio?.src) return;
  const duration = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : Math.max(0, song.end - song.start);
  if (!duration) return;
  audio.currentTime = Math.max(0, Math.min(1, proportion)) * duration;
  sessionPreviewUpdatePlayer(song);
}
function sessionMixPhase(state) {
  return ({checking:'Checking saved mix',locating:'Locating local tracks',plan:'Recovering mix plan',
    preparing:'Preparing audio',mixing:'Mixing DSP',mastering:'Mastering',encoding:'Encoding MP3',
    ready:'Receiving mix',persisting:'Saving verified result'})[state.phase] || '';
}

function paintSessionRender(data) {
  const songs = (data.songs || []).filter(s => s.selected);
  const visible = songs.length && ['rendering','done','partial','failed'].includes(data.status);
  const root = $('#sessionRender');
  root.hidden = !visible;
  if (!visible) return;
  $('#sessionHint').hidden = true;
  $('#sessionProgress').hidden = true;
  $('#sessionEta').textContent = '';
  root.setAttribute('aria-label', 'Previews');
  const completed = new Map([...(data.results || []), ...(fullSession.localResults || [])].map(s => [String(s.id), s]));
  const states = {...fullSession.localProgress, ...data.render_progress};
  const signature = JSON.stringify(songs.map(s => [s.id,s.name,s.start,s.end,(states[s.id]?.tracks || data.track_files || []).map(t => t.file || t)]));
  const host = $('#sessionBars');
  if (root.dataset.signature !== signature) {
    root.dataset.signature = signature;
    host.innerHTML = songs.map(s => `<div class="session-preview-row" data-preview-song="${s.id}">
      <div class="session-preview-main" data-render-song="${s.id}" role="group" aria-label="${escapeHtml(s.name || 'Song '+s.id)}">
        <button class="session-preview-play" type="button" data-preview-play="${s.id}" disabled aria-label="Play ${escapeHtml(s.name || 'Song '+s.id)}">…</button>
        <div class="session-preview-seek" role="slider" tabindex="-1" aria-disabled="true" data-preview-seek="${s.id}" aria-label="Playback position: ${escapeHtml(s.name || 'Song '+s.id)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
          <span class="session-preview-name">${escapeHtml(s.name || 'Song '+s.id)}</span>
          <span class="session-preview-state" data-preview-state="${s.id}">Queued</span>
          <span class="session-preview-time" data-preview-time="${s.id}" hidden></span>
        </div>
        <button class="session-preview-mp3" type="button" data-preview-download="${s.id}" hidden aria-label="Download MP3: ${escapeHtml(s.name || 'Song '+s.id)}">↓ MP3</button>
      </div>
      <div class="session-preview-tracks" data-track-song="${s.id}" aria-label="Tracks for ${escapeHtml(s.name || 'Song '+s.id)}">
        ${(states[s.id]?.tracks || data.track_files || []).map(t => `<i role="progressbar" aria-label="${escapeHtml(s.name || 'Song '+s.id)} · ${escapeHtml(t.file || t)}" aria-valuemin="0" aria-valuemax="100"></i>`).join('')}
      </div>
    </div>`).join('');
    for (const song of songs) {
      const row = host.querySelector(`[data-preview-song="${song.id}"]`);
      row.querySelector('[data-preview-download]').addEventListener('click', () => {
        const result = [...(fullSession.data?.results || []), ...(fullSession.localResults || [])].find(r => String(r.id) === String(song.id));
        if (result) downloadSessionMasters([result],result);
      });
      row.querySelector('[data-preview-play]').addEventListener('click', () => sessionPreviewToggle(song));
      const seek = row.querySelector('[data-preview-seek]');
      seek.addEventListener('click', event => {
        const box = seek.getBoundingClientRect();
        if (box.width > 0) sessionPreviewSeek(song, (event.clientX - box.left) / box.width);
      });
      seek.addEventListener('keydown', event => {
        const entry = sessionPreviewEntry(song), audio = entry?.audio;
        if (!entry?.loaded || !audio) return;
        const duration = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : song.end-song.start;
        if (!duration) return;
        const keys = {'ArrowLeft':-5,'ArrowRight':5,'Home':-Infinity,'End':Infinity};
        if (!(event.key in keys)) return;
        event.preventDefault();
        const delta = keys[event.key];
        sessionPreviewSeek(song, delta === -Infinity ? 0 : delta === Infinity ? 1 : (audio.currentTime + delta) / duration);
      });
    }
    $('#sessionTrackBars').replaceChildren();
  }
  for (const song of songs) {
    const state = states[song.id] || {};
    const transferred=transferTracksFor(song,data.track_files||[]);
    const hasDSP=Boolean(state.tracks?.length);
    const transferOnly=!hasDSP && transferred;
    const ready = completed.has(String(song.id));
    const fraction = ready ? 1 : Math.min(.99, Math.max(0,Number(state.progress) || 0));
    const main = host.querySelector(`[data-render-song="${song.id}"]`);
    if (!main) continue;
    main.style.setProperty('--preview-progress', `${Math.round(fraction * 100)}%`);
    main.classList.toggle('complete',ready);
    main.classList.toggle('processing',!ready && state.status === 'working');
    const status = main.querySelector('[data-preview-state]');
    const phase=sessionMixPhase(state);
    const eta = ''; // DSP stages are not a wall-clock estimate.
    const received=transferred?.filter(t=>t.phase==='ready').length||0;
    const requested=transferred?.filter(t=>t.phase).length||0;
    status.textContent = ready ? '✓ Completed' : transferOnly ? (
      transferred.some(t=>t.phase==='failed')?'Retry needed':received===requested?'Audio received · waiting for mix':`Preparing audio · ${received}/${requested}`) : phase ? phase : state.status === 'working' ? `${Math.round(fraction * 100)}%${eta}` : state.status === 'error' || state.status === 'failed' ? 'Retry needed' : 'Queued';
    main.querySelector('[data-preview-download]').hidden = !ready;
    const time = main.querySelector('[data-preview-time]');
    time.hidden = !ready;
    const group = host.querySelector(`[data-track-song="${song.id}"]`);
    if (group) [...group.children].forEach((bar,i) => {
      const track = hasDSP ? state.tracks[i] : transferred?.[i];
      const value = ready || (hasDSP && state.media_verified && track?.progress===1) || (!hasDSP && track?.phase==='ready') ? 1 : Math.max(0,Math.min(.99,Number(track?.progress) || 0));
      bar.style.setProperty('--preview-progress', `${Math.round(value*100)}%`);
      bar.classList.toggle('complete',ready || value >= 1);
      bar.classList.toggle('processing',!ready && Boolean(track?.active));
      bar.setAttribute('aria-valuenow',String(Math.round(value*100)));
      bar.setAttribute('aria-valuetext',value===1?'Track processed':phase || 'Queued');
    });
    sessionPreviewBindAudio(song);
    sessionPreviewUpdatePlayer(song);
  }
}

// The private Owner URL must be fetched inside Montara (authenticated bridge).
// A bare link navigates without the Owner's CSRF and can return Not Found.
// Never buffer/download the entire >128 MiB concert ZIP; each MP3 is bounded
// and written separately to the destination explicitly chosen by the person.
const sessionDownloads={busy:false, saved:new Set(), project:null, projectSaving:false};
async function syncSessionMastersToProject(data){
  if(sessionDownloads.projectSaving||!state.localProject?.id||!data?.results?.length)
    return;
  const session=fullSession.id, project=state.localProject;
  sessionDownloads.projectSaving=true;
  let count=0;
  try{
    for(const song of [...data.results].sort((a,b)=>a.start-b.start)){
      if(session!==fullSession.id)return;
      const id=session+':'+song.id+':'+project.id;
      if(sessionDownloads.saved.has(id))continue;
      const pos=data.songs.findIndex(item=>item.id===song.id);
      const blob=await getSessionMasterBlob(song,session);
      await montaraCompanion.saveInProject(project.id,savedSongName(song,Math.max(pos,0)),blob);
      sessionDownloads.saved.add(id);
      count++;
    }
    if(count)toast('Saved '+count+' finished MP3s in the project folder: '+project.folder);
  }catch(error){
    console.warn('Local project master copy could not complete',error);
    toast('Your MP3s remain on the Montara server. Could not save to project folder: '+
      error.message+'. Use Download all to choose a destination.',true);
  }finally{sessionDownloads.projectSaving=false;}
}
const savedSongName=(song,index)=>
  String(index+1).padStart(2,'0')+' - '+
  (song.name||'Song').replace(/[^\w .-]/g,'_').trim().slice(0,65)+'.mp3';
async function getSessionMasterBlob(song,session){
  // The authenticated tunnel cannot reliably carry a multi-MB response in
  // one request. Verify bounded HTTP 206 ranges, with the same strict byte
  // accounting as the saved-mix preview. Never silently save a partial MP3.
  const size=1024*1024;
  const max=128*1024*1024;
  const endpoint='/montara/session/'+session+'/result/'+song.id+'?download=1';
  const chunks=[];
  let offset=0,total=null;
  while(total===null||offset<total){
    if(fullSession.id!==session)throw Error('The active session changed.');
    const end=offset+size-1;
    let response,err;
    for(let attempt=0;attempt<4;attempt++){
      try{
        response=await fetch(endpoint,{cache:'no-store',
          headers:{Range:'bytes='+offset+'-'+end}});
        if(response.status===503||response.status===429||response.status===502||response.status===504)
          throw new Error('Temporary private download interruption ('+response.status+').');
        break;
      }catch(error){
        err=error;
        if(attempt===3)throw new Error('Song '+song.id+' transfer interrupted at byte '+offset+': '+error.message);
        await new Promise(resolve=>setTimeout(resolve,750*(attempt+1)));
      }
    }
    if(response.status!==206)
      throw new Error('Song '+song.id+' did not return a verified byte range ('+response.status+').');
    const mime=response.headers.get('Content-Type')||'';
    if(!['audio/mpeg','audio/mp3','application/octet-stream'].some(t=>mime.startsWith(t)))
      throw new Error('Song '+song.id+' returned an invalid media type.');
    const match=/^bytes (\d+)-(\d+)\/(\d+)$/.exec(response.headers.get('Content-Range')||'');
    if(!match||Number(match[1])!==offset||Number(match[2])<offset||
       Number(match[2])>end||Number(match[3])>max||
       (total!==null&&Number(match[3])!==total))
      throw new Error('Song '+song.id+' returned an invalid audio range.');
    const bytes=await response.arrayBuffer();
    const length=Number(match[2])-offset+1;
    if(bytes.byteLength!==length||length<1)
      throw new Error('Song '+song.id+' returned an incomplete audio chunk.');
    total=Number(match[3]);
    chunks.push(bytes);
    offset+=length;
    $('#sessionStatus').textContent='Downloading '+song.name+' · '+
      Math.round(100*offset/total)+'%';
  }
  return new Blob(chunks,{type:'audio/mpeg'});
}
async function chooseSessionDownloadDestination(all,song){
  // A real user click is required for this native browser picker.
  if(all&&typeof window.showDirectoryPicker==='function'){
    const dir=await window.showDirectoryPicker({mode:'readwrite',id:'montara-session-download'});
    return {type:'directory',dir};
  }
  if(!all&&typeof window.showSaveFilePicker==='function'){
    const handle=await window.showSaveFilePicker({
      suggestedName:savedSongName(song,Math.max(0,fullSession.data.songs.findIndex(s=>s.id===song.id))),
      types:[{description:'MP3 audio',accept:{'audio/mpeg':['.mp3']}}]
    });
    return {type:'file',handle};
  }
  // Older browser or blocked native file APIs: Companion provides the OS
  // picker, not a silent download to the default Downloads directory.
  await montaraCompanion.detect();
  if(!montaraCompanion.info)
    throw new Error('Choose a supported browser (Chrome/Edge) or start Companion to select a download folder.');
  const project=await montaraCompanion.projectFolder(
    'Concert downloads '+new Date().toISOString().slice(0,10),[]);
  if(!project)throw new Error('No download folder was selected.');
  return {type:'companion',project};
}
async function saveSessionDownloadedFile(destination,name,blob){
  if(destination.type==='directory'){
    const file=await destination.dir.getFileHandle(name,{create:true});
    const writer=await file.createWritable();
    try{await writer.write(blob);await writer.close();}
    catch(error){await writer.abort().catch(()=>{});throw error;}
  }else if(destination.type==='file'){
    const writer=await destination.handle.createWritable();
    try{await writer.write(blob);await writer.close();}
    catch(error){await writer.abort().catch(()=>{});throw error;}
  }else{
    await montaraCompanion.saveInProject(destination.project.id,name,blob);
  }
}
async function downloadSessionMasters(songs,oneSong=null){
  if(sessionDownloads.busy)return toast('A download is already saving files.',true);
  const selected=oneSong?[oneSong]:songs;
  if(!selected.length)return toast('There are no finished MP3s to download.',true);
  const session=fullSession.id;
  sessionDownloads.busy=true;
  // Folder picker before fetch: never download 24 songs before user decides
  // where to save them. This destination is independent of project creation.
  let destination;
  try{destination=await chooseSessionDownloadDestination(!oneSong,selected[0]);}
  catch(error){sessionDownloads.busy=false;if(error?.name!=='AbortError')toast(error.message,true);return;}
  let saved=0;
  try{
    for(const song of selected){
      if(fullSession.id!==session)throw Error('The session changed. Reopen the saved session and retry.');
      const position=fullSession.data.songs.findIndex(s=>s.id===song.id);
      const name=savedSongName(song,Math.max(0,position));
      $('#sessionStatus').textContent='Saving MP3 '+(saved+1)+'/'+selected.length+' · '+song.name;
      const blob=await getSessionMasterBlob(song,session);
      await saveSessionDownloadedFile(destination,name,blob);
      sessionDownloads.saved.add(session+':'+song.id);
      saved++;
    }
    toast('Saved '+saved+' MP3'+(saved===1?'':'s')+' to the selected destination.');
    $('#sessionStatus').textContent='Downloaded '+saved+' of '+selected.length+' finished songs.';
  }catch(error){
    toast('Saved '+saved+' of '+selected.length+' MP3s. '+error.message+
      ' Retry Download to complete the remaining files.',true);
  }finally{sessionDownloads.busy=false;}
}

const sessionResultCache = new Map();
function clearSessionResults() {
  for (const entry of sessionResultCache.values()) {
    entry.controller.abort();
    entry.audio.pause();
    if (entry.url) URL.revokeObjectURL(entry.url);
  }
  sessionResultCache.clear();
  $('#sessionResults').replaceChildren();
  $('#sessionRender')?.querySelector('.session-download-all')?.remove();
}

function drawSessionResults(data, blobs = {}) {
  const container = $('#sessionResults'), session = fullSession.id;
  const songs = [...(data.results || [])].sort((a, b) => a.start - b.start);
  for (const song of songs) {
    const key = `${session}:${fullSession.exportRun || 0}:${song.id}:${song.start}:${song.end}`;
    if (sessionResultCache.has(key)) continue;  // never restart a playing/preloading song at a poll
    const row = document.createElement('div'); row.className = 'session-song session-result';
    row.dataset.result = String(song.id);
    const name = document.createElement('b'); name.textContent = song.name;
    const loading = document.createElement('button'); loading.className = 'song-play loading';
    loading.type = 'button'; loading.disabled = true; loading.textContent = '▶';
    loading.setAttribute('aria-label', `Loading ${song.name}`);
    const fill = document.createElement('progress'); fill.max = 1; fill.value = 0;
    fill.setAttribute('aria-label', `Loading ${song.name}`);
    const audio = document.createElement('audio'); audio.controls = true; audio.preload = 'auto'; audio.hidden = true;
    const link = document.createElement('button'); link.className = 'btn ghost small';
    link.type='button'; link.textContent = 'Download';
    link.addEventListener('click',()=>downloadSessionMasters([song],song));
    row.append(name, loading, fill, audio, link);
    const after = [...container.querySelectorAll('.session-result')].find(r => Number(r.dataset.start) > song.start);
    row.dataset.start = song.start;
    container.insertBefore(row, after || null);
    const entry = {audio, controller: new AbortController(), url: null, loaded: false, progress: 0};
    sessionResultCache.set(key, entry);
    const prepare = async () => {
      loading.disabled = true; loading.classList.add('loading');
      fill.hidden = false;
      try {
        let blob = blobs[song.id];
        if (!blob) {
          const response = await fetch(`/montara/session/${session}/result/${song.id}?v=${fullSession.exportRun || 0}`, {signal: entry.controller.signal, cache: 'no-store'});
          if (!response.ok) throw new Error('Could not load this song.');
          const total = Number(response.headers.get('Content-Length'));
          const reader = response.body.getReader(), chunks = []; let bytes = 0;
          for (;;) {
            const {done, value} = await reader.read(); if (done) break;
            chunks.push(value); bytes += value.byteLength;
            if (total) { fill.value = bytes / total; entry.progress = fill.value; } else fill.removeAttribute('value');
            paintSessionRender(fullSession.data);
          }
          blob = new Blob(chunks, {type: 'audio/mpeg'});
        }
        if (entry.controller.signal.aborted) return;
        entry.url = URL.createObjectURL(blob);
        // Only attach a complete local blob: play can no longer outrun the network.
        audio.src = entry.url; audio.load();
        entry.loaded = true; entry.progress = 1;
        audio.hidden = false; loading.hidden = true; fill.hidden = true;
        paintSessionRender(fullSession.data);
      } catch (error) {
        if (entry.controller.signal.aborted) return;
        loading.disabled = false; loading.classList.remove('loading'); loading.textContent = '↻';
        loading.setAttribute('aria-label', `Retry loading ${song.name}`); fill.hidden = true;
        loading.onclick = prepare;
      }
    };
    prepare();
  }
  let all = $('#sessionRender').querySelector('.session-download-all');
  if (container.querySelectorAll('.session-result').length > 1) {
    if (!all) {
      all = document.createElement('div'); all.className = 'session-song session-download-all';
      const button=document.createElement('button');
      button.type='button';button.className='btn primary small';
      button.textContent='Download all · choose folder';
      button.addEventListener('click',()=>{
        const available=[...(fullSession.data?.results||[])].sort((a,b)=>a.start-b.start);
        downloadSessionMasters(available);
      });
      all.replaceChildren(button);
      $('#sessionRender').prepend(all);
    }
  }
}

// Keep the exact session through a refresh; no rerun of detection or mixing.
addEventListener('pagehide',()=>{
  try {if(fullSession.active && fullSession.id)sessionStorage.setItem('montara-open-session',fullSession.id);else sessionStorage.removeItem('montara-open-session');} catch {}
});
document.addEventListener('DOMContentLoaded',()=>{
  try {if(sessionStorage.getItem('montara-open-session') && !sessionStorage.getItem('montara-open-edit')){
    clearTimeout(introTimer);state.platform='youtube';
    // The private bridge defers recovery probes until Footage is visible.
    // Enter that existing phase before resuming; otherwise hiding the intro
    // and waiting for its deferred probe leaves both sides waiting forever.
    show('footage');$('#sessionResume').click();
  }} catch {}
});

// MAIN-only: the pinned original HTML is intentionally immutable. Adjust
// the visible Project Name control without changing the project/file contract.
function installRequiredProjectName(){
  const field=document.getElementById('videoName');
  const button=document.getElementById('continueFootage');
  if(!field||!button)return;
  const label=field.closest('label');
  if(label){
    for(const node of [...label.childNodes]){
      if(node.nodeType===Node.TEXT_NODE && /Project name/i.test(node.textContent))
        node.textContent='';
    }
  }
  field.placeholder='Project Name';
  field.setAttribute('aria-label','Project Name');
  field.required=true;
  const originalRenderFiles=renderFiles;
  renderFiles=function(...args){
    const result=originalRenderFiles(...args);
    if(!field.value.trim())button.disabled=true;
    return result;
  };
  // Mode selection used to silently insert today's date as the project name.
  // Only clear for a new project; an existing edit can keep its actual name.
  document.addEventListener('click',event=>{
    if(!event.target?.closest?.('[data-audio-task], .mode[data-platform]'))return;
    if(state.projectId)return;
    queueMicrotask(()=>{
      if(state.projectId||document.getElementById('footage').hidden)return;
      field.value='';
      renderFiles();
    });
  });
  field.addEventListener('input',()=>renderFiles());
  // Safety net for keyboard/programmatic flows: blank names never reach
  // registerProject or any branch that may start a private worker.
  const originalRegisterProject=registerProject;
  registerProject=async function(...args){
    if(!field.value.trim()){
      toast('Enter a Project Name before continuing.',true);
      field.focus();
      renderFiles();
      return;
    }
    return originalRegisterProject(...args);
  };
  document.addEventListener('click',event=>{
    if(event.target?.closest?.('#continueFootage')&&!field.value.trim()){
      event.preventDefault();
      event.stopImmediatePropagation();
      toast('Enter a Project Name before continuing.',true);
      field.focus();
      renderFiles();
    }
  },true);
  renderFiles();
}
document.addEventListener('DOMContentLoaded',installRequiredProjectName);
