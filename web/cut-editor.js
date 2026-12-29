// All edit modes use the same boundary control. Save once, on release; never render on drag.
let cutLoadToken=0,cutBusy=false,musicTimeline=null,selectedShowCut=null;
const musicOriginalQualityCache=new Map();
function musicOriginalQuality(choice){
  const original=typeof NativeExport==='undefined'?null:NativeExport.originalFor(
    {path:choice.source_path},Array.isArray(state?.files)?state.files:[]);
  if(!original||typeof montaraCompanion?.originalQuality!=='function')return Promise.resolve(null);
  const key=original.size+'|'+original.fingerprint;
  if(!musicOriginalQualityCache.has(key)){
    const request=montaraCompanion.originalQuality(original).then(result=>{
      if(!result)musicOriginalQualityCache.delete(key);
      return result;
    });
    musicOriginalQualityCache.set(key,request);
  }
  return musicOriginalQualityCache.get(key);
}
function selectShowCut(doc,shot,host){
  selectedShowCut={project:doc.project_id,revision:doc.revision,index:shot.index};
  host.closest('#showEditorTimeline').querySelectorAll('.cut-shot').forEach(button=>{const on=button.dataset.shotIndex===String(shot.index)&&button.dataset.cutKind==='show';button.classList.toggle('selected',on);button.setAttribute('aria-pressed',String(on));});
  const remove=document.querySelector('#showCutToolsHost [data-cut-delete]');if(remove)remove.disabled=false;
  const label=document.querySelector('#showCutToolsHost [data-cut-selection]');if(label)label.textContent=`Shot ${shot.index+1} selected`;
}
function optimisticCutDocument(doc,change){
  const next=structuredClone(doc);let shots=next.shots;
  if(change.op==='split'){
    const at=Math.round(change.at*doc.fps)/doc.fps,index=shots.findIndex(s=>s.start<at&&s.end>at);if(index<0)return doc;
    const old=shots[index];shots.splice(index,1,{...old,end:at},{...old,start:at});
  }else if(change.op==='delete'){
    const removed=shots[change.index];if(!removed||shots.length===1)return doc;const duration=removed.end-removed.start;shots.splice(change.index,1);shots.slice(change.index).forEach(s=>{s.start-=duration;s.end-=duration;});
  }
  shots.forEach((s,i)=>{s.index=i;s.label=s.label.replace(/^Shot \d+/,`Shot ${i+1}`);});
  next.boundaries=shots.slice(1).map((s,i)=>({index:i+1,at:s.start,min:shots[i].start+.2,max:s.end-.2}));return next;
}
async function changeSourceCut(doc,change){
  if(cutBusy)return;cutBusy=true;$('#showSceneVideo').pause();cancelShowAutoPreview();const scene=showEdit.scenes[showEdit.selected],absolute=scene.start+showPlaybackOffset();
  const began=performance.now(),host=$('#showEditorTimeline');host.dataset.pending='true';requestAnimationFrame(()=>host.dataset.feedbackMs=(performance.now()-began).toFixed(1));
  const original=showEdit.timelineCache;showEdit.timelineCache=optimisticCutDocument(doc,change);selectedShowCut=null;renderCutTimelines();$('#showPreviewStatus').textContent='Saving…';
  try{
    const result=await api('/montara/show/cuts',{project_id:doc.project_id,revision:doc.revision,...change});
    host.dataset.saveMs=(performance.now()-began).toFixed(1);host.dataset.serverMs=result.processing_ms;
    showPlaybackState.cache.clear();showEditor.selected=null;
    showPushUndo({type:'cut',operationId:result.operation_id,sceneId:scene.id,change:structuredClone(change)});
    let target=change.op==='split'?Math.round(change.at*doc.fps)/doc.fps:absolute;
    if(change.op==='delete'){const shot=doc.shots[change.index];target=absolute<=shot.start?absolute:absolute<shot.end?shot.start:absolute-result.removed;}
    applyShowEditorData(result.editor,scene.id);const next=showEdit.scenes[showEdit.selected];showEdit.seekAfterEdit=Math.max(0,Math.min(next.end-next.start,target-next.start));showPlaybackState.liveEditing=true;showEdit.skipAutoPreviewOnce=change.op==='split';renderShowScene();
    $('#showPreviewStatus').textContent='Saved';if(change.op!=='split')scheduleShowAutoPreview();
  }catch(error){showEdit.timelineCache=original;$('#showPreviewStatus').textContent=error.message;renderCutTimelines();}finally{cutBusy=false;host.dataset.pending='false';}
}

function cutMenu(event,doc,shot,at,onSelect){
  document.querySelector('.cut-context')?.remove();const menu=document.createElement('div');menu.className='cut-context';menu.setAttribute('role','menu');
  const action=(name,fn)=>{const button=document.createElement('button');button.type='button';button.textContent=name;button.setAttribute('role','menuitem');button.onclick=()=>{menu.remove();fn();};menu.append(button);};
  action('Edit framing',()=>onSelect(shot));action('Split here',()=>changeSourceCut(doc,{op:'split',at}));action('Delete shot',()=>changeSourceCut(doc,{op:'delete',index:shot.index}));
  document.body.append(menu);menu.style.left=Math.min(event.clientX,window.innerWidth-menu.offsetWidth-8)+'px';menu.style.top=Math.min(event.clientY,window.innerHeight-menu.offsetHeight-8)+'px';menu.querySelector('button').focus();
  const close=e=>{if(!menu.contains(e.target)){menu.remove();document.removeEventListener('pointerdown',close,true);}};document.addEventListener('pointerdown',close,true);menu.onkeydown=e=>{if(e.key==='Escape')menu.remove();};
}

function cutKind(){return showModeReview.kind==='podcast'?'podcast':showModeReview.kind==='storytelling'?'story':'show';}
async function cutDocument(kind){if(kind==='show' && showEdit.timelineCache?.project_id===state.projectId)return showEdit.timelineCache;return api('/edit/timeline?kind='+kind);}
function makeCutTrack(doc,scene,label,onSelect,options={}){
  const row=document.createElement('div');row.className='cut-track';
  const heading=document.createElement('strong');heading.textContent=label;row.append(heading);
  const scroll=document.createElement('div');scroll.className='cut-scroll';const bed=document.createElement('div');bed.className='cut-bed';scroll.append(bed);row.append(scroll);
  const length=scene.end-scene.start;
  const sourceEditable=doc.kind==='show' && cutKind()==='show';
  const ranges=doc.kind==='show'||doc.kind==='music'?[[scene.start,scene.end]]:scene.segments;
  const toOffset=time=>{let acc=0;for(const [a,b] of ranges){if(time<a)return acc;if(time<=b)return acc+time-a;acc+=b-a;}return acc;};
  const toTime=position=>{let acc=0;for(const [a,b] of ranges){if(position<=acc+b-a)return a+position-acc;acc+=b-a;}return ranges.at(-1)[1];};
  bed.style.minWidth='0';
  if(options.pxPerSecond)bed.style.width=Math.max(650,Math.ceil(length*options.pxPerSecond))+'px';
  const atClick=event=>toTime(Math.max(0,Math.min(length,(event.clientX-bed.getBoundingClientRect().left)/bed.getBoundingClientRect().width*length)));
  if(sourceEditable){
    const tools=document.createElement('div');tools.className='cut-tools';
    const scissors=document.createElement('button');scissors.type='button';scissors.className='btn ghost small';scissors.textContent='✂';scissors.setAttribute('aria-label','Scissors');scissors.title='Split at the white playhead';
    scissors.onclick=()=>{const current=showEdit.scenes[showEdit.selected];changeSourceCut(doc,{op:'split',at:current.start+showPlaybackOffset()});};
    const remove=document.createElement('button');remove.type='button';remove.className='btn ghost small';remove.textContent='⌫';remove.setAttribute('aria-label','Delete shot');remove.title='Delete selected shot';remove.dataset.cutDelete='';
    const valid=selectedShowCut?.project===doc.project_id&&selectedShowCut?.revision===doc.revision;remove.disabled=!valid;
    remove.onclick=()=>{if(selectedShowCut)changeSourceCut(doc,{op:'delete',index:selectedShowCut.index});};
    const label=document.createElement('span');label.className='hint';label.dataset.cutSelection='';label.textContent=valid?`Shot ${selectedShowCut.index+1} selected`:'Select a shot';tools.append(scissors,remove,label);$('#showCutToolsHost').replaceChildren(tools);
    bed.onclick=e=>{if(e.ctrlKey||e.metaKey)changeSourceCut(doc,{op:'split',at:atClick(e)});};
    row.onkeydown=e=>{if((e.key==='Delete'||e.key==='Backspace')&&e.target.closest('.cut-shot')&&selectedShowCut&&!cutBusy){e.preventDefault();changeSourceCut(doc,{op:'delete',index:selectedShowCut.index});}};
  }
  let offset=0;
  for(const [a,b] of ranges){
    for(const shot of doc.shots){const lo=Math.max(a,shot.start),hi=Math.min(b,shot.end);if(hi<=lo)continue;
      const block=document.createElement('button');block.type='button';block.className='cut-shot';block.style.left=((offset+lo-a)/length*100)+'%';block.style.width=((hi-lo)/length*100)+'%';block.textContent=shot.label;block.title=`${shot.start.toFixed(2)}–${shot.end.toFixed(2)}s · ${shot.label}. Right-click to edit this shot.`;
      // Capture the offset for this source interval, not the loop's final accumulator.
      const seekOffset=offset+lo-a;
      block.dataset.shotIndex=shot.index;block.dataset.cutKind=doc.kind;
      const selected=sourceEditable&&selectedShowCut?.project===doc.project_id&&selectedShowCut?.revision===doc.revision&&selectedShowCut?.index===shot.index;
      block.classList.toggle('selected',!!selected);if(sourceEditable)block.setAttribute('aria-pressed',String(!!selected));
      block.onclick=e=>{e.stopPropagation();if(sourceEditable&&(e.ctrlKey||e.metaKey)){changeSourceCut(doc,{op:'split',at:atClick(e)});return;}if(doc.kind==='music')onSelect(shot);else{$('#showSceneVideo').pause();if(sourceEditable)selectShowCut(doc,shot,row);seekShowTimeline(e.detail?toOffset(atClick(e)):seekOffset);updateShowCursor();}};
      block.oncontextmenu=e=>{e.preventDefault();e.stopPropagation();if(sourceEditable){if(e.ctrlKey){changeSourceCut(doc,{op:'split',at:atClick(e)});return;}selectShowCut(doc,shot,row);seekShowTimeline(toOffset(atClick(e)));updateShowCursor();cutMenu(e,doc,shot,atClick(e),onSelect);}else onSelect(shot);};bed.append(block);
    }
    offset+=b-a;
  }
  for(const boundary of doc.boundaries){
      const a=ranges[0][0],b=ranges.at(-1)[1];if(boundary.at<a || boundary.at>b || boundary.max<=boundary.min)continue;
      const minimum=Math.max(a,boundary.min),maximum=Math.min(b,boundary.max);if(maximum-minimum<1/doc.fps)continue;
      const handle=document.createElement('button');handle.type='button';handle.className='cut-handle';handle.setAttribute('aria-label',`${label}: move cut ${boundary.index}`);handle.setAttribute('role','slider');handle.setAttribute('aria-valuemin',minimum.toFixed(2));handle.setAttribute('aria-valuemax',maximum.toFixed(2));
      const position=at=>{handle.style.left=(toOffset(at)/length*100)+'%';handle.title=`Cut ${boundary.index} · ${at.toFixed(2)}s. Drag, use arrow keys, or double-click for an exact time.`;handle.setAttribute('aria-valuenow',at.toFixed(2));};position(boundary.at);
      let drag=null,next=boundary.at;
      const clamp=at=>Math.max(Math.ceil(minimum*doc.fps)/doc.fps,Math.min(Math.floor(maximum*doc.fps)/doc.fps,Math.round(at*doc.fps)/doc.fps));
      const status=text=>{const el=options.statusEl || $(doc.kind==='music'?'#musicCutStatus':'#showProgramStatus');if(el)el.textContent=text;};
      const save=async at=>{if(cutBusy)return;cutBusy=true;status('Saving cut…');try{
        const saved=await showPatch('/edit/timeline',{kind:doc.kind,project_id:doc.project_id,revision:doc.revision,index:boundary.index,at});
        if(doc.kind==='music'){musicTimeline=saved;renderMusicCuts();options.onSaved?.(saved);await refreshMusicReview();}
        else{
          if(doc.kind==='podcast')showModeReview.podcast=await api('/show/podcast/plan');
          if(doc.kind==='story')showModeReview.story=(await api('/show/story/plan')).plan;
          await refreshShowEditor(showEdit.scenes[showEdit.selected].id);
          await renderCutTimelines();
        }
        status('Cut saved. Preview when you are ready.');
      }catch(error){status(error.message);if(doc.kind==='music')await loadMusicCuts();else await renderCutTimelines();}finally{cutBusy=false;}};
      handle.onpointerdown=e=>{if(e.button!==0||cutBusy||(sourceEditable&&(e.ctrlKey||e.metaKey)))return;e.preventDefault();e.stopPropagation();$('#showSceneVideo').pause();drag={x:e.clientX,at:boundary.at,width:bed.getBoundingClientRect().width};next=boundary.at;handle.setPointerCapture(e.pointerId);handle.classList.add('dragging');};
      const rollPreview=at=>{
        if(doc.kind!=='music')return;
        const left=bed.querySelector('.cut-shot[data-shot-index="'+(boundary.index-1)+'"]');
        const right=bed.querySelector('.cut-shot[data-shot-index="'+boundary.index+'"]');
        const previous=doc.shots[boundary.index-1],following=doc.shots[boundary.index];
        if(left&&previous)left.style.width=(Math.max(0,at-previous.start)/length*100)+'%';
        if(right&&following){
          right.style.left=(toOffset(at)/length*100)+'%';
          right.style.width=(Math.max(0,following.end-at)/length*100)+'%';
        }
      };
      handle.onpointermove=e=>{if(!drag)return;next=clamp(toTime(toOffset(drag.at)+(e.clientX-drag.x)/drag.width*length));position(next);rollPreview(next);status(`Cut ${boundary.index} · ${next.toFixed(2)}s`);};
      handle.onpointerup=e=>{if(!drag)return;e.stopPropagation();drag=null;handle.classList.remove('dragging');if(Math.abs(next-boundary.at)>.001)save(next);else rollPreview(boundary.at);};
      handle.onpointercancel=()=>{drag=null;position(boundary.at);rollPreview(boundary.at);handle.classList.remove('dragging');};
      handle.onclick=e=>{e.stopPropagation();if(!sourceEditable||cutBusy)return;const time=e.detail?atClick(e):boundary.at;if(e.ctrlKey||e.metaKey){changeSourceCut(doc,{op:'split',at:time});return;}const shot=doc.shots.find(s=>s.start<=time&&s.end>time);if(shot){selectShowCut(doc,shot,row);$('#showSceneVideo').pause();seekShowTimeline(e.detail?toOffset(time):toOffset(shot.start));updateShowCursor();}};
      handle.onkeydown=e=>{if(!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();save(clamp(boundary.at+(e.key==='ArrowRight'?1:-1)*(e.shiftKey?.5:1/doc.fps)));};
      handle.ondblclick=e=>{e.preventDefault();openExactCut(boundary,minimum,maximum,doc.fps,save);};bed.append(handle);
    }
  if(doc.kind!=='music'){const cursor=document.createElement('i');cursor.className='show-playhead';bed.append(cursor);wireShowScrub(bed,length,label);}
  return row;
}
function openExactCut(boundary,min,max,fps,save){
  const dialog=document.createElement('dialog');dialog.className='cut-dialog';dialog.innerHTML='<form><h3>Move cut</h3><label>Time in the full edit (seconds)<input type="number" required step="any"></label><p class="hint"></p><div class="actions"><button type="button">Cancel</button><button class="btn primary">Save cut</button></div></form>';
  const input=dialog.querySelector('input');input.value=boundary.at.toFixed(3);input.min=Math.ceil(min*fps)/fps;input.max=Math.floor(max*fps)/fps;dialog.querySelector('p').textContent=`Between ${Number(input.min).toFixed(2)} and ${Number(input.max).toFixed(2)} seconds. Arrow keys move by one frame; Shift moves by half a second.`;
  dialog.querySelector('button[type=button]').onclick=()=>dialog.close();dialog.querySelector('form').onsubmit=e=>{e.preventDefault();const at=Math.round(Number(input.value)*fps)/fps;dialog.close();save(at);};dialog.onclose=()=>dialog.remove();document.body.append(dialog);dialog.showModal();input.focus();
}
async function renderCutTimelines(){
  const token=++cutLoadToken;if($('#showReview').hidden)return;
  try{const kind=cutKind(),docs=await Promise.all([cutDocument(kind)]);if(token!==cutLoadToken||$('#showReview').hidden)return;
    if(kind!=='show')$('#showCutToolsHost').replaceChildren();
    const scene=showEdit.scenes[showEdit.selected],host=$('#showEditorTimeline');host.querySelectorAll('.cut-track,.cut-help').forEach(el=>el.remove());
    host.querySelector('.show-video-bed')?.parentElement.classList.add('cut-replaced');
    if(kind==='podcast')host.querySelector(':scope > p.hint:not(.cut-help)')?.remove();
    host.style.setProperty('--timeline-width',Math.max(650,docs.reduce((n,d)=>Math.max(n,d.shots.filter(s=>s.start<scene.end&&s.end>scene.start).length),0)*65+90)+'px');
    const before=host.querySelector('.show-track:not(.cut-replaced)');
    docs.forEach(doc=>host.insertBefore(makeCutTrack(doc,scene,doc.kind==='podcast'?'Cameras':doc.kind==='story'?'Story pictures':kind==='show'?'Video cuts':'Voice cuts',shot=>{
      if(doc.kind==='podcast')openPodcastShot(shot.index);
      else if(doc.kind==='story')$('#showDecisionsOpen').click();
      else openShowShotFrame(doc,shot);
    }),before));
    const help=document.createElement('p');help.className='hint cut-help';help.textContent=kind==='show'?'Drag the white playhead, then Scissors to split. Ctrl/⌘ + click cuts here. Select a shot to delete it. Orange lines move the cuts.':'Drag a cut line to move it. Right-click a shot to edit its picture or framing.';host.insertBefore(help,before);updateShowCursor();
  }catch(error){$('#showProgramStatus').textContent=error.message;}
}
async function openShowShotFrame(doc,shot){
  try{const track=await api('/show/narrator'),original=track.shots[shot.index];$('#showSceneVideo').pause();
    const dialog=document.createElement('dialog');dialog.className='cut-dialog';dialog.innerHTML='<form><h3>Shot framing</h3><div class="cut-aim"><video muted playsinline></video><i></i></div><p class="hint">Click the image to choose the focus. Choose where the camera looks in this shot. The preview updates after saving.</p><label>Zoom<input name="zoom" type="range" min="1" max="2.5" step=".05"></label><label>Look left / right<input name="x" type="range" min="0" max="1" step=".01"></label><label>Look up / down<input name="y" type="range" min="0" max="1" step=".01"></label><p class="cut-error"></p><div class="actions"><button type="button">Cancel</button><button class="btn primary">Save framing</button></div></form>';
    const field=name=>dialog.querySelector(`[name="${name}"]`);field('zoom').value=original.zoom;field('x').value=(original.face||original.focus||[.5,.5])[0];field('y').value=(original.face||original.focus||[.5,.5])[1];
    const aim=dialog.querySelector('.cut-aim'),image=aim.querySelector('video'),box=aim.querySelector('i');image.src=track.source_url;image.onloadedmetadata=()=>{image.currentTime=(original.source[0]+original.source[1])/2;};
    const draw=()=>{const w=100/Number(field('zoom').value),x=Math.max(w/2,Math.min(100-w/2,Number(field('x').value)*100)),y=Math.max(w/2,Math.min(100-w/2,Number(field('y').value)*100));Object.assign(box.style,{width:w+'%',height:w+'%',left:(x-w/2)+'%',top:(y-w/2)+'%'});};
    ['zoom','x','y'].forEach(n=>field(n).oninput=draw);aim.onclick=e=>{const rect=aim.getBoundingClientRect();field('x').value=Math.max(0,Math.min(1,(e.clientX-rect.left)/rect.width));field('y').value=Math.max(0,Math.min(1,(e.clientY-rect.top)/rect.height));draw();};draw();
    dialog.querySelector('button[type=button]').onclick=()=>dialog.close();dialog.onclose=()=>{image.removeAttribute('src');image.load();dialog.remove();};dialog.querySelector('form').onsubmit=async e=>{e.preventDefault();try{await api('/show/narrator/framing',{project_id:doc.project_id,revision:doc.revision,op:'frame',start:shot.start,end:shot.end,zoom:Number(field('zoom').value),face:[Number(field('x').value),Number(field('y').value)],move:'cut'});dialog.close();await refreshShowEditor(showEdit.scenes[showEdit.selected].id);await renderCutTimelines();$('#showProgramStatus').textContent='Framing saved. Updating preview…';}catch(error){dialog.querySelector('.cut-error').textContent=error.message;}};document.body.append(dialog);dialog.showModal();
  }catch(error){$('#showProgramStatus').textContent=error.message;}
}
async function loadMusicCuts(){try{musicTimeline=await cutDocument('music');renderMusicCuts();}catch(error){$('#musicCutStatus').textContent=error.message;}}
let stageReviewCleanup=null;
function mountStageReview(host,doc){
  // The accepted Owner frontend opts in. Other entry points retain their
  // existing behavior; the same flag provides an immediate UI rollback.
  if(globalThis.MONTARA_STAGE_CONTINUOUS_REVIEW!==true || state.platform!=='youtube')return;
  const master=state.mixMaster?{path:state.mixMaster}:state.files.find(file=>file.kind==='master');
  if(!master)return;
  const positions=globalThis.montaraStageReviewPositions ||= new Map();
  const project=state.projectId;
  const panel=document.createElement('section');panel.className='stage-edit-review';
  const makeDeck=()=>{const deck=document.createElement('video');deck.muted=true;deck.playsInline=true;deck.preload='auto';deck.setAttribute('aria-label','Continuous Stage edit review');deck.hidden=true;return deck;};
  let video=makeDeck(),standby=makeDeck();
  const sound=new Audio();sound.preload='metadata';
  // Owner resolves the master into an authenticated blob asynchronously.
  // Starting the video first lets it advance against a stationary audio clock
  // and then seek backwards when that private audio finally becomes playable.
  const masterReady=new Promise((resolve,reject)=>{
    const clear=()=>{sound.onloadedmetadata=null;sound.onerror=null;};
    sound.onloadedmetadata=()=>{clear();resolve();};
    sound.onerror=()=>{clear();reject(new Error('The master audio could not be loaded. Retry the review.'));};
    sound.src=audioUrl(master);
    if(sound.readyState>=1){clear();resolve();}
  });
  masterReady.catch(()=>{}); // Errors are presented by the deliberate Play action.

  const button=document.createElement('button');button.type='button';button.className='btn ghost';button.textContent='Play edit';
  const seek=document.createElement('input');seek.type='range';seek.min=doc.shots[0].start;seek.max=doc.shots.at(-1).end;seek.step=1/doc.fps;seek.value=Math.max(Number(seek.min),Math.min(Number(seek.max),positions.get(project) ?? Number(seek.min)));seek.setAttribute('aria-label','Stage edit playback position');
  const status=document.createElement('p');status.className='hint';status.setAttribute('role','status');status.textContent='Review the saved cuts with the master song. Full-shot previews are prepared one ahead.';
  panel.append(video,standby,button,seek,status);host.prepend(panel);
  let disposed=false,wanted=false,current=-1,serial=0,starting=false;
  const loaded=new Map();let pending=Promise.resolve();
  // Cut endpoints are serialized through different numeric paths. Compare
  // frame ticks for seeking; natural transitions carry the exact next index.
  const shotAt=time=>{const tick=Math.round(time*doc.fps);return doc.shots.findIndex(shot=>tick>=Math.round(shot.start*doc.fps) && tick<Math.round(shot.end*doc.fps));};
  const prepare=index=>{
    if(index>=doc.shots.length)return Promise.resolve(null);
    if(loaded.has(index))return loaded.get(index);
    const task=pending.catch(()=>{}).then(async()=>{
      if(disposed)return null;
      const thumb=document.querySelector('#frameGrid [data-index="'+index+'"] .thumb');
      if(!thumb?.dataset.preview)throw new Error('This shot preview is not ready yet. Try again after the thumbnails finish.');
      const url=new URL(thumb.dataset.preview,location.href);url.searchParams.delete('ready');url.searchParams.set('full','1');
      const response=await fetch(url.pathname+url.search);
      if(!response.ok)throw new Error('Shot '+(index+1)+' preview failed (HTTP '+response.status+').');
      const object=URL.createObjectURL(await response.blob());
      if(disposed){URL.revokeObjectURL(object);return null;}
      return object;
    });
    pending=task;loaded.set(index,task);task.catch(()=>loaded.delete(index));return task;
  };
  const deckLoads=new Map();
  function loadDeck(deck,index,src){
    const existing=deckLoads.get(deck);
    if(existing?.index===index && existing.src===src)return existing.promise;
    existing?.cancel?.();
    deck.pause();
    const record={index,src,ready:false,cancel:null,promise:null};
    record.promise=new Promise((resolve,reject)=>{
      const clear=()=>{deck.onloadeddata=null;deck.onerror=null;record.cancel=null;};
      const ready=()=>{clear();record.ready=true;resolve(deck);};
      deck.onloadeddata=ready;
      deck.onerror=()=>{clear();reject(new Error('The shot preview could not be decoded.'));};
      record.cancel=()=>{clear();const e=new Error('Preview selection changed');e.name='AbortError';reject(e);};
      deck.src=src;deck.load();
      if(deck.readyState>=2)ready();
    });
    deckLoads.set(deck,record);
    record.promise.catch(()=>{if(deckLoads.get(deck)===record)deckLoads.delete(deck);});
    return record.promise;
  }
  const prime=async index=>{
    if(index>=doc.shots.length||disposed)return;
    const target=standby,src=await prepare(index);
    if(!src||disposed||target!==standby)return;
    await loadDeck(target,index,src);
  };
  const stop=()=>{if(!starting&&current>=0)seek.value=sound.currentTime;wanted=false;serial++;starting=false;sound.pause();video.pause();standby.pause();button.textContent='Play edit';};
  const warmTimer=typeof setTimeout==='function'?setTimeout(()=>{const first=Math.max(0,shotAt(Number(seek.value)));for(let i=first;i<Math.min(doc.shots.length,first+3);i++)prepare(i).catch(()=>{});},400):null;
  const focusShot=event=>{if(event.detail?.project!==project)return;const shot=doc.shots.find(s=>s.index===event.detail.index);if(!shot)return;stop();current=-1;seek.value=shot.start;positions.set(project,shot.start);status.textContent='Shot '+(shot.index+1)+' selected. Play edit continues here.';};
  document.addEventListener('montara:music-shot-focus',focusShot);
  const finish=()=>{stop();seek.value=seek.min;status.textContent='Review finished.';};
  const playAt=async (time,nextIndex)=>{
    const token=++serial;let index=nextIndex ?? shotAt(time);
    if(index<0){time=doc.shots[0].start;index=0;}
    const buffered=nextIndex!==undefined && deckLoads.get(standby)?.index===index && deckLoads.get(standby)?.ready && standby.readyState>=2;
    starting=true;button.textContent='Pause edit';status.textContent='Preparing shot '+(index+1)+'…';
    // At a warm cut, leave the audio clock running and the old picture
    // visible until the predecoded next deck is playing. Never blank src.
    if(!buffered){sound.pause();video.pause();}
    try{
      const [src]=await Promise.all([prepare(index),masterReady,...(nextIndex===undefined?[prepare(index+1),prepare(index+2)]:[])]);
      if(disposed||token!==serial||!wanted)return;
      const nextDeck=buffered?standby:(current<0?video:standby);
      await loadDeck(nextDeck,index,src);
      if(disposed||token!==serial||!wanted)return;
      if(nextIndex===undefined && nextDeck===video)await prime(index+1);
      if(disposed||token!==serial||!wanted)return;
      let actual=buffered?Math.max(time,Math.min(sound.currentTime,doc.shots[index].end-1/doc.fps)):time;
      if(!buffered){
        sound.currentTime=actual;
        // Metadata alone does not mean the absolute master seek has finished.
        // Never let the picture run against a seeking, stationary song clock.
        if(sound.seeking)await new Promise((resolve,reject)=>{
          const timer=setTimeout(()=>{sound.onseeked=null;reject(new Error('Master seek timed out.'));},10000);
          sound.onseeked=()=>{clearTimeout(timer);sound.onseeked=null;resolve();};
          if(!sound.seeking){clearTimeout(timer);sound.onseeked=null;resolve();}
        });
        if(disposed||token!==serial||!wanted)return;
        await sound.play();
        if(disposed||token!==serial||!wanted){sound.pause();return;}
        actual=sound.currentTime;
      }
      nextDeck.currentTime=Math.max(0,actual-doc.shots[index].start);
      await nextDeck.play();
      if(disposed||token!==serial||!wanted){nextDeck.pause();return;}
      if(nextDeck!==video){const old=video;video=nextDeck;standby=old;video.hidden=false;old.hidden=true;old.pause();}
      else video.hidden=false;
      current=index;starting=false;if(sound.paused)resumeAudio();
      status.textContent='Playing shot '+(index+1)+' of '+doc.shots.length;button.textContent='Pause edit';
      prime(index+1).catch(error=>{if(!disposed&&wanted&&error.name!=='AbortError')status.textContent=error.message;});
      prepare(index+2).catch(()=>{});prepare(index+3).catch(()=>{});
      for(const [old,task]of loaded)if(old<index-1||old>index+3){loaded.delete(old);task.then(url=>{if(url)URL.revokeObjectURL(url);}).catch(()=>{});}
    }catch(error){if(token===serial){stop();status.textContent=error.message;}}
  };
  button.onclick=()=>{if(wanted)stop();else{wanted=true;playAt(Number(seek.value));}};
  seek.oninput=()=>{if(wanted)playAt(Number(seek.value));else{sound.currentTime=Number(seek.value);}};
  sound.ontimeupdate=()=>{
    // pause()/seek/ended can queue one last event from the previous shot.
    // It must never start another transition while loading or after Stop.
    if(disposed||!wanted||starting)return;
    seek.value=sound.currentTime;
    if(current>=0 && sound.currentTime>=doc.shots[current].end){
      if(current===doc.shots.length-1)finish();
      else playAt(doc.shots[current+1].start,current+1);
    }else if(wanted && !sound.paused && !sound.seeking && !video.paused && !video.seeking && sound.currentTime>=doc.shots[current].start && Math.abs(video.currentTime-(sound.currentTime-doc.shots[current].start))>.15){
      video.currentTime=Math.max(0,sound.currentTime-doc.shots[current].start);
    }
  };
  const clockTimer=typeof setInterval==='function'?setInterval(()=>sound.ontimeupdate(),30):null;
  const resumeAudio=()=>sound.play().catch(error=>{if(error.name!=='AbortError'&&wanted){stop();status.textContent=error.message;}});
  for(const deck of [video,standby]){
    deck.onended=()=>{if(deck===video&&wanted&&!starting&&!disposed){if(sound.currentTime<doc.shots[current].end-.04){if(sound.paused)resumeAudio();return;}if(current<doc.shots.length-1)playAt(doc.shots[current+1].start,current+1);else finish();}};
    deck.onwaiting=()=>{if(deck===video&&wanted&&!starting){sound.pause();status.textContent='Buffering shot '+(current+1)+'…';}};
    deck.onplaying=()=>{if(deck===video&&wanted&&!starting&&sound.paused)resumeAudio();};
  }
  const pauseForEdit=event=>{if(event.target.closest('.cut-shot,.cut-handle') || (event.target.closest('button')&&!panel.contains(event.target)))stop();};
  document.addEventListener('pointerdown',pauseForEdit,true);
  stageReviewCleanup=()=>{disposed=true;stop();positions.set(project,Number(seek.value));if(warmTimer!==null)clearTimeout(warmTimer);if(clockTimer!==null)clearInterval(clockTimer);document.removeEventListener('montara:music-shot-focus',focusShot);document.removeEventListener('pointerdown',pauseForEdit,true);for(const deck of [video,standby]){deckLoads.get(deck)?.cancel?.();deck.removeAttribute('src');deck.load();}sound.removeAttribute('src');sound.load();for(const task of loaded.values())task.then(url=>{if(url)URL.revokeObjectURL(url);}).catch(()=>{});};
}
function renderMusicCuts(){
  stageReviewCleanup?.();stageReviewCleanup=null;
  const host=$('#musicCuts');if(!musicTimeline?.shots.length)return;const scroll=host.querySelector('.cut-scroll')?.scrollLeft || 0;host.replaceChildren(makeCutTrack(musicTimeline,{start:musicTimeline.shots[0].start,end:musicTimeline.shots.at(-1).end},'Video cuts',shot=>openMusicShot(shot.index)));mountStageReview(host,musicTimeline);const track=host.querySelector('.cut-scroll');if(track)track.scrollLeft=scroll;
}
const musicShotWarm=new Map();
let activeMusicShotToken=null;
function musicShotWarmKey(index){return state.projectId+':'+(musicTimeline?.revision || '')+':'+index;}
function warmMusicShot(index){
  if(!musicTimeline?.revision)return null;
  const key=musicShotWarmKey(index);
  if(musicShotWarm.has(key))return musicShotWarm.get(key);
  const request=api('/edit/shot?index='+index);
  musicShotWarm.set(key,request);
  while(musicShotWarm.size>3)musicShotWarm.delete(musicShotWarm.keys().next().value);
  request.catch(()=>musicShotWarm.delete(key));
  return request;
}
document.addEventListener('pointerover',event=>{
  const button=event.target.closest?.('#frameGrid .shot-edit');
  if(button)warmMusicShot(Number(button.closest('.frame').dataset.index));
});
async function openMusicShot(index){
  if(typeof musicShotOpening!=='undefined'){if(musicShotOpening)return;musicShotOpening=true;}
  const token=Symbol('music-shot');activeMusicShotToken=token;
  const releaseOpening=()=>{if(activeMusicShotToken===token){activeMusicShotToken=null;if(typeof musicShotOpening!=='undefined')musicShotOpening=false;}};
  const dialog=document.createElement('dialog');dialog.className='cut-dialog music-shot-editor';
  dialog.addEventListener('close',releaseOpening);
  const project=state.projectId, generation=work.generation;
  if(typeof CustomEvent==='function')document.dispatchEvent(new CustomEvent('montara:music-shot-focus',{detail:{project,index}}));
  const shot=musicTimeline?.shots?.find(s=>s.index===index);if(shot)(globalThis.montaraStageReviewPositions ||= new Map()).set(project,shot.start);
  const card=document.querySelector('#frameGrid [data-index="'+index+'"] .thumb img');
  const placeholder=document.createElement('div');placeholder.className='music-shot-loading-picture';
  if(card?.complete&&card.naturalWidth&&card.currentSrc){
    const photo=document.createElement('img');photo.src=card.currentSrc;photo.alt='Saved shot preview';placeholder.append(photo);
  }
  const loading=document.createElement('p');loading.className='hint music-shot-loading-status';loading.setAttribute('role','status');loading.textContent='Opening Edit…';placeholder.append(loading);
  dialog.innerHTML='<h3>Camera / viewpoint</h3><button type="button" class="btn ghost">Cancel</button>';
  dialog.querySelector('button').before(placeholder);
  dialog.querySelector('button').onclick=()=>{releaseOpening();dialog.close();};dialog.onclose=()=>dialog.remove();
  document.body.append(dialog);dialog.showModal();
  try{const details=warmMusicShot(index) || api('/edit/shot?index='+index);
    // The saved timeline already knows the exact edit revision. The Owner
    // bridge deduplicates this URL with the actual image request. If an
    // edit changed meanwhile, the old revision is rejected, never displayed.
    let warmFrame=null;
    if(globalThis.MONTARA_STAGE_CONTINUOUS_REVIEW===true&&musicTimeline?.project_id===project&&/^[a-f0-9]{20}$/.test(musicTimeline.revision)){
      warmFrame=new Image();warmFrame.src='/api/v1/edit/shot/frame?'+new URLSearchParams({index,choice:0,revision:musicTimeline.revision});
    }
    let doc=structuredClone(await details);
    if(!dialog.open||project!==state.projectId||generation!==work.generation||doc.project_id!==project){if(dialog.open)dialog.close();return;}
    loading.textContent=doc.choices[0]?.kind==='photo'?'Loading photo…':'Loading camera view…';
    dialog.innerHTML='<form><h3>Camera / viewpoint</h3><label>Shot<select name="camera"></select></label><div class="music-flat" hidden></div><div class="music-performers" hidden></div><canvas class="music-spherical" role="img" aria-label="Drag the 360 picture to aim this shot" hidden style="max-width:100%;max-height:420px;width:auto;margin:auto;border:1px solid #f5f3ef;cursor:grab;touch-action:none"></canvas><label>Look left / right<input name="yaw" type="range" min="-180" max="180" step="0.1"></label><label>Look up / down<input name="pitch" type="range" min="-45" max="45" step="0.1"></label><label>Zoom / field of view<input name="fov" type="range" min="30" max="300" step="0.1"></label><label class="shot-toggle"><input type="checkbox" name="movement"><span>Camera Movement</span></label><label>Shot speed <output class="music-shot-speed-value">1×</output><input name="playback_speed" type="range" min="0.5" max="2" step="0.05" value="1"></label><p class="hint">Speed changes only this camera shot; the master song stays in time. Faster motion requires enough source footage.</p><p class="hint music-sphere-hint">360 controls affect this shot only. Preview or render after saving.</p><p class="cut-error" role="status" aria-live="polite"></p><div class="actions"><button type="button">Cancel</button><button class="btn primary">Save shot</button></div></form>';
    const field=n=>dialog.querySelector(`[name="${n}"]`);doc.choices.forEach((c,i)=>field('camera').add(new Option(c.label,i)));field('yaw').value=(((Number(doc.pose.yaw)||0)+180)%360+360)%360-180;field('pitch').value=doc.pose.pitch||0;field('fov').value=doc.pose.fov||95;field('movement').checked=doc.movement===true;field('playback_speed').value=doc.playback_speed ?? 1;field('playback_speed').oninput=()=>{dialog.querySelector('.music-shot-speed-value').textContent=Number(field('playback_speed').value).toFixed(2).replace(/0+$/,'').replace(/\.$/,'')+'×';};field('playback_speed').oninput();let flatUI=null;const sphericalImage=new Image(),sphereTarget=dialog.querySelector('.music-spherical');
    let sphereDrawRequest=0;const drawSphere=()=>{if(sphereDrawRequest)return;sphereDrawRequest=requestAnimationFrame(()=>{sphereDrawRequest=0;if(!doc.choices[Number(field('camera').value)].spherical || !sphericalImage.naturalWidth)return;try{const picture=sphereRenderer().draw(sphericalImage,{hd:true,yaw:Number(field('yaw').value),pitch:Number(field('pitch').value),fov:Number(field('fov').value),aspect:doc.platform==='reel'&&!doc.reel_contain?9/16:16/9,projection:['megaview','ultrawide','crystal_ball','tiny_planet'].includes(doc.choices[Number(field('camera').value)].pose?.projection_preset)?'sg':'flat'});if(sphereTarget.width!==picture.width||sphereTarget.height!==picture.height){sphereTarget.width=picture.width;sphereTarget.height=picture.height;}sphereTarget.getContext('2d').drawImage(picture,0,0);sphereTarget.dataset.ready='1';placeholder.hidden=true;}catch(error){dialog.querySelector('.cut-error').textContent=error.message;}});};
    sphericalImage.onload=drawSphere;
    sphericalImage.onerror=()=>{if(Number(field('camera').value)===0){placeholder.hidden=false;loading.textContent='Could not load the 360 camera frame. Select a camera to retry.';}else dialog.querySelector('.cut-error').textContent='Could not load this 360 camera frame.';};
    ['yaw','pitch','fov'].forEach(n=>field(n).oninput=drawSphere);
    sphereTarget.onpointerdown=e=>{if(e.button!==0)return;e.preventDefault();sphereTarget.setPointerCapture(e.pointerId);const start={x:e.clientX,y:e.clientY,yaw:Number(field('yaw').value),pitch:Number(field('pitch').value)};sphereTarget.onpointermove=move=>{field('yaw').value=((start.yaw-(move.clientX-start.x)*.35+540)%360)-180;field('pitch').value=Math.max(-45,Math.min(45,start.pitch+(move.clientY-start.y)*.25));drawSphere();};sphereTarget.onpointerup=sphereTarget.onpointercancel=()=>{sphereTarget.onpointermove=null;};};sphereTarget.onwheel=e=>{e.preventDefault();field('fov').value=Math.max(30,Math.min(Number(field('fov').max),Number(field('fov').value)+(e.deltaY>0?3:-3)));drawSphere();};
    sphereTarget.tabIndex=0;sphereTarget.setAttribute('aria-label','360 framing: drag or use arrow keys to aim, plus or minus to zoom');
    sphereTarget.onkeydown=event=>{
      if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-'].includes(event.key))return;
      event.preventDefault();
      if(event.key==='ArrowLeft'||event.key==='ArrowRight')field('yaw').value=((Number(field('yaw').value)+(event.key==='ArrowLeft'?-3:3)+540)%360)-180;
      else if(event.key==='ArrowUp'||event.key==='ArrowDown')field('pitch').value=Math.max(Number(field('pitch').min),Math.min(Number(field('pitch').max),Number(field('pitch').value)+(event.key==='ArrowUp'?3:-3)));
      else field('fov').value=Math.max(Number(field('fov').min),Math.min(Number(field('fov').max),Number(field('fov').value)+(event.key==='-'?3:-3)));
      drawSphere();
    };
    // Saved musicians are reusable shot-local viewpoints, never a command
    // to redistribute the rest of the song. Labels are visible UI: English.
    const musicians=dialog.querySelector('.music-performers');
    musicians.innerHTML='<label class="shot-toggle"><input type="checkbox" name="markMusician"><span>Save View</span></label><label class="music-name" hidden>View name<input name="rememberMusician" type="text" maxlength="40" placeholder="Guitar, piano, singer…"></label><div class="music-view-buttons"></div>';
    field('markMusician').onchange=()=>{musicians.querySelector('.music-name').hidden=!field('markMusician').checked;};
    const stabilizationToggle=document.createElement('label');
    stabilizationToggle.className='shot-toggle';
    stabilizationToggle.innerHTML='<input type="checkbox" name="stabilization"><span>Stabilization</span>';
    stabilizationToggle.title='Reduce physical camera shake in this shot';
    field('movement').closest('label').after(stabilizationToggle);
    let stabilizationTouched=false;
    field('stabilization').onchange=()=>{
      stabilizationTouched=true;
    };
    const updateStabilization=()=>{
      stabilizationTouched=false;
      const selected=doc.choices[Number(field('camera').value)];
      const available=doc.stabilization_supported===true && selected?.kind==='moving' && !selected.spherical;
      const photo=selected?.kind==='photo';
      field('playback_speed').closest('label').hidden=photo;
      field('playback_speed').disabled=photo;
      if(photo){field('playback_speed').value=1;field('playback_speed').oninput();}
      stabilizationToggle.hidden=!available;field('stabilization').disabled=!available;
      field('stabilization').checked=available&&selected.stabilization===true;
    };
    const buttons=musicians.querySelector('.music-view-buttons');
    const choices=doc.choices || [];
    const viewNames=doc.saved_views || [];
    let selectedViewName='';
    const applyRemembered=(saved)=>{
      const camera=choices.findIndex(c=>c.source_path===saved.source_path &&
        !!c.spherical===!!saved.spherical_shot);
      if(camera<0){dialog.querySelector('.cut-error').textContent='This musician view is not available at this shot time.';return;}
      selectedViewName=saved.name;
      field('camera').value=String(camera);
      update();updateStabilization();
      field('movement').checked=saved.motion_enabled===true;
      if(saved.spherical_shot){
        const pose=saved.spherical_shot;
        for(const key of ['yaw','pitch','fov']){
          const value=Number(pose[key] ?? (key==='fov'?95:0));
          field(key).value=key==='yaw' ? (((value+180)%360+360)%360-180) : value;
        }
        drawSphere();
      }else if(saved.flat_framing){
        flatUI?.set(saved.flat_framing);
      }
      curve=structuredClone(saved.spherical_shot?.curve || []);
      keyframeEnabled.checked=saved.spherical_shot?.type==='recorded_move' && curve.length>=2;
      renderKeyframes();refreshKeyframeVisibility();
      dialog.querySelector('.cut-error').textContent='';
    };
    for(const saved of viewNames){
      const button=document.createElement('button');
      button.type='button';button.className='btn ghost small';
      button.textContent=saved.name;
      button.title='Use this saved view in this shot only';
      button.onclick=()=>{showFraming();applyRemembered(saved);positionReview();};
      buttons.append(button);
    }
    const performerSettings=()=>field('markMusician').checked && field('rememberMusician').value.trim()
      ? {remember_musician:field('rememberMusician').value.trim()} : {};
    const configureProjection=()=>{
      const pose=doc.choices[Number(field('camera').value)]?.pose || {};
      const preset=pose.projection_preset || 'linear';
      field('pitch').min=preset==='tiny_planet'?-90:-45;field('pitch').max=preset==='tiny_planet'?90:45;
      const wide=['megaview','ultrawide','crystal_ball'].includes(preset);
      field('fov').min=preset==='tiny_planet'?220:preset==='dewarp'?70:30;
      field('fov').max=preset==='tiny_planet'?300:preset==='dewarp'?100:wide?170:110;
    };
    const frameUrl=choice=>'/api/v1/edit/shot/frame?'+new URLSearchParams({index,choice,revision:doc.revision});
    const update=()=>{placeholder.hidden=Number(field('camera').value)!==0;configureProjection();const choice=Number(field('camera').value),sphere=doc.choices[choice].spherical,photo=doc.choices[choice].kind==='photo';loading.textContent=photo?'Loading photo…':'Loading camera view…';dialog.querySelector('h3').textContent=photo?'Photo / framing':'Camera / viewpoint';['yaw','pitch','fov'].forEach(n=>field(n).closest('label').hidden=!sphere||n!=='fov');dialog.querySelector('.music-flat').hidden=sphere;musicians.hidden=doc.platform!=='youtube';sphereTarget.hidden=!sphere;if(sphere){delete sphereTarget.dataset.ready;sphericalImage.src=frameUrl(choice);}dialog.querySelector('.music-sphere-hint').hidden=!sphere;
      if(!sphere){flatUI ||= mountFlatCamera(dialog.querySelector('.music-flat'),choice===0?doc.framing:{},{aspect:doc.platform==='reel'?9/16:null,contain:doc.reel_contain,compactControls:true,qualityWarning:doc.platform==='youtube'});flatUI.setSourceQuality(null);flatUI.setImage(frameUrl(choice),doc.choices[choice].kind);
        if(doc.platform==='youtube')musicOriginalQuality(doc.choices[choice]).then(quality=>{
          if(dialog.open&&Number(field('camera').value)===choice)
            flatUI?.setSourceQuality(quality?{...quality,movement:doc.choices[choice].movement}:null);
        });
        const img=dialog.querySelector('.music-flat .flat-frame img');
        img.addEventListener('load',()=>{if(Number(field('camera').value)===choice)placeholder.hidden=true;},{once:true});
        img.addEventListener('error',()=>{if(Number(field('camera').value)===choice){placeholder.hidden=true;dialog.querySelector('.cut-error').textContent=photo?'Could not load this photo. Select it again to retry.':'Could not load this camera frame.';}},{once:true});
        if(img.complete&&img.naturalWidth)placeholder.hidden=true;
      }
    };
    field('camera').onchange=()=>{selectedViewName='';
      const selected=choices[Number(field('camera').value)] || {};
      configureProjection();
      ['yaw','pitch','fov'].forEach(key=>{
        const value=Number(selected.pose?.[key] ?? (key==='fov'?95:0));
        field(key).value=key==='yaw' ? (((value+180)%360+360)%360-180) : value;
      });
      field('movement').checked=selected.movement===true;
      // Mount the newly selected camera's controls before restoring its crop.
      update();updateStabilization();
      if(selected.spherical)drawSphere();
      else flatUI?.set(selected.framing || {zoom:1,x:.5,y:.5});
    };
    update();updateStabilization();
    const framing=()=>doc.choices[Number(field('camera').value)].spherical
      ? {yaw:Number(field('yaw').value),pitch:Number(field('pitch').value),fov:Number(field('fov').value)}
      : {flat_framing:flatUI?.get()};
    const initialFraming=JSON.stringify(framing());
    const keyframes=document.createElement('details');keyframes.className='music-keyframes';
    keyframes.innerHTML='<summary>Movement keyframes</summary><label><input type="checkbox" name="useKeyframes"> Use keyframes for this 360 shot</label><div class="music-keyframe-rows"></div><button type="button" class="btn ghost small">Add keyframe at preview time</button><p class="hint">Times are relative to this shot. Include start and end. Camera turns are limited to 40° per second.</p>';
    musicians.after(keyframes);
    const keyframeEnabled=keyframes.querySelector('input');
    let curve=structuredClone(doc.pose?.curve || []);
    keyframeEnabled.checked=doc.pose?.type==='recorded_move' && curve.length>=2;
    const duration=()=>currentCutDocument?.shots?.[index]
      ? currentCutDocument.shots[index].end-currentCutDocument.shots[index].start
      : musicTimeline.shots[index].end-musicTimeline.shots[index].start;
    const renderKeyframes=()=>{
      const rows=keyframes.querySelector('.music-keyframe-rows');rows.replaceChildren();
      curve.forEach((frame,i)=>{
        const row=document.createElement('div');row.className='music-keyframe-row';
        for(const key of ['t','yaw','pitch','fov']){
          const label=document.createElement('label');label.textContent=key==='t'?'Time (s)':key;
          const input=document.createElement('input');input.type='number';input.step='any';input.required=true;input.value=frame[key];
          input.setAttribute('aria-label',`Keyframe ${i+1} ${key}`);
          input.onchange=()=>{frame[key]=Number(input.value);};label.append(input);row.append(label);
        }
        const remove=document.createElement('button');remove.type='button';remove.textContent='Remove';
        remove.onclick=()=>{curve.splice(i,1);renderKeyframes();};row.append(remove);rows.append(row);
      });
    };
    keyframeEnabled.onchange=()=>{
      if(keyframeEnabled.checked)field('movement').checked=true;
      if(keyframeEnabled.checked && curve.length<2){const pose=framing();curve=[{t:0,...pose},{t:duration(),...pose}];}
      renderKeyframes();
    };
    keyframes.querySelector('button').onclick=()=>{
      const t=Math.max(0,Math.min(duration(),reviewVideo.currentTime));
      if(!keyframeEnabled.checked){keyframeEnabled.checked=true;keyframeEnabled.onchange();}
      if(curve.length>=32){dialog.querySelector('.cut-error').textContent='Use at most 32 movement keyframes.';return;}
      const frame={t,...framing()},old=curve.findIndex(f=>Math.abs(f.t-t)<.05);
      if(old>=0)curve[old]=frame;else curve.push(frame);
      curve.sort((a,b)=>a.t-b.t);renderKeyframes();
    };
    const refreshKeyframeVisibility=()=>{keyframes.hidden=!doc.choices[Number(field('camera').value)]?.spherical;};
    const cameraKeyframeChange=field('camera').onchange;
    field('camera').onchange=()=>{cameraKeyframeChange();curve=structuredClone(doc.choices[Number(field('camera').value)]?.pose?.curve||[]);keyframeEnabled.checked=curve.length>=2;renderKeyframes();refreshKeyframeVisibility();};
    renderKeyframes();refreshKeyframeVisibility();

    // Video Cuts is the existing timeline, enlarged in this shot editor.
    // No frame thumbnails: one continuous horizontal track with draggable
    // boundaries. Each successful server edit is revision-checked.
    const zoomArea=document.createElement('section');
    zoomArea.className='music-cut-zoom';
    zoomArea.innerHTML='<div class="music-cut-zoom-heading"><strong>Video cuts</strong><label>Horizontal zoom <input type="range" min="8" max="80" step="4" value="32" aria-label="Video cuts horizontal zoom"></label><output></output></div><div class="music-cut-zoom-content"></div><p class="hint music-cut-zoom-status" role="status">Drag a divider to lengthen one shot and shorten the next. Scroll sideways to navigate.</p>';
    const review=document.createElement('section');
    review.className='music-shot-playback';
    const reviewVideo=document.createElement('video');
    reviewVideo.controls=false;
    reviewVideo.playsInline=true;
    reviewVideo.preload='none';
    reviewVideo.className='music-inline-video';
    reviewVideo.setAttribute('aria-label','Playback of the current edit shot');
    const playButton=document.createElement('button');
    playButton.type='button';
    playButton.className='btn ghost small music-shot-play-toggle';
    playButton.textContent='Play preview';
    const reviewSeek=document.createElement('input');
    reviewSeek.type='range';reviewSeek.min=0;reviewSeek.max=1;reviewSeek.step=.01;reviewSeek.value=0;
    reviewSeek.setAttribute('aria-label','Shot preview position');
    const reviewTime=document.createElement('output');
    reviewTime.className='music-shot-playback-time';reviewTime.textContent='00:00.00';
    const reviewHint=document.createElement('p');
    reviewHint.className='hint';
    const savedHint=doc.draft_preview?'Preview shows your current unsaved changes with master audio. Drag the image to adjust the framing.':'Preview plays the saved shot with master audio. Drag the image to edit framing; save before previewing changes.';
    reviewHint.textContent=savedHint;
    let previewMode=false,previewSource=null,playToken=0,cancelPreviewLoad=null,draftBlob=null,draftKey=null;
    let savedDraftKey=null,previewWarmTimer=null;
    const clearDraftBlob=()=>{if(draftBlob)URL.revokeObjectURL(draftBlob);draftBlob=null;draftKey=null;};
    const draftPayload=()=>{
      const crop=framing(), performers=performerSettings();
      if(selectedViewName)performers.selected_musician_view=selectedViewName;
      const keyframeChange=keyframeEnabled.checked || !!doc.pose?.curve;
      const choice=Number(field('camera').value);
      const movementOnly=!keyframeChange && doc.platform==='youtube' && choice===0 &&
        !Object.keys(performers).length && JSON.stringify(crop)===initialFraming;
      return {project_id:doc.project_id,revision:doc.revision,index,choice,apply_to_source:false,
        edit_component:movementOnly?'movement':'framing',movement:field('movement').checked,
        ...(doc.stabilization_supported&&stabilizationTouched&&!field('stabilization').disabled?{stabilization:field('stabilization').checked}:{}),
        playback_speed:Number(field('playback_speed').value),
        ...(movementOnly?{}:{...crop,...performers,...(keyframeChange&&!keyframes.hidden?{motion_keyframes:keyframeEnabled.checked?curve:[]}:{} )})};
    };
    const sphereViewport=document.createElement('div');sphereViewport.className='music-edit-viewport sphere-viewport';
    sphereTarget.before(sphereViewport);sphereViewport.append(sphereTarget);
    const activeFraming=()=>doc.choices[Number(field('camera').value)]?.spherical
      ? sphereViewport : dialog.querySelector('.music-flat');
    const showFraming=()=>{
      playToken++;previewMode=false;cancelPreviewLoad?.();reviewVideo.pause();reviewVideo.hidden=true;
      playButton.textContent='Play preview';
    };
    playButton.onclick=async()=>{
      if(cancelPreviewLoad){showFraming();return;}
      if(previewMode&&!reviewVideo.paused){reviewVideo.pause();return;}
      if(!doc.draft_preview&&(!previewSource||Number(field('camera').value)!==0))return;
      const token=++playToken;previewMode=true;playButton.textContent='Preparing preview…';
      try{
        if(doc.draft_preview && (!previewSource || JSON.stringify(draftPayload())!==savedDraftKey)){
          const payload=draftPayload(),key=JSON.stringify(payload);
          if(key!==draftKey||!draftBlob){
            const controller=new AbortController();
            const deadline=setTimeout(()=>controller.abort(),90000);
            cancelPreviewLoad=()=>{clearTimeout(deadline);controller.abort();cancelPreviewLoad=null;};
            reviewHint.textContent='Rendering current shot settings…';
            const response=await fetch('/api/v1/edit/shot/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:key,signal:controller.signal});
            if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.error?.message||data.error||'Preview could not be prepared ('+response.status+').');}
            if(!(response.headers.get('Content-Type')||'').startsWith('video/mp4'))throw new Error('Preview did not return video.');
            const blob=await response.blob();clearTimeout(deadline);
            if(token!==playToken||!dialog.open)return;
            cancelPreviewLoad=null;
            clearDraftBlob();draftBlob=URL.createObjectURL(blob);draftKey=key;
            reviewVideo.preload='auto';reviewVideo.src=draftBlob;
          }
          if(token!==playToken||!dialog.open)return;
          reviewHint.textContent=savedHint;
        } else if(reviewVideo.getAttribute('src')!==previewSource){
          await new Promise((resolve,reject)=>{
            const timeout=setTimeout(()=>failed(),30000);
            const cleanup=()=>{clearTimeout(timeout);reviewVideo.removeEventListener('loadedmetadata',ready);reviewVideo.removeEventListener('error',failed);cancelPreviewLoad=null;};
            const ready=()=>{cleanup();resolve();};const failed=()=>{cleanup();reject(new Error('Preview unavailable.'));};
            reviewVideo.addEventListener('loadedmetadata',ready);reviewVideo.addEventListener('error',failed);
            cancelPreviewLoad=()=>{cleanup();reviewVideo.src='';reviewVideo.removeAttribute('src');reviewVideo.load();reject(new Error('Preview cancelled'));};
            // The authenticated Owner bridge resolves the private blob.
            reviewVideo.preload='auto';reviewVideo.src=previewSource;
            if(reviewVideo.readyState>=1)ready();
          });
        }
        if(token!==playToken||!dialog.open)return;
        if(reviewVideo.ended)reviewVideo.currentTime=0;
        placeholder.hidden=true;reviewVideo.hidden=false;await reviewVideo.play();
      }catch(error){if(token===playToken){showFraming();reviewHint.textContent=error.message;}}
    };
    reviewVideo.addEventListener('play',()=>{playButton.textContent='Pause preview';});
    reviewVideo.addEventListener('pause',()=>{playButton.textContent='Play preview';});
    reviewVideo.addEventListener('ended',()=>{playButton.textContent='Play preview';});
    reviewSeek.oninput=()=>{if(Number.isFinite(reviewVideo.duration))reviewVideo.currentTime=Number(reviewSeek.value);};
    reviewVideo.addEventListener('timeupdate',()=>{reviewSeek.value=reviewVideo.currentTime;});
    reviewVideo.addEventListener('loadedmetadata',()=>{reviewSeek.max=reviewVideo.duration;});
    const transport=document.createElement('div');transport.className='music-inline-transport';
    const reviewVolume=document.createElement('input');reviewVolume.type='range';reviewVolume.min=0;reviewVolume.max=1;reviewVolume.step=.05;reviewVolume.value=reviewVideo.volume;reviewVolume.className='music-preview-volume';reviewVolume.setAttribute('aria-label','Preview volume');reviewVolume.oninput=()=>{reviewVideo.volume=Number(reviewVolume.value);};
    transport.append(playButton,reviewSeek,reviewTime,reviewVolume);review.append(transport,reviewHint);
    reviewVideo.hidden=true;
    const positionReview=()=>{
      const sphere=doc.choices[Number(field('camera').value)]?.spherical;
      sphereViewport.hidden=!sphere;
      const host=sphere?sphereViewport:dialog.querySelector('.music-flat .flat-frame');
      if(host){host.classList.add('music-edit-viewport');host.append(reviewVideo,placeholder);placeholder.classList.add('in-viewport');}
      activeFraming().after(review,zoomArea);
      playButton.disabled=!doc.draft_preview&&(!previewSource||Number(field('camera').value)!==0);
      reviewHint.textContent=doc.draft_preview||Number(field('camera').value)===0?savedHint:'Save the selected camera to preview it.';
    };
    dialog.addEventListener('pointerdown',event=>{
      if(previewMode&&event.target.closest('.music-edit-viewport,.flat-zoom-row'))showFraming();
    },true);
    dialog.addEventListener('keydown',event=>{if(previewMode&&event.target.closest('.music-edit-viewport')&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-'].includes(event.key))showFraming();},true);
    dialog.addEventListener('input',event=>{
      if(previewMode&&(event.target.closest('.flat-camera')||['yaw','pitch','fov','movement','playback_speed','markMusician','rememberMusician','useKeyframes','stabilization'].includes(event.target.name)))showFraming();
    },true);
    const previousCameraChange=field('camera').onchange;
    field('camera').onchange=()=>{
      showFraming();previousCameraChange?.();positionReview();
    };
    const reviewThumb=document.querySelector('#frameGrid [data-index="'+index+'"] .thumb');
    const fullPreview=url=>{const value=new URL(url,location.href);value.searchParams.delete('ready');value.searchParams.set('full','1');return value.pathname+value.search;};
    previewSource=reviewThumb?.dataset.preview?fullPreview(reviewThumb.dataset.preview):null;
    positionReview();
    const loadingPhoto=placeholder.querySelector('img');
    if(loadingPhoto?.naturalWidth){
      const host=placeholder.parentElement;host.style.aspectRatio=loadingPhoto.naturalWidth+'/'+loadingPhoto.naturalHeight;
      const sourceImage=host.querySelector(':scope > img');
      sourceImage?.addEventListener('load',()=>{host.style.aspectRatio='';},{once:true,capture:true});
    }
    const zoomControl=zoomArea.querySelector('input');
    const zoomContents=zoomArea.querySelector('.music-cut-zoom-content');
    const zoomOutput=zoomArea.querySelector('output');
    const zoomStatus=zoomArea.querySelector('.music-cut-zoom-status');
    let currentCutDocument=musicTimeline;
    let focusAt=null;
    const renderZoom=()=>{
      if(!currentCutDocument?.shots?.length)return;
      const shots=currentCutDocument.shots;
      const whole={start:shots[0].start,end:shots.at(-1).end};
      const zoom=Number(zoomControl.value);
      const track=makeCutTrack(currentCutDocument,whole,'',()=>{},{
        pxPerSecond:zoom,statusEl:zoomStatus,
        onSaved:saved=>{
          currentCutDocument=saved;renderZoom();
          showFraming();previewSource=null;playButton.disabled=true;reviewVideo.src='';
          // The old preview encoded the previous durations. Do not play it
          // as though it represented the new boundary.
          reviewVideo.removeAttribute('src');
          reviewVideo.load();
          reviewHint.textContent='Cut saved. Refreshing the updated motion preview…';
          if(doc.draft_preview){
            clearDraftBlob();
            api('/edit/shot?index='+index).then(latest=>{
              if(!dialog.open)return;
              const current=doc.choices[Number(field('camera').value)];
              const match=latest.choices.map((c,i)=>({c,i})).filter(({c})=>c.source_path===current.source_path&&c.label===current.label&&JSON.stringify(c.pose||{})===JSON.stringify(current.pose||{})&&JSON.stringify(c.framing||{})===JSON.stringify(current.framing||{}));
              if(latest.project_id!==doc.project_id||match.length!==1)throw new Error('Camera selection changed with the cut. Reopen Edit.');
              doc=latest;field('camera').value=String(match[0].i);positionReview();
              reviewHint.textContent='Cut saved. Play preview to see the current edit.';
            }).catch(error=>{reviewHint.textContent=error.message;});
            return;
          }
          refreshMusicReview(index).then(()=>{
            const thumb=document.querySelector('#frameGrid [data-index="'+index+'"] .thumb');
            if(thumb?.dataset.preview && dialog.open){
              previewSource=fullPreview(thumb.dataset.preview);
              positionReview();
              reviewHint.textContent='Press Play preview to review the updated cut.';
            }
          }).catch(error=>{reviewHint.textContent='Preview not ready: '+error.message;});
        }
      });
      track.querySelector('strong')?.remove();
      zoomContents.replaceChildren(track);
      const indicator=document.createElement('i');
      indicator.className='music-cut-playhead';
      indicator.setAttribute('aria-hidden','true');
      track.querySelector('.cut-bed').append(indicator);
      const viewport=track.querySelector('.cut-scroll');
      const centre=focusAt ?? (shots[index]?.start ?? whole.start);
      requestAnimationFrame(()=>{
        if(dialog.open){
          zoomOutput.textContent=Math.max(1,Math.round(viewport.clientWidth/zoom))+'s visible';
          viewport.scrollLeft=Math.max(0,(centre-whole.start)*zoom-viewport.clientWidth*.38);
        }
      });
    };
    const updatePlaybackMarker=()=>{
      if(!currentCutDocument?.shots?.length)return;
      const shots=currentCutDocument.shots;
      const shot=shots[index];
      if(!shot)return;
      const length=shots.at(-1).end-shots[0].start;
      if(length<=0)return;
      // Review clips may be shorter than a shot. Do not stretch three
      // seconds of playback across the whole shot's timeline.
      const second=shot.start+Math.max(0,Math.min(shot.end-shot.start,reviewVideo.currentTime));
      const pos=(second-shots[0].start)/length;
      const line=zoomContents.querySelector('.music-cut-playhead');
      if(line)line.style.left=(pos*100)+'%';
      reviewTime.textContent=new Date(Math.floor(reviewVideo.currentTime)*1000)
        .toISOString().slice(14,19)+'.'+String(Math.floor(reviewVideo.currentTime%1*100)).padStart(2,'0');
      const viewport=zoomContents.querySelector('.cut-scroll'),bed=zoomContents.querySelector('.cut-bed');
      if(!viewport||!bed||reviewVideo.paused)return;
      const x=pos*bed.getBoundingClientRect().width;
      if(x>viewport.scrollLeft+viewport.clientWidth-30 || x<viewport.scrollLeft+30)
        viewport.scrollLeft=Math.max(0,x-viewport.clientWidth*.38);
    };
    reviewVideo.addEventListener('timeupdate',updatePlaybackMarker);
    reviewVideo.addEventListener('loadedmetadata',updatePlaybackMarker);
    reviewVideo.addEventListener('seeked',updatePlaybackMarker);
    zoomControl.addEventListener('input',()=>{
      const viewport=zoomContents.querySelector('.cut-scroll');
      const bed=zoomContents.querySelector('.cut-bed');
      if(!viewport||!bed||!currentCutDocument?.shots?.length)return;
      const oldZoom=Number(zoomControl.dataset.previousZoom || 32);
      const zoom=Number(zoomControl.value);
      const start=currentCutDocument.shots[0].start;
      const duration=currentCutDocument.shots.at(-1).end-start;
      focusAt=start+(viewport.scrollLeft+viewport.clientWidth*.38)/oldZoom;
      // Percent-based cuts resize with the bed. Do not recreate 300+
      // handles on every slider tick; their pointer listeners stay live.
      bed.style.width=Math.max(650,Math.ceil(duration*zoom))+'px';
      zoomOutput.textContent=Math.max(1,Math.round(viewport.clientWidth/zoom))+'s visible';
      viewport.scrollLeft=Math.max(0,(focusAt-start)*zoom-viewport.clientWidth*.38);
      zoomControl.dataset.previousZoom=zoomControl.value;
    });
    if(!currentCutDocument)api('/edit/timeline?kind=music')
      .then(result=>{if(dialog.open){currentCutDocument=result;renderZoom();}})
      .catch(error=>{zoomStatus.textContent=error.message;});
    else renderZoom();
    const actions=dialog.querySelector('.actions');
    const defaultButton=document.createElement('button');
    defaultButton.type='button';defaultButton.className='btn ghost';
    defaultButton.textContent='Default';
    defaultButton.title='Restore the original shot settings before saving';
    actions.insertBefore(defaultButton,actions.querySelector('.primary'));
    defaultButton.onclick=()=>{
      field('camera').value='0';
      field('camera').onchange();
      for(const name of ['yaw','pitch','fov'])
        field(name).value=doc.pose?.[name] ?? (name==='fov'?95:0);
      if(!doc.choices[0]?.spherical)flatUI?.set(doc.framing||{zoom:1,x:.5,y:.5});
      else drawSphere();
      field('movement').checked=doc.movement===true;
      field('playback_speed').value=doc.playback_speed??1;
      field('playback_speed').oninput();
      field('markMusician').checked=false;
      field('rememberMusician').value='';
      field('markMusician').onchange();
      selectedViewName='';
      curve=structuredClone(doc.pose?.curve || []);keyframeEnabled.checked=curve.length>=2;renderKeyframes();
      dialog.querySelector('.cut-error').textContent='';
    };
    dialog.querySelector('.actions button[type=button]').onclick=()=>dialog.close();
    dialog.onclose=()=>{clearTimeout(previewWarmTimer);cancelAnimationFrame(sphereDrawRequest);showFraming();clearDraftBlob();reviewVideo.src='';reviewVideo.removeAttribute('src');reviewVideo.load();sphericalImage.src='';flatUI?.destroy();dialog.remove();};
    savedDraftKey=JSON.stringify(draftPayload());
    previewWarmTimer=setTimeout(()=>{
      if(dialog.open && previewSource && JSON.stringify(draftPayload())===savedDraftKey){
        reviewVideo.preload='auto';reviewVideo.src=previewSource;
      }
    },700);
    dialog.querySelector('form').onsubmit=async e=>{
      e.preventDefault();
      const choice=Number(field('camera').value);
      if(field('markMusician').checked && !field('rememberMusician').value.trim()){
        dialog.querySelector('.cut-error').textContent='Enter a musician or instrument name.';
        return;
      }
      const crop=framing(), performers=performerSettings();
      if(selectedViewName)performers.selected_musician_view=selectedViewName;
      const keyframeChange=keyframeEnabled.checked || !!doc.pose?.curve;
      const movementOnly=!keyframeChange && doc.platform==='youtube' && choice===0 &&
        !Object.keys(performers).length && JSON.stringify(crop)===initialFraming;
      const save=dialog.querySelector('button.primary');
      const originalLabel=save.textContent;
      save.disabled=true;
      save.textContent='Saving…';
      dialog.querySelector('.cut-error').textContent='Saving your shot…';
      try {
        const base=doc;
        const selected=base.choices[choice];
        // A roll changes edit_plan revision while this dialog is still open.
        // Never make the user manually reload just to update that token.
        // Retry once ONLY if exactly the same target shot/camera remains.
        const sameOriginal=(left,right)=>
          left?.project_id===right?.project_id &&
          left?.choices?.[0]?.source_path===right?.choices?.[0]?.source_path &&
          !!left?.choices?.[0]?.spherical===!!right?.choices?.[0]?.spherical &&
          JSON.stringify(left?.pose||{})===JSON.stringify(right?.pose||{}) &&
          JSON.stringify(left?.framing||{})===JSON.stringify(right?.framing||{}) &&
          left?.movement===right?.movement &&
          left?.stabilization===right?.stabilization &&
          Number(left?.playback_speed??1)===Number(right?.playback_speed??1);
        const persist=async(latest)=>{
          // Source path and visible name are not enough for two different
          // saved 360 viewpoints. Rebase only an exact unique camera recipe.
          const matches=latest.choices.map((camera,i)=>({camera,i})).filter(({camera})=>
            camera.source_path===selected.source_path &&
            camera.label===selected.label &&
            !!camera.spherical===!!selected.spherical &&
            JSON.stringify(camera.pose||{})===JSON.stringify(selected.pose||{}) &&
            JSON.stringify(camera.framing||{})===JSON.stringify(selected.framing||{}));
          if(matches.length!==1 || (movementOnly&&matches[0].i!==0))
            throw new Error('The selected camera/view changed. Reopen Edit to avoid overwriting another viewpoint.');
          const mapped=matches[0].i;
          const payload={
            project_id:latest.project_id,revision:latest.revision,index,
            ...(movementOnly?{}:{...crop,...performers,...(keyframeChange&&!keyframes.hidden?{motion_keyframes:keyframeEnabled.checked?curve:[]}:{} )}),
            edit_component:movementOnly?'movement':'framing',apply_to_source:false,
            movement:field('movement').checked,choice:mapped,
            ...(doc.stabilization_supported&&stabilizationTouched&&!field('stabilization').disabled?{stabilization:field('stabilization').checked}:{}),
            playback_speed:Number(field('playback_speed').value)
          };
          return showPatch('/edit/shot',payload);
        };
        try { await persist(base); }
        catch(error){
          if(!(error.status===409 && /reopen|changed|revision/i.test(error.message)))
            throw error;
          const latest=await api('/edit/shot?index='+index);
          if(!sameOriginal(base,latest))
            throw new Error('This shot was changed in another edit. Reopen Edit before saving to avoid overwriting it.');
          // The Engine still checks the newest revision atomically; if it
          // changes again, fail rather than retrying indefinitely.
          await persist(latest);
          doc=latest;
        }
      }catch(error){
        dialog.querySelector('.cut-error').textContent=
          error.status===409?'Another edit is in progress. Try Save again after it finishes.':
          error.message;
        save.textContent=originalLabel;
        save.disabled=false;
        return;
      }
      musicShotWarm.clear();
      save.textContent=originalLabel;
      dialog.close();
      const card=document.querySelector('#frameGrid [data-index="'+index+'"]');
      if(card){card.classList.add('updating-shot');const hint=card.querySelector('.hover-status');if(hint){hint.textContent='Saved · updating this preview…';hint.hidden=false;}}
      $('#musicCutStatus').textContent='Shot saved. Updating its preview…';
      try{await refreshEditedStageShot(index);await loadMusicCuts();}
      catch(error){toast('Shot saved. Could not refresh the review: '+error.message,true);}
      finally{card?.classList.remove('updating-shot');}
    };
    // The modal is already visible. Only the real camera frame is awaited.
  }catch(error){if(!dialog.open||project!==state.projectId)return;dialog.close();dialog.remove();$('#musicCutStatus').textContent=error.message;toast('Could not open Edit: '+error.message,true);}finally{releaseOpening();}
}
document.addEventListener('montara:show-scene',renderCutTimelines);

function previewMusicShot(index){return openMusicShot(index);}

async function refreshMusicReview(index){
  await refreshFrames(true,index);
  if(state.framesPending)pollFrames();
}
