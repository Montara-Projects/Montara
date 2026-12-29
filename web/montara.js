// Montara web interface. Talks to the unchanged engine API at /api/v1 and to
// Montara's own small endpoints at /montara/*.
"use strict";

const MODES = { youtube: "Stage", reel: "Push", show: "Show" };
const SUBJECTS = [
  ["general", "Everyone / wide"], ["singer", "Singer"], ["drummer", "Drums"], ["pianist", "Keys"],
  ["guitarist", "Guitar"], ["bassist", "Bass"], ["audience", "Audience"],
];
// The engine's fixed 360 viewpoint slots; the person names them freely.
const VIEW_SLOTS = [
  ["full_stage", "Wide"], ["singer", "Singer"], ["drummer", "Drums"], ["pianist", "Piano"],
  ["left", "Left"], ["right", "Right"], ["audience", "Audience"],
];
// 360 zoom levels. Rectilinear views stop at 110°; wider ones use the engine's stereographic presets.
const ZOOMS = [
  ["super_close", "Super close", 70, "linear"],
  ["close", "Close", 90, "linear"],
  ["normal", "Normal", 110, "linear"],
  ["wide", "Wide", 140, "megaview"],
  ["ultra_wide", "Ultra wide", 170, "ultrawide"],
];
// Who a 360 view shows. The same person filmed by a camera and a 360 view must share
// one identity so the edit never shows them twice in a row.
const WHO = [["general", "Wide"], ["singer", "Singer"], ["drummer", "Drums"], ["pianist", "Keys"],
  ["guitarist", "Guitar"], ["bassist", "Bass"], ["audience", "Audience"]];
const WHO_WORDS = { stage: "general", wide: "general", everyone: "general", band: "general", singer: "singer", vocals: "singer",
  voice: "singer", drums: "drummer", drummer: "drummer", keys: "pianist", piano: "pianist", guitar: "guitarist",
  bass: "bassist", audience: "audience", crowd: "audience" };
const SLOT_WHO = { full_stage: "general", singer: "singer", drummer: "drummer", pianist: "pianist", audience: "audience" };
function whoOf(slot, view) {
  if (view?.who) return view.who;
  const word = String(view?.subject || "").trim().toLowerCase();
  return WHO_WORDS[word] || SLOT_WHO[slot] || "general";
}
// How a flat camera was filmed; the engine only scores steadiness on handheld cameras.
const guessRole = (f) => (/fixed|tripod|static/i.test(f.name) ? "fixed_rear" : "handheld");
const zoomOf = (view) => ZOOMS.reduce((best, z) => (Math.abs(z[2] - view.fov) < Math.abs(best[2] - view.fov) ? z : best), ZOOMS[2]);
const BOX_HELP = {
  youtube: [
    ["Videos", "Every camera of the same performance: phone, camera, 360. They don't need to start at the same time; Montara syncs them by sound."],
    ["Audio", "A finished master, or separate instrument and mic tracks for Montara to mix."],
    ["Not here", "Photos. Use Story for those (coming soon)."],
  ],
  reel: [
    ["Videos", "Any clips, as many as you like: each becomes short, punchy cuts."],
    ["Audio", "Optional: the song to cut on. Without it, the clips' own sound is used."],
    ["Not here", "Photos. Use Story for those (coming soon)."],
  ],
};

const state = {
  platform: null,
  audioTask: null,
  files: [],          // {id, name, kind: video|master|songs|ignored|uploading|error, path, progress, sample, projection}
  uploads: 0,
  projectId: null,
  polling: null,
  framesPoll: null,
  viewpoints: {},     // path -> {slot: {yaw, pitch, fov, subject, enabled}}
  subjects: {},       // path -> subject
  cameraMusicians: {version:1,musicians:[],cameras:{},views:{}},
  roles: {},          // path -> fixed_rear | handheld
  branding: "montara",
  hasLogo: false,
  syncExcluded: new Set(),
  automaticSyncReady: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];

async function api(path, body, extra = {}, waitedForCancel = false) {
  const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  Object.assign(options,extra);
  const url = path.startsWith("/montara") ? path : `/api/v1${path}`;
  let response;
  for (let attempt = 0; ; attempt++) {
    try { response = await fetch(url, options); break; }
    catch (error) {
      // A dropped connection (tunnel, Wi-Fi) is retried for reads; never resend a POST blindly.
      if (body === undefined && attempt < 2) { await new Promise((resolve) => setTimeout(resolve, 1500 * (attempt + 1))); continue; }
      console.warn('Montara request failed', url, error);
      throw new Error(`Lost the connection to Montara (${url.split('?')[0]}). Check that the server window is still open, then retry.`);
    }
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (!waitedForCancel && data.error?.code === 'wizard_busy' &&
        ['/wizard/projects/new','/wizard/prepare','/wizard/recover-sync'].includes(path)) {
      let previous = await api('/wizard/status');
      if (previous.status === 'cancelling') {
        toast('Stopping the previous preparation… Your saved project is safe.');
        const deadline = Date.now() + 60000;
        while (previous.status === 'cancelling' && Date.now() < deadline) {
          await new Promise(resolve => setTimeout(resolve, 500));
          previous = await api('/wizard/status');
        }
        if (!['running','cancelling'].includes(previous.status)) return api(path,body,extra,true);
      }
    }
    if(response.status===410 || location.hostname.endsWith('.vercel.run') && (response.status===401 || [502,503,504].includes(response.status) && !data.error)){
      showPausedPreview();throw new Error('Your preview paused. Reopen Montara to resume your saved project.');
    }
    if(window.MONTARA_PILOT_PLAN && response.status===413 && /upload|storage|allowance|file|project/i.test(data.error?.message||''))window.montaraPlanOffer?.(data.error.message);
    const error=new Error(data.error?.message || `Request failed (${response.status})`);error.code=data.error?.code;error.status=response.status;throw error;
  }
  if(body && /^\/show\/(narrator\/framing|captions\/(enabled|style)|scenes\/.+\/(overlays|decision)|review\/)/.test(path))document.dispatchEvent(new Event('montara:edit-saved'));
  return data;
}

function showPausedPreview(){
  const existing=document.querySelector('#pausedPreview');if(existing){if(!existing.open)existing.showModal();return;}
  const dialog=document.createElement('dialog');dialog.id='pausedPreview';dialog.className='cut-dialog';
  const title=document.createElement('h3');title.textContent='Your preview paused';
  const text=document.createElement('p');text.textContent='The test session stopped. Reopen Montara to resume your saved project, then check your last edit.';
  const link=document.createElement('a');link.className='btn primary';link.href='https://montara-tau.vercel.app/';link.textContent='Resume Montara';dialog.append(title,text,link);document.body.append(dialog);dialog.showModal();
}
function toast(text, error = false) {
  const el = $("#toast");
  el.textContent = text;
  el.className = "toast" + (error ? " err" : "");
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 5000);
}

function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

const STEP_ORDER = ["footage", "showSetup", "showStyle", "mix", "cameras", "making", "frames", "showReview", "captions", "result"];
// Steps that apply to this video: no Mix step without separate tracks, no Captions outside Pulse.
function stepApplies(step) {
  if(state.audioTask)return (state.audioTask==='master'?['footage','making','result']:['footage','mix','result']).includes(step);
  if (state.platform === "show") return ["footage", "making", "showReview", "result"].includes(step);
  if (step === "showReview") return false;
  if (step === "cameras") return !state.files.length || videos().length > 0;
  if (step === "mix") return mixerMode() && videos().length===0;
  if (step === "captions") return state.platform === "reel";
  return true;
}
let showNavigating=false;
// Reload keeps this tab’s saved navigation; new projects still create a new flow.
let navigationFlow = typeof history.state?.montaraFlow === 'string' ? history.state.montaraFlow : crypto.randomUUID();
let introTimer = null;
function finishIntro() {
  if (!$("#home").hidden) { resetFlow(); show("mode"); }
}
// Durable recovery complements Engine edit plans and the existing audio store.
const recovery = {project:null,revision:null,chain:Promise.resolve(),timer:null,last:null,step:null,restoring:false,captionProject:null,audio:null,mixProject:null};
function recoveryPhase(step, status, hasResult) {
  if (['running','cancelling'].includes(status)) return 'making';
  if (step==='captions' && hasResult) return 'captions';
  if (step==='result' && hasResult) return 'result';
  if (step==='frames' && ['waiting_review','done','completed'].includes(status)) return 'frames';
  if (step==='showReview' && ['waiting_show_review','done','completed'].includes(status)) return 'showReview';
  return ['footage','cameras','mix'].includes(step) ? step : (hasResult?'result':status==='waiting_review'?'frames':'footage');
}
function recoverySnapshot() {
  const value={step:recovery.step,audioTask:state.audioTask || null};
  if(recovery.project===state.projectId && recovery.audio)value.audio=recovery.audio;
  if(recovery.mixProject===state.projectId && mix.plan && mix.sources.length)value.audio={controls:collectAudioControls()};
  if(recovery.captionProject===state.projectId)value.captions={list:cap.list,style:cap.style,timed:cap.timed,title:$('#capTitle').value};
  return JSON.parse(JSON.stringify(value));
}
async function flushRecovery({closing=false}={}) {
  clearTimeout(recovery.timer);
  if(!state.projectId || recovery.restoring || !recovery.step)return;
  const project=state.projectId, value=recoverySnapshot(), serialized=JSON.stringify(value);
  if(recovery.last===project+serialized)return recovery.chain;
  recovery.chain=recovery.chain.catch(()=>{}).then(async()=>{
    if(recovery.project!==project){
      const current=await api('/wizard/editor-state');
      if(current.project_id!==project)throw Error('Project changed before saving. Reload your project.');
      recovery.project=project;recovery.revision=current.revision;
    }
    const saved=await api('/wizard/editor-state',{project_id:project,revision:recovery.revision,state:value},{keepalive:closing && serialized.length<55000});
    recovery.revision=saved.revision;recovery.last=project+serialized;
  });
  return recovery.chain;
}
function queueRecoverySave(step) {
  if(step && ['footage','cameras','frames','captions','mix','result','showReview'].includes(step))recovery.step=step;
  if(!state.projectId || recovery.restoring || !recovery.step)return;
  clearTimeout(recovery.timer);
  recovery.timer=setTimeout(()=>flushRecovery().catch(error=>toast(`Edits not saved: ${error.message}`,true)),350);
}
window.montaraFlushRecovery=async()=>{await flushRecovery();clearTimeout(audioSaveTimer);await saveAudioProject();await audioSaveQueue;};
const pageWork = {id:crypto.randomUUID(), project:null, timer:null};
function followPageWork(project) {
  clearInterval(pageWork.timer);
  pageWork.project = project;
  const heartbeat=()=>void api('/wizard/heartbeat', {project_id:project,page_id:pageWork.id}).catch(() => {});
  heartbeat();
  pageWork.timer = setInterval(heartbeat, 30000);
}
window.addEventListener('pagehide',()=>{
  void flushRecovery({closing:true}).catch(()=>{});
  clearInterval(pageWork.timer);
  if (!pageWork.project) return;
  const body = {project_id:pageWork.project,page_id:pageWork.id,if_idle:true};
  if (window.montaraCancelPageWork) window.montaraCancelPageWork(body);
  else void api('/wizard/cancel',body,{keepalive:true}).catch(()=>{});
});
window.addEventListener('beforeunload',e=>{
  if(state.projectId && !recovery.restoring && recovery.step && recovery.last!==state.projectId+JSON.stringify(recoverySnapshot())){void flushRecovery().catch(()=>{});e.preventDefault();e.returnValue='';}
});
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')void flushRecovery();});
for(const event of ['input','change','click','pointerup'])document.addEventListener(event,e=>{
  if(e.target.closest?.('#captions,#strips'))queueRecoverySave();
});

function rememberOpenEdit(id){
  if(!state.projectId || ['home','mode'].includes(id))return;
  queueRecoverySave(id);
  try {sessionStorage.setItem('montara-open-edit',JSON.stringify({
    project:state.projectId,platform:state.platform,step:id,name:$('#videoName').value,
    audioTask:state.audioTask,branding:state.branding,localProject:state.localProject,mixMaster:state.mixMaster,
    nativeJob:state.nativeExport?.id || state.lastNativeJob,
    files:state.files.filter(f=>f.path).map(({id,name,path,kind,small,original,projection,preview,duration,cameraType,usage})=>({id,name,path,kind,small,original,projection,preview,duration,cameraType,usage}))
  }));} catch {}
}
function show(id) {
  if (id !== "making" && !$("#making").hidden) $("#rangeAudio").pause();
  if (id !== 'footage' && trackAudition.audio) stopTrackAudition();
  rememberOpenEdit(id);
  clearTimeout(introTimer);
  stopFrameHover();
  document.body.classList.toggle("is-intro", id === "home");
  if (id === "home") introTimer = setTimeout(finishIntro, matchMedia("(prefers-reduced-motion: reduce)").matches ? 650 : 2450);
  if(state.platform==='show' && id!=='showReview'){$('#showSceneVideo').pause();clearTimeout(showEdit.previewTimer);showEdit.previewToken++;$('#showPreviewPart').disabled=false;showSmoothRequest++;$('#showLivePlay').disabled=false;if(['showSetup','showStyle'].includes(id))stopPolling();}
  const showStep=state.platform==='show' && ['showSetup','showStyle','making','showReview','result'].includes(id);
  $("#showNavigation").hidden=!showStep;
  $('#steps [data-step=footage]').textContent=state.audioTask?'Audio':'Footage';
  $('#steps [data-step=making]').textContent=state.audioTask==='master'?'Master':'Edit';
  $$("[data-show-step]").forEach(b=>b.classList.toggle('on',b.dataset.showStep===id));
  if (!showNavigating && !recovery.restoring) {
    const entry = {...history.state, montaraStep:id, montaraFlow:navigationFlow,
      montaraPlatform:state.platform, montaraProject:state.projectId, montaraQuestion:modeQuestion, montaraMaster:state.audioTask==='master'?state.masterId:null};
    if (id === 'home' || history.state?.montaraFlow !== navigationFlow || history.state?.montaraStep === 'home' ||
        (history.state?.montaraStep === 'making' && ['frames','result','showReview'].includes(id))) {
      history.replaceState(entry, '', location.href);
    } else if (history.state?.montaraStep !== id) {
      history.pushState(entry, '', location.href);
    }
  }
  $$(".screen").forEach((s) => { s.hidden = s.id !== id; });
  const inFlow = STEP_ORDER.includes(id) || id === "failed" || id === "mode";
  $("#steps").hidden = !inFlow || id === "mode" || state.platform==='show';
  $("#newVideo").hidden = inFlow;
  const current = STEP_ORDER.indexOf(id === "failed" ? "making" : id === "mode" || id === "showSetup" ? "footage" : id);
  $$("#steps span").forEach((span, index) => {
    span.hidden = !stepApplies(span.dataset.step);
    const position = STEP_ORDER.indexOf(span.dataset.step);
    span.classList.toggle("on", position === current);
    span.classList.toggle("done", position < current);
  });
  if(['showSetup','showStyle'].includes(id)&&typeof renderShowModeInputs==='function'){const anchor=$('#'+(id==='showSetup'?'showSetupInputs':'showStyleInputs'));anchor.append($('#showModeInputs'));renderShowModeInputs();}
  if (id === "making") prepareMakingPlayback();
  window.scrollTo({ top: 0 });
}
$("#home").addEventListener("click", finishIntro);
document.addEventListener("keydown", (event) => {
  if (!$("#home").hidden && ["Enter", "Escape", " "].includes(event.key)) { event.preventDefault(); finishIntro(); }
});

function todayName() {
  const d = new Date();
  return `Session ${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const videos = () => state.platform === 'youtube' && $('#stageAudioOnly').checked ? [] : state.files.filter((f) => f.kind === "video" && f.usage !== "asset");
const visuals = () => state.platform === "reel" ? state.files.filter(f => ["video","photo"].includes(f.kind) && f.usage !== "asset") : videos();
const audioTracks = () => state.files.filter((f) => f.kind === "master" || f.kind === "songs");
// Several audio files on Stage = separate instrument/mic tracks -> the mixer makes the master.
const audioOnly = () => state.platform === "youtube" && videos().length === 0 && audioTracks().length > 0;
const mixerMode = () => state.platform === "youtube" && (audioTracks().length >= 2 || audioOnly());
const isSphere = (f) => f.cameraType ? f.cameraType === "360" : f.projection === "equirect" || f.projection === "raw_insv" || /\.insv$/i.test(f.name);

// ---------- navigation ----------
document.addEventListener("click", (event) => {
  const go = event.target.closest("[data-go]");
  if (!go) return;
  event.preventDefault();
  const target = go.dataset.go === "footage" && state.platform === "show" ? "showSetup" : go.dataset.go;
  if ((target === "mode" || target === "home") && (state.polling || state.masterJob || state.masterStart)) return toast("A task is still running. Continue or cancel it first.");
  if (target === "mode") resetFlow();
  if (target === 'footage' || target === 'showSetup') {
    if (!$('#failed').hidden) return returnToFootage(target);
  }
  show(target);
});

// Returning from an error is local navigation, never another private request.
// Stop callbacks from the failed attempt without cancelling a server-side job.
function returnToFootage(target = state.platform === 'show' ? 'showSetup' : 'footage') {
  ++work.generation;
  stopPolling();
  const problems = [];
  for (const cleanup of [stopFrameHover, stopTrackAudition]) {
    try { cleanup(); } catch (error) { problems.push(error); }
  }
  frameHover = null;
  // Reveal the retained inputs even if optional playback/history cleanup fails.
  $$('.screen').forEach(screen => { screen.hidden = screen.id !== target; });
  try { show(target); } catch (error) { problems.push(error); }
  if (problems.length) {
    console.warn('Footage restored; optional view cleanup failed', problems);
    toast('Your files are still selected. Some preview controls could not be reset.', true);
  }
}

const AUDIO_TASKS = {
  song: ['Mix a song', 'Add one track per instrument or microphone from the same song. You can adjust the mix before downloading.'],
  session: ['Full session', 'Add a finished mix to cut into songs without changing the sound, or instrument and microphone tracks to mix each song.'],
  master: ['Master a mix', 'Add one finished mix. Montara measures loudness and peaks, then checks the final master. The instrument balance stays yours.'],
};
let modeQuestion='root';
function chooseQuestion(value, push=true){
  modeQuestion=['music','video'].includes(value)?value:'root';
  $('#intentChoices').hidden=modeQuestion!=='root';$('#musicChoices').hidden=modeQuestion!=='music';$('#videoChoices').hidden=modeQuestion!=='video';
  $('#modeQuestionBack').hidden=modeQuestion==='root';
  $('#modeQuestion').textContent=modeQuestion==='root'?'What would you like to make?':modeQuestion==='music'?'What does your music need?':'What kind of video?';
  if(push)history.pushState({...history.state,montaraQuestion:modeQuestion},'',location.href);
}
$$('[data-intent]').forEach(button=>button.onclick=()=>chooseQuestion(button.dataset.intent));
$('#modeQuestionBack').onclick=()=>history.back();
function resumeMasterTask(){
  if(!state.masterJob && !state.masterStart)return false;
  if(work.cancelling){toast('Wait for cancellation to finish.');return true;}
  toast('Finish or cancel your current master before starting another task.');
  show('making');const generation=beginWork();
  Promise.resolve(state.masterStart || {id:state.masterJob}).then(job=>watchMasterOnly(generation,job.id)).catch(fail);
  return true;
}
$$('[data-audio-task]').forEach(button=>button.onclick=()=>{
  if(resumeMasterTask())return;
  if(state.audioTask===button.dataset.audioTask && state.files.length){show('footage');return;}
  resetFlow();state.platform='youtube';state.audioTask=button.dataset.audioTask;
  chooseQuestion('music',false);
  history.replaceState({...history.state,montaraStep:'mode',montaraFlow:navigationFlow,montaraQuestion:'music',montaraProject:null,montaraPlatform:'youtube'},'',location.href);
  $('#stageAudioOnly').checked=true;$('#fullSessionOn').checked=state.audioTask==='session';
  $('#videoName').value=todayName();$('#modeLabel').textContent=AUDIO_TASKS[state.audioTask][0];
  $('#durationRow').hidden=true;$('#formatRow').hidden=true;
  renderFiles();show('footage');
  loadSamples(state.audioTask==='master'?'master':'').catch(console.warn);
  offerRestore().catch(console.warn);watchCompanion();
});

$$(".mode[data-platform]").forEach((card) => card.addEventListener("click", () => {
  if(resumeMasterTask())return;
  if (!state.audioTask && state.platform === card.dataset.platform && state.files.length) {
    show(state.platform === 'show' ? 'showSetup' : 'footage');
    return;
  }
  if (state.audioTask || state.platform && state.platform !== card.dataset.platform) {
    resetFlow();chooseQuestion('video',false);
    history.replaceState({...history.state,montaraStep:'mode',montaraFlow:navigationFlow,montaraQuestion:'video',
      montaraPlatform:null,montaraProject:null},'',location.href);
  }
  state.audioTask=null;$("#stageAudioOnly").checked=false;$("#fullSessionOn").checked=false;
  state.platform = card.dataset.platform;
  if (state.platform === "show") { openShowSetup().catch(fail); return; }
  $("#modeLabel").textContent = MODES[state.platform];
  $("#durationRow").hidden = state.platform !== "reel";
  $("#formatRow").hidden = state.platform !== "reel";
  if (!$("#videoName").value) $("#videoName").value = todayName();
  $("#audioSub").textContent = state.platform === "youtube"
    ? "One track per instrument or mic and Montara mixes them for you, or one finished master."
    : "Optional: the song the reel should cut on.";
  state.files = state.files.filter((f) => !f.sample);
  renderFiles();
  show("footage");
  loadSamples(state.platform === "youtube" ? "master" : "").catch((error) => console.warn("Samples unavailable", error));
  offerRestore().catch((error) => console.warn("Footage memory", error));
  watchCompanion();
}));

function resetFlow() {
  stopTrackAudition();
  const nextURL=new URL(location.href);
  for(const key of ['resume','mode','push_pack','session'])nextURL.searchParams.delete(key);
  history.replaceState(history.state,'',nextURL.pathname+nextURL.search+nextURL.hash);
  navigationFlow = crypto.randomUUID();
  try {sessionStorage.removeItem('montara-open-edit');sessionStorage.removeItem('montara-last-master');} catch {}
  stopPolling();
  state.localProject = null;state.masterId=null;state.masterJob=null;state.masterStart=null;
  state.lastNativeJob=null;
  state.savedLocally = false;state.resultSave = null;
  range.start = 0; range.end = null; range.manual=false;range.lockedLoop=null;
  state.platform = null;state.audioTask=null;state.syncExcluded.clear();state.automaticSyncReady=null;
  $('#stageAudioOnly').checked=false;$('#fullSessionOn').checked=false;chooseQuestion('root',false);
  state.files.forEach(releaseCameraAudioPreview);
  const player=$('#rangeAudio');
  player.pause();player.removeAttribute('src');player.load();
  player.dataset.url='';
  state.files = [];
  state.projectId = null;
  state.captioned = false;
  cap.list = [];
  cap.timed = false;
  cap.selected = -1;
  $("#capText").value = "";
  $("#capTitle").value = "";
  state.viewpoints = {};
  state.subjects = {};
  state.cameraMusicians = {version:1,musicians:[],cameras:{},views:{}};
  state.roles = {};
  $("#videoName").value = "";
  $("#sampleNote").hidden = true;
  renderFiles();
}

// ---------- samples ----------
let sampleLoadToken=0;
async function loadSamples(variant = "") {
  if(state.platform === "show" && !variant)variant=showEdit.pace;
  if (state.files.some((f) => !f.sample)) return;  // the person already added their own files
  const token=++sampleLoadToken;
  const response = await fetch(`/montara/samples?platform=${encodeURIComponent(state.platform)}&variant=${variant}`);
  const data = await response.json().catch(() => ({enabled:false}));
  if (!response.ok) { $("#footageHint").textContent=data.error?.message || "The example could not load. Try again."; return; }
  if (!data.enabled || token!==sampleLoadToken || state.files.some(f=>!f.sample)) return;
  state.files=state.files.filter(f=>!f.sample);
  for (const [group, kind] of [["videos", "video"], ["master", "master"], ["songs", "songs"]]) {
    for (const item of data[group] || []) {
      state.files.push({ id: crypto.randomUUID(), name: kind === "master" && state.platform === "reel" ? "Song master · Much to Me" : item.path.split("/").pop(), kind, path: item.path, projection: item.projection, sample: true, showSource: state.platform === "show", ...(data.example ? {name:data.example.title,exampleDuration:data.example.duration}: {}) });
    }
  }
  if(state.audioTask)state.files=state.files.filter(f=>f.kind!=='video');
  for (const [path, slots] of Object.entries(data.viewpoints || {})) state.viewpoints[path] = structuredClone(slots);
  $("#sampleNote").hidden = false;
  state.sampleVariant = variant;
  if(state.platform === "show"){
    resetShowSources();
    if(data.inputs?.podcast)showSources.podcast=structuredClone(data.inputs.podcast);
    if(data.inputs?.story)showSources.story=structuredClone(data.inputs.story);
    showEdit.resume=null;
    $("#showInputVideo").src=`/montara/show/sample?variant=${encodeURIComponent(variant)}`;
    if($("#showExampleChoice").querySelector(`option[value="${variant}"]`))$("#showExampleChoice").value=variant;
    renderShowExample();
  }
  $("#variantRow").hidden = state.platform !== "youtube";
  $("#switchSample").textContent = variant === "master" ? "Use the separate tracks instead" : "Use the finished master instead";
  renderFiles();
}

$("#switchSample").addEventListener("click", () => loadSamples(state.sampleVariant === "master" ? "" : "master").catch(console.warn));

$("#clearSamples").addEventListener("click", () => {
  state.files = state.files.filter((f) => !f.sample);
  $("#sampleNote").hidden = true;
  renderFiles();
});

// ---------- footage ----------
$$("[data-drop]").forEach((drop) => {
  ["dragenter", "dragover"].forEach((name) => drop.addEventListener(name, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((name) => drop.addEventListener(name, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => {
    const files = [...e.dataTransfer.files];
    footageMemory.handlesFromDrop(e.dataTransfer).then((handles) => addFiles(files, handles), () => addFiles(files));
  });
  drop.querySelector("input").addEventListener("change", (e) => { addFiles([...e.target.files]); e.target.value = ""; });
  // Chrome/Edge: the system picker returns handles, so an interrupted upload can resume later.
  if (footageMemory.pickerAvailable) drop.querySelector(".drop-prompt")?.addEventListener("click", async (e) => {
    e.preventDefault();
    try { const {files, handles} = await footageMemory.pick(drop.dataset.drop === "video" && state.platform === "reel" ? "visual" : drop.dataset.drop); addFiles(files, handles); }
    catch (error) { if (error.name !== "AbortError") toast(error.message, true); }
  });
});
$("#reelDuration").addEventListener("input", (e) => { $("#reelDurationOut").textContent = `${e.target.value} s`; });

async function addFiles(list, handles = []) {
  if (rejectRaw360(list)) return;
  if (list.some(file => montaraCompanion.isVideo(file) ||
      (state.platform !== 'show' && montaraCompanion.isAudio(file))) && !montaraCompanion.info) {
    // File selection/drop is a user action: this is the right moment for
    // Chromium/Brave to ask for loopback access instead of probing on page load.
    await montaraCompanion.detect({userInitiated:true});
  }
  if (['song','session'].includes(state.audioTask) &&
      state.files.filter(f=>!f.sample && !f.removed).length + list.length > 30) {
    toast('Mixing accepts up to 30 tracks in one project.', true); return;
  }
  if (state.files.some((f) => f.sample)) { state.files = state.files.filter((f) => !f.sample); $("#sampleNote").hidden = true; }
  $("#restoreNote").hidden = true;
  const unused = [...handles];
  for (const file of list) {
    const handle = unused.splice(unused.findIndex((h) => h.name === file.name) >>> 0, 1)[0];
    const entry = { id: crypto.randomUUID(), name: file.name, kind: "uploading", progress: 0, localFile: file,
      memory: { platform: state.platform, task: state.audioTask || 'video', size: file.size, lastModified: file.lastModified, handle: handle?.name === file.name ? handle : undefined } };
    state.files.push(entry);
    remember(entry);
    upload(file, entry);
  }
  renderFiles();
}

// An untouched tab does not keep the VM alive; real input and running work do.
let lastRealInput=0,lastActivitySent=0;
['pointerdown','keydown','wheel','touchstart'].forEach(name=>addEventListener(name,()=>{lastRealInput=Date.now();},{passive:true}));
setInterval(()=>{
  const now=Date.now();
  const busy=state.polling || state.uploads || state.nativeExport || state.masterJob ||
    (typeof fullSession!=='undefined' && (fullSession.busy || fullSession.sending));
  if(now-lastActivitySent<30000 || (!busy && now-lastRealInput>30000))return;
  lastActivitySent=now;
  fetch('/montara/activity',{method:'POST'}).catch(()=>{});
},15000);

// ---------- song range: choose the part of the song the video covers ----------
const range = { start: 0, end: null, duration: 0, manual:false, lockedLoop:null };
let rangeSourcesList = [];
// Store only bounded, temporary Companion video proxies for camera-audio
// audition. Originals never enter this cache and it is never an export master.
const MAX_CAMERA_AUDIO_PROXY_FILE = 256 * 1024 * 1024;
const MAX_CAMERA_AUDIO_PROXY_TOTAL = 384 * 1024 * 1024;
let cameraAudioProxyBytes = 0;
function releaseCameraAudioPreview(entry) {
  if (entry.cameraAudioObjectUrl) URL.revokeObjectURL(entry.cameraAudioObjectUrl);
  if (entry.cameraProxyAudioFile)
    cameraAudioProxyBytes=Math.max(0,cameraAudioProxyBytes-entry.cameraProxyAudioFile.size);
  delete entry.cameraAudioObjectUrl;
  delete entry.cameraProxyAudioFile;
}
const clock = (t) => { t = Math.max(0, Math.floor(t || 0)); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = String(t % 60).padStart(2, "0"); return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`; };
// The song-range player remains alive under the progress screen. Its music
// can continue from the user's previous Play action; the render never depends
// on or controls this playback.
function prepareMakingPlayback() {
  const audio = $("#rangeAudio"), button = $("#makingAudioToggle");
  if (!audio.getAttribute("src")) {
    const track = state.mixMaster ? {path:state.mixMaster} :
      audioTracks().length === 1 ? audioTracks()[0] : null;
    if (track) audio.src = audioUrl(track);
  }
  button.hidden = !audio.getAttribute("src");
  updateMakingPlayback();
}
function updateMakingPlayback() {
  const audio = $("#rangeAudio"), button = $("#makingAudioToggle");
  const playing = !audio.paused && !audio.ended;
  // The visual control is an icon; keep accessible text for screen readers.
  button.setAttribute("aria-pressed", String(playing));
  button.setAttribute("aria-label", playing ? "Pause music while Montara works" : "Play music while Montara works");
  button.title = playing ? "Pause music" : "Play music";
}
$("#makingAudioToggle").addEventListener("click", async () => {
  const audio = $("#rangeAudio");
  if (audio.paused || audio.ended) {
    try { await audio.play(); }
    catch { toast("Could not play the music. Check the audio source.", true); }
  } else audio.pause();
  updateMakingPlayback();
});
for (const event of ["play","pause","ended","error"]) {
  $("#rangeAudio").addEventListener(event, updateMakingPlayback);
}

function audioUrl(f) {
  if (f.cameraEntry) {
    const camera=f.cameraEntry;
    if (!camera.cameraProxyAudioFile) return '';
    return (camera.cameraAudioObjectUrl ||= URL.createObjectURL(camera.cameraProxyAudioFile));
  }
  if (f.localFile) return (f.objectUrl ||= URL.createObjectURL(f.localFile));
  return f.path ? `/montara/audio?path=${encodeURIComponent(f.path)}` : "";
}
function cameraAudioPreviewSources(cameraFiles, hasMaster) {
  if (hasMaster) return [];
  return cameraFiles.filter(f => f.kind==='video' && f.path &&
      f.cameraProxyAudioFile && !f.removed && f.usage!=='filler')
    .map(f=>({name:f.name+' · camera audio (preview only)',cameraEntry:f}));
}
function openSongRange() {
  rangeSourcesList = ["youtube","reel"].includes(state.platform)
    ? state.platform === 'youtube' && mixerMode()
      ? state.mixMaster ? [{name: 'Your song master', path: state.mixMaster}] : []
      : audioTracks().filter((f) => audioUrl(f)) : [];
  // No separate song master: play the camera's embedded AAC from the small
  // local Companion proxy. Do NOT submit this track to mixing or export.
  if (!rangeSourcesList.length && ['youtube','reel'].includes(state.platform) &&
      !state.mixMaster && !audioTracks().length)
    rangeSourcesList=cameraAudioPreviewSources(
      videos().filter(f=>!state.syncExcluded.has(f.path)),false);
  $("#songRange").hidden = !rangeSourcesList.length;
  $("#mixedMasterDownload").hidden = !state.mixDownload || !state.mixMaster;
  if(state.mixDownload && state.mixMaster){$("#mixedMasterDownload").href=state.mixDownload;$("#mixedMasterDownload").download=projectDownloadName(true);}
  if (!rangeSourcesList.length) return;
  const select = $("#rangeTrack");
  const preferred = rangeSourcesList.findIndex((f) => /\b(ov|room|mix|master|ambi|stereo|lr)\b/i.test(f.name.replace(/[_.-]/g, " ")));
  select.innerHTML = rangeSourcesList.map((f, i) => `<option value="${i}">${escapeHtml(f.name)}</option>`).join("");
  select.value = String(preferred >= 0 ? preferred : 0);
  select.hidden = rangeSourcesList.length < 2;
  $("#songRange .hint").textContent=rangeSourcesList[0]?.cameraEntry
    ? "Listen to audio embedded in the camera preview. This is not a Master and does not change your mix."
    : state.platform==='reel' ? "Push finds a natural musical loop automatically. Select a range only to restrict the search."
    : "Play the song and mark where the video starts and ends.";
  $("#rangeReset").textContent=state.platform==='reel' ? "Automatic loop" : "Whole song";
  const url = audioUrl(rangeSourcesList[Number(select.value)]);
  if ($("#rangeAudio").dataset.url !== url) {
    if(range.savedSource!==rangeSourcesList[Number(select.value)]?.path){range.start=0;range.end=state.platform==='reel'?Number($('#reelDuration').value):null;range.manual=false;}
    range.duration=0;$("#rangeAudio").src=url;$("#rangeAudio").dataset.url=url;
  }
  drawRange();
}
function drawRange() {
  const audio = $("#rangeAudio"), d = range.duration || audio.duration || 0;
  const end = range.end ?? d;
  $("#rangeFill").style.left = d ? `${(range.start / d) * 100}%` : "0";
  $("#rangeFill").style.width = d ? `${Math.max(0, (end - range.start) / d) * 100}%` : "100%";
  $("#rangeHead").style.left = d ? `${(audio.currentTime / d) * 100}%` : "0";
  $("#rangeStartOut").textContent = clock(range.start);
  $("#rangeEndOut").textContent = range.end === null ? (d ? clock(d) : "end") : clock(range.end);
}
$("#rangeTrack").addEventListener("change", () => {
  const audio = $("#rangeAudio"), t = audio.currentTime, url = audioUrl(rangeSourcesList[Number($("#rangeTrack").value)]);
  audio.src = url; audio.dataset.url = url;
  audio.addEventListener("loadedmetadata", () => { audio.currentTime = t; }, { once: true });
});
$("#rangeAudio").addEventListener("loadedmetadata", () => { range.duration = $("#rangeAudio").duration || 0; if(state.platform==='reel' && !range.manual)range.end=Math.min(range.duration,range.start+Number($("#reelDuration").value));drawRange(); });
$("#rangeAudio").addEventListener("timeupdate", drawRange);
$("#rangeStart").addEventListener("click", () => {
  range.manual=true; range.start = $("#rangeAudio").currentTime || 0;
  if(state.platform==='reel')range.end=Math.min(range.duration||Infinity,range.start+Number($("#reelDuration").value));
  else if (range.end !== null && range.end <= range.start + 1) range.end = null;
  drawRange();
});
$("#rangeEnd").addEventListener("click", () => {
  const t = $("#rangeAudio").currentTime || 0;
  if (t <= range.start + 1) return toast("Mark the end after the start.", true);
  range.manual=true; range.end = t; drawRange();
});
$("#rangeReset").addEventListener("click", () => { range.manual=false; range.start = 0; range.end = state.platform==='reel'?Math.min(range.duration||Infinity,Number($("#reelDuration").value)):null; drawRange(); });
$("#rangeBar").addEventListener("click", (e) => {
  const audio = $("#rangeAudio"), d = range.duration || audio.duration || 0, box = $("#rangeBar").getBoundingClientRect();
  if(d){
    const at=Math.max(0,Math.min(d,((e.clientX-box.left)/box.width)*d));
    if(state.platform==='reel'){
      range.manual=true;range.start=Math.min(at,Math.max(0,d-Number($('#reelDuration').value)));
      range.end=Math.min(d,range.start+Number($('#reelDuration').value));
      audio.currentTime=range.start;drawRange();
    }else audio.currentTime=at;
  }
});

// ---------- companion: one connection and distribution contract ----------
const isDesktopMac = /Macintosh|Mac OS X/.test(navigator.userAgent) && !/iPhone|iPad/.test(navigator.userAgent) && navigator.maxTouchPoints < 2;
const isDesktopWindows = /Windows NT/.test(navigator.userAgent) && !/Windows Phone/.test(navigator.userAgent);
const isCompanionDesktop = !/Android|iPhone|iPad/.test(navigator.userAgent) &&
  !(/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
const companionPlatform = isDesktopMac ? 'mac' : isDesktopWindows ? 'windows' : null;
async function configureCompanionDownload(link, status, update=false){
  if(!link || !status || !companionPlatform)return;
  const base='/urano/v1/companion/download/'+companionPlatform;
  const label=(update?'Update':'Download')+' Companion for '+(isDesktopMac?'Mac':'Windows');
  link.textContent=label;link.href=base;link.hidden=true;
  link.removeAttribute('download'); // server supplies verified attachment filename
  status.textContent='Checking compatible installers…';
  try{
    const response=await fetch('/urano/v1/companion/releases',{cache:'no-store'});
    if(!response.ok)throw Error('catalog unavailable');
    const catalog=await response.json();
    const platform=isDesktopMac?'macos':'windows';
    const entries=(Array.isArray(catalog.releases)?catalog.releases:[]).filter(e=>e.os===platform && ['x64','arm64'].includes(e.arch) && e.download===base+'?arch='+e.arch);
    if(!entries.length){
      link.hidden=true;status.textContent='A verified installer for this computer has not been published yet. If already installed, open Companion and press Connect.';
      return;
    }
    let arch=null;
    try{
      const hints=await navigator.userAgentData?.getHighEntropyValues(['architecture','bitness']);
      if(hints?.architecture==='arm' && hints.bitness==='64')arch='arm64';
      if(hints?.architecture==='x86' && hints.bitness==='64')arch='x64';
    }catch{}
    const selected=entries.find(e=>e.arch===arch);
    if(arch && !selected){link.hidden=true;status.textContent='No verified installer for your processor is published yet.';return;}
    if(selected){link.href=selected.download;link.hidden=false;status.textContent='Open the verified installer to install or update Companion.';return;}
    link.hidden=true;status.textContent='Choose your processor: ';
    entries.forEach(e=>{
      const choice=document.createElement('a');
      choice.className='link';choice.href=e.download;choice.textContent=e.arch==='arm64'?'ARM64 / Apple Silicon':'x64 / Intel or AMD';
      status.append(choice,document.createTextNode('  '));
    });
  }catch{link.hidden=true;status.textContent='Companion installer catalog is unavailable. Try again later.';}
}
let companionWatch = null;
function ensureCompanionConnectButton() {
  const offer = $('#companionOffer');
  if (!offer || $('#companionConnect')) return;
  const button = document.createElement('button');
  button.id = 'companionConnect';
  button.type = 'button';
  button.className = 'btn ghost small';
  button.textContent = 'Connect Companion';
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      const info = await montaraCompanion.detect({userInitiated:true});
      if (info) {
        toast('Companion connected: videos stay on your computer.');
        await watchCompanion();
      } else {
        await watchCompanion();
        toast($('#companionNote').textContent, true);
      }
    } finally { button.disabled = false; }
  });
  // Connection is cross-platform; the Mac-only installer offer is separate.
  $('#companionNote').after(button);
}
async function watchCompanion() {
  clearTimeout(companionWatch);
  if(globalThis.MONTARA_PILOT_FREE){$('#companionNote').hidden=false;$('#companionNote').textContent='Free renders online at reduced quality, with the Montara watermark. Upgrade for HD and Companion.';$('#companionOffer').hidden=true;if($('#companionConnect'))$('#companionConnect').hidden=true;return;}
  const permission = await montaraCompanion.permissionState();
  const info = ['granted', 'denied'].includes(permission)
    ? await montaraCompanion.detect({userInitiated:false}) : montaraCompanion.info;
  // This is the single connection status, shared with import and export.
  if (!watchCompanion.release) watchCompanion.release = fetch('/montara/companion/version', {cache:'no-store'})
    .then(response => response.ok ? response.json() : null).catch(() => null);
  const release = await watchCompanion.release;
  const connection = montaraCompanion.status(release?.engine);
  const note = $('#companionNote');
  note.hidden = false;
  note.textContent = connection === 'connected'
    ? 'Companion connected: your videos stay on your computer and only small versions are uploaded.'
    : connection === 'incompatible'
      ? 'Companion is connected. Its Engine is incompatible with original-quality export; uploads remain available.'
      : connection === 'blocked'
        ? 'The browser blocked Companion. Allow local network access for this site, then press Connect Companion.'
        : connection === 'unverified'
          ? 'Companion has not been verified. Press Connect Companion to check local access.'
          : 'Cannot reach Companion. It may be stopped or local access may be blocked. Open Companion and check this site’s local network permission.';
  const needsInstaller=!info || connection==='incompatible';
  $('#companionOffer').hidden = !needsInstaller || !companionPlatform || state.platform === 'show';
  if(!$('#companionOffer').hidden && !watchCompanion.installerChecked){
    watchCompanion.installerChecked=true;
    void configureCompanionDownload($('#companionDownload'),$('#companionInstallerStatus'),Boolean(info));
  }
  if(!needsInstaller)watchCompanion.installerChecked=false;
  if (!info && isCompanionDesktop && state.platform !== 'show') ensureCompanionConnectButton();
  const connect = $('#companionConnect');
  if (connect) connect.hidden = Boolean(info) || !isCompanionDesktop || state.platform === 'show';
  // Poll only after the browser already granted loopback. Never repeatedly poke
  // localhost while permission is prompt/denied.
  if (permission === 'granted' && !$('#footage').hidden)
    companionWatch = setTimeout(watchCompanion, 4000);
  else if (info && renderFiles.companionSeen === false)
    toast('Companion connected: videos stay on your computer.');
  renderFiles.companionSeen = Boolean(info);
}


// ---------- footage memory: survive a reload ----------
function remember(entry) {
  if (!entry.memory) return;
  const { id, name, kind, path, reason, projection, duration, uploadId, small, preview, original, usage, cameraType } = entry;
  footageMemory.save({ id, name, kind: kind === "error" ? "uploading" : kind, path, reason, projection, duration, uploadId, small, preview, original, usage, cameraType, ...entry.memory });
}
async function offerRestore() {
  const records = (await footageMemory.list(state.platform)).filter(r=>(r.task || 'video')===(state.audioTask || 'video')).filter((r) => !state.files.some((f) => f.id === r.id));
  state.restorable = records;
  const done = records.filter((r) => r.path).length;
  $("#restoreText").textContent = `${records.length} file${records.length === 1 ? "" : "s"} from your last visit` + (done < records.length ? ` (${records.length - done} still to upload).` : ".");
  $("#restoreNote").hidden = !records.length || state.files.some((f) => !f.sample);
}
$("#restoreForget").addEventListener("click", async () => { await Promise.all((state.restorable || []).map(record=>footageMemory.forget(record.id))); state.restorable = []; $("#restoreNote").hidden = true; });
$("#restoreFiles").addEventListener("click", async () => {
  const records = state.restorable || [];
  $("#restoreNote").hidden = true;
  state.files = state.files.filter((f) => !f.sample);
  $("#sampleNote").hidden = true;
  for (const record of records) {
    const entry = { id: record.id, name: record.name, kind: record.kind, path: record.path, reason: record.reason, projection: record.projection,
      usage: record.usage, duration: record.duration, uploadId: record.uploadId, small: record.small, preview: record.preview, original: record.original, progress: 0,
      memory: { platform: record.platform, task: record.task, size: record.size, lastModified: record.lastModified, handle: record.handle } };
    state.files.push(entry);
    if (record.path) continue;
    let file = null;
    try { file = await footageMemory.reopen(record); } catch (error) { console.warn(error); }
    if (file) { entry.kind = "uploading"; upload(file, entry); }  // resumable uploads continue where they stopped
    else { entry.kind = "error"; entry.error = "Add this file again to continue its upload"; }
  }
  renderFiles();
});

// URANO U3C: local original upload is retained for explicit manual tests.
// Never silently fall back to an original when Companion is unavailable.
const companionVideoFiles = new WeakSet();
function confirmOriginalVideoUpload(file, entry, reason) {
  if (entry.removed || file.size > 256 * 1024 * 1024) return false;
  if (entry.manualOriginalUpload === file) return true;
  const size = (file.size / (1024 * 1024)).toFixed(1);
  const approved = window.confirm(
    `${reason}\n\nFor testing only: upload the ORIGINAL video (${size} MiB) to the server?\n` +
    "This may consume considerable bandwidth and server storage.\n\n" +
    "Cancel = do not upload. OK = upload original for this attempt."
  );
  if (approved) {
    entry.manualOriginalUpload = file;
    entry.small = false;
    entry.preview = false;
    entry.original = null;
  }
  return approved;
}

// With the companion running, a video becomes a small version on the person's
// computer and only that is uploaded; the original stays where it is.
// A session slot covers local preparation AND server transfer. Do not start
// 30 FFmpeg/proxy polling jobs before the separate upload lane can accept them.
const sessionImportLane={active:0,waiting:[]};
async function uploadSmall(file, entry, options = {}) {
  const session=(entry.memory?.task || state.audioTask)==='session' && montaraCompanion.isAudio(file);
  if(!session)return uploadSmallNow(file,entry,options);
  state.uploads++;
  if(sessionImportLane.active>=3) {
    entry.phase='Queued';renderFiles();
    await new Promise(resolve=>sessionImportLane.waiting.push(resolve));
  } else sessionImportLane.active++;
  try {
    if(!entry.removed)await uploadSmallNow(file,entry,options);
  } finally {
    state.uploads--;
    const next=sessionImportLane.waiting.shift();
    if(next)next();else sessionImportLane.active--;
    renderFiles();
  }
}
async function uploadSmallNow(file, entry, {allowRecovery = false} = {}) {
  entry.viaCompanion = true;
  state.uploads += 1;
  let small = null;
  try {
    // A full session only needs light previews; the export asks for the original song ranges.
    // Big audio files in Stage are whole sessions in practice (20 min of 24-bit mono ≈ 170 MB).
    const task=entry.memory?.task || state.audioTask;
    const preview = !['master','song'].includes(task) && (entry.memory?.platform || state.platform) === 'youtube' && (task==='session' || $('#fullSessionOn').checked || (montaraCompanion.isAudio(file) && file.size > LONG_AUDIO_BYTES));
    small = await montaraCompanion.smallVersion(file, (phase, progress) => { entry.phase = phase; entry.progress = progress; renderFiles(); }, () => entry.removed, {preview, allowRecovery});
  } catch (error) { console.warn(error); }
  // A local proxy blocked by browser network permission is NOT consent to upload an original.
  if (!entry.removed && small?.downloadFailed) {
    entry.kind = "error";
    entry.error = "The browser could not read Companion on this computer. Allow Local Network Access for this Montara site, then retry the same file.";
    entry.wholeFile = file;
    state.uploads -= 1;
    renderFiles();
    return;
  }
  // Companion problems never trigger an automatic video-original upload.
  // An explicit confirmation retains this as an experimental escape hatch.
  if (!entry.removed && small?.diagnosis?.status === 'damaged') {
    entry.kind = 'error';
    entry.diagnosis = small.diagnosis;
    entry.repairSourceId = small.sourceId;
    entry.error = small.diagnosis.reason === 'missing_index'
      ? 'Damaged MP4 index. Recovery requires a healthy reference recording from the same camera.'
      : 'The original video appears damaged. You can try a safe local repair.';
    state.uploads -= 1;
    renderFiles();
    return;
  }
  if (!entry.removed && montaraCompanion.isVideo(file) && !small?.file) {
    const message = small?.downloadFailed ? "Could not read the prepared proxy from Companion. In Brave, allow Local Network Access for this Montara site in site permissions, reload and retry. No need to disable Shields globally." : small?.missing
      ? "Video not found on this computer. Check the file and retry with Companion."
      : "Companion could not prepare this video. Check Companion and retry. In Brave, allow Local Network Access for this Montara site in site permissions, reload and retry. No need to disable Shields globally.";
    if (small?.downloadFailed || !confirmOriginalVideoUpload(file, entry, message)) {
      entry.kind = "error";
      entry.error = message;
      entry.wholeFile = file;
      state.uploads -= 1;
      renderFiles();
      return;
    }
  }
  // Never silently upload a long session original when Companion could
  // not make a light preview; a retry keeps the original on the computer.
  if (!entry.removed && (entry.memory?.task || state.audioTask)==='session' &&
      montaraCompanion.isAudio(file) && (!small?.file || !small.preview || !/\.opus$/i.test(small.file.name))) {
    entry.kind='error';entry.error='Companion could not prepare the audio preview. Reconnect and retry this track.';
    entry.wholeFile=file;state.uploads--;renderFiles();return;
  }
  if (small?.missing) small = null;
  if (!entry.removed) {
    entry.phase = small ? (small.preview ? "Uploading preview" : montaraCompanion.isAudio(file) ? "Uploading lossless copy" : "Uploading small version") : montaraCompanion.info ? "Uploading the whole file" : "";
    entry.progress = 0;
    if (small) {
      if (montaraCompanion.isVideo(file)) {
        companionVideoFiles.add(small.file);
        if (small.file.type==='video/mp4' &&
            small.file.size<=MAX_CAMERA_AUDIO_PROXY_FILE &&
            cameraAudioProxyBytes+small.file.size<=MAX_CAMERA_AUDIO_PROXY_TOTAL) {
          releaseCameraAudioPreview(entry);
          entry.cameraProxyAudioFile=small.file;
          cameraAudioProxyBytes+=small.file.size;
        }
      }
      entry.small = true; entry.preview = small.preview; entry.original = small.original;
      entry.splitPlan = small.splitPlan;
      if (small.recoveredFrom) {
        entry.recoveredFrom=small.recoveredFrom;
        entry.name=small.original.name;
        entry.localFile=null; // the damaged browser File must never become the export original
        entry.diagnosis=null; entry.repairSourceId=null; entry.error=null;
        if (entry.memory) Object.assign(entry.memory, {size:small.original.size,
          lastModified:small.original.lastModified,handle:undefined});
      }
      remember(entry);
    }
    if((entry.memory?.task || state.audioTask)==='session' && montaraCompanion.isAudio(file))
      await upload(small ? small.file : file, entry);
    else upload(small ? small.file : file, entry);
  }
  state.uploads -= 1;
  renderFiles();
}

function upload(file, entry) {
  if (!file || typeof file.size !== "number" || typeof file.name !== "string") {
    entry.kind = "error";
    entry.error = "No valid file was supplied to the upload. Select the original again and retry.";
    renderFiles();
    return;
  }
  // A local video normally uses Companion; importing its full original is
  // allowed only after per-file consent. Neither a filename nor restored
  // metadata proves that these particular bytes came from Companion.
  const isCompanionProxy = companionVideoFiles.has(file);
  if (montaraCompanion.isVideo(file) && !isCompanionProxy && entry.manualOriginalUpload !== file) {
    if (montaraCompanion.info) return uploadSmall(file, entry);
    const message = 'Connect Montara Companion to import this video without uploading the original.';
    // JM's Owner server admits manual originals only up to 256 MiB. Larger
    // videos must use Companion; do not send them into the 2 GiB proxy limit
    // and produce the misleading "test environment" error.
    if (file.size > 256 * 1024 * 1024) {
      entry.kind = 'error';
      entry.error = message + ' If Brave/Chrome blocks it, allow Local Network / localhost access for this site.';
      entry.wholeFile = file;
      renderFiles();
      return;
    }
    if (!confirmOriginalVideoUpload(file, entry, message)) {
      entry.kind = "error";
      entry.error = message;
      renderFiles();
      return;
    }
  }
  if ((entry.memory?.task || state.audioTask)==='session' && !entry.viaCompanion &&
      montaraCompanion.isAudio(file) && !montaraCompanion.info) {
    entry.kind='error';entry.error='Connect Companion to import full-session audio without uploading the original.';
    entry.wholeFile=file;renderFiles();return;
  }
  if (montaraCompanion.info && !entry.viaCompanion && montaraCompanion.helps(file)) return uploadSmall(file, entry);
  // A lossless copy must reach the server through the resumable path, which restores the WAV.
  if (['song','session','master'].includes(entry.memory?.task || state.audioTask) || isCompanionProxy || file.size > 8 * 1024 * 1024 || /\.(wav|aiff?)\.(flac|opus|wv)$/i.test(file.name)) return uploadInParts(file, entry);
  state.uploads += 1;
  const xhr = new XMLHttpRequest();
  entry.xhr = xhr;
  xhr.open("POST", "/api/v1/wizard/upload");
  xhr.setRequestHeader("Content-Type", "application/octet-stream");
  xhr.setRequestHeader("X-Zucker-Filename", encodeURIComponent(file.name));
  xhr.upload.onprogress = (e) => { if (e.lengthComputable) { entry.progress = e.loaded / e.total; renderFiles(); } };
  xhr.onload = () => {
    state.uploads -= 1;
    let data = {};
    try { data = JSON.parse(xhr.responseText); } catch { /* handled below */ }
    if (xhr.status >= 400) {
      entry.kind = "error";
      entry.error = data.error?.message || "Upload failed";
    } else {
      const found = ["videos", "photos", "master", "songs", "ignored"].map((kind) => [kind, (data[kind] || [])[0]]).find(([, item]) => item);
      if (found) {
        entry.kind = found[0] === "videos" ? "video" : found[0] === "photos" ? (entry.memory?.platform === "reel" ? "photo" : "ignored") : found[0];
        entry.path = found[1].path;
        entry.reason = entry.kind==="ignored" && found[0]==="photos" ? "Photos are available in Push." : found[1].reason || found[1].note;
        entry.projection = found[1].projection;
        entry.duration = Number(found[1].duration) || 0;
        entry.error = null; entry.diagnosis = null; entry.repairSourceId = null; entry.wholeFile = null;
        remember(entry);
      } else {
        entry.kind = "error";
        entry.error = "Not a usable media file";
      }
    }
    renderFiles();
  };
  xhr.onerror = () => { state.uploads -= 1; entry.kind = "error"; entry.error = "Connection interrupted"; renderFiles(); };
  xhr.onabort = () => { state.uploads -= 1; renderFiles(); };
  xhr.send(file);
}

async function uploadInParts(file, entry) {
  state.uploads += 1;
  const controller = new AbortController();
  entry.uploadController = controller;
  try {
    const extra = companionVideoFiles.has(file) && entry.original ? {video_preview:true,original:{name:entry.original.name,size:entry.original.size,fingerprint:entry.original.fingerprint}} : entry.manualOriginalUpload === file ? {original_video_consent:true} : /\.opus$/i.test(file.name) && entry.original ? {original: {name: entry.original.name, size: entry.original.size, fingerprint: entry.original.fingerprint}, compact_preview:(entry.memory?.platform || state.platform)==='youtube' && ((entry.memory?.task || state.audioTask)==='session' || state.files.some(f=>f.kind==='video'||/\.(mp4|mov|mkv|mts|m2ts|webm|avi|m4v)$/i.test(f.name)))} : {};
    const data = await sendResumableUpload(file, (progress, phase) => { entry.progress = progress; if(phase)entry.phase=phase; renderFiles(); }, id => {entry.uploadId = id; if (!entry.removed) remember(entry);}, () => entry.removed, extra, controller.signal);
    const found = ['videos', 'photos', 'master', 'songs', 'ignored'].map(kind => [kind, (data[kind] || [])[0]]).find(([, item]) => item);
    if (!found) throw new Error('Not a usable media file');
    entry.kind = found[0] === 'videos' ? 'video' : found[0] === 'photos' ? (entry.memory?.platform === 'reel' ? 'photo' : 'ignored') : found[0];
    entry.path = found[1].path; entry.reason = entry.kind==="ignored" && found[0]==="photos" ? "Photos are available in Push." : found[1].reason || found[1].note; entry.projection = found[1].projection;
    entry.duration = Number(found[1].duration) || 0;
    entry.error = null; entry.diagnosis = null; entry.repairSourceId = null; entry.wholeFile = null;
    remember(entry);
  } catch (error) {
    if (entry.removed) {
      if (entry.uploadId) fetch(`/montara/uploads/${entry.uploadId}`, {method: 'DELETE'}).catch(() => {});
      return;
    }
    entry.kind = 'error'; entry.error = error.message;
  } finally { delete entry.uploadController; state.uploads -= 1; renderFiles(); }
}

const KIND_LABEL = { photo: "PHOTO", video: "VIDEO", master: "AUDIO", songs: "SONGS", ignored: "SKIPPED", uploading: "UPLOAD", error: "ERROR" };
const isAudioEntry = (f) => f.kind === "master" || f.kind === "songs" || (f.kind !== "video" && /\.(wav|mp3|m4a|aiff?|flac|ogg)$/i.test(f.name));
function fileLabel(f) {
  if (f.kind === "video" && f.usage === "asset") return "ASSET";
  if (f.kind === "video") return f.usage === "filler" ? "INSERT" : isSphere(f) ? "360" : "VIDEO";
  if(state.audioTask==='master' && f.kind==='master')return 'MIX';
  if (f.kind === "master" || f.kind === "songs") return mixerMode() ? "TRACK" : "MASTER";
  return KIND_LABEL[f.kind] || f.kind.toUpperCase();
}
// One bounded listening preview per uploaded audio track. Never changes the mix or classification.
const trackAudition = { audio: null, id: null, window: 0, start: 0, token: 0 };
function stopTrackAudition() {
  trackAudition.token++;
  const a=trackAudition.audio;
  if(a){a.pause();a.removeAttribute('src');a.load();}
  trackAudition.audio=null;trackAudition.id=null;
  document.querySelectorAll('[data-audition]').forEach(button => {
    button.textContent='▶ Listen 12 s';button.setAttribute('aria-pressed','false');
  });
}
async function playTrackAudition(file, next=false) {
  if(!file?.path && !file?.localFile)return;
  if(trackAudition.id===file.id && !next){stopTrackAudition();return;}
  const windowIndex=trackAudition.id===file.id && next ? (trackAudition.window+1)%3 : 0;
  stopTrackAudition();
  const token=trackAudition.token;
  const audio=new Audio();
  Object.assign(trackAudition,{audio,id:file.id,window:windowIndex,start:0});
  audio.preload='metadata';audio.src=audioUrl(file);
  const button=[...document.querySelectorAll('[data-audition]')].find(b=>b.dataset.audition===file.id);
  if(button){button.textContent='Loading…';button.setAttribute('aria-pressed','true');}
  const finish=()=>{if(trackAudition.token===token)stopTrackAudition();};
  audio.addEventListener('error',()=>{if(trackAudition.token===token){finish();toast('Could not play this audio track.',true);}});
  audio.addEventListener('timeupdate',()=>{
    if(trackAudition.token!==token)return;
    if(audio.currentTime-trackAudition.start>=12)finish();
  });
  audio.addEventListener('ended',finish);
  try {
    await new Promise((resolve,reject)=>{
      if(audio.readyState>=1){resolve();return;}
      audio.addEventListener('loadedmetadata',resolve,{once:true});
      audio.addEventListener('error',()=>reject(new Error('Audio metadata unavailable')),{once:true});
    });
    if(trackAudition.token!==token)return;
    const duration=Number.isFinite(audio.duration)?audio.duration:Number(file.duration)||0;
    const room=Math.max(0,duration-12);
    const start=room ? Math.min(room,room*[.25,.5,.75][windowIndex]) : 0;
    trackAudition.start=start;
    if(start>0)audio.currentTime=start;
    await audio.play();
    if(trackAudition.token===token && button)button.textContent='❚❚ Stop';
  }catch(error){
    if(trackAudition.token===token){finish();toast('Cannot play this track. Try another audio format.',true);}
  }
}
document.addEventListener('click',event=>{
  const play=event.target.closest('[data-audition]');
  const another=event.target.closest('[data-audition-next]');
  const button=play||another;
  if(!button)return;
  const file=state.files.find(f=>f.id===(play?.dataset.audition||another?.dataset.auditionNext));
  if(file)playTrackAudition(file,Boolean(another));
});

// Minutes left for one file, from its own pace (restarts when its phase changes).
function uploadEta(f) {
  const now = performance.now() / 1000;
  if (f.etaPhase !== f.phase || f.progress < (f.etaFrom ?? 0)) Object.assign(f, { etaPhase: f.phase, etaFrom: f.progress, etaStart: now });
  const done = f.progress - f.etaFrom, spent = now - f.etaStart;
  if (done < .03 || spent < 3) return "";
  const left = spent / done * (1 - f.progress);
  return left < 50 ? " · <1 min" : ` · ${Math.round(left / 60)} min`;
}
function fileRow(f, typed = false) {
  return `
    <li>
      <span class="kind ${f.kind}">${fileLabel(f)}</span>
      <span class="name" title="${escapeHtml(f.name)}">${escapeHtml(f.name)}</span>
      <span class="state">${f.kind === "uploading" ? (f.phase ? escapeHtml(f.phase) + " " : "") + Math.round(f.progress * 100) + "%" + uploadEta(f) : state.syncExcluded.has(f.path) ? "No sync" : f.usage === "asset" ? "Ready" : f.automaticallySynced ? "Synced automatically" : f.small && f.kind === "video" ? "Ready · small version" : f.preview ? "Ready · preview" : f.small ? "Ready · lossless" : f.kind === "error" ? escapeHtml(f.error) : f.kind === "ignored" ? escapeHtml(f.reason || "not used") : "Ready"}</span>
      <button class="remove" data-remove-file="${f.id}" type="button" aria-label="Remove ${escapeHtml(f.name)}" title="Remove">×</button>
      ${f.recoveredFrom ? `<span class="source-note">Recovered video adopted automatically; original ${escapeHtml(f.recoveredFrom)} preserved.</span>` : ''}
      ${f.diagnosis?.status === 'damaged' ? `<span class="source-note">Local diagnosis: ${f.diagnosis.reason === 'missing_index' ? 'Missing video index. A compatible reference recording is needed.' : 'Possible damaged container.'} Original preserved.</span><button type="button" class="link" data-repair-video="${f.id}">Repair video</button>` : ''}
      ${f.splitPlan?.status === 'ready' && f.splitPlan.segments?.length > 1 ? `<span class="source-note">Long recording: ${f.splitPlan.segments.length} virtual editing sections planned. Original untouched; automated song-boundary editing is being integrated.</span>` : ''}
      ${f.wholeFile && f.kind === "error" ? `<button class="link whole" data-upload-whole="${f.id}" type="button">Upload the whole file (${(f.wholeFile.size / 1e9).toFixed(1)} GB)</button>` : ""}
      ${state.platform === 'youtube' && !state.audioTask && ['uploading','video'].includes(f.kind) && !isAudioEntry(f) ? `<label class="track-type">Camera type <select data-pending-camera="${f.id}" aria-label="Camera type for ${escapeHtml(f.name)}">${[['auto','Automatic'],['360','360'],['fixed','Fixed camera'],['moving','Moving camera']].map(([value,label])=>`<option value="${value}" ${cameraTypeOf(f)===value?'selected':''}>${label}</option>`).join('')}</select></label>` : ''}
      ${state.platform === 'youtube' && f.kind === 'video' && !isSphere(f) ? `<label class="track-type">Use as <select data-video-usage="${f.id}" aria-label="Use for ${escapeHtml(f.name)}"><option value="camera" ${!['filler','asset'].includes(f.usage) ? 'selected' : ''}>Camera</option><option value="filler" ${f.usage === 'filler' ? 'selected' : ''}>Insert · optional, no sync</option><option value="asset" ${f.usage === 'asset' ? 'selected' : ''}>Asset / logo · keep out of montage</option></select></label>` : ''}
      ${state.syncExcluded.has(f.path) ? `<span class="source-note">This camera is saved. Montara checks its recording time and matches its movement automatically.</span><button type="button" data-auto-sync="${f.id}">Retry automatic sync</button>` : ''}
      ${f.syncClipId ? syncTimingControls(f) : ''}

      ${f.path && (f.kind === "master" || f.kind === "songs") && state.audioTask !== 'master' ? `<span class="track-audition"><button type="button" data-audition="${f.id}" aria-pressed="false" aria-label="Listen to ${escapeHtml(f.name)} for 12 seconds">▶ Listen 12 s</button><button type="button" data-audition-next="${f.id}" aria-label="Listen to another part of ${escapeHtml(f.name)}">Another part</button></span>` : ""}
      ${typed && (f.kind === "master" || f.kind === "songs") ? TrackTypes.controls(f.name) : ""}
      ${f.kind === "uploading" ? `<span class="bar"><i style="width:${Math.round(f.progress * 100)}%"></i></span>` : ""}
    </li>`;
}
function syncTimingControls(file) {
  const references = videos().filter(other=>other!==file && other.syncClipId && !state.syncExcluded.has(other.path));
  return `<details class="source-note sync-timing"><summary>Advanced: adjust synchronization manually</summary>
    <p>Optional correction if the automatic result needs adjustment. Compare the same event in both cameras before saving.</p>
    <label>This camera time (seconds)<input type="number" min="0" step="0.04" value="1" data-sync-camera="${file.id}"></label>
    <label>Reference camera<select data-sync-reference="${file.id}">${references.map(other=>`<option value="${escapeHtml(other.syncClipId)}">${escapeHtml(other.name)}</option>`).join('')}</select></label>
    <label>Reference camera time (seconds)<input type="number" min="0" step="0.04" value="${Math.max(1,-(references[0]?.syncOffsetSec || 0)+1).toFixed(4)}" data-sync-reference-time="${file.id}"></label>
    <button type="button" data-sync-compare="${file.id}" ${references.length?'':'disabled'}>Compare frames</button>
    <div class="sync-frame-pair" data-sync-frames="${file.id}" role="status"></div>
    <label>Master time (seconds)<input type="number" min="0" step="0.01" data-sync-master="${file.id}"></label>
    <button type="button" data-sync-confirm="${file.id}">Confirm matching event</button></details>`;
}
document.addEventListener('click', event=>{
  if(event.target.closest('[data-auto-sync]'))void synchronizeCamerasAutomatically().catch(fail);
});
document.addEventListener('change', event => {
  const select=event.target.closest('[data-sync-reference]');
  if(!select)return;
  const reference=videos().find(file=>file.syncClipId===select.value);
  document.querySelector(`[data-sync-reference-time="${select.dataset.syncReference}"]`).value=Math.max(1,-(reference?.syncOffsetSec || 0)+1).toFixed(4);
});
document.addEventListener('click', async event => {
  const button = event.target.closest('[data-sync-compare]');
  if (!button) return;
  const file = videos().find(item=>item.id===button.dataset.syncCompare);
  const field = key=>document.querySelector(`[data-sync-${key}="${file.id}"]`);
  const output = field('frames');
  button.disabled = true;output.textContent = 'Loading the selected frames…';
  try {
    const result = await api('/stages/sync/compare',{project_id:state.projectId,clip_id:file.syncClipId,
      reference_id:field('reference').value,clip_sec:Number(field('camera').value),reference_sec:Number(field('reference-time').value)});
    output.replaceChildren(...['candidate','reference'].map(key=>{
      const figure=document.createElement('figure'),image=document.createElement('img'),caption=document.createElement('figcaption');
      image.src=result[key].image;image.alt=result[key].filename;
      caption.textContent=`${result[key].filename} · ${result[key].time_sec.toFixed(2)} s`;
      figure.append(image,caption);return figure;
    }));
    field('master').value=result.master_sec.toFixed(4);
  } catch (error) {output.textContent=error.message;}
  finally {button.disabled=false;}
});
document.addEventListener('click', async event => {
  const button = event.target.closest('[data-sync-confirm]');
  if (!button) return;
  const file = videos().find(item => item.id === button.dataset.syncConfirm);
  const masterInput = document.querySelector(`[data-sync-master="${file.id}"]`);
  const cameraInput = document.querySelector(`[data-sync-camera="${file.id}"]`);
  if (!masterInput.value || !cameraInput.value) return toast('Enter both event times.');
  button.disabled = true;
  try {
    await api('/stages/sync/anchor', {project_id:state.projectId,
      clip_id:file.syncClipId, master_sec:Number(masterInput.value), clip_sec:Number(cameraInput.value)});
    state.syncExcluded.delete(file.path);
    file.syncPending = false;
    remember(file);
    renderFiles();
    renderCameras();
    toast('Camera timing saved. Build the edit to include it.');
  } catch (error) { fail(error); }
  finally { button.disabled = false; }
});
document.addEventListener('click', async event => {
  const button=event.target.closest('[data-repair-video]');
  if (!button) return;
  const entry=state.files.find(f=>f.id===button.dataset.repairVideo);
  if (!entry?.repairSourceId || button.disabled) return;
  button.disabled=true;
  try {
    if (!window.confirm('Montara will attempt to repair this video locally. The original will never be modified. Continue?')) return;
    // Restrict automatic candidate selection to videos on the current Footage board.
    const references=state.files.filter(f=>f!==entry && f.kind==='video'
      && f.original?.name && f.original?.fingerprint).map(f=>f.original);
    const job=await montaraCompanion.requestRepair(entry.repairSourceId,references);
    if (job.status==='existing_recovery') {
      entry.kind='uploading';entry.diagnosis=null;entry.error=null;
      entry.phase='Importing recovered video';entry.progress=0;
      renderFiles();
      await uploadSmall(entry.localFile,entry);
      return;
    }
    if (job.status==='reference_candidate_found' && !job.id) {
      entry.error=`Found a likely reference among these videos (${job.candidate_count} candidate(s)), but the recovery engine is not ready. Original preserved.`;
      renderFiles();return;
    }
    if (job.status==='needs_reference') {
      entry.error='No compatible camera reference was found among the videos in this project. Add a healthy clip from the same camera and click Repair video again.';
      renderFiles();return;
    }
    if (!job.id) throw new Error('This damage cannot be recovered by remuxing.');
    entry.error='Repair running locally. Original preserved.';
    renderFiles();
    for (let i=0;i<360;i++) {
      if (entry.removed) return;
      const status=await montaraCompanion.repairStatus(job.id);
      if (!['working','queued'].includes(status.status)) {
        if (status.status==='recovered') {
          entry.kind='uploading';entry.diagnosis=null;entry.error=null;
          entry.phase='Importing recovered video';entry.progress=0;
          renderFiles();
          await uploadSmall(entry.localFile,entry);
          return;
        }
        entry.error=status.status==='recovered'
          ? 'Recovered copy is available.'
          : status.status==='needs_reference' ? 'A healthy reference clip is required for this damage.'
          : status.reason==='insufficient_space'
            ? `Not enough space for recovery. Required ${status.required_gib ?? '?'} GiB; available ${status.available_gib ?? '?'} GiB on the recovery volume. Original preserved.`
          : status.reason==='untrunc_no_recovery'
            ? 'This reference did not recover usable video. Try another healthy clip from the same camera; original preserved.'
          : `Repair unsuccessful (${status.reason || 'unknown cause'}). Original preserved.`;
        renderFiles();
        return;
      }
      await new Promise(resolve=>setTimeout(resolve,2000));
    }
    entry.error='Repair continues locally. Original preserved.';
  } catch(error) {entry.error=error.message || 'Repair unavailable.';}
  finally {button.disabled=false;renderFiles();}
});

document.addEventListener('click', event => {
  const button = event.target.closest('[data-upload-whole]');
  const entry = button && state.files.find(f => f.id === button.dataset.uploadWhole);
  if (!entry?.wholeFile) return;
  const file = entry.wholeFile;
  Object.assign(entry, { kind: "uploading", error: null, wholeFile: null, phase: "Uploading the whole file", progress: 0 });
  upload(file, entry);
  renderFiles();
});

document.addEventListener('change', event => {
  const pending = event.target.closest('[data-pending-camera]');
  if (pending) {
    const file = state.files.find(f => f.id === pending.dataset.pendingCamera);
    if (file) { file.cameraType = pending.value || undefined; remember(file); }
    return;
  }
  const select = event.target.closest('[data-video-usage]');
  const file = select && state.files.find(f => f.id === select.dataset.videoUsage);
  if (!file) return;
  file.usage = select.value;remember(file);
  state.syncExcluded.delete(file.path);
  rememberOpenEdit('footage');
  renderFiles();
});

// Every file row can be removed, also while it uploads: the upload stops and
// an unfinished server copy is discarded. Finished files simply leave this project.
document.addEventListener('click', event => {
  const button = event.target.closest('[data-remove-file]');
  if (!button) return;
  const entry = state.files.find(f => f.id === button.dataset.removeFile);
  if (!entry) return;
  if(trackAudition.id===entry.id)stopTrackAudition();
  releaseCameraAudioPreview(entry);
  entry.removed = true;
  entry.uploadController?.abort();
  footageMemory.forget(entry.id);
  if (entry.xhr && entry.kind === 'uploading') entry.xhr.abort();
  if (!entry.uploadController && entry.uploadId && entry.kind !== 'video' && entry.kind !== 'photo' && entry.kind !== 'master' && entry.kind !== 'songs') {
    fetch(`/montara/uploads/${entry.uploadId}`, {method: 'DELETE'}).catch(() => {});
  }
  state.files = state.files.filter(f => f !== entry);
  if (!state.files.some(f => f.sample)) $('#sampleNote').hidden = true;
  renderFiles();
});
function renderFiles() {
  $('#stageSessionOptions').hidden = state.platform !== 'youtube' || !!state.audioTask && state.audioTask!=='session';
  $('#stageAudioOptions').hidden=!!state.audioTask;
  $('#taskHelp').textContent=state.audioTask ? AUDIO_TASKS[state.audioTask][1] : state.platform==='youtube' ? 'Add the cameras and a finished mix of the same performance. A 360 video lets you turn the view inside the picture; use a stitched MP4.' : 'Choose your clips, then the part you want to turn into a reel.';
  $('#footage .branding').hidden=!!state.audioTask;$('#footage .small-note').hidden=!!state.audioTask;
  $('#audioSub').textContent=state.audioTask==='master'?'One finished mix, in full quality.':state.audioTask==='session'?'One finished mix or separate instrument tracks.':state.audioTask?'One track per instrument or microphone.':state.platform==='youtube'?'A finished song master, or separate tracks for an automatic mix.':'Optional: the song for your reel.';
  $('[data-drop=audio] strong').textContent=state.audioTask==='master'?'Drop your finished mix':'Drop your audio tracks';
  $('[data-drop=audio] input').multiple=state.audioTask!=='master';
  $('#footage .boxes').classList.toggle('audio-only',!!state.audioTask);
  $('[data-drop="video"]').closest('.box').hidden = state.platform === 'youtube' && $('#stageAudioOnly').checked;
  // Several tracks of one recording: each one says what it is (pre-filled from its name).
  const typed = state.platform === "youtube" && audioTracks().length >= 2;
  // Do not rebuild the list under an open track-type menu (other uploads keep reporting progress).
  if (!document.activeElement?.closest?.("#audioFiles .track-type"))
    $("#audioFiles").innerHTML = state.files.filter(isAudioEntry).map(f => fileRow(f, typed)).join("");
  $("#audioFiles").classList.toggle("compact", state.files.filter(isAudioEntry).length > 4);
  const focusedCamera = document.activeElement?.closest?.('[data-pending-camera]');
  if (!state.files.some(f => f.id === focusedCamera?.dataset.pendingCamera && f.kind === 'uploading'))
    $("#videoFiles").innerHTML = state.files.filter((f) => !isAudioEntry(f)).map(fileRow).join("");
  const master = state.files.find((f) => f.kind === "master");
  let hint = "";
  const visualInput=$('[data-drop="video"] input');
  visualInput.accept=state.platform==="reel"?"video/*,.mov,.mp4,.mts,image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp":"video/*,.mov,.mp4,.mts";
  let ready = (visuals().length > 0 || audioOnly()) && state.uploads === 0;
  if (mixerMode()) hint = `${audioTracks().length} separate tracks: Montara will mix them for you, then you can adjust every fader.`;
  else if (state.platform === "youtube" && !master) { hint = "Stage needs the master audio (one mixed track of the song) to sync every camera."; ready = false; }
  if (state.platform === "reel" && !master && videos().length > 1) hint = "Tip: add the song so the reel cuts on the music.";
  if (state.platform === "reel" && visuals().some(f=>f.kind==="photo") && !master) {hint="Add an audio master for the photographs.";ready=false;}
  if (state.platform === "reel" && master) hint = "The reel uses your song master. Camera sound is muted.";
  if (state.platform === "reel" && state.files.some(f=>f.sample) && !master) { hint = "The example song master is missing. Reopen the example."; ready = false; }
  if (state.uploads) hint = state.platform === "youtube" && !state.audioTask ? "Files are preparing in the background. You can name the project and choose camera types now." : "Uploading…";
  if (state.platform === 'youtube' && $('#fullSessionOn').checked && !state.uploads && audioTracks().length) hint = audioTracks().length===1?'Find and review the cuts. Export each song without mixing or mastering.':'Find and review the songs, then export their mixes.';
  const longest = Math.max(0, ...state.files.filter(isAudioEntry).map(f => f.duration || 0));
  if (state.platform === 'youtube' && !$('#fullSessionOn').checked && !state.uploads && longest > 20 * 60) hint = `Your audio is ${Math.round(longest / 60)} min long. If it is a whole session and you want one song, tick Full session to find the songs first, or trim the tracks to that song.`;
  // Long sessions: everything scales with how much audio comes in.
  if (state.platform === 'youtube' && longest > 30 * 60) hint = `${hint ? hint + ' ' : ''}Tip: only send what you need. If you want a few songs from a ${Math.round(longest / 60)} min session, export just that part of the tracks: uploading, finding songs and mixing all take much less time.`;
  if (state.platform === 'youtube' && videos().length && (audioTracks().length >= 2 || state.files.some(f=>f.preview)) && !state.uploads)
    hint = 'Montara will find, mix and master the song in your videos.';
  if(state.audioTask==='master'){hint=audioTracks().length>1?'Choose one finished mix for mastering.':'';ready=audioTracks().length===1 && state.uploads===0;}
  if (!audioOnly() && state.branding === "mine" && !state.hasLogo) { hint = "Choose your logo, or pick another option."; ready = false; }
  $("#footageHint").textContent = hint;
  $("#continueFootage").disabled = !ready;
  $("#continueFootage").textContent=state.platform==='youtube' && videos().some(file=>file.syncPending)?'Synchronize cameras automatically':'Continue';
  if (state.platform === "show") renderShowInput();
}

// ---------- branding ----------
async function loadBranding() {
  try {
    const data = await api("/montara/branding");
    state.branding = data.mode;
    state.hasLogo = Boolean(data.has_logo);
    const radio = document.querySelector(`input[name=branding][value="${data.mode}"]`);
    if (radio) radio.checked = true;
    if (data.has_logo) await showLogoPreview();
    renderFiles();
  } catch (error) { console.warn('Could not load branding', error); }
}
async function showLogoPreview() {
  const img = $("#myLogoPreview");
  const response = await fetch(`/montara/logo?t=${Date.now()}`, {cache:'no-store'});
  if (!response.ok) throw new Error('The saved logo could not be loaded. Choose it again.');
  const blob = await response.blob();
  if (!blob.size || !/^image\/(png|jpeg|webp)$/.test(blob.type))
    throw new Error('The saved logo is not a valid image. Choose it again.');
  const url = URL.createObjectURL(blob);
  await new Promise((resolve,reject)=>{
    const check=new Image();
    check.onload=resolve;
    check.onerror=()=>reject(new Error('The saved logo is not a readable image.'));
    check.src=url;
  }).catch(error=>{URL.revokeObjectURL(url);throw error;});
  if (img.dataset.logoUrl) URL.revokeObjectURL(img.dataset.logoUrl);
  img.src=img.dataset.logoUrl=url;
  img.hidden=false;
  $("#pickLogo").textContent="Change logo";
}
$$("input[name=branding]").forEach((radio)=>radio.addEventListener("change",()=>{
  state.branding=radio.value;
  if (radio.value==="mine" && !state.hasLogo) $("#logoInput").click();
  renderFiles();
}));
$("#pickLogo").addEventListener("click",(event)=>{
  event.preventDefault();
  $("#logoInput").click();
});
$("#logoInput").addEventListener("change",async(event)=>{
  const file=event.target.files[0];
  event.target.value="";
  if (!file)return;
  if (file.size > 9*1024*1024) {
    toast('Choose a logo smaller than 9 MiB.',true);
    return;
  }
  const button=$("#pickLogo");
  button.disabled=true;
  button.textContent='Saving logo…';
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),45000);
  try {
    const body=new FormData();body.append('file',file);
    const response=await fetch('/montara/logo',{method:'POST',body,signal:controller.signal});
    const result=await response.json().catch(()=>({}));
    if (!response.ok)
      throw new Error(result.error?.message || result.error || 'Logo upload failed ('+response.status+').');
    await showLogoPreview();
    state.hasLogo=true;
    state.branding='mine';
    document.querySelector('input[name=branding][value="mine"]').checked=true;
    toast('Logo saved. Continue is available.');
  } catch(error) {
    toast(error.name==='AbortError'?'Logo upload timed out. Retry the same image.':error.message || 'Logo upload failed.',true);
  } finally {
    clearTimeout(timeout);
    button.disabled=false;
    if (!state.hasLogo) button.textContent='Choose logo';
    renderFiles();
  }
});

// ---------- continue: register the project, then cameras ----------
$("#continueFootage").addEventListener("click", () => {
  const generation = work.generation;
  registerProject().catch(error => { if (generation === work.generation) fail(error); });
});

// Pulse format: the engine's reel_aspect (9:16, 16:9, mix = framed, mix_vertical_horizontal = mixed).
const reelFormat = () => document.querySelector("input[name=format]:checked")?.value || "9:16";
const engineReelFormat = () => globalThis.MONTARA_PILOT_FREE && reelFormat()==="16:9" ? "16:9" : ({"16:9":"mix",mix:"mix_vertical_horizontal",mix_vertical_horizontal:"mix_vertical_horizontal"})[reelFormat()] || "9:16";
$$("input[name=format]").forEach((radio) => radio.addEventListener("change", () => {
  $("#mixShareRow").hidden = reelFormat() !== "mix";
}));

function inputs() {
  const master = mixerMode() ? (state.mixMaster ? { path: state.mixMaster } : null) : state.files.find((f) => f.kind === "master");
  return {
    master: master?.path || "",
    songs: mixerMode() ? "" : state.files.find((f) => f.kind === "songs")?.path || "",
    videos: visuals().map((f) => f.path),
  };
}

const LONG_AUDIO_BYTES = 150 * 1024 * 1024, LONG_AUDIO_SECONDS = 20 * 60;
// A whole jam goes to song detection, never to the one-song mixer: that mixer would
// analyse and download every full-length track (and previews can only be exported per song).
function isWholeSession() {
  const audio = state.files.filter(isAudioEntry);
  return audio.some(f => f.preview || (Number(f.duration)>LONG_AUDIO_SECONDS) ||
    (!(Number(f.duration)>0) && (f.original?.size || f.sourceBytes || f.memory?.size || 0)>LONG_AUDIO_BYTES));
}

async function registerProject({mixed = false} = {}) {
  if (state.uploads) return toast('Wait for the files to finish preparing.');
  if(state.audioTask==='master')return runMasterOnly().catch(fail);
  if(work.cancelling)return toast('Wait for cancellation to finish.');
  if(!mixed && await resumePendingCameraTiming())return;
  if(!mixed){state.mixMaster=null;state.mixDownload=null;state.syncExcluded.clear();}
  if (!mixed && state.platform === 'youtube' && videos().length && (audioTracks().length >= 2 || state.files.some(f=>f.preview))) return openFullSession(true);
  if (!mixed && videos().length && state.files.some(f => f.preview)) return toast('Some audio was sent as a light session preview. Remove it and add it again to use it in a video.', true);
  if (!state.audioTask && state.platform === 'youtube' && !videos().length && !$('#fullSessionOn').checked && isWholeSession()) {
    $('#fullSessionOn').checked = true;
    toast('This is a whole session: Montara finds the songs first, then mixes each one.');
  }
  if (!mixed && state.platform === 'youtube' && !videos().length && $('#fullSessionOn').checked) return openFullSession();
  $("#continueFootage").disabled = true;
  try {
    if (audioOnly()) { state.mixMaster = null; state.projectId = null; return await openMixer(); }
    await api("/montara/branding", { mode: state.branding });
    const name = $("#videoName").value.trim() || todayName();
    const data = inputs();
    if (montaraCompanion.info && !state.localProject) {
      toast("Choose on your Mac where Montara keeps this project (a window opened).");
      state.localProject = await montaraCompanion.projectFolder(name, state.files.filter((f) => f.original).map((f) => f.original));
      if (state.localProject) toast(`Project folder: ${state.localProject.folder}`);
    }
    // The temporary draft used to sync cameras to a long session belongs to the
    // pre-mix guide audio. Once a song master is rendered, create a fresh final
    // project; reusing the old draft can leave /wizard/start without a prepared
    // project even though /wizard/prepare briefly reports waiting_choice.
    // Keep selected cameras, filler choices and viewpoint edits in state.
    const existingProject = !mixed ? state.projectId : null;
    const draft = await api("/wizard/draft", { name, project_id: existingProject, platform: state.platform, audio_paths: data.master ? [data.master] : [], ...data });
    if (!mixed) {state.mixMaster = null;state.mixDownload = null;}
    if (!draft.project_id) throw new Error("The server did not return a project identity.");
    state.projectId = draft.project_id;
    if(state.localProject) rememberLocalFolder();
  } finally {
    $("#continueFootage").disabled = false;
  }
  if (state.platform === "show") return makeShow();
  if (mixerMode() && !state.mixMaster) return openMixer();
  const needsCameras = visuals().length > 0;
  if (!needsCameras) return afterCameras();
  renderCameras();
  openSongRange();
  show("cameras");
}

// ---------- cameras & 360 viewpoints ----------
function cameraTypeOf(f){
  const type=({fixed_rear:'fixed',handheld:'moving'})[f.cameraType] || f.cameraType;
  if(['auto','360','fixed','moving'].includes(type))return type;
  return ['equirect','raw_insv'].includes(f.projection) || /\.insv$/i.test(f.name)?'360':
    state.roles[f.path]==='fixed_rear'?'fixed':state.roles[f.path]==='handheld'?'moving':'auto';
}
function musicianChecks(selected, attribute) {
  return state.cameraMusicians.musicians.map(person => `<label class="opt"><input type="checkbox" ${attribute}="${person.id}" ${selected.includes(person.id)?'checked':''}><span>${escapeHtml(person.name)}${person.instrument?' · '+escapeHtml(person.instrument):''}</span></label>`).join('');
}
function renderMusicianRoster() {
  const root=$('#musicianRoster');
  root.hidden=state.platform!=='youtube';
  if(root.hidden)return;
  root.innerHTML=`<h3>Which musicians appear in your videos?</h3><p class="hint">Enter instruments, roles or names once, then select who appears in each camera.</p>
    <div class="musician-roster">${state.cameraMusicians.musicians.map(person=>`<div class="cam"><input data-musician-name="${person.id}" aria-label="Musician or instrument" maxlength="80" value="${escapeHtml(person.name)}"><input data-musician-instrument="${person.id}" aria-label="Instrument for ${escapeHtml(person.name)}" placeholder="Instrument (optional)" maxlength="80" value="${escapeHtml(person.instrument)}"><button type="button" class="btn ghost small" data-remove-musician="${person.id}" aria-label="Remove ${escapeHtml(person.name)}">Remove</button></div>`).join('')}</div>
    <label>Musicians or instruments (separated by commas)<input id="newMusicians" type="text" maxlength="1000" placeholder="Singer, Drums, Bass, Guitar, Keys, Trumpet"></label><button type="button" class="btn ghost small" id="addMusicians">Add musicians</button>`;
  root.querySelectorAll('[data-musician-name]').forEach(input=>input.onchange=()=>{
    const person=state.cameraMusicians.musicians.find(p=>p.id===input.dataset.musicianName);
    if(person&&input.value.trim())person.name=input.value.trim();
  });
  root.querySelectorAll('[data-musician-instrument]').forEach(input=>input.onchange=()=>{
    const person=state.cameraMusicians.musicians.find(p=>p.id===input.dataset.musicianInstrument);
    if(person)person.instrument=input.value.trim();
  });
  root.querySelectorAll('[data-remove-musician]').forEach(button=>button.onclick=()=>{
    const id=button.dataset.removeMusician;
    state.cameraMusicians.musicians=state.cameraMusicians.musicians.filter(person=>person.id!==id);
    for(const selected of Object.values(state.cameraMusicians.cameras))selected.splice(0,selected.length,...selected.filter(item=>item!==id));
    for(const slots of Object.values(state.cameraMusicians.views))for(const selected of Object.values(slots))selected.splice(0,selected.length,...selected.filter(item=>item!==id));
    renderCameras();
  });
  root.querySelector('#newMusicians').addEventListener('keydown', event=>{
    if(event.key==='Enter'){
      event.preventDefault();
      root.querySelector('#addMusicians').click();
    }
  });
  root.querySelector('#addMusicians').onclick=()=>{
    const names=root.querySelector('#newMusicians').value.split(',').map(s=>s.trim()).filter(Boolean);
    for(const name of names){
      if(name.length>80 || state.cameraMusicians.musicians.length>=200)continue;
      if(state.cameraMusicians.musicians.some(p=>p.name.toLocaleLowerCase()===name.toLocaleLowerCase()))continue;
      state.cameraMusicians.musicians.push({id:'m_'+crypto.randomUUID().replace(/-/g,'').slice(0,12),name,instrument:''});
    }
    renderCameras();
  };
}
function renderCameras() {
  $$('#sphereList .pano-img[data-object-url]').forEach(node=>URL.revokeObjectURL(node.dataset.objectUrl));
  $('#cameras>h2').textContent=state.platform==='reel'?'Choose the music':'Your cameras';
  $('#cameras>.lead').hidden=state.platform==='reel';
  $('#cameraList').hidden=state.platform==='reel';
  renderMusicianRoster();
  $('#cameraList').innerHTML=videos().filter(f=>f.usage!=='filler' && !state.syncExcluded.has(f.path)).map((f,index)=>`<div class="cam" data-musician-camera="${escapeHtml(f.path)}"><span class="kind video">${String(index+1).padStart(2,'0')}</span><div class="camera-reference" style="width:100%;max-width:320px"><video data-camera-reference muted playsinline preload="none" style="display:none;width:100%;aspect-ratio:16/9;object-fit:contain;background:#111;border-radius:8px"></video><span data-camera-reference-status class="hint"></span></div><span class="name">${escapeHtml(f.name)}</span><span class="hint">${escapeHtml(cameraTypeOf(f))} · set in Box</span><div class="musician-choices" style="display:flex;flex-wrap:wrap;gap:8px">${musicianChecks(state.cameraMusicians.cameras[f.path]||[],'data-camera-musician')}</div><button type="button" class="btn ghost small" data-all-musicians style="font-size:12px;opacity:.8">Whole band</button><button type="button" class="btn ghost small" data-no-musicians>None identified</button></div>`).join('');
  $$('#cameraList [data-musician-camera]').forEach(row=>{
    const file=videos().find(f=>f.path===row.dataset.musicianCamera);
    const reference=row.querySelector('[data-camera-reference]');
    const referenceStatus=row.querySelector('[data-camera-reference-status]');
    if(file?.localFile && !isSphere(file)){
      reference.muted=true;
      reference.preload='metadata';
      reference.onloadedmetadata=()=>{
        reference.currentTime=Math.min(2,reference.duration/2 || 0);
      };
      reference.onseeked=()=>{
        reference.style.display='block';
        referenceStatus.textContent='';
      };
      reference.onerror=()=>{
        reference.style.display='none';
        referenceStatus.textContent='Reference frame unavailable';
      };
      reference.src=(file.objectUrl ||= URL.createObjectURL(file.localFile));
    }else{
      referenceStatus.textContent=file && isSphere(file)
        ? '360° — reference below'
        : 'Local reference unavailable';
    }
    const save=()=>{state.cameraMusicians.cameras[row.dataset.musicianCamera]=[...row.querySelectorAll('[data-camera-musician]:checked')].map(item=>item.dataset.cameraMusician);};
    row.querySelectorAll('[data-camera-musician]').forEach(box=>box.onchange=save);
    row.querySelector('[data-all-musicians]').onclick=()=>{row.querySelectorAll('[data-camera-musician]').forEach(box=>box.checked=true);save();};
    row.querySelector('[data-no-musicians]').onclick=()=>{row.querySelectorAll('[data-camera-musician]').forEach(box=>box.checked=false);save();};
  });
  const spheres=videos().filter(isSphere);
  $('#sphereList').innerHTML=spheres.map((f,index)=>`<div class="sphere" data-sphere="${index}"><h3><span class="kind video">360</span> ${escapeHtml(f.name)}</h3><p class="hint">Choose a viewpoint, click where it should look, and give it a name.</p><div class="sphere-body"><div class="sphere-slots"><ul class="slots"></ul><button type="button" class="btn ghost small add-point-of-view">+ Add Point of View</button></div><div class="pano-wrap"><div class="pano"><div class="pano-img"></div><span class="loading">Loading 360 frame…</span></div><p class="hint tiny">Drag to turn · click to place the viewpoint</p><div class="preview"><div class="pv"><img alt="" hidden draggable="false"></div><span class="hint">Drag to aim, scroll to zoom.</span></div></div></div></div>`).join('');
  spheres.forEach((f,index)=>setupSphere(f,$(`[data-sphere="${index}"]`)));
}

function setupSphere(file, root) {
  const views = state.viewpoints[file.path] ||= {};
  const slotEntries = () => [...VIEW_SLOTS, ...Object.keys(views).filter(key => /^custom_([1-9]|1[0-6])$/.test(key)).sort((a,b) => Number(a.slice(7))-Number(b.slice(7))).map(key => [key, views[key]?.subject || "New viewpoint"])];
  let active = Object.keys(views).find((slot) => views[slot].enabled) || "full_stage";
  root.querySelector(".add-point-of-view").onclick = () => {
    const key = Array.from({length:16}, (_,i)=>`custom_${i+1}`).find(key => !views[key]);
    if (!key) return toast("Maximum of 16 extra viewpoints for this camera.");
    const base = views[active] || views.full_stage || {};
    views[key] = {yaw:base.yaw ?? 0,pitch:base.pitch ?? 0,fov:base.fov ?? 110,
      projection_preset:base.projection_preset || "linear",subject:`View ${key.slice(7)}`,who:"general",enabled:false};
    active=key;renderSlots();drawMarkers();preview();
    const input=root.querySelector(`.slot[data-slot="${key}"] input[type=text]`);
    input?.focus();input?.select();
    toast("Name your view, then click on the 360 panorama to aim it.");
  };
  const pano = root.querySelector(".pano");
  const panoImg = pano.querySelector(".pano-img");
  // The panorama scrolls sideways (it wraps around); start with the stage in the middle.
  const anchor = views.full_stage || Object.values(views).find((v) => v.enabled);
  let offset = anchor ? wrap(0.5 - (anchor.yaw + 180) / 360) : 0;
  const frame = new Image();
  const status = pano.querySelector('.loading');
  const retry = document.createElement('button');
  retry.type = 'button'; retry.className = 'btn ghost small';
  retry.textContent = 'Retry 360 frame'; retry.hidden = true;
  status.after(retry);
  let attempt = 0;
  let frameUrl = null;
  const fail = () => {
    if (!root.isConnected) return;
    status.hidden = false;
    status.textContent = 'Could not load the 360 frame.';
    retry.hidden = false;
  };
  frame.onload = () => {
    if (!root.isConnected) return;
    status.hidden = true; retry.hidden = true;
    panoImg.style.backgroundImage = `url("${frame.src}")`;
    place(); preview();
  };
  frame.onerror = fail;
  const loadFrame = async () => {
    const request = ++attempt;
    retry.hidden = true; status.hidden = false;
    status.textContent = 'Loading 360 frame…';
    try {
      const response = await fetch(`/api/v1/wizard/spherical-source-frame?source=${encodeURIComponent(file.path)}`, {cache:'no-store'});
      if (!response.ok) throw new Error('Panorama unavailable');
      const blob = await response.blob();
      if (!root.isConnected || request !== attempt) return;
      const previous = frameUrl;
      frameUrl = URL.createObjectURL(blob);
      panoImg.dataset.objectUrl = frameUrl;
      frame.src = frameUrl;
      if (previous) URL.revokeObjectURL(previous);
    } catch (_) {
      if (request === attempt) fail();
    }
  };
  retry.onclick = loadFrame;
  loadFrame();

  function wrap(v) { return ((v % 1) + 1) % 1; }
  new ResizeObserver(() => place()).observe(pano);
  function place() {
    // Percentages do nothing on a full-width background: shift it in pixels (it repeats sideways).
    panoImg.style.backgroundPositionX = `${offset * panoImg.clientWidth}px`;
    panoImg.style.backgroundSize = "100% 100%";
    drawMarkers();
  }

  function renderSlots() {
    root.querySelector(".slots").innerHTML = slotEntries().map(([slot, fallback]) => {
      const view = views[slot];
      return `<li class="slot ${slot === active ? "on" : ""} ${view?.enabled ? "set" : ""}" data-slot="${slot}">
        <input type="checkbox" ${view?.enabled ? "checked" : ""} title="Use this point of view">
        <input type="text" value="${escapeHtml(view?.subject || fallback)}" maxlength="24" title="Name">
        <select class="who" title="Who it shows">${WHO.map(([value, label]) => `<option value="${value}" ${whoOf(slot, view) === value ? "selected" : ""}>${label}</option>`).join("")}</select>


      </li>`;
    }).join("");
    root.querySelectorAll(".slot").forEach((li) => {
      const slot = li.dataset.slot;
      li.addEventListener("click", (e) => { if (e.target.tagName !== "INPUT" && e.target.tagName !== "SELECT") { select(slot); } });
      li.querySelector("input[type=checkbox]").addEventListener("change", (e) => {
        if (!views[slot]) { select(slot); return toast("Now click in the 360 image where this view should look."); }
        views[slot].enabled = e.target.checked; drawMarkers();
      });
      li.querySelector("input[type=text]").addEventListener("input", (e) => { if (views[slot]) { views[slot].subject = e.target.value; drawMarkers(); } });
      li.querySelector("input[type=text]").addEventListener("focus", () => { active = slot; root.querySelectorAll(".slot").forEach((x) => x.classList.toggle("on", x.dataset.slot === slot)); drawMarkers(); preview(); });
      li.querySelector("select.who").addEventListener("change", (e) => { if (views[slot]) views[slot].who = e.target.value; });
      li.querySelectorAll('[data-view-musician]').forEach(box=>box.onchange=()=>{
        const selected=[...li.querySelectorAll('[data-view-musician]:checked')].map(item=>item.dataset.viewMusician);
        const visible=state.cameraMusicians.cameras[file.path]||[];
        if(selected.some(id=>!visible.includes(id))){box.checked=false;return toast('First choose this musician for the camera.');}
        (state.cameraMusicians.views[file.path] ||= {})[slot]=selected;
      });
      li.querySelector("select.zoom")?.addEventListener("change", (e) => {
        if (!views[slot]) return;
        setZoom(slot, ZOOMS.find(([value]) => value === e.target.value));
        if (slot === active) preview();
      });
    });
  }

  function select(slot) { active = slot; renderSlots(); drawMarkers(); preview(); }
  function setZoom(slot, zoom) { views[slot].fov = zoom[2]; views[slot].projection_preset = zoom[3]; }

  function drawMarkers() {
    pano.querySelectorAll(".pin").forEach((pin) => pin.remove());
    for (const [slot, view] of Object.entries(views)) {
      if (!view.enabled && slot !== active) continue;
      const pin = document.createElement("span");
      pin.className = "pin" + (slot === active ? " on" : "");
      pin.style.left = `${wrap((view.yaw + 180) / 360 + offset) * 100}%`;
      pin.style.top = `${(90 - view.pitch) / 180 * 100}%`;
      pin.textContent = view.subject || slot;
      pano.append(pin);
    }
  }

  // The view is drawn in the browser from the panorama already on screen (WebGL), so
  // aiming and zooming are instant. The engine's exact view (wide presets are not
  // rectilinear) replaces it once the person stops moving, if it is still current.
  let previewTimer = null, previewToken = 0;
  function preview() {
    const view = views[active];
    const img = root.querySelector(".preview img");
    if (!view) { img.hidden = true; return; }
    const token = ++previewToken;
    let local = "";
    // Wide and Ultra wide are stereographic in the engine (fisheye look), not stretched rectilinear.
    const stereographic = ["megaview", "ultrawide", "tiny_planet", "crystal_ball"].includes(view.projection_preset || zoomOf(view)[3]);
    try { local = webSphericalStill(frame, { yaw: view.yaw, pitch: view.pitch, fov: view.fov, projection: stereographic ? "sg" : "flat" }); } catch (error) { console.warn(error); }
    if (local) { img.src = local; img.hidden = false; }
    clearTimeout(previewTimer);
    previewTimer = setTimeout(() => {
      const zoom = zoomOf(view);
      const params = new URLSearchParams({ source: file.path, shot: active, yaw: view.yaw, pitch: view.pitch, fov: view.fov,
        projection_preset: view.projection_preset || zoom[3], time_sec: 20 });
      const exact = new Image();
      exact.onload = () => { if (token === previewToken) { img.src = exact.src; img.hidden = false; } };
      exact.src = `/api/v1/wizard/spherical-preview?${params}`;
    }, local ? 1500 : 0);
  }

  // Panorama: drag turns it, a click (no drag) places the selected point of view.
  let drag = null;
  pano.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, start: offset, moved: false }; pano.setPointerCapture(e.pointerId); });
  pano.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = (e.clientX - drag.x) / pano.getBoundingClientRect().width;
    if (Math.abs(e.clientX - drag.x) > 4) drag.moved = true;
    if (drag.moved) { offset = wrap(drag.start + dx); place(); }
  });
  pano.addEventListener("pointerup", (e) => {
    const wasDrag = drag?.moved;
    drag = null;
    if (wasDrag) return;
    const rect = pano.getBoundingClientRect();
    const x = wrap((e.clientX - rect.left) / rect.width - offset);
    const y = Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height));
    const label = slotEntries().find(([slot]) => slot === active)?.[1] || "Custom view";
    const previous = views[active];
    views[active] = {
      yaw: Math.round((x * 360 - 180) * 10) / 10,
      pitch: Math.round((90 - y * 180) * 10) / 10,
      fov: previous?.fov || 110,
      projection_preset: previous?.projection_preset || "linear",
      subject: previous?.subject || label,
      enabled: true,
    };
    renderSlots(); drawMarkers(); preview();
  });

  // Preview: drag to aim the selected view, scroll to change the zoom level.
  const pv = root.querySelector(".pv");
  let aim = null;
  pv.addEventListener("pointerdown", (e) => { const view = views[active]; if (!view) return; aim = { x: e.clientX, y: e.clientY, yaw: view.yaw, pitch: view.pitch }; pv.setPointerCapture(e.pointerId); });
  pv.addEventListener("pointermove", (e) => {
    const view = views[active];
    if (!aim || !view) return;
    const width = pv.getBoundingClientRect().width;
    const degPerPx = Math.min(view.fov, 110) / width;
    view.yaw = Math.round(((((aim.yaw - (e.clientX - aim.x) * degPerPx) + 180) % 360 + 360) % 360 - 180) * 10) / 10;
    view.pitch = Math.round(Math.max(-89, Math.min(89, aim.pitch + (e.clientY - aim.y) * degPerPx)) * 10) / 10;
    drawMarkers(); preview();
  });
  pv.addEventListener("pointerup", () => { if (aim) { aim = null; preview(); } });
  pv.addEventListener("wheel", (e) => {
    const view = views[active];
    if (!view) return;
    e.preventDefault();
    const index = ZOOMS.indexOf(zoomOf(view));
    const next = ZOOMS[Math.max(0, Math.min(ZOOMS.length - 1, index + (e.deltaY > 0 ? 1 : -1)))];
    setZoom(active, next);
    renderSlots(); preview();
  }, { passive: false });

  renderSlots();
  preview();
}

$("#continueCameras").addEventListener("click", async () => {
  const button = $("#continueCameras");
  if (button.disabled) return;
  button.disabled = true;
  try { await saveCameras(); await afterCameras(); }
  catch (error) { fail(error); }
  finally { button.disabled = false; }
});

function savedEditMatches(project, selected) {
  const wizard=project.settings?.wizard || {}, stages=project.stages || {};
  if(stages.edit?.status!=='done' || stages.cut?.status!=='done')return false;
  const trim=wizard.audio_trim || {};
  if(wizard.platform!==selected.platform)return false;
  if(!!trim.locked_loop!==!!selected.lockedLoop)return false;
  if(Math.abs(Number(trim.start_sec || 0)-selected.start)>0.001)return false;
  if(selected.end!==null && Math.abs(Number(trim.end_sec)-selected.end)>0.001)return false;
  if(selected.platform==='reel'){
    if(Number(wizard.reel_duration_sec)!==selected.duration)return false;
    if((wizard.reel_aspect || '9:16')!==selected.aspect)return false;
    if(String(wizard.reel_mix_vertical_ratio || 'auto')!==String(selected.ratio))return false;
  }
  return true;
}

async function afterCameras() {
  if(mixerMode() && !state.mixMaster)return openMixer();
  // The saved plan already owns shot timings, camera choices and framing.
  // Camera setters invalidate edit/cut when changed; unchanged settings must
  // reopen that plan instead of starting a new automatic edit.
  if(state.projectId){
    const project=await api('/project');
    if(savedEditMatches(project,{platform:state.platform,start:range.start,end:state.platform==="reel"&&!range.manual?null:range.end,
      lockedLoop:!!range.lockedLoop && range.lockedLoop.start===range.start && range.lockedLoop.end===range.end, duration:Number($('#reelDuration').value),aspect:engineReelFormat(),
      ratio:reelFormat()==='mix'?$('#mixShare').value:'auto'})){
      const sync=await api('/artifacts/sync');
      const pending=updateCameraTiming(videos(),sync);
      if(pending.length)return showCameraTiming(pending);
      return openFrames();
    }
  }
  return make();
}

// ---------- mixer ----------
// Original filename is always the Owner audio key; presentation alone
// shortens names and sorts by instrument.
const MixerChannels = (() => {
  const order=['kick','snare','hh','drums','overhead','percussion','bass',
    'guitar','guitar_electric','guitar_acoustic','keys','keys_l','keys_r',
    'synth','horn','sax','trumpet','trombone','flute','violin','strings',
    'room','other','vocal','co_lead_vocal','backing_vocal','choir','podcast_voice','narration'];
  const role=t=>{
    const identified=TrackTypes.of(t.file);
    if(identified.chosen)return identified.type;
    const type=identified.type;
    return type==='other'&&t.role&&t.role!=='other'?t.role:type;
  };
  const family=t=>{
    const kind=role(t);
    if(['kick','snare','hh','drums','overhead','percussion'].includes(kind))return 'drums';
    if(kind==='bass')return 'bass';
    if(['guitar','guitar_electric','guitar_acoustic'].includes(kind))return 'guitars';
    if(['keys','keys_l','keys_r','synth'].includes(kind))return 'keys';
    if(['horn','sax','trumpet','trombone','flute'].includes(kind))return 'horns';
    if(['vocal','co_lead_vocal','backing_vocal','choir','podcast_voice','narration'].includes(kind))return 'voices';
    return 'other';
  };
  const short=t=>{
    const label=TrackTypes.sourceLabel(t.file)||t.name||t.file;
    const kind=role(t);
    if(kind==='kick')return /kick\s*in/i.test(label)?'Kick In':
      /kick\s*out/i.test(label)?'Kick Out':'Kick';
    if(kind==='snare')return 'Snare';
    if(kind==='hh')return 'Hi-hat';
    if(kind==='overhead')return 'Overhead';
    if(kind==='drums')return /^tom/i.test(label)?label:'Drums';
    if(kind==='bass')return 'Bass';
    if(['guitar','guitar_electric'].includes(kind))return 'Guitar';
    if(kind==='guitar_acoustic')return 'Acoustic guitar';
    if(['keys','keys_l','keys_r'].includes(kind))return 'Piano / Keys';
    if(kind==='synth')return 'Synth';
    if(kind==='sax')return 'Sax';
    if(kind==='trumpet')return 'Trumpet';
    if(['vocal','co_lead_vocal','backing_vocal','choir','podcast_voice','narration'].includes(kind))return label;
    return label;
  };
  const rank=t=>{const i=order.indexOf(role(t));return i<0?order.length:i;};
  const sort=tracks=>tracks.map((track,i)=>({track,i})).sort((a,b)=>
    rank(a.track)-rank(b.track)||short(a.track).localeCompare(short(b.track))||a.i-b.i).map(x=>x.track);
  const stereoStem=t=>(TrackTypes.sourceLabel(t.file)||'')
    .replace(/(?:[ _-]+(?:left|right|l|r)|(?<=[a-z])(?:L|R))$/i,'').trim().toLowerCase();
  return Object.freeze({role,family,short,sort,stereoStem});
})();
const mix = { job: null, project: null, sources: [], plan: null, ctx: null, nodes: {}, buffers: {}, playing: false, startedAt: 0, offset: 0, master: null, timer: null };

// Saved audio projects use the same Owner's Mixer source files after Engine restarts.
// Every save contains stable project ID + revision, never an Owner or storage root.
let audioSaveTimer = null;
let audioSaveQueue = Promise.resolve();
function collectAudioControls() {
  return Object.fromEntries((mix.plan?.tracks || []).map(t => [t.file, {
    fader_db:t.fader_db, mute:!!t.mute, pan:t.pan,
    eq:t.eq ? JSON.parse(JSON.stringify(t.eq)) : null,
    fx:t.fx ? JSON.parse(JSON.stringify(t.fx)) : null
  }]));
}
function saveAudioProject() {
  if (fullSession.active || !mix.job || !mix.plan || !mix.sources.length || !audioOnly()) return Promise.resolve();
  audioSaveQueue = audioSaveQueue.catch(() => {}).then(async () => {
    const result = await api('/montara/mix/projects', {
      name:$('#videoName').value.trim() || todayName(),
      project_id:mix.project?.id || null,revision:mix.project?.revision ?? null,
      sources:mix.sources,track_types:TrackTypes.forFiles(mix.sources),
      controls:collectAudioControls(),master_path:mix.masterPath || null
    });
    mix.project = result;
    return result;
  });
  return audioSaveQueue;
}
function queueAudioSave() {
  clearTimeout(audioSaveTimer);
  audioSaveTimer=setTimeout(() => saveAudioProject().catch(error =>
    toast(error.message || 'Could not save audio project',true)),650);
}
// Only genuine user edits trigger autosave; animated faders and presets do not.
document.addEventListener('input',event => {
  if (event.isTrusted && event.target.closest?.('#strips')) queueAudioSave();
});
document.addEventListener('click',event => {
  if (event.isTrusted && event.target.closest?.('#strips button')) queueAudioSave();
});

// The mixer screen with placeholder strips whose faders keep moving: shown the moment a
// mixer is asked for, so every wait happens on this screen. Returns the stop function.
function mixLoadingScreen(sources, text) {
  show("mix");
  stopMix();
  $("#mixStatus").classList.remove("done");
  $("#mixStatusText").textContent = text;
  $("#transport").hidden = true;
  $("#referenceRow").hidden = true;
  $("#useMix").disabled = true;
  $("#strips").innerHTML = sources.map((path) => `<div class="strip loading"><small>&nbsp;</small><span class="db">&nbsp;</span><input type="range" min="-60" max="12" value="-20" disabled aria-hidden="true"><button class="mute" disabled>…</button><b>${escapeHtml(String(path).split("/").pop().replace(/\.[^.]+$/, ""))}</b></div>`).join("");
  return startFaderDance();
}

async function runMasterOnly(){
  const generation=beginWork();
  if(state.masterStart || state.masterJob){
    show('making');const existing=await Promise.resolve(state.masterStart || {id:state.masterJob});
    checkWork(generation);return watchMasterOnly(generation,existing.id);
  }
  if(audioTracks().length!==1)throw new Error('Choose one finished mix.');
  show('making');setProgress(0,'Measuring your finished mix…','');
  state.masterStart=api('/montara/master',{tracks:[audioTracks()[0].path]});
  let started;
  try {started=await state.masterStart;}catch(error){state.masterStart=null;throw error;}
  state.masterJob=started.id;state.masterId=started.id;
  try {sessionStorage.setItem('montara-last-master',JSON.stringify({id:started.id,name:$('#videoName').value}));}catch{}
  checkWork(generation);
  return watchMasterOnly(generation,started.id);
}
async function watchMasterOnly(generation,id){
  state.masterJob=id;state.masterId=id;
  if(history.state?.montaraStep==='making')history.replaceState({...history.state,montaraMaster:id},'',location.href);
  for(;;){
    const job=await api(`/montara/master/${id}`);checkWork(generation);
    if(job.status==='failed' || job.status==='cancelled'){state.masterJob=null;state.masterStart=null;throw new Error(job.error || 'Mastering stopped.');}
    if(job.status==='done'){
      state.masterJob=null;state.masterStart=null;
      showResult({result:{audio:true,url:`/montara/master/${job.id}/result`}});
      $('#resultInfo').textContent=`${job.before.lufs.toFixed(1)} → ${job.after.lufs.toFixed(1)} LUFS · final true peak ${job.after.true_peak_db.toFixed(1)} dBTP`;
      return;
    }
    setProgress(0,job.phase,'');await new Promise(resolve=>setTimeout(resolve,750));
  }
}

async function openMixer(sessionTracks = null, restoredProject = null, previewKey = null) {
  recovery.mixProject=state.projectId;mix.plan=null;
  if (!sessionTracks) {fullSession.active = false;fullSession.forVideo = false;}
  $("#useMix").textContent=state.platform==='youtube' && videos().length ? 'Use this mix for the video' : 'Use this mix';
  if(state.audioTask){
    $('#mix>.lead').textContent='Montara balanced your tracks automatically. Press play and adjust any fader. When it sounds right, make and download the master.';
    $('#useMix').textContent='Make the master';
  }else $('#mix>.lead').textContent='Montara mixed your tracks automatically. Press play and move any fader: you hear the change at once. When it sounds right, use this mix for your video or download the mastered audio.';
  const sources = sessionTracks || audioTracks().map((f) => f.path);
  mix.sources = [...sources];
  mix.project = restoredProject ? {id:restoredProject.id,revision:restoredProject.revision} : null;
  if(restoredProject)for(const [name,selection] of Object.entries(restoredProject.track_types || {})){
    if(selection && typeof selection.type==='string')TrackTypes.set(name,selection);
  }
  const dance = mixLoadingScreen(sources, "Mixing your tracks automatically…");
  let job;
  try { job = await api("/montara/mix", { tracks: sources, track_types: TrackTypes.forFiles(sources), ...(previewKey ? {session_preview_key:previewKey} : {}) }); } catch (error) { dance(); throw error; }
  mix.job = job.id;
  $("#referenceName").textContent = "Automatic (no reference)";
  $("#referenceStatus").hidden = true;
  $("#referenceUrl").value = "";
  $("#useReferenceLink").disabled = false;
  $("#pickReference").disabled = false;
  mix.buffers = {};
  mix.fxBuffers = {};
  const ready = job.status === "ready" ? job : await pollMix((j) => j.status !== "analyzing");
  if (ready.status === "failed") throw new Error(ready.error || "The automatic mix failed");
  mix.plan = { ...ready.plan, tracks: ready.plan.tracks.map(track => {
    const prepared=MixLevels.prepare(sessionTracks ? {...track, active: true} : track);
    const saved=restoredProject?.controls?.[prepared.file];
    if (saved) {
      prepared.auto_mute=prepared.mute;
      if (prepared.eq) prepared.auto_eq=JSON.parse(JSON.stringify(prepared.eq));
      if (Number.isFinite(saved.fader_db)) prepared.fader_db=saved.fader_db;
      if (typeof saved.mute==='boolean') prepared.mute=saved.mute;
      if (Number.isFinite(saved.pan)) prepared.pan=saved.pan;
      if (saved.eq && typeof saved.eq==='object' && prepared.eq) prepared.eq={...prepared.eq,...saved.eq};
      if (saved.fx && typeof saved.fx==='object') prepared.fx={...prepared.fx,...saved.fx};
    }
    return prepared;
  }) };
  for(const track of mix.plan.tracks)track.auto_pan=Number(track.pan||0);
  // Persist new Audio-only projects as soon as the Engine supplies a plan.
  // Buffer decoding and animated mixer readiness may take minutes or fail;
  // neither should be a prerequisite for creating the saved project.
  if(audioOnly()&&!restoredProject){
    await saveAudioProject();
  }
  mix.groupLinks={stereo:true,drums:false,voices:false};
  dance();
  renderStrips();queueRecoverySave();
  $("#mixStatusText").textContent = "Loading the tracks for the preview…";
  const dance2 = ready.analysis_cache_hit === true ? () => {} : startFaderDance();
  try { await loadBuffers(); } finally { dance2(); }
  // A restored valid analysis already has final faders. Do not replay the
  // initial analysis animation; restore the DOM after the loading indicator.
  if (ready.analysis_cache_hit === true) {
    for (const id of ['#playMix','#resetMix','#mixBack']) $(id).disabled = false;
  } else await animateMixFaders();
  $("#mixStatus").classList.add("done");
  $("#mixStatusText").textContent = "Auto-mix ready. Faders start where Montara put them.";
  $("#transport").hidden = false;
  $("#referenceRow").hidden = false;
  if (sessionTracks) $('#mixStatusText').textContent = 'Previewing the first selected song. Your fader adjustments apply to every selected song.';
  $("#useMix").disabled = false;
}

async function pollMix(done) {
  for (;;) {
    const job = await api(`/montara/mix/${mix.job}`);
    if (done(job) || job.status === "failed") return job;
    await new Promise((r) => setTimeout(r, 1000));
  }
}

const dbToGain = (db) => Math.pow(10, db / 20);
function trackGain(track) {
  return MixLevels.gain(track, mix.plan?.tracks.some((t) => t.solo));
}
// Only the EQ bands the person moved, in the mixer's own terms.
function eqIsEdited(track, slot, field) {
  return Boolean(track.eqEdited?.[slot] ||
    (track.eq?.[slot] && track.auto_eq?.[slot] &&
     Math.abs(track.eq[slot][field] - track.auto_eq[slot][field]) > 0.05));
}
function eqChanges() {
  const keys = { low: ["eq_low_cut_hz", "hz"], mid: ["eq_mid_gain_db", "db"], air: ["eq_air_gain_db", "db"], high: ["eq_high_cut_hz", "hz"] };
  return Object.fromEntries(mix.plan.tracks.map((t) => [t.file, Object.fromEntries(Object.entries(keys)
    .filter(([slot, [, field]]) => t.eq?.[slot] && eqIsEdited(t,slot,field))
    .map(([slot, [key, field]]) => [key, t.eq[slot][field]]))]).filter(([, bands]) => Object.keys(bands).length));
}
// Solo is for listening only (as on a desk): it never changes the export.
function applyAllGains() { for (const t of mix.plan?.tracks || []) applyGain(t); }
const EQ_SLOTS = [["low", "Low cut", "eq_low_cut_hz"], ["mid", "Mid", "eq_mid_gain_db"], ["air", "Air", "eq_air_gain_db"], ["high", "High cut", "eq_high_cut_hz"]];
const isCut = (slot) => slot === "low" || slot === "high";
function eqLabel(slot, band) { return slot === "high" && band.hz >= 19999 ? "off" : isCut(slot) ? `${band.hz >= 1000 ? (band.hz / 1000).toFixed(1) + " kHz" : Math.round(band.hz) + " Hz"}` : `${band.db >= 0 ? "+" : ""}${band.db.toFixed(1)} dB`; }
function applyEq(track) {
  const node = mix.nodes[track.file];
  if (!node?.eq || !mix.ctx) return;
  for (const [slot] of EQ_SLOTS) {
    const band = track.eq?.[slot], filter = node.eq[slot];
    if (!band || !filter) continue;
    filter.frequency.setTargetAtTime(band.hz, mix.ctx.currentTime, 0.03);
    if (!isCut(slot)) filter.gain.setTargetAtTime(band.db, mix.ctx.currentTime, 0.03);
  }
}

function renderStrips() {
  mix.groupLinks ||= {stereo:true,drums:false,voices:false};
  mix.plan.tracks=MixerChannels.sort(mix.plan.tracks);
  orderStereoPairs();
  for(const t of mix.plan.tracks)t.auto_pan ??= Number(t.pan||0);
  for(const [l,r] of stereoPairs(mix.plan.tracks)){
    for(const [i,position] of [[l,-1],[r,1]]){
      const t=mix.plan.tracks[i];
      if(!t.panEdited && Number(t.pan||0)===Number(t.auto_pan))t.pan=position;
    }
  }
  renderMixerLinkToolbar();
  $("#strips").innerHTML = mix.plan.tracks.map((t, i) => `
    <div class="strip ${t.mute || t.active === false ? "off" : ""}" data-track="${i}" data-family="${MixerChannels.family(t)}" title="${escapeHtml(t.active === false ? `${t.file}: almost no signal, so the mix leaves it out` : t.file)}">
      <small title="${escapeHtml(t.file)}">${escapeHtml(TrackTypes.sourceLabel(t.file)||t.name||t.file)}</small>
      <b class="strip-name" title="${escapeHtml(t.file)}">${escapeHtml(MixerChannels.short(t)+(TrackTypes.of(t.file).side?" · "+TrackTypes.of(t.file).side:""))}</b>
      <span class="db">${(t.fader_db >= 0 ? "+" : "") + Number(t.fader_db).toFixed(1)} dB</span>
      <input class="volume-fader" type="range" min="${Math.min(-60, Math.floor(t.fader_db))}" max="${Math.max(12, Math.ceil(t.fader_db))}" step="0.01" value="${t.fader_db}" aria-label="${escapeHtml(t.name)} fader">
      <div class="strip-buttons">${t.active === false ? `<button class="mute wide" disabled>NO SIGNAL</button>` : `<button class="mute ${t.mute ? "on" : ""}">${t.mute ? "OFF" : "ON"}</button><button class="solo ${t.solo ? "on" : ""}" aria-pressed="${t.solo ? "true" : "false"}" title="Listen to this track alone (does not change the export)">SOLO</button>`}</div>
      <div class="strip-buttons">${t.eq ? `<button class="eq-toggle" aria-expanded="false">EQ</button>` : ""}<button class="fx-toggle" aria-expanded="false">FX</button></div>
      ${t.eq ? `<div class="track-eq" hidden>${EQ_SLOTS.filter(([slot]) => t.eq[slot]).map(([slot, label]) => `<label>${label}${slot === "mid" ? ` · ${Math.round(t.eq.mid.hz)} Hz` : slot === "air" ? ` · ${Math.round(t.eq.air.hz / 1000)} kHz` : ""}<input type="range" data-eq="${slot}" ${slot === "low" ? `min="20" max="1000" step="1"` : slot === "high" ? `min="1000" max="20000" step="100"` : `min="-15" max="15" step="0.5"`} value="${isCut(slot) ? t.eq[slot].hz : t.eq[slot].db}" aria-label="${escapeHtml(t.name)} ${label}"><output data-eq="${slot}">${eqLabel(slot, t.eq[slot])}</output></label>`).join("")}</div>` : ""}
      <div class="track-fx" hidden>
        ${["reverb", "delay"].map((effect) => `<label><input type="checkbox" data-effect="${effect}" ${t.fx?.[effect]?.enabled ? "checked" : ""}>${effect === "reverb" ? "Reverb" : "Delay"}</label><input class="fx-amount" data-effect="${effect}" type="range" min="0" max="100" value="${t.fx?.[effect]?.amount ?? 35}" aria-label="${escapeHtml(t.name)} ${effect} intensity"><output data-effect="${effect}">${t.fx?.[effect]?.amount ?? 35}%</output>`).join("")}
      </div>
    </div>`).join("");
  $$(".strip").forEach((strip) => {
    const track = mix.plan.tracks[Number(strip.dataset.track)];
    track.auto_mute = track.auto_mute ?? track.mute;
    if (track.eq && !track.auto_eq) track.auto_eq = JSON.parse(JSON.stringify(track.eq));
    // Active indicators represent the restored controls, not just a recent
    // click. aria-expanded remains independent (panel open/closed).
    const eqButton=strip.querySelector('.eq-toggle');
    if(eqButton) {
      const active=EQ_SLOTS.some(([slot])=>eqIsEdited(track,slot,isCut(slot)?'hz':'db'));
      eqButton.classList.toggle('active',active);
      eqButton.title=active?'EQ adjustments applied':'Automatic EQ';
    }
    const fxButton=strip.querySelector('.fx-toggle');
    fxButton.classList.toggle('active',Object.values(track.fx||{}).some(setting=>setting.enabled));
    track.auto_pan ??= Number(track.pan||0);
    {
      const panLabel=document.createElement('label');
      panLabel.className='track-pan';
      panLabel.setAttribute('aria-label',track.name+' pan left/right');
      const slider=document.createElement('input');
      slider.className='pan-slider';
      slider.type='range';
      slider.min='-1';slider.max='1';slider.step='0.01';
      slider.value=String(Number(track.pan||0));
      slider.setAttribute('aria-label',track.name+' stereo position');
      const output=document.createElement('output');
      output.className='pan-value';
      const panText=value=>Math.abs(value)<.005?'C':value<0?'L'+Math.round(-value*100):'R'+Math.round(value*100);
      output.textContent=panText(Number(track.pan||0));
      panLabel.append(slider,output);
      strip.querySelector('.strip-name').after(panLabel);
      slider.addEventListener('input',()=>{
        track.pan=Number(slider.value);track.panEdited=true;
        output.textContent=panText(track.pan);
        const node=mix.nodes[track.file];
        if(node?.pan&&mix.ctx)node.pan.pan.setTargetAtTime(track.pan,mix.ctx.currentTime,0.02);
      });
    }
    strip.querySelector(".eq-toggle")?.addEventListener("click", (e) => {
      const panel = strip.querySelector(".track-eq");
      panel.hidden = !panel.hidden;
      e.target.setAttribute("aria-expanded", String(!panel.hidden));
    });
    strip.querySelectorAll(".track-eq input").forEach((input) => input.addEventListener("input", () => {
      const slot = input.dataset.eq, band = track.eq[slot];
      if (isCut(slot)) band.hz = Number(input.value); else band.db = Number(input.value);
      track.eqEdited ||= {};
      track.eqEdited[slot]=true;
      strip.querySelector(`.track-eq output[data-eq="${slot}"]`).textContent = eqLabel(slot, band);
      strip.querySelector(".eq-toggle").classList.toggle("active", EQ_SLOTS.some(([key])=>eqIsEdited(track,key,isCut(key)?'hz':'db')));
      applyEq(track);
    }));
    track.fx ||= { reverb: { enabled: false, amount: 35 }, delay: { enabled: false, amount: 35 } };
    strip.querySelector(".fx-toggle").addEventListener("click", (e) => {
      const panel = strip.querySelector(".track-fx");
      panel.hidden = !panel.hidden;
      e.target.setAttribute("aria-expanded", String(!panel.hidden));
    });
    strip.querySelectorAll(".track-fx input").forEach((input) => input.addEventListener("input", async () => {
      const effect = input.dataset.effect;
      const setting = track.fx[effect];
      if (input.type === "checkbox") setting.enabled = input.checked;
      else setting.amount = Number(input.value);
      strip.querySelector(`output[data-effect="${effect}"]`).textContent = `${setting.amount}%`;
      strip.querySelector(".fx-toggle").classList.toggle("active", Object.values(track.fx).some((s) => s.enabled));
      const out = strip.querySelector(`output[data-effect="${effect}"]`);
      try {
        if (setting.enabled && !mix.fxBuffers[`${track.file}:${effect}`]) out.textContent = "preparing…";  // the server renders the effect once
        if (setting.enabled) await loadFxBuffer(track, effect);
        out.textContent = `${setting.amount}%`;
        await syncTrackFx(track);
      } catch (error) {
        out.textContent = `${setting.amount}%`;
        setting.enabled = false;
        strip.querySelector(`input[type=checkbox][data-effect="${effect}"]`).checked = false;
        strip.querySelector(".fx-toggle").classList.toggle("active",Object.values(track.fx).some(s=>s.enabled));
        toast(error.message || "Could not prepare the effect", true);
      }
    }));
    strip.querySelector('.volume-fader').addEventListener("input", (e) => {
      track.fader_db = Number(e.target.value);
      strip.querySelector(".db").textContent = `${track.fader_db >= 0 ? "+" : ""}${track.fader_db.toFixed(1)} dB`;
      applyGain(track);
    });
    if (track.active === false) return;
    strip.querySelector(".mute").addEventListener("click", (e) => {
      track.mute = !track.mute;
      e.target.classList.toggle("on", track.mute);
      e.target.textContent = track.mute ? "OFF" : "ON";
      strip.classList.toggle("off", track.mute);
      applyGain(track);
    });
    strip.querySelector(".solo").addEventListener("click", (e) => {
      track.solo = !track.solo;
      e.target.classList.toggle("on", track.solo);
      e.target.setAttribute("aria-pressed", String(track.solo));
      applyAllGains();
    });
  });
  linkMixerGroups();
}

// Stereo pairs (two tracks marked L and R of the same type) sit side by side and move together:
// fader (same change), ON, SOLO and EQ. Each strip keeps its own controls, so either side works.
function stereoPairs(tracks) {
  const groups=new Map();
  tracks.forEach((t,i)=>{
    const me=TrackTypes.of(t.file);
    if(!['L','R'].includes(me.side))return;
    const key=me.type+':'+MixerChannels.stereoStem(t);
    if(!groups.has(key))groups.set(key,{L:[],R:[]});
    groups.get(key)[me.side].push(i);
  });
  return [...groups.values()].filter(g=>g.L.length===1&&g.R.length===1).map(g=>[g.L[0],g.R[0]]);
}
function panChanges(){
  return Object.fromEntries(mix.plan.tracks.filter(t=>t.panEdited===true||Math.abs(Number(t.pan||0)-Number(t.auto_pan??t.pan??0))>.001).map(t=>[t.file,Math.max(-1,Math.min(1,Number(t.pan||0)))]));
}
function orderStereoPairs() {  // the R strip right after its L strip
  const tracks = mix.plan.tracks, pairs = stereoPairs(tracks);
  if (!pairs.length) return;
  const right = new Set(pairs.map(([, j]) => j)), partner = Object.fromEntries(pairs);
  mix.plan.tracks = tracks.flatMap((t, i) => right.has(i) ? [] : partner[i] !== undefined ? [t, tracks[partner[i]]] : [t]);
}
// Linked groups are reversible. All original mono/stereo sources remain
// separate on disk and in the exported 15-stem mix.
function mixerPeers(track) {
  const selected=new Set([track]);
  const pairs=mix.groupLinks.stereo?stereoPairs(mix.plan.tracks):[];
  let changed=true;
  while(changed){
    changed=false;
    for(const a of [...selected])for(const b of mix.plan.tracks){
      if(selected.has(b))continue;
      const family=MixerChannels.family(a);
      const linked=family===MixerChannels.family(b)&&
        ((family==='drums'&&mix.groupLinks.drums)||
         (family==='voices'&&mix.groupLinks.voices));
      const pair=pairs.some(([i,j])=>
        (mix.plan.tracks[i]===a&&mix.plan.tracks[j]===b)||
        (mix.plan.tracks[j]===a&&mix.plan.tracks[i]===b));
      if(linked||pair){selected.add(b);changed=true;}
    }
  }
  return [...selected];
}
function paintMixerGroupTrack(track){
  const strip=$$('#strips .strip')[mix.plan.tracks.indexOf(track)];
  if(!strip)return;
  const input=strip.querySelector('.volume-fader');
  input.value=String(track.fader_db);
  input.dataset.previous=String(track.fader_db);
  strip.querySelector('.db').textContent=
    (track.fader_db>=0?'+':'')+Number(track.fader_db).toFixed(1)+' dB';
  strip.classList.toggle('off',!!track.mute||track.active===false);
  const mute=strip.querySelector('.mute');
  if(mute&&!mute.disabled){
    mute.classList.toggle('on',!!track.mute);
    mute.textContent=track.mute?'OFF':'ON';
  }
  const solo=strip.querySelector('.solo');
  if(solo){
    solo.classList.toggle('on',!!track.solo);
    solo.setAttribute('aria-pressed',String(!!track.solo));
  }
}
function paintMixerGroupLinks(){
  $$('#strips .strip').forEach((strip,i)=>
    strip.classList.toggle('group-linked',mixerPeers(mix.plan.tracks[i]).length>1));
}
function renderMixerLinkToolbar(){
  let bar=document.querySelector('#mixerLinkGroups');
  if(!bar){
    bar=document.createElement('div');
    bar.id='mixerLinkGroups';
    bar.className='mixer-link-groups';
    $('#strips').before(bar);
  }
  bar.replaceChildren();
  const count=name=>mix.plan.tracks.filter(t=>MixerChannels.family(t)===name).length;
  const enough={drums:count('drums')>1,voices:count('voices')>1,
    stereo:stereoPairs(mix.plan.tracks).length>0};
  for(const key of ['drums','voices','stereo']){
    const button=document.createElement('button');
    button.type='button';
    button.className='btn ghost small';
    button.dataset.mixLink=key;
    button.disabled=!enough[key];
    button.textContent=({drums:'Drums',voices:'Voices',stereo:'Stereo L/R'}[key])+
      ' · '+(mix.groupLinks[key]?'Linked':'Independent');
    button.setAttribute('aria-pressed',String(!!mix.groupLinks[key]));
    button.title='Link volume, Mute and Solo. Click again for individual channels.';
    button.classList.toggle('linked',!!mix.groupLinks[key]);
    button.addEventListener('click',()=>{
      mix.groupLinks[key]=!mix.groupLinks[key];
      renderMixerLinkToolbar();
      paintMixerGroupLinks();
    });
    bar.append(button);
  }
}
function linkMixerGroups(){
  $$('#strips .strip').forEach((strip,i)=>{
    const track=mix.plan.tracks[i];
    const fader=strip.querySelector('.volume-fader');
    fader.dataset.previous=String(track.fader_db);
    fader.addEventListener('input',()=>{
      const delta=Number(track.fader_db)-Number(fader.dataset.previous);
      fader.dataset.previous=String(track.fader_db);
      if(!Number.isFinite(delta)||!delta)return;
      for(const peer of mixerPeers(track))if(peer!==track&&peer.active!==false){
        peer.fader_db=Math.max(-60,Math.min(12,Number(peer.fader_db)+delta));
        paintMixerGroupTrack(peer);
        applyGain(peer);
      }
    });
    strip.querySelector('.mute')?.addEventListener('click',()=>{
      for(const peer of mixerPeers(track))if(peer!==track&&peer.active!==false){
        peer.mute=track.mute;
        paintMixerGroupTrack(peer);
        applyGain(peer);
      }
    });
    strip.querySelector('.solo')?.addEventListener('click',()=>{
      for(const peer of mixerPeers(track))if(peer!==track&&peer.active!==false){
        peer.solo=track.solo;
        paintMixerGroupTrack(peer);
      }
      applyAllGains();
    });
  });
  // Preserve stereo-linked EQ, and link effects. Pan stays independent.
  let copyingStereo=false;
  for(const [left,right] of stereoPairs(mix.plan.tracks)){
    const strips=$$('#strips .strip');
    strips[left]?.classList.add('pair-l');
    strips[right]?.classList.add('pair-r');
    for(const [from,to] of [[left,right],[right,left]]){
      const src=strips[from],dst=strips[to];
      if(!src||!dst)continue;
      for(const input of src.querySelectorAll('.track-eq input, .track-fx input')){
        input.addEventListener('input',()=>{
          if(copyingStereo||!mix.groupLinks.stereo)return;
          const selector=input.dataset.eq?'.track-eq input[data-eq="'+input.dataset.eq+'"]':
            '.track-fx input[type="'+input.type+'"][data-effect="'+input.dataset.effect+'"]';
          const twin=dst.querySelector(selector);
          if(!twin||twin.disabled)return;
          copyingStereo=true;
          try{
            if(input.type==='checkbox')twin.checked=input.checked;
            else twin.value=input.value;
            twin.dispatchEvent(new Event('input',{bubbles:true}));
          }finally{copyingStereo=false;}
        });
      }
    }
  }
  paintMixerGroupLinks();
}

function applyGain(track) {
  const node = mix.nodes[track.file];
  if (node && mix.ctx) node.gain.gain.setTargetAtTime(trackGain(track), mix.ctx.currentTime, 0.03);
}

async function loadFxBuffer(track, effect) {
  const cache = mix.fxBuffers;
  const key = `${track.file}:${effect}`;
  if (!cache[key]) cache[key] = (async () => {
    const response = await fetch(`/montara/mix/${mix.job}/fx/${effect}/${encodeURIComponent(track.file)}`);
    if (!response.ok) throw new Error("Could not prepare the effect");
    return mix.ctx.decodeAudioData(await response.arrayBuffer());
  })();
  try { return await cache[key]; } catch (error) { delete cache[key]; throw error; }
}

async function syncTrackFx(track) {
  const node = mix.nodes[track.file];
  if (!node || !mix.playing) return;
  for (const effect of ["reverb", "delay"]) {
    const setting = track.fx?.[effect];
    if (!setting?.enabled) {
      if (node.fx[effect]) node.fx[effect].gain.gain.setTargetAtTime(0, mix.ctx.currentTime, 0.03);
      continue;
    }
    const buffer = await loadFxBuffer(track, effect);
    if (mix.nodes[track.file] !== node || !mix.playing) return;
    if (!node.fx[effect]) {
      const source = mix.ctx.createBufferSource(); source.buffer = buffer;
      const gain = mix.ctx.createGain(); gain.gain.value = 0;
      source.connect(gain); gain.connect(node.fxInput);
      const offset = mix.ctx.currentTime - mix.startedAt;
      if (offset >= buffer.duration) continue;
      source.start(0, offset);
      node.fx[effect] = { source, gain };
    }
    node.fx[effect].gain.gain.setTargetAtTime(track.fx[effect].enabled ? track.fx[effect].amount / 100 : 0, mix.ctx.currentTime, 0.03);
  }
}

async function loadBuffers() {
  mix.ctx = mix.ctx || new (window.AudioContext || window.webkitAudioContext)();
  const context=mix.ctx, buffers=mix.buffers, job=mix.job;
  // Downloads still overlap. Bound only codec work: the real 14-track Mac
  // comparison was faster with two lanes, with identical decoded PCM hashes.
  const lanes=[Promise.resolve(),Promise.resolve()];let nextLane=0;
  const decodePreview=data=>{
    const lane=nextLane++%lanes.length;
    const result=lanes[lane].then(()=>context.decodeAudioData(data));
    lanes[lane]=result.catch(()=>{});
    return result;
  };
  await Promise.all(mix.plan.tracks.map(async (t) => {
    if (buffers[t.file]) return;
    const url = `/montara/mix/${job}/track/${encodeURIComponent(t.file)}`;
    for (let attempt = 0; ; attempt++) {
      try {
        const response = await fetch(attempt ? `${url}?format=wav` : url);  // compressed first; WAV if this browser can not decode it
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        buffers[t.file] = await decodePreview(await response.arrayBuffer());
        return;
      } catch (error) {
        if (attempt >= 2) { console.warn('Montara track failed', url, error); throw new Error(`Could not load ${t.file} for the preview (${error.message}). Retry.`); }
        await new Promise((resolve) => setTimeout(resolve, 1500 * (attempt + 1)));
      }
    }
  }));
  $("#mixSeek").max = String(mix.plan.duration || 60);
}

function startMix(offset) {
  const ctx = mix.ctx;
  mix.master = ctx.createDynamicsCompressor();  // keeps the preview from clipping
  mix.master.connect(ctx.destination);
  for (const t of mix.plan.tracks) {
    const source = ctx.createBufferSource();
    source.buffer = mix.buffers[t.file];
    const gain = ctx.createGain();
    gain.gain.value = trackGain(t);
    const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
    if (pan) pan.pan.value = Math.max(-1, Math.min(1, Number(t.pan || 0)));
    // The same three bands the mixer applies (its low cut, mid and air), so the preview matches the export.
    const eq = {};
    let head = source;
    let fxInput = null;
    for (const [slot] of EQ_SLOTS) {
      const band = t.eq?.[slot];
      if (!band) continue;
      const filter = ctx.createBiquadFilter();
      filter.type = band.type; filter.frequency.value = Math.min(band.hz, ctx.sampleRate / 2 - 100); filter.Q.value = band.q || 0.707;
      if (!isCut(slot)) filter.gain.value = band.db;
      if (!fxInput) fxInput = filter;
      head.connect(filter); head = filter; eq[slot] = filter;
    }
    head.connect(gain);
    (pan ? gain.connect(pan) && pan : gain).connect(mix.master);
    source.start(0, offset);
    // The server combines the wet signal with dry audio before track EQ.
    // Route browser FX through that same EQ chain for audible/render parity.
    mix.nodes[t.file] = { source, gain, pan, fxInput: fxInput || gain, fx: {}, eq };
  }
  mix.startedAt = ctx.currentTime - offset;
  mix.playing = true;
  for (const t of mix.plan.tracks) syncTrackFx(t).catch((error) => toast(error.message, true));
  $("#playMix").textContent = "Pause";
  clearInterval(mix.timer);
  mix.timer = setInterval(() => {
    const now = mix.ctx.currentTime - mix.startedAt;
    if (now >= (mix.plan.duration || 0)) { stopMix(); mix.offset = 0; return; }
    $("#mixSeek").value = String(now);
    $("#mixTime").textContent = `${Math.floor(now / 60)}:${String(Math.floor(now % 60)).padStart(2, "0")}`;
  }, 200);
}

function stopMix() {
  if (mix.playing && mix.ctx) mix.offset = mix.ctx.currentTime - mix.startedAt;
  for (const node of Object.values(mix.nodes)) {
    for (const part of [node, ...Object.values(node.fx || {})]) {
      try { part.source.stop(); } catch { /* already stopped */ }
      part.source.disconnect();
    }
    node.gain.disconnect();
    for (const part of Object.values(node.fx || {})) part.gain.disconnect();
  }
  mix.master?.disconnect();
  mix.nodes = {};
  mix.playing = false;
  clearInterval(mix.timer);
  $("#playMix").textContent = "Play";
}

$("#playMix").addEventListener("click", async () => {
  if (!mix.ctx) return;
  await mix.ctx.resume();
  if (mix.playing) stopMix(); else startMix(mix.offset || 0);
});
$("#mixSeek").addEventListener("input", (e) => {
  const wasPlaying = mix.playing;
  stopMix();
  mix.offset = Number(e.target.value);
  if (wasPlaying) startMix(mix.offset);
});
$("#resetMix").addEventListener("click", async () => {
  stopMix();
  for (const t of mix.plan.tracks) {
    t.fader_db = t.auto_fader_db; t.mute = t.auto_mute; t.solo = false; t.pan=Number(t.auto_pan||0);t.panEdited=false; if (t.auto_eq) t.eq = JSON.parse(JSON.stringify(t.auto_eq)); t.eqEdited={};
    t.fx = { reverb: { enabled: false, amount: 35 }, delay: { enabled: false, amount: 35 } };
    applyGain(t); syncTrackFx(t).catch((error) => toast(error.message, true));
  }
  renderStrips();
  await animateMixFaders();
});
$("#pickReference").addEventListener("click", () => $("#referenceInput").click());
$("#referenceInput").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`/montara/mix/${mix.job}/reference`, { method: "POST", body: form });
  if (!response.ok) return toast("Could not use that reference", true);
  $("#referenceName").textContent = `Matched to: ${file.name}`;
});
$("#referenceLinkForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const jobId = mix.job, button = $("#useReferenceLink"), status = $("#referenceStatus");
  button.disabled = true; $("#useMix").disabled = true;
  $("#pickReference").disabled = true;
  status.hidden = false; status.textContent = "Preparing reference audio…";
  try {
    let result = await api(`/montara/mix/${jobId}/reference/link`, { url: $("#referenceUrl").value.trim() });
    while (result.status === "importing") {
      await new Promise((resolve) => setTimeout(resolve, 900));
      result = await api(`/montara/mix/${jobId}/reference/link`);
      if (mix.job !== jobId) return;
    }
    if (result.status !== "ready") throw new Error(result.message || "Could not use this reference.");
    $("#referenceName").textContent = `Matched to: ${result.title}`;
    status.textContent = "Reference ready.";
  } catch (error) { status.textContent = error.message; }
  finally { if (mix.job === jobId) { button.disabled = false; $("#pickReference").disabled = false; $("#useMix").disabled = false; } }
});
$("#mixBack").addEventListener("click", () => { stopMix(); $("#mixAll").hidden = true; $("#useMix").textContent = "Use this mix"; show(fullSession.active ? 'sessionReview' : 'footage'); });

$("#useMix").addEventListener("click", async () => {
  try {
    if (fullSession.active) return await saveSongMix();
    stopMix();
    $("#useMix").disabled = true;
    $("#mixStatus").classList.remove("done");
    $("#mixStatusText").textContent = "Rendering the final mix and mastering it…";
    const faders = Object.fromEntries(mix.plan.tracks.map((t) => [t.file, MixLevels.offset(t)]));
    const mutes = Object.fromEntries(mix.plan.tracks.map((t) => [t.file, Boolean(t.mute)]));
    const effects = Object.fromEntries(mix.plan.tracks.map((t) => [t.file, Object.fromEntries(["reverb", "delay"].map((key) => [key, t.fx?.[key]?.enabled ? t.fx[key].amount / 100 : 0]))]));
    const eq = eqChanges();
    const animation = animateMixFaders(true);
    await api(`/montara/mix/${mix.job}/render`, { faders, mutes, effects, pans:panChanges(), ...(Object.keys(eq).length ? { eq } : {}) });
    const job = await pollMix((j) => j.status === "done");
    await animation;
    if (job.status === "failed") throw new Error(job.error || "The final mix failed");
    state.mixMaster = job.master_path;
    mix.masterPath = job.master_path;
    state.mixDownload=`/montara/mix/${mix.job}/result?download_name=${encodeURIComponent(projectDownloadName(true))}`;
    if (audioOnly()) return showResult({ result: { audio: true, url: `/montara/mix/${mix.job}/result` } });
    // Register the finished master before presenting any song range.
    const data = inputs();
    const draft = await api("/wizard/draft", { name: $("#videoName").value.trim() || todayName(), project_id: state.projectId, platform: state.platform, audio_paths: [data.master], ...data });
    if (!draft.project_id) throw new Error("The server did not return a project identity.");
    state.projectId = draft.project_id;
    renderCameras();
    openSongRange();
    show('cameras');
  } catch (error) {
    $("#useMix").disabled = false;
    fail(error);
  }
});

async function saveCameras() {
  // A source review may leave rejected cameras in the upload list even though
  // the current draft registers only the accepted cameras. The engine correctly
  // refuses settings for sources absent from project.inputs.videos.
  const project = await api("/project");
  const registered = new Set((project.inputs?.videos || []).map(item => typeof item === "string" ? item : item.path));
  const cameras = videos().filter(f => registered.has(f.path) && !state.syncExcluded.has(f.path));
  if (!cameras.length && videos().length) throw new Error("No registered cameras remain in this song. Return to Footage and select the matching cameras.");
  if(state.platform==='youtube')await api("/settings/video-light",{project_id:state.projectId,enabled:true});
  const priorEdit=project.settings?.edit || {};
  if(state.platform==='youtube'){
    const profile=state.cameraMusicians || {version:1,musicians:[],cameras:{},views:{}};
    const registeredCameras=new Set(cameras.map(f=>f.path));
    const saved={version:1,musicians:profile.musicians,
      cameras:Object.fromEntries(Object.entries(profile.cameras).filter(([path])=>registeredCameras.has(path))),
      views:Object.fromEntries(Object.entries(profile.views).filter(([path])=>registeredCameras.has(path)))};
    if(JSON.stringify(saved)!==JSON.stringify(priorEdit.camera_musicians || {version:1,musicians:[],cameras:{},views:{}}))
      await api('/settings/camera-musicians',{project_id:state.projectId,camera_musicians:saved});
  }
  const types=Object.fromEntries(cameras.map(f=>[f.path,cameraTypeOf(f)]));
  const priorTypes=Object.fromEntries(cameras.map(f=>[f.path,priorEdit.camera_type_modes?.[f.path] || priorEdit.camera_types?.[f.path] ||
    (isSphere(f)?'360':(priorEdit.camera_roles?.[f.path] || project.inputs.videos.find(v=>v.path===f.path)?.camera_role)==='fixed_rear'?'fixed':'moving')]));
  if(JSON.stringify(types)!==JSON.stringify(priorTypes))await api('/settings/camera-types',{project_id:state.projectId,camera_types:types});
  const flat = cameras.filter((f) => !isSphere(f) && f.usage !== "filler");
  const subjects = Object.fromEntries(flat.map((f) => [f.path, state.subjects[f.path] || "general"]));
  if(flat.some(f=>subjects[f.path] !== (priorEdit.camera_subjects?.[f.path] || 'general')))
    await api('/settings/camera-subjects',{camera_subjects:subjects});
  const roles = Object.fromEntries(flat.filter(f=>cameraTypeOf(f)!=='auto').map((f) => [f.path, state.roles[f.path] || (f.cameraType==='fixed' ? 'fixed_rear' : f.cameraType==='moving' ? 'handheld' : guessRole(f))]));
  if(flat.filter(f=>cameraTypeOf(f)!=='auto').some(f=>roles[f.path] !== (priorEdit.camera_roles?.[f.path] || project.inputs.videos.find(v=>v.path===f.path)?.camera_role || guessRole(f))))
    await api('/settings/camera-roles',{camera_roles:roles});
  for (const file of cameras.filter(isSphere)) {
    const views = state.viewpoints[file.path] || {};
    if (!Object.keys(views).length) continue;
    // The engine identifies people by subject; the free name stays in Montara (frames, pins).
    const landmarks = Object.fromEntries(Object.entries(views).map(([slot, view]) => {
      const { who, ...rest } = view;
      return [slot, { ...rest, subject: whoOf(slot, view), label: view.subject || slot }];
    }));
    for (const slot of [...VIEW_SLOTS.map(([key]) => key), "audience_stage_wide", "planet"]) {
      if (!landmarks[slot]) landmarks[slot] = { yaw: 0, pitch: 0, enabled: false, weight: 0 };
    }
    await api("/settings/spherical-landmarks", { spherical_landmarks: landmarks, spherical_source_path: file.path });
  }
}

// ---------- making ----------
/* #348: The engine already sends measured IngestStage progress and task
 * details. The old Owner screen rendered only overall wizard progress (0-22
 * while ingest runs), hiding the actual per-stage percentage. No extra HTTP
 * requests or fake estimates are needed. */
function ingestProgressModel(snapshot, totalVideos, elapsedSeconds, previousPercent=0, nowSeconds=Date.now()/1000) {
  const s=snapshot || {};
  const ingest=s.stage==='ingest' && s.status==='running';
  const percentMeasured=ingest && typeof s.stage_progress==='number' &&
    Number.isFinite(s.stage_progress) &&
    typeof s.progress_updated_at==='number' && Number.isFinite(s.progress_updated_at);
  // Ingest may report 100 before the wizard has left the stage. Cap a
  // still-running indicator at 99, never represent the entire edit as done.
  const pct=percentMeasured
    ? Math.min(99,Math.max(previousPercent,Math.max(0,Math.min(100,s.stage_progress))))
    : null;
  const tasks=Array.isArray(s.tasks)?s.tasks:[];
  const completedProxies=new Set();
  const fullyAnalyzed=new Set();
  for (const task of tasks) {
    if (!task || typeof task.id!=='string' || typeof task.percent!=='number' || task.percent<100)continue;
    const proxy=/^proxy-([0-9]{1,4})$/.exec(task.id);
    const prepared=/^prepared-([0-9]{1,4})$/.exec(task.id);
    if (proxy)completedProxies.add(proxy[1]);
    if (prepared)fullyAnalyzed.add(prepared[1]);
  }
  const task=tasks.find(t=>t && /^(proxy|framing|operator|prepared)-[0-9]+$/.test(t.id||'') &&
    typeof t.percent==='number' && t.percent<100);
  const old=percentMeasured?Math.max(0,nowSeconds-s.progress_updated_at):null;
  const elapsed=Math.max(0,Math.floor(elapsedSeconds));
  const clockElapsed=Math.floor(elapsed/60)+':'+String(elapsed%60).padStart(2,'0');
  const count=totalVideos>0 ? totalVideos+' video'+(totalVideos===1?'':'s') : 'Videos';
  let detail=count;
  if (completedProxies.size)detail+=' · proxies ready '+completedProxies.size;
  if (fullyAnalyzed.size)detail+=' · analyzed '+fullyAnalyzed.size;
  if (task?.label)detail+=' · '+task.label;
  if (old!==null && old>45)detail+=' · waiting for engine update ('+Math.floor(old)+' s)';
  return {active:ingest,percent:pct,detail:detail+' · elapsed '+clockElapsed};
}
const ingestIndicator={startedAt:0,highest:0,container:null,bar:null,meta:null,number:null,taskList:null};
// Show individual measured engine tasks alongside the (possibly unchanged)
// aggregate. A flat global 81% can conceal real FFmpeg proxy progress 8→12%.
function ingestVideoTasks(snapshot,totalVideos,nowSeconds=Date.now()/1000) {
  const tasks=Array.isArray(snapshot?.tasks)?snapshot.tasks:[];
  const groups=new Map();
  const order={proxy:0,framing:1,operator:2,prepared:3};
  for (const task of tasks) {
    if(!task || typeof task.id!=='string')continue;
    const match=/^(proxy|framing|operator|prepared)-(\d{1,4})$/.exec(task.id);
    if(!match)continue;
    const index=Number(match[2]);
    if(index>=Math.min(totalVideos,40))continue;
    const kind=match[1];
    const percent=typeof task.percent==='number' && Number.isFinite(task.percent)
      ? Math.max(0,Math.min(100,Math.round(task.percent))) : null;
    const current=groups.get(index);
    // Prefer the later processing phase, not an old completed proxy task.
    if(!current || order[kind]>order[current.kind] ||
        (order[kind]===order[current.kind] && percent!==null)) {
      groups.set(index,{index,kind,percent,label:String(task.label||'').slice(0,140)});
    }
  }
  const reportedAt=typeof snapshot?.progress_updated_at==='number'
    && Number.isFinite(snapshot.progress_updated_at)?snapshot.progress_updated_at:null;
  const age=reportedAt===null?null:Math.max(0,Math.floor(nowSeconds-reportedAt));
  const fresh=age!==null && age<=45;
  const items=Array.from({length:Math.min(Math.max(totalVideos,0),40)},(_,index)=>{
    const t=groups.get(index);
    const done=t?.kind==='prepared' && t.percent===100;
    let phase=t ? ({proxy:'Preparing proxy',framing:'Analyzing framing',operator:'Checking camera operator',prepared:'Finishing analysis'})[t.kind] : 'Waiting for a measurement';
    if(t?.percent===100)phase=({proxy:'Proxy prepared',framing:'Framing complete',operator:'Operator check complete',prepared:'Video ready'})[t.kind];
    return {index,phase,percent:t?.percent??null,done,
      active:Boolean(t&&!done&&fresh&&(t.percent===null||t.percent<100)),name:t?.label||''};
  });
  return {items,age,fresh,more:Math.max(0,totalVideos-40)};
}

function initIngestIndicator() {
  ingestIndicator.startedAt=Date.now();ingestIndicator.highest=0;
  updateIngestIndicator(null,true);
}
function updateIngestIndicator(snapshot,initial=false) {
  const info=ingestIndicator;
  if (!info.container) {
    const holder=document.createElement('div');
    holder.id='ingestMeasuredProgress';
    holder.hidden=true;
    holder.style.cssText='width:min(480px,92%);margin:10px auto 22px;text-align:center;';
    const label=document.createElement('div');
    label.textContent='Preparing your videos';
    label.style.cssText='font-weight:600;margin-bottom:7px;';
    const bar=document.createElement('progress');
    bar.max=100;
    bar.setAttribute('aria-label','Measured video preparation progress');
    bar.style.cssText='display:block;width:100%;height:16px;accent-color:var(--accent);';
    const percent=document.createElement('div');
    percent.style.cssText='font-variant-numeric:tabular-nums;margin-top:4px;font-weight:600;';
    const meta=document.createElement('p');
    meta.className='hint';
    meta.style.cssText='font-size:12px;margin:5px 0 0;overflow-wrap:anywhere;';
    meta.setAttribute('role','status');
    const taskList=document.createElement('div');
    taskList.className='ingest-task-list';
    taskList.setAttribute('aria-label','Measured progress for each video');
    holder.append(label,bar,percent,meta,taskList);
    $('#stageDetail').insertAdjacentElement('afterend',holder);
    Object.assign(info,{container:holder,bar,meta,number:percent,taskList});
  }
  const running=initial || (snapshot?.stage==='ingest' && snapshot.status==='running');
  if (!running) {info.container.hidden=true;return;}
  if (!info.startedAt)info.startedAt=Date.now();
  const total=videos().filter(f=>!state.syncExcluded.has(f.path)).length;
  const model=ingestProgressModel(snapshot,total,(Date.now()-info.startedAt)/1000,info.highest);
  info.container.hidden=false;
  if (model.percent===null) {
    info.bar.removeAttribute('value');
    info.number.textContent='Measuring…';
  } else {
    info.highest=model.percent;
    info.bar.value=model.percent;
    info.number.textContent=model.percent+'%';
  }
  const live=ingestVideoTasks(snapshot,total);
  info.meta.textContent=initial
    ? total+' video'+(total===1?'':'s')+' · waiting for engine measurements'
    : model.detail;
  // Text content + DOM nodes instead of HTML built from camera filenames.
  // The engine reports per-video tasks separately, sometimes advancing every
  // few seconds while the rounded aggregate does not change for minutes.
  info.taskList.replaceChildren();
  if(!initial) {
    for(const task of live.items) {
      const row=document.createElement('div');
      row.className='ingest-task-row'+(task.active?' ingest-task-active':'')+
        (task.done?' ingest-task-done':'');
      const name=document.createElement('span');
      name.className='ingest-task-name';
      name.textContent='Video '+(task.index+1)+' · '+task.phase+
        (task.name?' · '+task.name:'');
      const value=document.createElement('span');
      value.className='ingest-task-value';
      value.textContent=task.done?'Ready':task.percent===null?'Measuring…':task.percent+'%';
      if(task.active) {
        const pulse=document.createElement('span');
        pulse.className='ingest-task-pulse';
        pulse.setAttribute('aria-hidden','true');
        name.prepend(pulse);
      }
      const line=document.createElement('progress');
      line.max=100;
      line.setAttribute('aria-label','Video '+(task.index+1)+' '+task.phase);
      if(task.percent!==null)line.value=task.percent;
      row.append(name,value,line);
      info.taskList.append(row);
    }
  }
  if(live.more) {
    const more=document.createElement('p');
    more.className='hint';
    more.textContent=live.more+' additional videos — progress shown in the overall bar';
    info.taskList.append(more);
  }
}
class WorkCancelled extends Error {}
const work = {generation:0, cancelled:false, cancelling:false, pending:new Set()};
function beginWork() {
  if(work.cancelling)throw new Error('Wait for cancellation to finish.');
  work.cancelled=false;state.lastNativeJob=null;state.savedLocally=false;state.resultSave=null;
  return ++work.generation;
}
function checkWork(generation) {
  if(work.cancelled || generation!==work.generation)throw new WorkCancelled();
}
async function workRequest(generation,path,body) {
  checkWork(generation);
  const request=api(path,body);work.pending.add(request);
  try {const result=await request;checkWork(generation);return result;}
  catch(error){checkWork(generation);throw error;}
  finally {work.pending.delete(request);}
}
async function saveFillerRoles(input) {
  const fillers = videos().filter(f=>f.usage==='filler' && input.videos.includes(f.path)).map(f=>f.path);
  await api('/settings/fillers', {fillers, cutaways:fillers});
}

async function resumePendingCameraTiming() {
  if(state.platform!=='youtube' || !state.projectId || !videos().some(file=>file.syncPending))return false;
  const project=await api('/project'), selected=inputs();
  const registered=new Set((project.inputs?.videos || []).map(file=>file.path));
  if(selected.master!==project.inputs?.master?.path || !selected.videos.every(path=>registered.has(path)))return false;
  const sync=await api('/artifacts/sync');
  const pending=updateCameraTiming(videos(),sync);
  if(!pending.length)return false;
  return !(await synchronizeCamerasAutomatically());
}
let automaticSyncPromise=null;
function synchronizeCamerasAutomatically(){
  if(automaticSyncPromise)return automaticSyncPromise;
  automaticSyncPromise=(async()=>{
    const generation=beginWork();
    show('making');setProgress(0,'Synchronizing cameras automatically…','Checking recording times and matching motion.');
    await workRequest(generation,'/wizard/recover-sync',{project_id:state.projectId,page_id:pageWork.id});
    followPageWork(state.projectId);
    await waitFor(s=>['waiting_choice','waiting_sync'].includes(s.status),generation);
    const pending=updateCameraTiming(videos(),await api('/artifacts/sync'));checkWork(generation);
    if(pending.length){showCameraTiming(pending);return false;}
    state.automaticSyncReady=state.projectId;
    renderFiles();show('footage');queueRecoverySave('footage');
    toast('All cameras synchronized automatically. Ready to build the edit.');
    return true;
  })().finally(()=>{automaticSyncPromise=null;});
  return automaticSyncPromise;
}
function updateCameraTiming(selected,sync) {
  const review=SyncSelection.review(selected,sync.clips,{end:sync.master_duration_sec || Infinity});
  for (const file of selected) {
    const entry=Object.entries(sync.clips || {}).find(([,clip])=>[clip.source_path,clip.path].includes(file.path));
    file.syncClipId=entry?.[0];
    file.syncOffsetSec=entry?.[1]?.offset_sec;
    file.automaticallySynced=entry?.[1]?.non_audio_sync_verified===true;
    file.syncPending=review.uncertain.includes(file) || review.silent.includes(file);
    if(file.syncPending)state.syncExcluded.add(file.path);else state.syncExcluded.delete(file.path);
  }
  return [...review.uncertain,...review.silent];
}
function showCameraTiming(pending) {
  stopPolling();renderFiles();show('footage');queueRecoverySave('footage');
  toast(`Automatic sync could not yet verify ${pending.map(file=>file.name).join(', ')}. The cameras remain saved; retry automatic sync.`);
}

async function prepareStageSources(generation, input, name) {
  // The editor decides from audio evidence, not from filenames or manual searching.
  // Only explicitly selected fillers may appear without an audio match.
  await saveFillerRoles(input);
  let alreadyPrepared=false;
  if(state.automaticSyncReady===state.projectId){
    const project=await api('/project');checkWork(generation);
    const registered=(project.inputs?.videos || []).map(file=>file.path);
    alreadyPrepared=project.stages?.ingest?.status==='done' && project.stages?.sync?.status==='done' &&
      project.inputs?.master?.path===input.master && registered.length===input.videos.length && input.videos.every(path=>registered.includes(path));
  }
  if(!alreadyPrepared){
    const preparation = await workRequest(generation,'/wizard/prepare',{name,platform:'youtube',project_id:state.projectId,page_id:pageWork.id,...input});
    followPageWork(state.projectId || preparation.project_id || preparation.project_path);
    await waitFor(s=>['waiting_choice','done'].includes(s.status),generation);
  }
  let sync=await api('/artifacts/sync');checkWork(generation);
  const selected=videos().filter(f=>input.videos.includes(f.path));
  const review=SyncSelection.review(selected,sync.clips,{end:sync.master_duration_sec || Infinity});
  const rejected=[...review.uncertain,...review.silent];
  updateCameraTiming(selected,sync);
  renderFiles();
  if(rejected.length){
    showCameraTiming(rejected);
    throw new WorkCancelled();
  }
  return {input,sync};
}

async function make() {
  const generation=beginWork();
  const name = $("#videoName").value.trim() || todayName();
  const platform = state.platform;
  let data = inputs();
  setProgress(0, "Getting your footage ready…", "");
  show("making");
  if (platform === 'youtube' || platform === 'reel')initIngestIndicator();
  if (platform === "youtube") {
    const prepared = await prepareStageSources(generation,data,name);
    data = prepared.input;
    const selected = videos().filter(f => data.videos.includes(f.path));
    const end = range.end ?? prepared.sync.master_duration_sec ?? Infinity;
    const window = SyncSelection.windowCoverage(selected, prepared.sync.clips, {start:range.start, end});
    if (!window.valid) throw new Error("Choose a valid song range before editing.");
    if (!window.covered) {
      const first = window.available.length ? Math.min(...window.available.map(v => v.start)) : null;
      const hint = first === null ? "" : " The first matched camera begins around " + clock(first) + " of the master audio.";
      throw new Error("No synced camera covers the selected song range (" + clock(range.start) +
        "–" + clock(end) + "). Choose a matching part of the audio or add a camera covering it." + hint);
    }
  }
  if (platform === 'youtube') {
    const evidence = state.mixMaster && state.mixMaster === mix.masterPath ? mix.plan?.instrument_activity : null;
    const activity = evidence ? {...evidence, tracks:evidence.tracks.map(({file,...t})=>{
      const track=mix.plan.tracks.find(v=>v.file===file),silent=!track||track.mute||track.active===false;
      const gain=Number(track?.fader_db||0);
      return {...t,db:t.db.map(v=>silent?-120:Math.max(-120,Math.min(24,v+gain)))};
    })} : null;
    await workRequest(generation, '/settings/stage-performers', {project_id:state.projectId, master:state.mixMaster, activity});
  }
  await workRequest(generation,"/wizard/start", {
    project_id: state.projectId, page_id:pageWork.id, name, platform, ...data,
    reel_duration_sec: platform === "reel" ? Number($("#reelDuration").value) : undefined,
    locked_loop: platform === "reel" && !!range.lockedLoop && range.lockedLoop.start === range.start && range.lockedLoop.end === range.end,
    trim_start_sec: ["youtube","reel"].includes(platform) && (range.start > 0 || range.lockedLoop) ? range.start : undefined,
    trim_end_sec: ["youtube","reel"].includes(platform) && range.end !== null && (platform!=="reel" || range.manual) ? range.end : undefined,
    reel_aspect: platform === "reel" ? engineReelFormat() : undefined,
    reel_mix_vertical_ratio: platform === "reel" ? (reelFormat() === "mix" ? $("#mixShare").value : "auto") : undefined,
  });
  followPageWork(state.projectId);
  state.captioned = false;
  startPolling();
}

async function status(projectId = state.projectId) {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
  return api(`/wizard/status${query}`);
}

// Long footage (a whole jam, 4K phone video) can prepare for hours. Wait while the
// engine reports progress; give up only if nothing changes for 45 minutes.
const STALL_LIMIT_MS = 45 * 60 * 1000;
async function waitFor(predicate,generation=work.generation) {
  let signature = "", changedAt = Date.now();
  for (;;) {
    checkWork(generation);
    let s;
    try { s = await status(); }
    catch (error) {  // a dropped connection must not end a job the server is still doing
      checkWork(generation);
      if (Date.now() - changedAt > STALL_LIMIT_MS) throw error;
      await new Promise((r) => setTimeout(r, 5000));
      continue;
    }
    checkWork(generation);
    renderStatus(s);
    if(s.status==='cancelled' || s.status==='cancelling')throw new WorkCancelled();
    if (s.status === "failed") throw new Error(s.error || s.message || "Preparation failed");
    if (predicate(s)) return s;
    const now = JSON.stringify([s.status, s.stage, s.progress, s.message, s.detail, (s.tasks || []).map((t) => [t.label, t.progress])]);
    if (now !== signature) { signature = now; changedAt = Date.now(); }
    if (Date.now() - changedAt > STALL_LIMIT_MS) throw new Error("The preparation stopped making progress.");
    await new Promise((r) => setTimeout(r, 2000));
  }
}

function startPolling() {
  stopPolling();
  const generation = state.pollGeneration;
  const poll = async () => {
    try {
      const s = await status();
      if (generation !== state.pollGeneration) return;
      renderStatus(s);
      if (s.status === "waiting_show_review" && state.platform === "show") {
        stopPolling(); await openShowReview();
      } else if (s.status === "waiting_review") {
        stopPolling(); await openFrames().catch(fail);
      } else if (s.status === "done") {
        stopPolling();
        if (state.platform === "reel" && !state.captioned && !globalThis.MONTARA_PILOT_FREE) openCaptions(); else showResult(s);
      } else if (s.status === "failed" || s.status === "cancelled") {
        stopPolling(); fail(new Error(s.error || s.message || "The edit stopped"));
      }
    } catch (error) {
      if (generation === state.pollGeneration) {
        console.warn(error);
        if (state.platform === "show" || !/503|Service Unavailable|Failed to fetch|NetworkError/i.test(String(error?.message || ""))) {fail(error);return;}
      }
    }
    if (generation === state.pollGeneration) state.polling = setTimeout(poll, 1000);
  };
  state.polling = setTimeout(poll, 0);
}

function stopPolling() {
  state.pollGeneration = (state.pollGeneration || 0) + 1;
  clearTimeout(showEdit.previewTimer); clearTimeout(state.polling); state.polling = null;
  clearInterval(state.framesPoll); state.framesPoll = null;
  state.waitingFrames=false;state.framesPending=false;
}

function renderStatus(s) {
  updateIngestIndicator(s);
  if(state.platform==='show' && (!$('#showSetup').hidden || !$('#showStyle').hidden))return;
  if (state.platform === "show") {
    const p = Number(s.progress || 0);
    const exporting = s.stage === "export";
    setProgress(exporting && s.status !== "done" ? Math.min(99, p) : p, exporting ? "Finishing your video…" : p < 40 ? "Listening and finding the cuts…" : "Shaping your edit…", exporting && p >= 99 ? "Joining, checking playback and saving the final file. This can take a little longer." : exporting ? "Keeping the choices from your preview." : "Preparing the framing and the rhythm you chose.");
    return;
  }
  renderShotBars(s);
  const rendering = (s.tasks || []).some((t) => /^segment-/.test(t.id || ""));
  const task = rendering ? { label: "Rendering your video" } : (s.tasks || [])[0] || {};
  const finalizing = s.status !== "done" && Number(s.progress || 0) >= 99;
  setProgress(finalizing ? 99 : Number(s.progress || 0), finalizing ? "Finishing your video…" : task.label || s.message || "Working…", finalizing ? "Joining, checking playback and saving the final file. This can take a little longer." : s.detail || "");
}

// One small bar per shot while the engine renders (tasks "segment-N", label "Shot N/T").
function renderShotBars(s) {
  const box = $("#renderBars");
  const shots = (s.tasks || []).filter((t) => /^segment-\d+$/.test(t.id || ""));
  const total = Math.max(0, ...shots.map((t) => Number((/\/(\d+)/.exec(t.label || "") || [])[1] || 0)));
  // Companion seeds every segment at 0% before export starts. Do not show
  // empty shot bars during original inspection, transcoding or preparation.
  const started = shots.some(t => Number(t.percent || 0) > 0);
  if (!total || !started || s.status === "done" || s.status === "ready") { box.hidden = true; box.innerHTML = ""; return; }
  if (box.children.length !== total) box.innerHTML = Array.from({ length: total }, () => "<i></i>").join("");
  box.classList.toggle("many", total > 60);
  for (const t of shots) {
    const index = Number(t.id.split("-")[1]) - 1;
    const bar = box.children[index];
    if (bar) bar.style.setProperty("--p", Math.max(0, Math.min(1, Number(t.percent || 0) / 100)).toFixed(3));
  }
  box.hidden = false;
}

window.addEventListener('montara-workspace-preparing',()=>{
  if(!$('#making').hidden)setProgress(0,'Recovering your private media…','Restoring your saved project from private storage. No need to import it again.');
});
function setProgress(percent, message, detail) {
  const p = Math.max(0, Math.min(100, Math.round(percent)));
  $("#pct").textContent = p===0 ? "…" : `${p}%`;
  $("#ringBar").classList.toggle("indeterminate",p===0);
  $("#ringBar").style.strokeDashoffset = String(326.7 * (1 - p / 100));
  $("#stageMsg").textContent = message;
  $("#stageDetail").textContent = detail;
}

$("#cancel").addEventListener("click", async () => {
  if(work.cancelling)return;
  work.cancelled=true;++work.generation;work.cancelling=true;
  stopPolling();
  updateIngestIndicator(null);
  const button=$('#cancel'),native=state.nativeExport;
  button.disabled=true;setProgress(0,'Cancelling…','');
  if(native)native.cancelled=true;
  try {
    if(state.masterStart || state.masterJob){
      const started=state.masterStart ? await state.masterStart : {id:state.masterJob};
      const response=await fetch(`/montara/master/${started.id}`,{method:'DELETE'});
      if(!response.ok)throw new Error('Could not stop mastering.');
      while(['queued','running'].includes((await api(`/montara/master/${started.id}`)).status))await new Promise(resolve=>setTimeout(resolve,250));
      state.masterJob=null;state.masterStart=null;
    } else if(native){
      if(native.startRequest)try{native.id=await native.startRequest;}catch(error){if(![400,404,409].includes(error.status))throw error;}
      if(native.id)await montaraCompanion.cancelVideo(native.id);
      state.nativeExport=null;
    }
    else {
      // A start request may still be reaching the server. Fence its UI
      // continuation, then cancel after it has actually registered the job.
      await Promise.allSettled([...work.pending]);
      await api('/wizard/cancel',{if_idle:true,project_id:state.projectId});
      while(['running','cancelling'].includes((await status()).status))await new Promise(r=>setTimeout(r,250));
    }
    show(native?'frames':state.platform==='show'?'showSetup':'footage');
  } catch(error){toast('Could not confirm cancellation. Please try Cancel again. '+error.message,true);}
  finally {work.cancelling=false;button.disabled=false;}
});

// ---------- frames ----------
// Name a 360 shot by where it really looks: the person's view closest to the shot's
// direction. The engine's slot type alone can be a variant aimed elsewhere.
const angleGap = (a, b) => Math.abs((((a - b) % 360) + 540) % 360 - 180);
function viewpointName(item) {
  const pose = item.pose || {};
  if (!item.landmark && !pose.type) return "";
  if (pose.type === "planet") return "little planet";  // the engine's own round view of the whole stage
  if (Number.isFinite(pose.yaw)) {
    let best = null;
    for (const views of Object.values(state.viewpoints)) {
      for (const view of Object.values(views)) {
        if (!view?.enabled) continue;
        const gap = angleGap(pose.yaw, view.yaw) + 0.5 * Math.abs((pose.pitch ?? view.pitch) - view.pitch);
        if (!best || gap < best.gap) best = { gap, name: view.subject };
      }
    }
    if (best && best.gap <= 20) return best.name;
    return item.landmark || "other angle";
  }
  const type = String(pose.type || "");
  for (const views of Object.values(state.viewpoints)) if (views[type]?.enabled && views[type].subject) return views[type].subject;
  return item.landmark || "360 view";
}
const swapping = new Set();
let frameHover = null;
function playFrameHover(entry) {
  const {video,thumb}=entry, label=thumb.querySelector('.hover-status');
  video.muted=false;
  video.play().then(()=>{if(frameHover===entry)label.hidden=true;else video.pause();}).catch(()=>{
    if(frameHover!==entry)return;
    // Browsers can require a tap before allowing audible autoplay.
    video.muted=true;video.play().catch(()=>{});
    label.textContent='Tap for sound';label.hidden=false;
  });
}
// Shot previews stay loaded once played, and are made in the background one by one
// after the shots appear, so hovering shows the movement at once.
function stopFrameHover() {
  if (!frameHover) return;
  clearTimeout(frameHover.timer);
  const { video, thumb } = frameHover;
  video.pause(); video.hidden = true;
  // Dropping an unready hover cancels Owner's verified 202 polling; keep
  // finished blobs warm so returning to the same shot is immediate.
  if (video.readyState < 2 && video.src) {
    video.src = "";
    video.load();
  }
  if (video.readyState >= 2) { try { video.currentTime = 0; } catch { /* not seekable yet */ } }
  const hoverStatus = thumb.querySelector(".hover-status");
  if (hoverStatus) hoverStatus.hidden = true;
  frameHover = null;
}
function resetFrameVideo(thumb) {
  const video = thumb.querySelector("video");
  video.pause(); video.src=""; video.removeAttribute("src"); video.load(); video.hidden = true;
  delete video.dataset.loadedPreview;
  delete thumb.dataset.warm;
}
let previewWarmer = 0;
async function warmFramePreviews() {
  const run = ++previewWarmer;
  // A 305-shot concert must not enqueue hundreds of preview encodes merely
  // by opening Frames. The bounded Engine queue only serves deliberate hovers.
  if (state.reviewShotCount > 100) return;
  for (const thumb of $$("#frameGrid .thumb")) {
    if (run !== previewWarmer || $("#frames").hidden) return;
    if (thumb.dataset.warm || thumb.closest(".frame").classList.contains("busy") || !thumb.dataset.preview) continue;
    try {
      const response = await fetch(thumb.dataset.preview, { headers: { Range: "bytes=0-1" } });
      if (response.status === 200 || response.status === 206) thumb.dataset.warm = "1";
      else if (response.status === 409) return;  // the engine is busy again; try on the next refresh
      // A 202 is queued, NOT a warm video ready to play.
    } catch { return; }
  }
}
function startFrameHover(thumb) {
  if (frameHover?.thumb === thumb) return;
  stopFrameHover();
  if (thumb.closest(".frame").classList.contains("busy")) return;
  const video = thumb.querySelector("video"), label = thumb.querySelector(".hover-status");
  const entry = { thumb, video, timer: null }; frameHover = entry;
  if (video.dataset.loadedPreview === thumb.dataset.preview && video.readyState >= 2) {
    video.hidden = false; label.hidden = true;
    playFrameHover(entry);
    return;
  }
  entry.timer = setTimeout(() => {
    if (frameHover !== entry || $("#frames").hidden) return;
    label.textContent = "Preparing preview…"; label.hidden = false;
    video.oncanplay = () => {
      video.dataset.loadedPreview=thumb.dataset.preview;
      if (frameHover !== entry) return;
      video.hidden = false; label.hidden = true;
      playFrameHover(entry);
    };
    video.onerror = () => { if (frameHover === entry) { label.textContent = "Preview unavailable"; label.hidden = false; } };
    video.preload = "auto";
    video.src = thumb.dataset.preview;
    video.load();
  // Deliberate pointer dwell: a scrolling gesture must not queue FFmpeg jobs.
  }, state.reviewShotCount > 100 ? 700 : (thumb.dataset.warm ? 0 : 250));
}
function pollFrames() {
  clearTimeout(state.framesPoll);
  if (state.frameMutationBusy || editedShotRefreshes) return; // editing must not compete with review polling
  state.framesPoll=setTimeout(async()=>{
    if($('#frames').hidden && !state.waitingFrames)return;
    if(state.frameMutationBusy || editedShotRefreshes)return;
    // The dialog must remain interactive; review polling over hundreds of
    // shots previously competed with the edit/shot request and its FFmpeg.
    if(musicShotOpening || document.querySelector('dialog.cut-dialog[open]')) {pollFrames();return;}
    try {
      await checkReviewJob();
      await refreshFrames(false);
      state.reviewTransientFailures=0;
    } catch(error) {
      // A busy private worker can return 503 during thumbnail generation.
      // Keep the existing project and retry at a bounded cadence rather than
      // treating the cloud worker as a corrupt or missing upload.
      if (/\b503\b|Service Unavailable|Private original editor unavailable/i.test(String(error?.message||''))) {
        state.reviewTransientFailures=Math.min(6,(state.reviewTransientFailures||0)+1);
        const delay=Math.min(20000,1500*2**state.reviewTransientFailures);
        clearTimeout(state.framesPoll);
        state.framesPoll=setTimeout(()=>pollFrames(),delay);
        return;
      }
      state.waitingFrames=false;state.framesPending=false;fail(error);return;
    }
    if(state.framesPending)pollFrames();
  },state.waitingFrames?1500:(state.reviewShotCount > 100 ? 8000 : 3000));
}
async function checkReviewJob() {
  const current=await status();
  if(current.status==='cancelled')throw new Error('Shot preparation stopped. Your edit and cameras are saved; reopen the project to continue.');
  return current;
}
async function openFrames() {
  const generation=work.generation;
  state.waitingFrames=true;
  state.framesPending=true;
  $('#frameGrid').innerHTML='';
  setProgress(0, 'Preparing your shots…', '');
  // Loading a saved review is transient: do not insert a second Frames
  // history entry when the page is restored.
  const wasNavigating=showNavigating;showNavigating=true;
  try {show('making');} finally {showNavigating=wasNavigating;}
  const current=await checkReviewJob();
  if(generation!==work.generation)throw new WorkCancelled();
  if(['running','cancelling'].includes(current.status)){
    state.waitingFrames=false;state.framesPending=false;startPolling();return;
  }
  await refreshFrames(true);
  if(generation!==work.generation)throw new WorkCancelled();
  await loadMusicCuts();
  if(generation!==work.generation)throw new WorkCancelled();
  if(state.framesPending)pollFrames();
}
// A long concert can contain hundreds of shots. Fetch private JPEGs only
// when their cards approach the viewport, never 300+ at once.
const frameThumbObserver = typeof IntersectionObserver === 'function'
  ? new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const img=entry.target;
        frameThumbObserver.unobserve(img);
        if (img.dataset.reviewThumbnail) img.src=img.dataset.reviewThumbnail;
      }
    },{rootMargin:'250px 0px'}) : null;
let musicShotOpening=false;
const stageMediaReady=(item)=>item.thumbnail_status==='failed' || Boolean(item.thumbnail);
function stageReadyPrefix(items){
  let count=0;
  for(let i=0;i<items.length;i+=3){
    const batch=items.slice(i,i+3);
    if(!batch.every(stageMediaReady))break;
    count+=batch.length;
  }
  return count;
}
// Small edits can have every picture and short preview ready before entering
// Frames. A long concert starts with three and reports remaining preparation.
const stagePreviewSettled=item=>item.thumbnail_status==='failed' || Boolean(item.thumbnail && (item.preview_ready || item.preview_error));
function stageStartupItems(items){
  return items.slice(0,items.length<=12?items.length:3);
}
async function warmStageStartup(grid,items,current){
  for(let start=0;start<items.length;start+=3){
    if(!current())return;
    await Promise.all(items.slice(start,start+3).map(async item=>{
      if(!item.thumbnail || !current())return;
      const fig=grid.querySelector('[data-index="'+item.index+'"]');
      if(!fig)return;
      const thumb=fig.querySelector('.thumb'),img=thumb.querySelector('img'),video=thumb.querySelector('video');
      if(frameThumbObserver)frameThumbObserver.unobserve(img);
      const photo=img.dataset.loadedThumbnail===item.thumbnail && img.complete && img.naturalWidth>0 || await waitCardMedia(img,item.thumbnail,false);
      if(!current())return;
      if(photo)img.dataset.loadedThumbnail=item.thumbnail;
      if(item.preview_ready && video.dataset.loadedPreview!==thumb.dataset.preview){
        const expected=thumb.dataset.preview;
        const ready=await waitCardMedia(video,expected,true);
        if(current() && ready && thumb.dataset.preview===expected)video.dataset.loadedPreview=expected;
      }
    }));
  }
}
function waitCardMedia(element,source,isVideo){
  return new Promise(resolve=>{
    const event=isVideo?'loadeddata':'load';
    let done=false;
    const finish=ok=>{
      if(done)return;done=true;clearTimeout(timer);
      element.removeEventListener(event,loaded);element.removeEventListener('error',failed);
      resolve(ok);
    };
    const loaded=()=>finish(true),failed=()=>finish(false);
    const timer=setTimeout(failed,25000);
    element.addEventListener(event,loaded);element.addEventListener('error',failed);
    if(isVideo){element.preload='auto';element.muted=true;}
    element.src=source;
    if(isVideo?element.readyState>=2:element.complete&&element.naturalWidth>0)loaded();
  });
}
async function prepareStageCard(fig,item){
  const thumb=fig.querySelector('.thumb'),img=thumb.querySelector('img'),video=thumb.querySelector('video');
  if(item.thumbnail_status==='failed'){fig.dataset.prepared='error';return;}
  if(fig.dataset.prepared===thumb.dataset.preview)return;
  const photo=img.complete&&img.naturalWidth>0&&img.dataset.loadedThumbnail===item.thumbnail
    ? true : await waitCardMedia(img,item.thumbnail,false);
  if(photo)img.dataset.loadedThumbnail=item.thumbnail;
  fig.dataset.prepared=photo?thumb.dataset.preview:'error';
  if(!photo){
    const status=thumb.querySelector('.hover-status');
    status.textContent='Picture unavailable · Edit to retry';status.hidden=false;
  }
  // The saved picture is immediately usable. Video preparation must not
  // hold the whole review hostage or hide pictures on the next poll.
  if(item.preview_ready && video.dataset.loadedPreview!==thumb.dataset.preview){
    void waitCardMedia(video,thumb.dataset.preview,true).then(ready=>{
      if(ready)video.dataset.loadedPreview=thumb.dataset.preview;
    });
  }
}
let framesRequest=null;
let editedShotRefreshes=0;
async function refreshFrames(first, index) {
  // One request in flight. An interval must not fill all server threads.
  if(framesRequest){
    const generation=work.generation,project=state.projectId;
    await framesRequest;
    if(generation!==work.generation || project!==state.projectId || work.cancelled)return;
    if(first || Number.isInteger(index))return refreshFrames(first,index);
    return;
  }
  framesRequest=updateFrames(first,index);
  try { return await framesRequest; } finally { framesRequest=null; }
}
async function updateFrames(first,index) {
  const generation=work.generation, project=state.projectId;
  if(state.frameMutationBusy && !first)return;
  const data = await api(`/wizard/review?render=${first ? 1 : 0}${Number.isInteger(index) ? "&shot="+index : ""}`);
  if(generation!==work.generation || project!==state.projectId)return;
  const all = data.items || [];
  const partial = data.partial === true;
  // A shot-scoped Save/Swap refresh cannot replace or delete the 304
  // untouched cards or change global reviewShotCount.
  if (partial && (all.length !== 1 ||
      !$("#frameGrid").querySelector('[data-index="'+all[0].index+'"]'))) return;
  if (!partial) state.reviewShotCount = all.length;
  const stage = (data.platform || state.platform) === 'youtube';
  if (!stage && all.slice(0,3).some(item=>item.thumbnail_status==='failed'))throw new Error('Could not prepare a camera frame. Your project is saved; retry or choose another camera.');
  let items = all;
  const settled = item => item.thumbnail_status === 'failed' ||
    Boolean(item.thumbnail && (item.preview_ready || item.preview_error));
  let pending = all.filter(item => !settled(item)).length;
  if (stage && !partial) {
    // Publish the saved edit at once; only visible pictures are downloaded.
    // A 106-shot edit must not wait through 35 twelve-second batches.
    pending=all.filter(item=>!stagePreviewSettled(item)).length;
  } else if (!stage && !partial) {
    let ready = 0;
    for (let start=0;start<all.length;start+=3) {
      const batch = all.slice(start,start+3);
      if (!batch.every(item => item.thumbnail && (item.preview_ready || item.preview_error))) break;
      ready += batch.length;
    }
    items = all.slice(0,ready);
    pending = all.length-ready;
  }
  const ready = all.length-pending;
  const waitingPhotos = all.filter(item => !item.thumbnail && item.thumbnail_status !== "failed").length;
  if(!partial)state.framesPending=Boolean(pending);
  if(!partial && state.waitingFrames && !stage && (ready || !all.length)){
    state.waitingFrames=false;
    show('frames');
  }
  if(!partial)$("#framesHint").textContent = waitingPhotos ? `Preparing pictures… ${all.length-waitingPhotos} of ${all.length}` : `${items.length} shots`;
  const grid = $("#frameGrid");
  if(!partial)for(const figure of grid.children)if(Number(figure.dataset.index)>=all.length)figure.remove();
  if (!partial && grid.children.length !== items.length) {
    grid.insertAdjacentHTML("beforeend", items.filter(item=>!grid.querySelector(`[data-index="${item.index}"]`)).map((item) => `
      <figure class="frame" data-index="${item.index}">
        <div class="thumb" tabindex="0" aria-label="Preview shot ${item.index + 1}"><img alt="" hidden><video muted playsinline loop preload="none" hidden></video><span class="spin"></span><span class="hover-status" role="status" hidden></span></div><div class="frame-actions"><button class="btn ghost small swap">Swap</button><button class="btn ghost small shot-edit">Edit</button></div>
        <figcaption><b>${String(item.index + 1).padStart(2, "0")}</b> <span class="src"></span> <span class="dur"></span></figcaption>
      </figure>`).join(""));
    grid.querySelectorAll(".shot-edit").forEach(button=>button.onclick=()=>{stopFrameHover();openMusicShot(Number(button.closest(".frame").dataset.index));});
    grid.querySelectorAll(".swap").forEach(button=>button.onclick=()=>swap(Number(button.closest(".frame").dataset.index)));
    grid.querySelectorAll(".thumb").forEach((thumb) => {
      thumb.onpointerenter = (event) => { if (event.pointerType !== "touch") startFrameHover(thumb); };
      thumb.onpointerleave = () => { if (frameHover?.thumb === thumb) stopFrameHover(); };
      thumb.onfocus = () => startFrameHover(thumb);
      thumb.onblur = () => { if (!thumb.matches(":hover") && frameHover?.thumb === thumb) stopFrameHover(); };
      thumb.onclick = (event) => {
        if (event.target.closest("button")) return;
        if (frameHover?.thumb === thumb && frameHover.video.readyState >= 2) playFrameHover(frameHover);
        else startFrameHover(thumb);
      };
      thumb.onkeydown = (event) => { if (event.target === thumb && ["Enter", " "].includes(event.key)) { event.preventDefault(); startFrameHover(thumb); } };
    });
  }
  for (const item of all) {
    const fig = grid.querySelector(`[data-index="${item.index}"]`);
    if(!fig)continue;
    const img = fig.querySelector("img");
    const thumb = fig.querySelector(".thumb");
    fig.classList.toggle("reel-frame",state.platform==='reel');
    // The thumbnail changes when a shot is swapped: use it to version the preview URL.
    let preview = item.preview || `/api/v1/wizard/review/preview/${item.index}?v=${encodeURIComponent(item.thumbnail || "")}`;
    if(stage&&item.preview_ready&&/\?v=[a-f0-9]{8}$/.test(preview))preview+="&ready=1";
    if (thumb.dataset.preview && thumb.dataset.preview !== preview) { if (frameHover?.thumb === thumb) stopFrameHover(); resetFrameVideo(thumb);delete fig.dataset.prepared; }
    thumb.dataset.preview = preview;
    const unavailable = item.thumbnail_status === 'failed' || item.preview_error;
    const status = thumb.querySelector(".hover-status");
    if (unavailable) {
      status.textContent = "Preview unavailable · Edit to change camera";
      status.hidden = false;
    } else if (status.textContent.startsWith("Preview unavailable ·")) {
      status.hidden = true;
    }
    const landmark = viewpointName(item);
    const type=item.media_kind==='photo'?'photo':item.camera_type || (item.pose && Object.keys(item.pose).length?"360":"moving");
    const label = `${{fixed:"Fixed",moving:"Moving","360":"360",photo:"Photo"}[type]}${type==="360" && landmark?" · "+landmark:""}`;
    if (item.thumbnail && img.dataset.reviewThumbnail !== item.thumbnail) {
      if(img.dataset.reviewThumbnail)img.src=''; // Cancel a prior Owner resolution, not an empty new image.
      img.dataset.reviewThumbnail=item.thumbnail;
      fig.classList.add('loading-picture');
      img.onload=()=>{
        fig.classList.remove('loading-picture');img.dataset.loadedThumbnail=item.thumbnail;
        const hint=thumb.querySelector('.hover-status');
        if(hint.textContent.startsWith('Picture unavailable'))hint.hidden=true;
      };
      img.onerror=event=>{
        // Clearing a native src is not a failed private image request.
        // Owner reports an actual authenticated-fetch failure with its own event.
        if(event.isTrusted && !img.getAttribute('src'))return;
        fig.classList.remove('loading-picture');const hint=thumb.querySelector('.hover-status');
        hint.textContent='Picture unavailable · Edit to retry';hint.hidden=false;
      };
      img.hidden = false;
      if(!stage||!fig.hidden){if(frameThumbObserver) frameThumbObserver.observe(img);
      else {img.src=item.thumbnail;img.dataset.loadedThumbnail=item.thumbnail;}}
      swapping.delete(item.index);
      fig.querySelector(".src").textContent = label;
    } else if (!fig.querySelector(".src").textContent) {
      fig.querySelector(".src").textContent = label;
    }
    fig.querySelector(".src").textContent=label;
    if(!item.thumbnail)img.hidden=true;
    if (unavailable) swapping.delete(item.index);
    // A pending hover video is NOT an unloaded shot. Keep all ready pictures
    // visible while Companion/FFmpeg prepares only the changed video preview.
    fig.classList.toggle("busy", !unavailable && (!item.thumbnail || swapping.has(item.index)));
    fig.querySelector(".dur").textContent = `${Number(item.duration_sec).toFixed(1)} s`;
    fig.querySelector(".swap").disabled = item.candidate_count !== undefined && item.candidate_count < (item.media_kind==="photo"?1:2);
  }
  if(stage && !partial){
    for(const fig of grid.children)fig.hidden=false;
    const startup=stageStartupItems(all),prepared=all.filter(stagePreviewSettled).length;
    state.framesPending=prepared<all.length;
    const pictures=all.length-waitingPhotos;
    $("#framesHint").textContent='Pictures '+pictures+'/'+all.length+' · previews '+prepared+'/'+all.length;
    if(state.waitingFrames){
      setProgress(all.length?Math.round(100*prepared/all.length):100,'Preparing your shots…',
        'Pictures '+pictures+'/'+all.length+' · previews '+prepared+'/'+all.length);
      if(startup.every(stagePreviewSettled)){
        const current=()=>generation===work.generation && project===state.projectId && !work.cancelled;
        await warmStageStartup(grid,startup,current);
        if(!current())return;
        state.waitingFrames=false;show('frames');
      }
    }
  }else if(stage&&partial){
    const item=all[0],fig=item&&grid.querySelector('[data-index="'+item.index+'"]');
    if(fig&&!stagePreviewSettled(item))state.framesPending=true;
    if(fig&&stageMediaReady(item)&&!musicShotOpening&&!document.querySelector('dialog.cut-dialog[open]')){
      await prepareStageCard(fig,item);
    }
  }
  if (!partial && !state.framesPending) { clearTimeout(state.framesPoll); state.framesPoll = null; }
  return data;
}

// An edited Stage picture need not wait for the next 3s/12s whole-review
// polling interval. Ask the existing render route once for this shot, then
// make at most one early read-only check. Keep ordinary polling as fallback;
// never start a second render, guess a thumbnail, or change cut revisions.
async function refreshEditedStageShot(index) {
  if(state.platform!=='youtube' || !Number.isInteger(index)){
    await refreshFrames(true,index);
    if(state.framesPending)pollFrames();
    return;
  }
  const generation=work.generation, project=state.projectId;
  const current=()=>generation===work.generation && project===state.projectId && !work.cancelled;
  editedShotRefreshes++;
  clearTimeout(state.framesPoll);state.framesPoll=null;
  try {
    const data=await refreshFrames(true,index);
    if(!current())return;
    const item=data?.items?.find(row=>row.index===index);
    if(!item || stageMediaReady(item))return;
    // A photo alone is no longer a complete Stage card: keep polling until
    // its new motion preview is available, including after an edit.
    // Rendering has already been queued. This read only checks its result.
    state.framesPending=true;
    await new Promise(resolve=>setTimeout(resolve,300));
    if(current() && !state.frameMutationBusy && !document.querySelector('dialog.cut-dialog[open]'))
      await refreshFrames(false,index);
  } finally {
    editedShotRefreshes--;
    // A newly opened project may have requested ordinary polling while
    // the previous shot's check was still pending. Resume its own poll,
    // never the stale shot-specific request.
    if(!editedShotRefreshes && !work.cancelled && state.framesPending)pollFrames();
  }
}

async function swap(index) {
  // Swaps change the saved edit. An owner-gateway timeout does not mean that
  // the Engine failed: it may still apply the change (we observed 89.6 s 200).
  // Never send a second POST while an earlier attempt has an unknown outcome.
  if(state.frameMutationBusy)return;
  state.frameMutationBusy=true;
  clearTimeout(state.framesPoll);
  stopFrameHover();
  swapping.add(index);
  const card=$(`.frame[data-index="${index}"]`);
  const button=card?.querySelector('.swap');
  if(button)button.disabled=true;
  card?.classList.add('busy');
  let uncertain=false;
  try {
    // Finish any read-only review request before submitting a mutation.
    // Otherwise slow overlapping JSON/FFmpeg work starves the private worker.
    if(framesRequest) { try {await framesRequest;} catch {} }
    const result=await api('/wizard/review/replace',{rejected:[index]});
    if(!(result.replaced||[]).length)toast('No other moment available for this shot.');
  } catch(error) {
    if(globalThis.MONTARA_PILOT_FREE && error.status===403){window.montaraTrialOffer?.(error.message);return;}
    uncertain=true;
    toast('Swap response unavailable. The edit may already have changed. Check the shot before pressing Swap again.',true);
  } finally {
    swapping.delete(index);
    state.frameMutationBusy=false;
    if(button)button.disabled=false;
  }
  try {
    if(uncertain)await refreshFrames(false);
    else {
      await refreshEditedStageShot(index);
      await loadMusicCuts();
    }
  } catch(error) {
    toast('Could not refresh the review. The project remains saved.',true);
  }
  if(state.framesPending)pollFrames();
}

$("#renderFrames").addEventListener("click", async () => {
  try {
    clearInterval(state.framesPoll);
    if(!globalThis.MONTARA_PILOT_FREE && state.platform==='youtube' && videos().some(f=>f.small && !state.syncExcluded.has(f.path)))return await finishOriginalVideo({result:{}});
    await ensureLocalFolder();
    const generation=beginWork();
    setProgress(0, "Rendering your video…", "");
    show("making");
    await workRequest(generation,"/wizard/review/render", {});
    startPolling();
  } catch (error) { fail(error); }
});

// ---------- captions (Pulse) ----------
// Same engine as Zucker's "Overlay & Captions": cues + style go to /wizard/compose,
// which burns them onto a clean copy of the rendered reel. Every caption carries its
// own place, size, colour, font and effect (engine style_override).
const CAP_STYLES = [
  ["clean_bottom", "Clean", "", 52], ["karaoke_word", "Karaoke", "karaoke", 54], ["bold_pop", "Bold", "big", 64],
  ["hard_shadow", "Shadow", "shadow", 58], ["neon_glow", "Glow", "neon", 64], ["lyric_serif", "Serif", "serif", 52],
];
const CAP_COLORS = ["#FFFFFF", "#0B0B0D", "#FF4F2E", "#FFE14D", "#3EE6C1", "#4DA3FF", "#FF5CC8"];
const CAP_FONTS = [["", "Look's font"], ["Arial", "Sans"], ["Georgia", "Serif"], ["Impact", "Impact"], ["Courier New", "Mono"]];
const CAP_EFFECTS = [
  ["word", "Word by word", { animation_in: "none", animation_out: "none", fun_effect: "none" }],
  ["none", "None", { animation_in: "none", animation_out: "none", fun_effect: "none" }],
  ["fade", "Fade", { animation_in: "fade", animation_out: "fade", fun_effect: "none" }],
  ["pop", "Pop", { fun_effect: "pop" }], ["bounce", "Bounce", { fun_effect: "bounce" }],
  ["pulse", "Pulse", { fun_effect: "pulse" }], ["shake", "Shake", { fun_effect: "shake" }],
  ["fly", "Fly in", { fun_effect: "fly_left" }], ["drop", "Drop", { fun_effect: "drop" }],
];
const cap = { list: [], style: "clean_bottom", timed: false, raf: 0, selected: -1 };
const capVideo = () => $("#capVideo");
const capDuration = () => Number(capVideo().duration) || Number($("#reelDuration").value) || 30;
const capBaseSize = () => CAP_STYLES.find(([id]) => id === cap.style)[3];
const outSize = () => [1080, 1920];
const fmtTime = (x) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, "0")}`;
const newCaption = (text, start, end) => ({ text, start, end, x: 50, y: 80, size: null, color: null, font: "", effect: "fade" });

function openCaptions() {
  recovery.captionProject=state.projectId;
  show("captions");
  $("#capFrame").classList.remove("wide");
  capVideo().loop = state.platform === "reel";
  capVideo().src = `/api/v1/wizard/compose-base?t=${Date.now()}`;
  $("#capStyles").innerHTML = CAP_STYLES.map(([id, label]) => `<button type="button" class="chip${id === cap.style ? " on" : ""}" data-style="${id}">${label}</button>`).join("");
  $("#capColors").innerHTML = CAP_COLORS.map((c) => `<button type="button" class="swatch" data-color="${c}" style="background:${c}" aria-label="${c}"></button>`).join("")
    + `<label class="swatch custom" title="Any colour"><input type="color" id="capCustomColor" value="#ffffff"></label>`;
  $("#capFonts").innerHTML = CAP_FONTS.map(([f, label]) => `<button type="button" class="chip" data-font="${f}" style="${f ? `font-family:'${f}'` : ""}">${label}</button>`).join("");
  $("#capEffects").innerHTML = CAP_EFFECTS.map(([id, label]) => `<button type="button" class="chip" data-effect="${id}">${label}</button>`).join("");
  renderCaps();
}

function splitCaptionPhrases(text) {
  return (String(text).match(/[^.!?¿¡,;\n]+[.!?,;]*/g) || []).map(line => line.trim()).filter(Boolean);
}
function textLines() { return splitCaptionPhrases($("#capText").value); }
function syncText() { $("#capText").value = cap.list.map((c) => c.text).join("\n"); queueRecoverySave(); }

function spreadCaptions(texts) {
  const duration = capDuration();
  const start = Math.min(1, duration * 0.05);
  const slot = (duration - start - 0.5) / Math.max(1, texts.length);
  const old = cap.list;
  cap.list = texts.map((text, i) => ({ ...(old[i] || newCaption()), text, words: undefined, start: start + i * slot, end: start + (i + 1) * slot - 0.15 }));
}

$("#capText").addEventListener("input", () => {
  const lines = textLines();
  if (!cap.timed || lines.length !== cap.list.length) { cap.timed = false; spreadCaptions(lines); }
  else lines.forEach((text, i) => { if (cap.list[i].text !== text) { cap.list[i].text = text; cap.list[i].words = undefined; } });
  if (cap.selected >= cap.list.length) cap.selected = -1;
  renderCaps();
});
$("#capSpread").addEventListener("click", () => { cap.timed = false; spreadCaptions(textLines()); renderCaps(); });
$("#capTitle").addEventListener("input", renderCaps);

// ---- what is on screen: captions over the video, bars on the timeline, the inspector ----
// Speech timestamps take priority; typed/spread lines use evenly spaced words.
function captionWords(c) {
  const words = (c.words || []).map(w => ({ text: String(w.text || w.word || "").trim(), start: Math.max(c.start, Number(w.start ?? w.start_sec)), end: Math.min(c.end, Number(w.end ?? w.end_sec)) }))
    .filter(w => w.text && Number.isFinite(w.start) && Number.isFinite(w.end) && w.end > w.start);
  if (words.length) return words;
  const text = c.text.trim().split(/\s+/).filter(Boolean);
  return text.map((word, i) => ({ text: word, start: c.start + (c.end - c.start) * i / text.length, end: c.start + (c.end - c.start) * (i + 1) / text.length }));
}
function captionCues(c) {
  const style_override = captionOverride(c);
  if (c.effect === "word") return captionWords(c).map(w => ({ lines: [w.text], start: w.start, end: w.end, words: [], style_override }));
  return [{ lines: splitCaption(c.text.trim()), start: c.start, end: c.end, words: c.words || [], style_override }];
}

function capScale() { return $("#capFrame").clientHeight / outSize()[1]; }
function renderCaps() {
  const t = capVideo().currentTime || 0;
  const layer = $("#capLayer");
  const previous = new Map([...layer.querySelectorAll(".capline")].map(el => [Number(el.dataset.i), el]));
  const look = CAP_STYLES.find(([id]) => id === cap.style)[2];
  cap.list.forEach((c, i) => {
    const visible = (t >= c.start && t < c.end) || (capVideo().paused && i === cap.selected);
    if (!visible) return;
    const el = previous.get(i) || document.createElement("div");
    previous.delete(i);
    el.className = `capline ${look} fx-${c.effect || "none"}${i === cap.selected ? " sel" : ""}${t >= c.start && t < c.end ? "" : " ghost"}`;
    el.dataset.i = i;
    el.style.left = `${c.x}%`;
    el.style.top = `${c.y}%`;
    el.style.fontSize = `${(c.size || capBaseSize()) * capScale()}px`;
    if (c.color) el.style.color = c.color;
    if (c.font) el.style.fontFamily = `'${c.font}'`;
    el.style.animationDelay = `-${Math.max(0, t - c.start)}s`;
    el.style.animationPlayState = "paused";
    el.style.color = c.color || (cap.style === "neon_glow" ? "#FFE14D" : "");
    el.style.fontFamily = c.font ? `'${c.font}'` : "";
    el.textContent = c.effect === "word" ? (captionWords(c).find(w => t >= w.start && t < w.end)?.text || (capVideo().paused ? c.text : "")) : c.text;
    const grip = document.createElement("i");
    grip.className = "grip";
    el.append(grip);
    layer.append(el);
  });
  previous.forEach(el => el.remove());
  const title = $("#capTitle").value.trim();
  $("#capTitlePreview").hidden = !title;
  $("#capTitlePreview").textContent = title;
  // timeline
  const d = capDuration();
  $("#capBars").innerHTML = cap.list.map((c, i) => `<div class="capbar${i === cap.selected ? " sel" : ""}" data-i="${i}" style="left:${c.start / d * 100}%;width:${Math.max(0.5, (c.end - c.start) / d * 100)}%"><i class="edge l"></i><span>${escapeHtml(c.text)}</span><i class="edge r"></i></div>`).join("");
  $("#capHead").style.left = `${Math.min(100, t / d * 100)}%`;
  $("#capTime").textContent = `${fmtTime(t)} / ${fmtTime(d)}`;
  renderInspector();
}

function renderInspector() {
  const c = cap.list[cap.selected];
  $("#capInspect").hidden = !c;
  $("#capNoneSelected").hidden = Boolean(c) || !cap.list.length;
  if (!c) return;
  $("#capWhich").textContent = `Caption ${cap.selected + 1} · ${fmtTime(c.start)}–${fmtTime(c.end)}`;
  if (document.activeElement !== $("#capEditText")) $("#capEditText").value = c.text;
  $$("#capColors .swatch[data-color]").forEach((b) => b.classList.toggle("on", (c.color || (cap.style === "neon_glow" ? "#FFE14D" : "#FFFFFF")).toUpperCase() === b.dataset.color));
  $$("#capFonts .chip").forEach((b) => b.classList.toggle("on", (c.font || "") === b.dataset.font));
  $$("#capEffects .chip").forEach((b) => b.classList.toggle("on", (c.effect || "none") === b.dataset.effect));
  $("#capSize").value = c.size || capBaseSize();
}


// ---- dragging: captions on the video (move / resize), bars on the timeline (move / trim) ----
let capDrag = null;
$("#capLayer").addEventListener("pointerdown", (e) => {
  const el = e.target.closest(".capline");
  if (!el) return;
  e.preventDefault();
  const i = Number(el.dataset.i);
  const c = cap.list[i];
  cap.selected = i;
  capDrag = { kind: e.target.classList.contains("grip") ? "size" : "move", i, x0: e.clientX, y0: e.clientY, cx: c.x, cy: c.y, size: c.size || capBaseSize() };
  $("#capLayer").setPointerCapture(e.pointerId);
  renderInspector();
});
$("#capTimeline").addEventListener("pointerdown", (e) => {
  const bar = e.target.closest(".capbar");
  const rect = $("#capTimeline").getBoundingClientRect();
  if (!bar) {  // seek
    capVideo().currentTime = Math.max(0, (e.clientX - rect.left) / rect.width * capDuration());
    renderCaps();
    return;
  }
  e.preventDefault();
  const i = Number(bar.dataset.i);
  const c = cap.list[i];
  cap.selected = i;
  const kind = e.target.classList.contains("l") ? "start" : e.target.classList.contains("r") ? "end" : "slide";
  capDrag = { kind, i, x0: e.clientX, start: c.start, end: c.end, width: rect.width };
  $("#capTimeline").setPointerCapture(e.pointerId);
  renderCaps();
});
$("#capTimeline").addEventListener("dblclick", (e) => {
  if (e.target.closest(".capbar")) return;
  const rect = $("#capTimeline").getBoundingClientRect();
  const at = Math.max(0, (e.clientX - rect.left) / rect.width * capDuration());
  const base = cap.list[cap.selected] || newCaption();
  cap.list.push({ ...base, text: "New caption", words: undefined, start: at, end: Math.min(capDuration(), at + 2.5) });
  cap.list.sort((a, b) => a.start - b.start);
  cap.timed = true;
  cap.selected = cap.list.findIndex((c) => c.start === at);
  syncText();
  renderCaps();
  $("#capEditText").focus();
  $("#capEditText").select();
});
function dragMove(e) {
  if (!capDrag) return;
  const c = cap.list[capDrag.i];
  if (capDrag.kind === "move") {
    const frame = $("#capFrame").getBoundingClientRect();
    c.x = Math.round(Math.max(-100, Math.min(200, capDrag.cx + (e.clientX - capDrag.x0) / frame.width * 100)) * 10) / 10;
    c.y = Math.round(Math.max(-100, Math.min(200, capDrag.cy + (e.clientY - capDrag.y0) / frame.height * 100)) * 10) / 10;
  } else if (capDrag.kind === "size") {
    const grow = ((e.clientX - capDrag.x0) + (e.clientY - capDrag.y0)) / capScale() / 3;
    c.size = Math.round(Math.max(24, Math.min(2160, capDrag.size + grow)));
  } else {
    const d = capDuration();
    const dt = (e.clientX - capDrag.x0) / capDrag.width * d;
    if (capDrag.kind === "slide") {
      const len = capDrag.end - capDrag.start;
      c.start = Math.max(0, Math.min(d - len, capDrag.start + dt));
      c.end = c.start + len;
    } else if (capDrag.kind === "start") c.start = Math.max(0, Math.min(c.end - 0.3, capDrag.start + dt));
    else c.end = Math.min(d, Math.max(c.start + 0.3, capDrag.end + dt));
    c.words = undefined;
    cap.timed = true;
  }
  renderCaps();
}
function dragEnd() {
  const selected=cap.list[cap.selected];
  if(capDrag?.kind && ["slide","start","end"].includes(capDrag.kind)){
    cap.list.sort((a,b)=>a.start-b.start);
    cap.selected=cap.list.indexOf(selected);
  }
  capDrag=null;
  queueRecoverySave();
  renderCaps();
}
["capLayer", "capTimeline"].forEach((id) => {
  $(`#${id}`).addEventListener("pointermove", dragMove);
  $(`#${id}`).addEventListener("pointerup", dragEnd);
});

// ---- inspector: this caption's own text, colour, font, size, effect ----
const current = () => cap.list[cap.selected];

function captionLuminance(rgb) {
  const v=rgb.map(x=>{
    x=x/255;
    return x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4;
  });
  return .2126*v[0]+.7152*v[1]+.0722*v[2];
}

function suggestCaptionColour(c) {
  const video=capVideo();
  if(!video.videoWidth || video.readyState<2)
    throw new Error("Wait for the video frame to load.");

  const canvas=document.createElement("canvas");
  canvas.width=96;
  canvas.height=96;
  const ctx=canvas.getContext("2d",{willReadFrequently:true});
  ctx.drawImage(video,0,0,96,96);

  const x=Math.max(0,Math.min(95,Math.round(c.x*.96)));
  const y=Math.max(0,Math.min(95,Math.round(c.y*.96)));
  const left=Math.max(0,x-24);
  const top=Math.max(0,y-7);
  const width=Math.min(48,96-left);
  const height=Math.min(14,96-top);

  const pixels=ctx.getImageData(left,top,width,height).data;
  const background=[];
  for(let i=0;i<pixels.length;i+=4)
    background.push(captionLuminance([
      pixels[i],pixels[i+1],pixels[i+2]
    ]));

  const ranked=CAP_COLORS.map(color=>{
    const rgb=color.slice(1).match(/../g).map(x=>parseInt(x,16));
    const lum=captionLuminance(rgb);
    const ratios=background.map(bg=>
      (Math.max(bg,lum)+.05)/(Math.min(bg,lum)+.05)
    ).sort((a,b)=>a-b);
    return {
      color,
      score:ratios[Math.floor(ratios.length*.2)]
    };
  }).sort((a,b)=>b.score-a.score);

  return ranked[0];
}

$("#capSuggestColor").addEventListener("click",()=>{
  const c=current();
  if(!c)return;
  try{
    const result=suggestCaptionColour(c);
    c.color=result.color;
    queueRecoverySave();
    renderCaps();
    toast(result.score>=4.5
      ?"Contrasting colour applied."
      :"Best available colour applied. Check readability.");
  }catch(error){
    toast("Colour suggestion unavailable: "+error.message,true);
  }
});
$("#capEditText").addEventListener("input", (e) => { const c = current(); if (!c) return; c.text = e.target.value; c.words = undefined; syncText(); renderCaps(); });
$("#capColors").addEventListener("click", (e) => { const b = e.target.closest("[data-color]"); if (b && current()) { current().color = b.dataset.color; renderCaps(); } });
$("#capColors").addEventListener("input", (e) => { if (e.target.id === "capCustomColor" && current()) { current().color = e.target.value.toUpperCase(); renderCaps(); } });
$("#capFonts").addEventListener("click", (e) => { const b = e.target.closest("[data-font]"); if (b && current()) { current().font = b.dataset.font; renderCaps(); } });
$("#capEffects").addEventListener("click", (e) => { const b = e.target.closest("[data-effect]"); if (b && current()) { current().effect = b.dataset.effect; renderCaps(); replayEffect(); } });
$("#capSize").addEventListener("input", (e) => { if (current()) { current().size = Number(e.target.value); renderCaps(); } });
$("#capDelete").addEventListener("click", () => { if (!current()) return; cap.list.splice(cap.selected, 1); cap.selected = -1; syncText(); renderCaps(); });
$("#capApplyAll").addEventListener("click", () => {
  const c = current();
  if (!c) return;
  cap.list.forEach((other) => Object.assign(other, { x: c.x, y: c.y, size: c.size, color: c.color, font: c.font, effect: c.effect }));
  renderCaps();
  toast("Every caption now has this look.");
});
function replayEffect() { const el = $("#capLayer .capline.sel"); if (el) { el.style.animation = "none"; void el.offsetWidth; el.style.animation = ""; } }

$("#capStyles").addEventListener("click", (event) => {
  const chip = event.target.closest("[data-style]");
  if (!chip) return;
  cap.style = chip.dataset.style;
  $$("#capStyles .chip").forEach((c) => c.classList.toggle("on", c === chip));
  renderCaps();
});

// ---- player ----
function capLoop() { renderCaps(); cap.raf = capVideo().paused ? 0 : requestAnimationFrame(capLoop); }
$("#capPlay").addEventListener("click", () => { if (capVideo().paused) capVideo().play().catch(() => toast("This browser cannot play the preview.", true)); else capVideo().pause(); });
capVideo().addEventListener("play", () => { $("#capPlay").textContent = "Pause"; cancelAnimationFrame(cap.raf); capLoop(); });
capVideo().addEventListener("pause", () => { $("#capPlay").textContent = "Play"; renderCaps(); });
capVideo().addEventListener("seeked", renderCaps);
capVideo().addEventListener("loadedmetadata", () => { if (!cap.timed && cap.list.length) spreadCaptions(textLines()); renderCaps(); });
$("#capFrame").addEventListener("click", (e) => { if (!e.target.closest(".capline") && !capDrag) { cap.selected = -1; renderCaps(); } });
new ResizeObserver(() => { if (!$("#captions").hidden) renderCaps(); }).observe($("#capFrame"));

// Do not mistake Whisper's music-only markers for recognised lyrics.
function isLyricCue(cue) {
  const text = (cue.lines || []).join(" ").trim();
  const bare = text.replace(/[♪♫♬♩🎵🎶\s.,!?:;()[\]{}—_-]/gu, "");
  return /[\p{L}\p{N}]/u.test(bare) && !/^(music|instrumental|música|musica|musique|applause|silence)$/iu.test(bare);
}
function usableLyricCues(cues, duration) {
  const usable=(Array.isArray(cues)?cues:[]).filter(c=>isLyricCue(c) &&
    Number.isFinite(c.start) && Number.isFinite(c.end) && c.start>=0 && c.end>c.start && c.end<=duration+.25);
  const words=usable.flatMap(c=>(c.lines||[]).join(" ").trim().split(/\s+/u)).filter(Boolean);
  if(words.length<6 || new Set(words.map(w=>w.toLowerCase())).size<3)return [];
  const span=usable.length?Math.max(...usable.map(c=>c.end))-Math.min(...usable.map(c=>c.start)):0;
  return span>=Math.min(3,duration*.2)?usable:[];
}
function lyricReadProgress(value) {
  const percent = Math.max(0, Math.min(100, Math.round(Number(value) || 0)));
  return percent > 0 ? `Listening to your song… ${percent}%` : "Listening to your song…";
}
$("#capRead").addEventListener("click", async () => {
  const button = $("#capRead");
  button.disabled = true;
  const statusText = $("#capReadStatus");
  try {
    let cues = [];
    const readiness=await api("/captions/auto-read/status");
    const models=(readiness.available_models || ["small", "medium"]).filter(m=>["small","medium"].includes(m));
    if (!models.length) throw new Error("Whisper has no installed model in LAB-JM");
    for (const model of models) {
      statusText.textContent = "Listening to your song…";
      await api("/captions/auto-read", { model });
      for (;;) {
        await new Promise(r => setTimeout(r, 1500));
        const job = await api("/captions/auto-read/status");
        if (job.status === "failed") throw new Error(job.error || "Could not read the lyrics");
        statusText.textContent = lyricReadProgress(job.progress);
        if (job.status === "done") {
          cues = usableLyricCues(job.result?.cues, capDuration());
          break;
        }

      }
      if (cues.length) break;
    }
    if (!cues.length) {
      statusText.textContent = "Whisper could not make out the sung words. Your captions are unchanged. Paste the lyrics and use Spread captions instead.";
      return;
    }
    const base = cap.list[0] || newCaption();
    cap.list = cues.map(c => ({ ...base, text: (c.lines || []).join(" "), start: c.start, end: c.end,
      words: (c.words || []).map(w => ({ ...w, start: w.start ?? w.start_sec, end: w.end ?? w.end_sec }))
        .filter(w => Number.isFinite(w.start) && Number.isFinite(w.end) && w.end>w.start && w.start>=c.start && w.end<=c.end) }));
    cap.timed = true;
    cap.selected = -1;
    syncText();
    renderCaps();
    statusText.textContent = `${cues.length} captions read. Check the words before adding them.`;
  } catch (error) {
    statusText.textContent = `Could not read the lyrics: ${error.message}. Your captions are unchanged.`;
  } finally { button.disabled = false; }
});

function splitCaption(text) {
  const words = text.split(/\s+/).filter(Boolean);
  if (text.length <= 32 || words.length < 2) return [text];
  let best = 1;
  for (let i = 1; i < words.length; i += 1) {
    const diff = (k) => Math.abs(words.slice(0, k).join(" ").length - words.slice(k).join(" ").length);
    if (diff(i) < diff(best)) best = i;
  }
  return [words.slice(0, best).join(" "), words.slice(best).join(" ")];
}

function captionOverride(c) {
  const effect = (CAP_EFFECTS.find(([id]) => id === (c.effect || "none")) || CAP_EFFECTS[0])[2];
  return {
    horizontal: c.x, vertical: c.y, ...effect,
    ...(cap.style === "neon_glow" ? { color: c.color || "#FFE14D", glow_color: "#FFE14D" } : (c.color ? { color: c.color } : {})),
    ...(c.size ? { size: c.size } : {}), ...(c.font ? { font: c.font } : {}),
  };
}

$("#capSkip").addEventListener("click", async () => { capVideo().pause(); state.captioned = true; showResult(await status()); });
$("#capApply").addEventListener("click", async () => {
  capVideo().pause();
  const title = $("#capTitle").value.trim();
  const cues = cap.list.filter((c) => c.text.trim() && c.end > c.start).flatMap(captionCues);
  state.captioned = true;
  if (!cues.length && !title) return showResult(await status());
  try {
    const generation=beginWork();
    setProgress(0, "Adding your captions…", "");show("making");
    await workRequest(generation,"/wizard/compose", {
      cues, style: cap.style, lang: "und", texts: [], images: [], videos: [], letterbox: { enabled: false },
      header: { title_enabled: Boolean(title), title, logo_source: "none" },
    });
    setProgress(0, "Adding your captions…", "");
    show("making");
    startPolling();
  } catch (error) { fail(error); }
});

// ---------- Show: one video, four rhythms, a short scene review ----------
const showEdit = { pace: "normal", scenes: [], proposals: [], selected: 0, previewTimer: null, previewToken: 0, blob: null };
async function openShowSetup() {
  stopPolling();
  state.platform = "show";
  show("showSetup");
  await loadShowExamples();
  if (!state.projectId) {
    const current = await api("/wizard/status");
    if (current.project_path) {
      const saved = await api("/project");
      const wizard = saved.settings?.wizard || {};
      let resumeStatus=current.status;
      if(wizard.platform==='show' && !['running','waiting_show_review','done','completed'].includes(resumeStatus)){
        try{const savedScenes=await api('/show/scenes');if(savedScenes.scenes?.length)resumeStatus='waiting_show_review';}catch{}
      }
      if (wizard.platform === "show" && ['running','waiting_show_review','done','completed'].includes(resumeStatus)) {
        state.projectId = current.project_path;
        state.files = (saved.inputs?.videos || []).map(f => ({ id: crypto.randomUUID(), name: f.path.split("/").pop(), kind: "video", path: f.path, showSource: true }));
        $("#videoName").value = saved.name || todayName();
        showEdit.pace = ({choe:"fast",calm:"normal"})[wizard.show?.style] || wizard.show?.style || "normal";
        await restoreShowModeSources(showEdit.pace);
        if (videos()[0]) $("#showInputVideo").src = `/api/v1/show/source?path=${encodeURIComponent(videos()[0].path)}`;
        showEdit.resume={projectId:current.project_path,style:showEdit.pace,source:videos()[0]?.path,status:resumeStatus};
      }
    }
  }
  if (!videos().length || !state.files.some(f => f.showSource)) {
    state.files = [];
    $("#showInputVideo").src = "/montara/show/sample";
    await loadSamples();
    state.files.forEach(f => { f.showSource = true; });
  }
  if(showExampleList.some(item=>item.id===showEdit.pace)){$("#showExampleChoice").value=showEdit.pace;renderShowExample();}
  $$("[data-show-pace]").forEach(b=>{const on=b.dataset.showPace===showEdit.pace;b.classList.toggle("on",on);b.setAttribute("aria-pressed",String(on));});
  renderShowInput();
}
function renderShowInput() {
  const file = videos()[0];
  const busy = state.uploads > 0;
  const error = state.files.find(f => f.kind === "error");
  $("#showInputStatus").textContent = busy ? `Uploading… ${Math.round((state.files[0]?.progress || 0) * 100)}%` : error ? error.error : file ? (file.sample ? `Example · ${file.name}${file.exampleDuration ? " · "+file.exampleDuration+"s" : ""}` : file.name) : "Choose your talking video.";
  $("#showMake").disabled = busy || !file;
  $("#showChooseType").disabled=busy || !file;
  if(typeof renderShowModeInputs==='function')renderShowModeInputs();
  if(typeof renderShowMaterialBoxes==='function')renderShowMaterialBoxes();
  $("#showChosenVideo").textContent=file?.name || "Choose a video first.";
}
async function chooseShowVideo(files) {
  if(rejectRaw360(files)||state.uploads||!files.length)return;
  try{
    const wasKit=state.files.some(f=>f.sample);
    if(wasKit){state.files=[];resetShowSources();state.sampleVariant='';}
    showEdit.resume=null;
    const items=await uploadShowSupport(files);
    for(const item of items){
      const audio=/\.(wav|mp3|m4a|flac|ogg|aac)$/i.test(item.name);
      const image=/\.(png|jpe?g|webp|gif)$/i.test(item.name);
      if(audio){if(showEdit.pace==='podcast')showSources.podcast.people.push({name:item.name.replace(/\.[^.]+$/,''),mic:item.path});else showSources.story.narration=item;}
      else {
        if(!image)state.files.push({...item,id:crypto.randomUUID(),kind:'video',showSource:true});
        if(showEdit.pace==='storytelling')showSources.story.clips.push(item);
      }
    }
    if(videos()[0])$('#showInputVideo').src=showInputURL(videos()[0].path);
    renderShowInput();
  }catch(error){toast(error.message,true);}
}

$("#showInputFile").addEventListener("change", event => {
  chooseShowVideo([...event.target.files]);
  event.target.value = "";
});
["dragenter", "dragover"].forEach(name => $("#showDrop").addEventListener(name, event => {
  event.preventDefault(); $("#showDrop").classList.add("over");
}));
["dragleave", "drop"].forEach(name => $("#showDrop").addEventListener(name, event => {
  event.preventDefault(); $("#showDrop").classList.remove("over");
  if (name === "drop") chooseShowVideo([...event.dataTransfer.files]);
}));
$$("[data-show-pace]").forEach(button => button.addEventListener("click", async () => {
  showEdit.pace = button.dataset.showPace;
  $$("[data-show-pace]").forEach(b => { b.classList.toggle("on", b === button); b.setAttribute("aria-pressed", String(b === button)); });
  $("#showExampleChoice").value=showEdit.pace;renderShowExample();
  $("#showPaceHint").textContent=showEdit.pace==='podcast'?"One microphone per person. Cameras follow the speakers; every shot stays editable.":showEdit.pace==='storytelling'?"Narration and matching pictures, with a saved, editable montage plan.":"The original voice stays with your video.";
  if(state.files.length&&state.files.every(f=>f.sample)&&state.sampleVariant!==showEdit.pace){state.files=[];state.projectId=null;await loadSamples(showEdit.pace);renderShowInput();}else renderShowModeInputs();
}));
$("#showMake").addEventListener("click", () => {
  if(['waiting_show_review','running','done','completed'].includes(showEdit.resume?.status) && state.projectId===showEdit.resume.projectId && videos()[0]?.path===showEdit.resume.source && showEdit.pace===showEdit.resume.style){if(showEdit.resume.status==='running'){show('making');startPolling();}else openShowReview().catch(fail);return;}
  $("#showMake").disabled = true;
  $("#showInputVideo").pause();
  $("#videoName").value = videos()[0]?.name.replace(/\.[^.]+$/, "") || todayName();
  state.branding = "montara";
  registerProject().catch(fail).finally(renderShowInput);
});
async function makeShow() {
  const generation=beginWork();
  await prepareShowSources();
  checkWork(generation);
  setProgress(0, "Listening to your video…", "Finding the natural cuts and preparing your preview.");
  show("making");
  await workRequest(generation,"/wizard/start", { project_id: state.projectId, name: $("#videoName").value, platform: "show", videos: videos().map(f => f.path), show_main: videos()[0].path,
    show_style: showEdit.pace, show_review: true, captions_english:false, show_captions:true, show_idea_mode: "automatic", show_gags: ["podcast","storytelling"].includes(showEdit.pace) ? "off" : "keywords", show_auto_research: !["podcast","storytelling"].includes(showEdit.pace) });
  startPolling();
}
async function showPatch(path, body) {
  const response = await fetch(`/api/v1${path}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...body, project_id: state.projectId }) });
  const data = await response.json();
  if (!response.ok) {
    // Preserve the Engine's real 409: stale revision and busy render are
    // conflicts, not a generic Cloudflare failure. Never replay PATCH.
    const detail = data?.error;
    const failure = new Error(
      (typeof detail === 'string' ? detail : detail?.message) ||
      "Could not save your change."
    );
    failure.status = response.status;
    failure.code = (typeof detail === 'object' && detail?.code) || data?.code || '';
    throw failure;
  }
  document.dispatchEvent(new Event('montara:edit-saved'));
  return data;
}
async function openShowReview() {
  const generation=work.generation;
  showEdit.direction = await api("/montara/show/direction", {});
  const data = await api("/show/scenes");
  const fast=await api("/montara/show/editor");showEdit.timelineCache=fast.timeline;showEdit.narratorCache=fast.narrator;
  showEdit.scenes = data.scenes || [];
  showEdit.proposals = data.proposals || [];
  showEdit.source = data.source;
  showEdit.sourceUrl = data.source_url;
  $('[data-show-step="showReview"]').disabled=false;
  if(!videos().length && data.source_url){
    const path=new URL(data.source_url,location.origin).searchParams.get('path');
    if(path)state.files=[{id:crypto.randomUUID(),name:path.split('/').pop(),kind:'video',path,showSource:true}];
  }
  showEdit.resources = data.resources || [];
  await loadShowModeReview(data);
  if(generation!==work.generation)throw new WorkCancelled();
  if (!showEdit.scenes.length) throw new Error("No scenes were found in this video.");
  // Ready automatic effects are kept; no drawing or provider sign-in is triggered here.
  for (const scene of showEdit.scenes) if (scene.decision === "pending") {
    await api(`/show/scenes/${encodeURIComponent(scene.id)}/decision`, { decision: "modified" });
    scene.decision = "modified";
  }
  if(generation!==work.generation)throw new WorkCancelled();
  showEdit.selected = 0;
  show("showReview");
  requestAnimationFrame(()=>document.querySelector(".show-picture-console").scrollIntoView({block:"start"}));
  renderShowScene();
  drawShowCaptions();renderShowProgramTimeline();
}
function renderShowScene() {
  const resumeOffset=showEdit.seekAfterEdit || 0;delete showEdit.seekAfterEdit;
  clearTimeout(showEdit.previewTimer);
  const token = ++showEdit.previewToken;
  const scene = showEdit.scenes[showEdit.selected];
  $("#showSceneTabs").innerHTML = showEdit.scenes.map((s, i) => `<button class="chip${i === showEdit.selected ? " on" : ""}" data-scene-index="${i}">Part ${i + 1}</button>`).join("");
  $("#showSceneTime").textContent = `Part ${showEdit.selected + 1} · ${fmtTime(scene.start)}–${fmtTime(scene.end)}`;
  $("#showSceneText").textContent = scene.text || "";
  $("#showSelectionEffect").hidden = true;
  $("#showSelectionEffect").dataset.text = "";
  const sceneLength = Math.max(0, scene.end - scene.start);
  $("#showEffectAt").value = "0";
  $("#showEffectAt").max = String(Math.max(0, sceneLength - 0.1));
  $("#showEffectDuration").value = String(Math.min(2, sceneLength));
  $("#showEffectDuration").max = String(sceneLength);
  $("#showEffectStatus").textContent = "";
  $("#showSceneVideo").pause();
  $("#showSceneVideo").hidden = true;

  renderShowEffectRows(scene);
  document.dispatchEvent(new CustomEvent("montara:show-scene"));
  $("#showPreviewPart").disabled = false;
  showPlayback(scene,false,resumeOffset);
  if(!showEdit.skipAutoPreviewOnce && scene.preview?.status!=='ready')scheduleShowAutoPreview();
  showEdit.skipAutoPreviewOnce=false;
}
async function pollShowScene(id, token) {
  if (token !== showEdit.previewToken || $("#showReview").hidden) return;
  try {
    const data = await api("/show/scenes");
    const scene = (data.scenes || []).find(s => s.id === id);
    if (!scene) throw new Error("This part is no longer available.");
    if (token !== showEdit.previewToken) return;
    if (scene.preview?.status === "ready") {
      const storedScene = showEdit.scenes.find(s => s.id === id);
      if (storedScene) storedScene.preview = scene.preview;
      $("#showPreviewPart").disabled = false;
      showPlayback(storedScene || scene);
      return;
    }
    if (scene.preview?.status === "failed") throw new Error(scene.preview.error || "Could not prepare this preview.");
    $("#showPreviewStatus").textContent = "Preparing this part…";
    showEdit.previewTimer = setTimeout(() => pollShowScene(id, token), 1200);
  } catch (error) { if (token === showEdit.previewToken) { $("#showPreviewStatus").textContent = error.message; $("#showPreviewPart").disabled = false; } }
}
$("#showSceneTabs").addEventListener("click", event => { const button = event.target.closest("[data-scene-index]"); if (button) { showEdit.selected = Number(button.dataset.sceneIndex); renderShowScene(); } });
$("#showSceneEffects").addEventListener("change", async event => {
  const id = event.target.dataset.showEffect || event.target.dataset.showText;
  if (!id) return;
  const item = showEdit.proposals.find(p => p.id === id);
  if (!item) return;
  try {
    const changes = event.target.dataset.showEffect ? { status: event.target.checked ? "approved" : "discarded" } : { text: event.target.value };
    await showPatch(`/show/review/${encodeURIComponent(id)}`, changes);
    if (changes.status) item.status = changes.status;
    else { item.params ||= {}; item.params.text = changes.text; }
    renderShowScene();
  } catch (error) { toast(error.message, true); renderShowScene(); }
});
document.addEventListener("selectionchange", () => {
  if ($("#showReview").hidden) return;
  const selection = window.getSelection();
  const transcript = $("#showSceneText");
  const text = selection && transcript.contains(selection.anchorNode) && transcript.contains(selection.focusNode) ? selection.toString().trim() : "";
  const button = $("#showSelectionEffect");
  // Keep the choice while the button takes focus; a new selection replaces it.
  if (text) { button.dataset.text = text; button.hidden = false; }
});
$("#showSelectionEffect").addEventListener("click", () => {
  const text = $("#showSelectionEffect").dataset.text || "";
  if (!text) return;
  $("#showEffectKind").value = "word";
  $("#showEffectTextLabel").hidden = false;
  $("#showEffectText").value = text.slice(0, 40);
  $("#showEffectStatus").textContent = text.length > 40 ? "Shortened to 40 characters. Choose the moment and duration below." : "Choose the moment and duration for these words.";
  openShowEffectTools("word", false);
  $("#showEffectText").focus({preventScroll: true});
});
$("#showEffectKind").addEventListener("change", () => {
  $("#showEffectTextLabel").hidden = $("#showEffectKind").value !== "word";
});
$("#showAddEffect").addEventListener("submit", async event => {
  event.preventDefault();
  const scene = showEdit.scenes[showEdit.selected];
  const offset = Number($("#showEffectAt").value);
  const duration = Number($("#showEffectDuration").value);
  const kind = $("#showEffectKind").value;
  const text = $("#showEffectText").value.trim();
  if (!scene || !Number.isFinite(offset) || !Number.isFinite(duration) || offset < 0 || duration < 0.1 || offset + duration > scene.end - scene.start + 0.001) {
    $("#showEffectStatus").textContent = "Keep the effect inside this part."; return;
  }
  if (kind === "word" && !text) { $("#showEffectStatus").textContent = "Write the words for your effect."; return; }
  const button = event.currentTarget.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const item = await api("/show/review/add", {kind, text, at: scene.start + offset, duration, warp: "wave"});
    await showPatch(`/show/review/${encodeURIComponent(item.id)}`, {status: "approved"});
    showPushUndo({type:'proposal',id:item.id,sceneId:scene.id,changes:{status:'discarded'}});
    await refreshShowEditor(scene.id);
    $("#showEffectDialog").close();
  } catch (error) { $("#showEffectStatus").textContent = error.message; }
  finally { button.disabled = false; }
});
$("#showCleanScene").addEventListener("click", async () => {
  const scene=showEdit.scenes[showEdit.selected];
  try{await clearShowSceneEffects(scene);}catch(error){toast(error.message,true);}
});
$("#showStartOver").addEventListener("click",()=>{clearTimeout(showEdit.previewTimer);++showEdit.previewToken;$("#showSceneVideo").pause();show('showStyle');renderShowInput();});
$("#showExport").addEventListener("click", async () => {
  const button = $("#showExport");button.disabled = true;
  try {
    const generation=beginWork();
    clearTimeout(showEdit.previewTimer);++showEdit.previewToken;$("#showSceneVideo").pause();
    await prepareShowProgramPreview();
    checkWork(generation);
    setProgress(0, "Finishing your video…", "Keeping the edits you chose.");show("making");
    await workRequest(generation,"/show/review/render", {});
    setProgress(0, "Finishing your video…", "Keeping the edits you chose.");show("making");startPolling();
  } catch (error) { if(!(error instanceof WorkCancelled))toast(error.message, true); } finally { button.disabled = false; }
});

async function finishOriginalVideo(s) {
  if(state.nativeExport)return;
  const generation=beginWork();
  const job={cancelled:false,id:null};state.nativeExport=job;stopPolling();show('making');setProgress(0,'Preparing original-quality video…','');
  try {
    if(state.platform==='youtube'){
      const pending=updateCameraTiming(videos(),await api('/artifacts/sync'));
      if(pending.length){state.nativeExport=null;showCameraTiming(pending);return;}
    }
    let recipe=await api('/edit/native-recipe?project_id='+encodeURIComponent(state.projectId));
    if(job.cancelled)return;
    const usedKeys=new Set(recipe.segments.map(shot=>shot.source));
    if (!recipe.sources.some(source=>usedKeys.has(source.key) && (source.preview || /\.small\.mp4$/i.test(source.path) || state.files.some(f=>f.path===source.path && f.small)))) {
      state.nativeExport=null;
      if (s.serverRendered) return showResult({...s,result:{...s.result,originalQuality:true}});
      setProgress(0,'Rendering your video…','');
      await workRequest(generation,'/wizard/review/render',{});
      startPolling();return;
    }
    const companion = await montaraCompanion.detect({userInitiated:true});
    if(job.cancelled)return;
    if (!companion || companion.local_video?.engine !== recipe.engine) {
      const error = new Error(!companion
        ? 'Montara could not reach Companion. Open it and allow local network access if your browser asks.'
        : !companion.local_video
          ? 'Companion is running, but its original-quality video renderer is unavailable.'
          : 'This edit requires a different version of the Companion video renderer.');
      error.companion = {needsUpdate: Boolean(companion), retry: () => finishOriginalVideo(s)};
      throw error;
    }
    renderShotBars({tasks:recipe.segments.map((_,i)=>({id:`segment-${i+1}`,label:`Shot ${i+1}/${recipe.segments.length}`,percent:0}))});
    await ensureLocalFolder();
    if(job.cancelled)return;
    if(!state.localProject)throw new Error('Choose a project folder to save the original-quality video.');
    // The browser may have remembered a Companion project ID from a process
    // that was replaced during an update. Never discard the saved edit:
    // reselect its local destination only when Companion confirms that ID
    // is unknown, then retry the one failed asset exactly once.
    const saveNativeAsset = async (name, blob) => {
      if (!blob?.size) throw new Error('The video asset "' + name + '" is empty. Check the master and retry.');
      try {
        return await montaraCompanion.saveInProject(state.localProject.id, name, blob);
      } catch (error) {
        if (error.status !== 404 || error.companionError !== 'unknown project' || job.cancelled) throw error;
        setProgress(0,'Reconnect local project…','Companion was restarted and lost the saved project folder. Choose where to save your video.');
        const selected = await montaraCompanion.projectFolder(
          $('#videoName').value.trim() || todayName(), state.files.filter(f => f.original).map(f => f.original));
        if (!selected) throw new Error('Companion lost the saved project folder. Choose a local folder to continue without losing your edits.');
        state.localProject = selected;
        rememberLocalFolder();
        rememberOpenEdit('making');
        if (job.cancelled) return;
        return montaraCompanion.saveInProject(selected.id, name, blob);
      }
    };
    const savedOriginals = await footageMemory.list(state.platform).catch(()=>[]);
    const candidates = [...state.files, ...savedOriginals];
    const identities = new Map();
    const unavailable = [];
    // Verify up to two independent camera originals concurrently. This only
    // runs identity/HEAD checks: never fetch full source bodies in parallel.
    const checksStarted = performance.now();
    const lookupByIdentity = new Map();
    let checkedSources = 0;
    const verifySources = async (source) => {
      if (job.cancelled) return;
      const original = NativeExport.originalFor(source, candidates);
      identities.set(source.key, original);
      let missing = false;
      if (original) {
        const identity = JSON.stringify([original.name, original.size, original.fingerprint]);
        if (!lookupByIdentity.has(identity)) lookupByIdentity.set(identity, montaraCompanion.locateOriginal(original));
        missing = !(await lookupByIdentity.get(identity));
      } else if (source.preview || /\.small\.mp4$/i.test(source.path) || state.files.some(f=>f.path===source.path && f.small)) {
        missing = true;
      } else {
        const checked = await fetch('/api/v1/edit/native-source/'+source.key+'?'+new URLSearchParams({revision:recipe.revision,project_id:state.projectId}), {method:'HEAD'});
        missing = [400,404,410].includes(checked.status);
        if (!missing && !checked.ok) throw new Error('Could not check this edit’s originals. Reopen the edit and retry.');
      }
      if (missing) unavailable.push(source.key);
      checkedSources += 1;
      if (!job.cancelled) setProgress(0,'Finding original camera files…',`Checked ${checkedSources} of ${recipe.sources.length} sources`);
    };
    for (let index=0;index<recipe.sources.length;index+=2) {
      await Promise.all(recipe.sources.slice(index,index+2).map(verifySources));
      if (job.cancelled) return;
    }
    console.info('[Montara native timing]', {phase:'check originals', seconds:(performance.now()-checksStarted)/1000, sources:checkedSources, local_checks:lookupByIdentity.size, unavailable:unavailable.length});
    const planned = NativeExport.plan(recipe, unavailable);
    if (planned.blocked) throw new Error(NativeExport.warnings(planned.diagnostics.filter(d=>d.status==='required')).join('\n'));
    recipe = planned.recipe;
    job.diagnostics = planned.diagnostics;
    if (planned.diagnostics.length) toast(NativeExport.warnings(planned.diagnostics).join(' '), true);
    const sources=[];
    let connectedSources=0, transferredBytes=0, fallbackSources=0;
    const transferStarted=performance.now();
    for(const source of recipe.sources){
      if(job.cancelled)return;
      setProgress(0,'Connecting original camera files…',`Source ${connectedSources+1} of ${recipe.sources.length} · ${identities.get(source.key)?'Checking local original':'Preparing server fallback'}`);
      const original = identities.get(source.key);
      const file=state.files.find(f=>f.path===source.path);
      if(original)sources.push({source:source.key,original});
      else {
        if(file?.small || /\.small\.mp4$/i.test(source.path)){
          const filename=source.path.split('/').pop();
          throw new Error('Montara cannot identify the local original for '+filename+'. Reconnect that exact camera file in Footage. If it was imported already, check that it has the same filename and contents as the original used for this edit.');
        }
        const response=await fetch('/api/v1/edit/native-source/'+source.key+'?'+new URLSearchParams({revision:recipe.revision,project_id:state.projectId}));
        if(!response.ok)throw new Error('The original camera video is unavailable.');
        const name='montara-render-source-'+crypto.randomUUID().replaceAll('-','')+'.mp4';
        const blob=await response.blob();
        if(job.cancelled)return;
        await saveNativeAsset(name,blob);sources.push({source:source.key,asset:name});
        transferredBytes+=blob.size;fallbackSources++;
      }
      connectedSources++;
      if(job.cancelled)return;
    }
    setProgress(1,'Preparing your master…','Copying the audio master to Companion');
    const response=await fetch('/api/v1/edit/native-master?'+new URLSearchParams({revision:recipe.revision,project_id:state.projectId}));
    if(!response.ok)throw new Error('The master is not available for this edit.');
    const master='montara-render-audio-'+crypto.randomUUID().replaceAll('-','')+'.audio';
    const masterBlob=await response.blob();
    if(job.cancelled)return;
    await saveNativeAsset(master,masterBlob);
    console.info('[Montara native timing]', {phase:'connect export assets', seconds:(performance.now()-transferStarted)/1000, fallback_sources:fallbackSources, fallback_bytes:transferredBytes, master_bytes:masterBlob.size});
    if(job.cancelled)return;
    let logo=null;
    if(state.branding==='mine'){
      const image=await fetch('/montara/logo');if(!image.ok)throw new Error('Your logo is unavailable. Choose it again.');
      logo='montara-render-logo-'+crypto.randomUUID().replaceAll('-','')+'.png';
      await saveNativeAsset(logo,await image.blob());
      if(job.cancelled)return;
    }
    job.startRequest=montaraCompanion.startVideo({project:state.localProject.id,recipe,master,originals:sources,logo,branding:state.branding||'none',name:projectDownloadName().slice(0,-4)});
    job.id=await job.startRequest;
    rememberOpenEdit('making');
    await watchNativeVideo(job,s);
  } catch(error){if(!job.cancelled){state.nativeExport=null;fail(error);}}
}
async function watchNativeVideo(job,s={}) {
    for(;;){
      if(job.cancelled){await montaraCompanion.cancelVideo(job.id);return;}
      const status=await montaraCompanion.videoStatus(job.id);
      if (!job.diagnostics && status.diagnostics) job.diagnostics=status.diagnostics;
      if(job.cancelled)return;
      if(status.status==='failed')throw new Error(status.error || 'The original-quality export failed.');
      if(status.status==='cancelled')return;
      renderShotBars(status);
      const phase = status.message?.trim() || (status.status === 'queued' ? 'Waiting to start the local render…' : 'Preparing original-quality video…');
      const elapsed = Number.isFinite(status.elapsed_sec) ? `Elapsed ${Math.floor(status.elapsed_sec / 60)}m ${Math.floor(status.elapsed_sec % 60)}s` : '';
      const activeShots = (status.tasks || []).filter(task => /^segment-/.test(task.id || '') && Number(task.percent || 0) > 0);
      const shotDetail = activeShots.length ? `${activeShots.filter(task => Number(task.percent || 0) >= 100).length} of ${activeShots.length} started shots finished` : 'Shot rendering has not started yet';
      setProgress(Math.min(99,Math.round((status.progress||0)*100)),phase,[elapsed,shotDetail].filter(Boolean).join(' · '));
      if(status.status==='ready')break;
      await new Promise(resolve=>setTimeout(resolve,700));
    }
    if(job.cancelled)return;
    renderShotBars({status:'done'});
    state.nativeExport=null;state.lastNativeJob=job.id;
    showResult({...s,result:{...s.result,native:true,export_diagnostics:job.diagnostics,url:montaraCompanion.videoUrl(job.id)}});
    $('#download').href=montaraCompanion.videoUrl(job.id,true);
}

// ---------- result ----------
function projectDownloadName(audio=false) {
  // Dots belong to the project name (e.g. Montara.Notetaker). Only an
  // actual media extension is removed, never an arbitrary suffix or a job id.
  const name=($('#videoName').value.trim()||todayName()).replace(/\.(mp4|mov|mkv|webm|mp3|wav)$/i,'').replace(/[\/\\\x00-\x1f\x7f]/g,'-').trim();
  return (name||'Montara')+(audio?'.mp3':'.mp4');
}
// Destination belongs to the saved project on this device, not to the current tab.
function readLocalFolder(project) {
  try { const f=JSON.parse(localStorage.getItem('montara-folder:'+project));return /^[a-f0-9]{16}$/.test(f?.id||'') ? f : null; } catch {return null;}
}
function rememberLocalFolder(){
  if(state.projectId && state.localProject)try {localStorage.setItem('montara-folder:'+state.projectId,JSON.stringify(state.localProject));}catch{}
}
async function ensureLocalFolder({reselect=false}={}){
  if(!reselect)state.localProject ||= readLocalFolder(state.projectId);
  if(!reselect && state.localProject)return state.localProject;
  if(!montaraCompanion.info)await montaraCompanion.detect({userInitiated:true});
  if(!montaraCompanion.info)return null;
  const folder=await montaraCompanion.projectFolder($('#videoName').value.trim()||todayName(),state.files.filter(f=>f.original).map(f=>f.original));
  if(!folder)throw new Error('Choose the project folder before saving your video.');
  state.localProject=folder;rememberLocalFolder();return folder;
}
async function saveFinishedRender(s,{restored=false}={}){
  const result=s.result||{}, project=state.projectId;
  if(result.native || result.audio || !project)return;
  // Start a fresh receipt for every explicit render; reopening the same finished
  // output must not create another local file.
  const key=String(result.path||result.filename||result.url||'');
  const receiptKey='montara-render-receipt:'+project;
  if(state.resultSave?.key===key && (state.resultSave.pending||state.resultSave.saved))return;
  if(restored && key)try{
    if(JSON.parse(localStorage.getItem(receiptKey))?.key===key)return;
  }catch{}
  const task={key,pending:true,saved:false};state.resultSave=task;
  const current=()=>state.projectId===project && state.resultSave===task;
  try {
    let folder=await ensureLocalFolder();
    if(!folder || !current())return;
    const url=result.url||result.media_url||'/api/v1/wizard/result';
    const blob=window.montaraReadRender && new URL(url,location.href).pathname==='/api/v1/wizard/result'
      ? await window.montaraReadRender(url,current) : await (async()=>{
        const r=await fetch(url);if(!r.ok || !/^video\//i.test(r.headers.get('Content-Type')||''))throw new Error('Could not read the finished video.');
        return r.blob();
      })();
    if(!blob.size || !current())return;
    const name=projectDownloadName();
    let saved;
    try{saved=await montaraCompanion.saveInProject(folder.id,name,blob,{versioned:true});}
    catch(error){
      if(!current() || error.status!==404 || error.companionError!=='unknown project')throw error;
      folder=await ensureLocalFolder({reselect:true});
      if(!folder||!current())return;
      saved=await montaraCompanion.saveInProject(folder.id,name,blob,{versioned:true});
    }
    task.saved=true;
    if(key)try{localStorage.setItem(receiptKey,JSON.stringify({key,saved}));}catch{}
    if(current()){state.savedLocally=true;toast('Saved on your computer: '+saved);}
  }catch(error){if(current())toast('Video ready, local save not completed: '+error.message,true);}
  finally{task.pending=false;}
}
function showResult(s, {restored=false}={}) {
  const result = s.result || {};
  if(!globalThis.MONTARA_PILOT_FREE && !restored && state.platform==='youtube' && !result.audio && !result.native && !result.originalQuality && videos().some(f=>f.small && !state.syncExcluded.has(f.path)))return finishOriginalVideo({...s,serverRendered:true});
  if(result.native){state.savedLocally=true;$('#resultVideo').crossOrigin='anonymous';}
  else $('#resultVideo').removeAttribute('crossorigin');
  footageMemory.clear(state.platform);  // the video is made; next visit starts clean
  if(!result.native && !result.audio && !globalThis.MONTARA_PILOT_FREE)void saveFinishedRender(s,{restored});
  else if(result.audio && state.localProject && !state.savedLocally){
    const folder=state.localProject.id;
    fetch(result.url).then(r=>{if(!r.ok)throw new Error('The audio is unavailable.');return r.blob();})
      .then(blob=>montaraCompanion.saveInProject(folder,projectDownloadName(true),blob))
      .then(saved=>{state.savedLocally=true;toast('Saved on your computer: '+saved);}).catch(error=>toast(error.message,true));
  }
  const url = result.url || `/api/v1/wizard/result?t=${Date.now()}`;
  $("#playerWrap").hidden = Boolean(result.audio);
  $("#resultVideo").hidden = Boolean(result.audio);
  $("#resultAudio").hidden = !result.audio;
  $("#resultAudio").src = result.audio ? url : "";
  $("#resultTitle").textContent = result.audio ? "Your master is ready." : state.platform === "show" ? "Your video is ready." : "Your night, edited.";
  const downloadName = projectDownloadName(result.audio);
  $("#resultVideo").classList.toggle("vertical", state.platform === "reel");
  $("#resultVideo").loop = state.platform === "reel";
  $("#resultLoopHint").hidden = !$("#resultVideo").loop;
  $("#resultVideo").src = result.audio ? "" : url;
  $("#download").href = result.native && state.lastNativeJob ? montaraCompanion.videoUrl(state.lastNativeJob,true) : `${url}${url.includes("?") ? "&" : "?"}download_name=${encodeURIComponent(downloadName)}`;
  $("#download").setAttribute("download", downloadName);
  const bits = [];
  if (!result.native && result.warnings?.length) bits.push(result.warnings.join('; '));
  if (result.export_diagnostics?.length) bits.push(NativeExport.warnings(result.export_diagnostics).join('; '));
  if (result.cut_count) bits.push(`${result.cut_count} cuts`);
  if (result.camera_usage) bits.push(`${Object.keys(result.camera_usage).length} camera${Object.keys(result.camera_usage).length === 1 ? "" : "s"}`);
  $("#resultInfo").textContent = result.audio ? "Your mastered audio is ready." : bits.join(" · ");
  show("result");
  refreshResultAttribution().catch(console.warn);
}

function fail(error) {
  if(error instanceof WorkCancelled)return;
  if(error.code==='camera_sync_required'){
    void api('/artifacts/sync').then(sync=>{
      const pending=updateCameraTiming(videos(),sync);
      if(pending.length)void synchronizeCamerasAutomatically().catch(next=>{next.code=null;fail(next);});
      else {error.code=null;fail(error);}
    }).catch(()=>{error.code=null;fail(error);});
    return;
  }
  stopPolling();
  $("#errorText").textContent = error.message;
  const recovery = $("#companionRecovery");
  recovery.hidden = !error.companion;
  if (error.companion) {
    const download = $("#companionRecoveryDownload");
    download.hidden = !companionPlatform;
    $("#companionRecoveryHelp").textContent = "Open Companion and check the connection.";
    if(companionPlatform)void configureCompanionDownload(download,$("#companionRecoveryHelp"),error.companion.needsUpdate);
    $("#companionRecoveryRetry").onclick = error.companion.retry;
  }
  show("failed");
}

document.addEventListener("DOMContentLoaded", async () => {
loadBranding();
api("/montara/version").then((v) => { $("#version").textContent = `Montara ${v.version}`; }).catch(() => {});
let savedEdit=null;
try {savedEdit=JSON.parse(sessionStorage.getItem('montara-open-edit'));} catch {}
const resumeTarget=new URLSearchParams(location.search).get('resume');
let lastMaster=null;
try {lastMaster=JSON.parse(sessionStorage.getItem('montara-last-master'));}catch{}
if(lastMaster?.id && !savedEdit?.project && !savedEdit?.audioProject && !resumeTarget){
  state.platform='youtube';state.audioTask='master';$('#stageAudioOnly').checked=true;$('#videoName').value=lastMaster.name || todayName();
  $('#modeLabel').textContent=AUDIO_TASKS.master[0];renderFiles();offerRestore().catch(console.warn);
  const generation=beginWork();show('making');
  watchMasterOnly(generation,lastMaster.id).catch(fail);return;
}
if(savedEdit?.audioProject) {
  clearTimeout(introTimer);
  sessionStorage.removeItem('montara-open-edit');
  const project=savedEdit.audioProject;
  try {
    state.platform='youtube';state.audioTask='song';state.projectId=null;
    state.files=project.sources.map(path=>({id:crypto.randomUUID(),kind:'master',name:path.split('/').pop(),path}));
    $('#stageAudioOnly').checked=true;
    $('#videoName').value=project.name;
    $('#modeLabel').textContent=AUDIO_TASKS.song[0];
    renderFiles();show('footage');
    await openMixer(null,project);
  } catch(error) {toast(error.message || 'Could not reopen audio project',true);show('footage');}
  return;
}
const resumeFrames=resumeTarget==='frames';
const resumeFootage=resumeTarget==='footage';
if(resumeFrames || resumeFootage || resumeTarget==='saved'){
  clearTimeout(introTimer);show('making');setProgress(0,'Opening your edit…','');
  try {
    const current=await status();
    if(current.project_path){
      const project=await api('/project');
      savedEdit={...(savedEdit?.project===current.project_path?savedEdit:{}),project:current.project_path,platform:project.settings?.wizard?.platform || 'youtube',step:resumeFootage?'footage':resumeFrames?'frames':savedEdit?.step};
    }
  } catch(error){toast(error.message,true);}
}
if(savedEdit?.project){
  recovery.restoring=true;
  clearTimeout(introTimer);
  show('making');setProgress(0,'Opening your edit…','');
  (async()=>{
    state.platform=savedEdit.platform;
    state.localProject=savedEdit.localProject || readLocalFolder(savedEdit.project);
    state.files=savedEdit.files || [];
    state.branding=savedEdit.branding || state.branding;
    $('#videoName').value=savedEdit.name || todayName();
    // sessionStorage may belong to an older Owner worker/login. Validate the
    // current workspace first, without sending an absolute stale project path.
    const current=await status(null);
    if(current.project_path!==savedEdit.project){
      try { sessionStorage.removeItem('montara-open-edit'); } catch {}
      recovery.restoring=false;state.projectId=null; show('home'); return;
    }
    state.projectId=current.project_path;
    if(!resumeFootage && savedEdit.nativeJob && ['making','result'].includes(savedEdit.step)){
      await montaraCompanion.detect({userInitiated:false});
      if(!montaraCompanion.info?.local_video)throw new Error('Open your Montara companion to resume this local video.');
      const job={id:savedEdit.nativeJob,cancelled:false};state.nativeExport=job;
      recovery.restoring=false;await watchNativeVideo(job);return;
    }
    const project=await api('/project');
    const recovered=await api('/wizard/editor-state');
    if(recovered.project_id!==state.projectId)throw Error('Saved editor belongs to another project');
    recovery.project=state.projectId;recovery.revision=recovered.revision;recovery.last=null;recovery.audio=recovered.state?.audio || null;
    if(recovered.state?.step && !resumeFootage && !resumeFrames)savedEdit.step=recovered.state.step;
    savedEdit.audioTask=recovered.state?.audioTask || savedEdit.audioTask;
    let draft=recovered.state?.captions;
    if(!draft && state.platform==='reel'){
      const applied=await api('/wizard/compose');const track=applied.cue_track;
      if(track?.cues?.length)draft={style:track.style,timed:true,title:track.header?.title || '',list:track.cues.map(c=>{
        const v=c.style_override || {};return {text:c.lines.join(' '),start:c.start,end:c.end,words:c.words || [],x:v.horizontal ?? 50,y:v.vertical ?? 80,size:v.size || null,color:v.color || null,font:v.font || '',effect:v.fun_effect!=='none' && v.fun_effect ? ({fly_left:'fly'}[v.fun_effect] || v.fun_effect) : v.animation_in==='fade'?'fade':'none'};
      })};
    }
    if(draft){cap.list=draft.list;cap.style=draft.style;cap.timed=draft.timed;$('#capTitle').value=draft.title;recovery.captionProject=state.projectId;syncText();}
    state.platform=savedEdit.platform;
    $('#videoName').value=project.name || todayName();
    const storedFiles=new Map((await footageMemory.list(state.platform)).filter(f=>f.path).map(f=>[f.path,f]));
    state.files=state.files.map(f=>{const stored=storedFiles.get(f.path);return stored?{...f,preview:f.preview??stored.preview,duration:f.duration||stored.duration,sourceBytes:stored.size,original:f.original||stored.original}:f;});
    const remembered=new Map(state.files.map(f=>[f.path,f]));
    const sourceAudio=state.files.filter(isAudioEntry);
    state.audioTask=savedEdit.audioTask || null;$('#stageAudioOnly').checked=!!state.audioTask;$('#fullSessionOn').checked=state.audioTask==='session';
    const serverVideos=(project.inputs?.videos||[]).map(f=>({...f,id:crypto.randomUUID(),name:f.path.split('/').pop(),kind:f.media_kind==='photo'?'photo':'video',path:f.path,small:/\.small\.mp4$/i.test(f.path),...remembered.get(f.path)}));
    // Recover persisted, per-camera 360 POV names and geometry after a page
    // refresh. Server profiles store 'subject' as musician identity and 'label'
    // as the editable name shown to the person.
    const wizard=project.settings?.wizard || {}, edit=project.settings?.edit || {};
    state.roles={...Object.fromEntries(serverVideos.filter(f=>f.camera_role).map(f=>[f.path,f.camera_role])),...(edit.camera_roles || {})};state.subjects={...(edit.camera_subjects || {})};
    state.cameraMusicians=structuredClone(edit.camera_musicians || {version:1,musicians:[],cameras:{},views:{}});
    for(const camera of serverVideos)camera.cameraType=edit.camera_type_modes?.[camera.path] ||
      edit.camera_types?.[camera.path] || (edit.camera_roles?.[camera.path]==='fixed_rear'?'fixed':
      edit.camera_roles?.[camera.path]==='handheld'?'moving':'auto');
    const syncSnapshot=await api('/artifacts/sync').catch(()=>null);
    if(syncSnapshot){
      const review=SyncSelection.review(serverVideos,syncSnapshot.clips);
      for(const camera of serverVideos){
        const clip=Object.values(syncSnapshot.clips || {}).find(item=>[item.source_path,item.path].includes(camera.path));
        camera.syncClipId=clip?.clip_id;
        camera.syncOffsetSec=clip?.offset_sec;
        camera.automaticallySynced=clip?.non_audio_sync_verified===true;
        camera.syncPending=review.silent.includes(camera) || review.uncertain.includes(camera);
        if(camera.syncPending)state.syncExcluded.add(camera.path);
        else state.syncExcluded.delete(camera.path);
      }
    }
    if(!serverVideos.some(file=>file.syncPending) && serverVideos.some(file=>file.automaticallySynced))state.automaticSyncReady=state.projectId;
    if(Number(wizard.reel_duration_sec)>0){$('#reelDuration').value=wizard.reel_duration_sec;$('#reelDurationOut').textContent=wizard.reel_duration_sec+' s';}
    const savedFormat=({'mix_vertical_horizontal':'mix',mix:'16:9'})[wizard.reel_aspect] || wizard.reel_aspect;
    for(const radio of $$('input[name=format]'))radio.checked=radio.value===savedFormat;
    if(wizard.reel_mix_vertical_ratio!==undefined)$('#mixShare').value=wizard.reel_mix_vertical_ratio;
    $('#mixShareRow').hidden=reelFormat()!=='mix';
    if(wizard.audio_trim){range.lockedLoop=wizard.audio_trim.locked_loop?{start:Number(wizard.audio_trim.start_sec),end:Number(wizard.audio_trim.end_sec)}:null;range.manual=Boolean(wizard.audio_trim.start_sec||wizard.audio_trim.end_sec);range.start=Number(wizard.audio_trim.start_sec || 0);range.end=wizard.audio_trim.end_sec ?? null;range.savedSource=project.inputs?.master?.path;}
    const savedSphereProfiles=project.settings?.spherical_landmarks_by_source || {};
    for(const camera of serverVideos){
      const profile=savedSphereProfiles[camera.path];
      if(!profile || Object.keys(state.viewpoints[camera.path] || {}).length)continue;
      state.viewpoints[camera.path]=Object.fromEntries(
        Object.entries(profile).map(([slot, view])=>[slot,{
          ...view,who:view.subject || "general",
          subject:view.label || VIEW_SLOTS.find(([key])=>key===slot)?.[1] || view.subject || slot
        }])
      );
    }
    const videoPaths=new Set(serverVideos.map(f=>f.path));
    // The draft may contain only a guide/master. Keep every actual source stem
    // from this browser, rather than replacing them with that intermediate audio.
    const serverAudio=((project.inputs?.master?.path?[project.inputs.master]:project.inputs?.audio)||[]).map(f=>({...f,id:crypto.randomUUID(),name:f.path.split('/').pop(),kind:'master',path:f.path,...remembered.get(f.path)}));
    for(const file of serverVideos)if(project.settings?.edit?.fillers?.includes(file.path))file.usage='filler';
    state.files=[...serverVideos,...state.files.filter(f=>f.kind==='video' && !videoPaths.has(f.path)),...(sourceAudio.length?sourceAudio:serverAudio)];
    state.mixMaster=savedEdit.mixMaster && savedEdit.mixMaster===project.inputs?.master?.path ? savedEdit.mixMaster : null;
    state.mixDownload=state.mixMaster ? audioUrl({path:state.mixMaster}) : null;
    if(resumeFootage || savedEdit.step==='footage'){
      $('#modeLabel').textContent=MODES[state.platform];
      $('#durationRow').hidden=state.platform!=='reel';$('#formatRow').hidden=state.platform!=='reel';
      $('#sampleNote').hidden=true;$('#restoreNote').hidden=true;
      recovery.restoring=false;show('footage');renderFiles();watchCompanion();
      if(state.platform==='youtube' && videos().some(file=>file.syncPending))await synchronizeCamerasAutomatically();
      return;
    }
    // Restore a valid saved phase without starting Make or repeating a render.
    renderFiles();
    const phase=recoveryPhase(savedEdit.step,current.status,Boolean(current.result?.path || current.result?.url));
    recovery.restoring=false;
    if(phase==='captions'){if(globalThis.MONTARA_PILOT_FREE)showResult(current,{restored:true});else openCaptions();return;}
    if(phase==='frames'){await openFrames();return;}
    if(phase==='showReview'){await openShowReview();return;}
    if(phase==='result'){showResult(current,{restored:true});return;}
    if(phase==='mix'){await openMixer(null,recovered.state?.audio || null);return;}
    if(phase==='cameras'){renderCameras();show('cameras');return;}
    if(phase==='making'){startPolling();return;}
    show('footage');renderFiles();
    if(resumeFrames && ['waiting_review','done','completed'].includes(current.status)){await openFrames();return;}
    if(['done','completed'].includes(current.status)){showResult(current);return;}
    if(current.status==='waiting_review'){await openFrames();return;}
    if(current.status==='waiting_show_review'){await openShowReview();return;}
    if(['running','cancelling'].includes(current.status)){startPolling();return;}
    show('footage');renderFiles();
  })().catch(error=>{recovery.restoring=false;toast(error.message,true);show('mode');});
}else show('home');
if (new URLSearchParams(location.search).get("mode") === "show") { state.platform = "show"; openShowSetup().catch(fail); }

});

let showExampleList=[];
async function loadShowExamples(){
  const response=await api('/montara/show/examples');showExampleList=response.items || [];
  $("#showExamples").hidden=!showExampleList.length;
  $("#showExampleChoice").replaceChildren(...showExampleList.map(item=>new Option(item.title,item.id)));
  if(showExampleList.some(item=>item.id===showEdit.pace))$("#showExampleChoice").value=showEdit.pace;
  renderShowExample();
}
function renderShowExample(){
  const item=showExampleList.find(item=>item.id===$("#showExampleChoice").value);if(!item)return;
  $("#showExampleInfo").textContent=`${item.duration} seconds · ${(item.bytes/1024/1024).toFixed(1)} MB including support files`;
  $("#showExampleGuide").href=item.guide_url;$("#showExampleKit").href=item.kit_url;
  $("#showExampleGuideText").textContent=item.id==='podcast' ? "Includes 4 cameras and 5 microphones, with a saved seat map for the first test." : item.id==='storytelling' ? "Includes narration, matching clips and a reference-guided montage plan for the first test." : "Use the same example with Gamer or Influencer to compare the cuts.";
}
$("#showExampleChoice").addEventListener('change',renderShowExample);
$("#showUseExample").addEventListener('click',async()=>{
  if(state.uploads)return;
  const variant=$("#showExampleChoice").value;
  showEdit.pace=variant;
  $$("[data-show-pace]").forEach(button=>{const on=button.dataset.showPace===variant;button.classList.toggle('on',on);button.setAttribute('aria-pressed',String(on));});
  $("#showPaceHint").textContent=variant==='podcast' ? "Microphones and cameras are loaded from the example kit. Every camera shot stays editable." : "The original voice stays with your video.";
  $("#showUseExample").disabled=true;
  try{
    state.files=[];state.projectId=null;
    if(showEdit.blob){URL.revokeObjectURL(showEdit.blob);showEdit.blob=null;}
    await loadSamples(variant);renderShowInput();
  }catch(error){fail(error);}finally{$("#showUseExample").disabled=false;}
});

$("#showChooseType").addEventListener('click',()=>{if(!videos().length)return;$("#showInputVideo").pause();show('showStyle');renderShowInput();});
$("#showStyleBack").addEventListener('click',()=>{show('showSetup');renderShowInput();});
$("#showBackHome").addEventListener('click',()=>show('mode'));
$$("[data-show-step]").forEach(button=>button.addEventListener('click',()=>{if(button.dataset.showStep==='showReview')openShowReview().catch(fail);else{show(button.dataset.showStep);renderShowInput();}}));
window.addEventListener('popstate',event=>{
  const entry=event.state;
  let step=entry?.montaraStep;
  const stale=entry?.montaraFlow!==navigationFlow ||
    (entry.montaraProject && entry.montaraProject!==state.projectId);
  if(stale || !document.getElementById(step)?.classList.contains('screen'))step='mode';
  stopPolling();
  if(state.audioTask==='master')++work.generation;
  stopMix();
  $$('video, audio').forEach(media=>media.pause());
  if(!stale && entry.montaraPlatform)state.platform=entry.montaraPlatform;
  if(step==='showReview' && !showEdit.scenes.length)step='showSetup';
  showNavigating=true;
  if(step==='mode')chooseQuestion(stale?'root':entry?.montaraQuestion || 'root',false);
  try {show(step);} finally {showNavigating=false;}
  if(stale)history.replaceState({...history.state,montaraStep:step,montaraFlow:navigationFlow,
    montaraPlatform:state.platform,montaraProject:state.projectId},'',location.href);
  if(['showSetup','showStyle'].includes(step))renderShowInput();
  if(step==='frames'){
    refreshFrames(true).catch(fail);
    pollFrames();
  }
  const masterId=entry?.montaraMaster || (state.audioTask==='master' && state.masterId);
  if(['making','result'].includes(step) && masterId){
    state.platform='youtube';state.audioTask='master';state.masterId=masterId;
    watchMasterOnly(beginWork(),masterId).catch(fail);
  }else if(step==='making' && !state.nativeExport)startPolling();
});

function rejectRaw360(files) {
  if (!Array.from(files).some(f => /\.(insv|msv|insp|lrv|360)$/i.test(f.name))) return false;
  toast("Export a stitched 360 MP4 (equirectangular) from your camera app first. Camera-original INSV/MSV files cannot be edited here.", true);
  return true;
}
// Faders move up and down as if someone were working on them, until stop() is called.
function startFaderDance() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return () => {};
  let running = true;
  const seeds = [];
  const frame = (now) => {
    if (!running) return;
    $$("#strips .volume-fader").forEach((input, i) => {
      seeds[i] ??= { speed: .6 + Math.random() * .9, phase: Math.random() * 6.28, centre: -24 + Math.random() * 16 };
      const s = seeds[i], value = s.centre + Math.sin(now / 1000 * s.speed + s.phase) * 9 + Math.sin(now / 1000 * s.speed * 2.7 + s.phase) * 3;
      input.value = value;
      const db = input.closest(".strip")?.querySelector(".db");
      if (db && !input.closest(".strip").classList.contains("loading")) db.textContent = `${value >= 0 ? "+" : ""}${value.toFixed(1)} dB`;
    });
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
  return () => { running = false; };
}

async function animateMixFaders(keepLocked = false) {
  const strips = Array.from($("#strips").children), duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 1050;
  const job = mix.job;
  strips.forEach(strip => strip.querySelectorAll("input,button").forEach(el => el.disabled = true));
  $("#playMix").disabled = true; $("#useMix").disabled = true;
  $("#resetMix").disabled = true;
  if (keepLocked) { $("#mixBack").disabled = true; $("#pickReference").disabled = true; $("#useReferenceLink").disabled = true; }
  await new Promise(resolve => {
    const start = performance.now();
    const frame = now => {
      if (mix.job !== job || $("#mix").hidden) { resolve(); return; }
      const p = duration ? Math.min(1, (now - start) / duration) : 1;
      strips.forEach((strip, i) => {
        const t = mix.plan.tracks[i], amount = 1 - Math.pow(1 - p, 3);
        const value = -60 + (t.fader_db + 60) * amount;
        strip.querySelector('.volume-fader').value = value;
        strip.querySelector('.db').textContent = `${value >= 0 ? '+' : ''}${value.toFixed(1)} dB`;
      });
      if (p < 1) requestAnimationFrame(frame); else resolve();
    };
    requestAnimationFrame(frame);
  });
  if (mix.job === job && !keepLocked) {
    strips.forEach((strip, i) => strip.querySelectorAll("input,button").forEach(el => el.disabled = mix.plan.tracks[i].active === false));
    $("#playMix").disabled = false; $("#useMix").disabled = false;
    $("#resetMix").disabled = false; $("#mixBack").disabled = false;
  }
}
