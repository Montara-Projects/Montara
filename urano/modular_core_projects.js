'use strict';
(() => {
 const q=s=>document.querySelector(s);
 const panel=q('#coreProjectPanel'), list=q('#coreProjectList'), notice=q('#coreStatus');
 let context=null, project=null, activeJob=null, baseReview=null, features=new Set();
 const product=document.body.dataset.coreProduct==='true';
 const productPath=()=>'/api/product/projects/'+encodeURIComponent(project.id);
 async function productFetch(path,options={}){
  const res=await fetch(path,{credentials:'same-origin',cache:'no-store',...options});
  if(!res.ok)throw Error(res.status===409?'Your plan, quota or current job does not allow this action.':res.status===413?'File exceeds the local upload limit.':'Request failed ('+res.status+')');
  return res.json();
 }
 async function sources(){
  const rows=await productFetch(productPath()+'/sources');
  const list=q('#coreSourceList');list.replaceChildren();q('#coreFaders').replaceChildren();
  for(const [index,row] of rows.entries()){
   const item=document.createElement('li'),label=document.createElement('label'),input=document.createElement('input');
   input.type='checkbox';input.checked=true;input.dataset.id=row.id;input.dataset.kind=row.kind;
   label.append(input,document.createTextNode(' '+row.kind+' '+(index+1)+' · '+(row.size/1000000).toFixed(2)+' MB'));
   item.append(label);list.append(item);
   if(row.kind==='audio'){
    const group=document.createElement('div');group.dataset.source=row.id;
    const gain=document.createElement('input');gain.type='range';gain.min=-60;gain.max=12;gain.step=.5;gain.value=0;gain.dataset.role='fader';
    const mute=document.createElement('input');mute.type='checkbox';mute.dataset.role='mute';
    const level=document.createElement('span');level.textContent='0 dB';gain.oninput=()=>level.textContent=gain.value+' dB';
    group.append('Audio '+(index+1)+' ',gain,level,' Mute ',mute);q('#coreFaders').append(group);
   }
  }
 }
 function clearResult(){
  q('#coreDownload').hidden=true;q('#coreDownload').removeAttribute('href');
  for(const player of [q('#coreResultVideo'),q('#coreResultAudio')]){
   player.pause();player.removeAttribute('src');player.load();player.hidden=true;
  }
 }
 function addCaption(start=0,end=3,text=''){
  const box=q('#coreCaptionCues');if(box.children.length>=128)return;
  const row=document.createElement('fieldset');row.className='box';
  const label=(name,tag,role,options)=>{const l=document.createElement('label'),i=document.createElement(tag);Object.assign(i,options);i.dataset.role=role;l.append(name+' ',i);row.append(l);return i;};
  label('Text','textarea','text',{value:text,maxLength:1203,rows:2});
  label('From (s)','input','start',{type:'number',min:0,step:.001,value:start});
  label('To (s)','input','end',{type:'number',min:0,step:.001,value:end});
  const del=document.createElement('button');del.type='button';del.className='btn ghost small';del.textContent='Remove';del.onclick=()=>row.remove();row.append(del);box.append(row);
 }
 function captionRecipe(duration){
  const cues=[];
  for(const row of q('#coreCaptionCues').children){
   const val=role=>row.querySelector('[data-role="'+role+'"]').value;
   const text=val('text').trim();if(!text)continue;
   const lines=text.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
   const start_ms=Math.round(Number(val('start'))*1000),end_ms=Math.round(Number(val('end'))*1000);
   if(!val('start')||!val('end')||!Number.isInteger(start_ms)||!Number.isInteger(end_ms)||start_ms<0||end_ms<=start_ms||end_ms>duration||!lines.length||lines.length>4||lines.some(x=>x.length>300||/[\x00-\x1f]/.test(x)))throw Error('Check caption text and times. Each caption must fit inside the edit.');
   cues.push({start_ms,end_ms,lines});
  }
  cues.sort((a,b)=>a.start_ms-b.start_ms);
  if(cues.some((cue,i)=>i>0&&cue.start_ms<cues[i-1].end_ms))throw Error('Caption intervals must not overlap.');
  return cues.length?{style:q('#coreCaptionStyle').value,cues}:null;
 }
 function playResult(path,kind){
  q('#coreDownload').href=path+'/download';q('#coreDownload').hidden=false;
  const player=q(kind==='mixer'?'#coreResultAudio':'#coreResultVideo');
  player.src=path+'/play';player.hidden=false;player.load();
 }
 async function selectProject(selected){
  if(activeJob)return; baseReview=null;q('#coreFrames').hidden=true;clearResult();q('#coreCaptionCues').replaceChildren();q('#coreCaptionStyle').value='clean_bottom';project=selected;q('#coreSelectedProject').textContent=project.name;
  q('#coreRenderPanel').hidden=false;await sources();
 }
 const chunkBytes=8*1024*1024;
 const hex=buffer=>Array.from(new Uint8Array(buffer),x=>x.toString(16).padStart(2,'0')).join('');
 async function fileCommitment(file){
  const blocks=new Uint8Array(Math.ceil(file.size/chunkBytes)*32);
  for(let offset=0;offset<file.size;offset+=chunkBytes){
   const hash=await crypto.subtle.digest('SHA-256',await file.slice(offset,offset+chunkBytes).arrayBuffer());
   blocks.set(new Uint8Array(hash),offset/chunkBytes*32);
  }
  return hex(await crypto.subtle.digest('SHA-256',blocks));
 }
 function jsonPost(body,ctx){return {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,session_context:ctx})};}
 function abortControl(destination,id,ctx,message,key){
  notice.textContent=message+' ';
  const button=document.createElement('button');button.type='button';button.className='btn ghost small';button.textContent='Cancel unfinished upload';
  button.onclick=async()=>{
   button.disabled=true;
   try{await productFetch(destination+'/uploads/'+id+'/abort',jsonPost({},ctx));if(key)try{localStorage.removeItem(key);}catch(_){} notice.textContent='Upload cancelled. Select a file to start again.';}
   catch(e){notice.textContent=e.message;}
  };
  notice.append(button);
 }
 async function largeUpload(file,destination,ctx){
  const base=destination+'/uploads';
  notice.textContent='Checking '+file.name+'…';
  const commitment=await fileCommitment(file);
  const key='montara-upload:'+destination+':'+commitment;
  const previous=await productFetch(base);
  let id=previous?.id;
  if(previous&&(previous.size!==file.size||previous.commitment!==commitment)){
   abortControl(destination,id,ctx,'Another upload is unfinished. Select its original file to resume.','montara-upload:'+destination+':'+previous.commitment);
   return null;
  }
  if(!id)try{id=localStorage.getItem(key);}catch(_){}
  if(!id)id=crypto.randomUUID();
  try{localStorage.setItem(key,id);}catch(_){}
  let state=await productFetch(base,jsonPost({id,size:file.size,commitment},ctx));
  const route=base+'/'+id;
  try{
   for(let offset=state.offset;offset<file.size;){
    if(!Number.isSafeInteger(offset)||offset<0||offset%chunkBytes)throw Error('Invalid upload position.');
    const part=file.slice(offset,offset+chunkBytes);
    const digest=hex(await crypto.subtle.digest('SHA-256',await part.arrayBuffer()));
    notice.textContent='Uploading '+file.name+' · '+Math.floor(offset/file.size*100)+'%';
    const next=await productFetch(route+'/chunk',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Montara-Session-Context':ctx,'X-Montara-Upload-Offset':String(offset),'X-Montara-Chunk-SHA256':digest},body:part});
    if(next.offset!==offset+part.size)throw Error('Upload position changed. Select the same file to resume.');
    offset=next.offset;
   }
   notice.textContent='Verifying and saving '+file.name+'…';
   const receipt=await productFetch(route+'/complete',jsonPost({},ctx));
   try{localStorage.removeItem(key);}catch(_){}
   return receipt;
  }catch(e){
   abortControl(destination,id,ctx,e.message+' Select the same file to resume.',key);
   return null;
  }
 }
 let importing=false;
 async function upload(files,expected){
  if(!project){notice.textContent='Create or select a project first.';panel.scrollIntoView({block:'nearest'});return;}
  if(!files.length||importing)return;
  importing=true;
  const destination=productPath(),ctx=context;
  try{
   for(const file of files){
    notice.textContent='Importing '+file.name+'…';
    const row=file.size>64*1024*1024?await largeUpload(file,destination,ctx):
     await productFetch(destination+'/sources',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Montara-Session-Context':ctx},body:file});
    if(!row)return;
    if((expected==='audio')!==(row.kind==='audio'))notice.textContent='File recognized as '+row.kind+'.';
   }
   if(productPath()===destination)await sources();notice.textContent='Files imported.';
  }catch(e){notice.textContent=e.message;}finally{importing=false;}
 }
 function chooseFiles(event,drop){
  if(event.type==='drop'){upload([...event.dataTransfer.files],drop.dataset.drop);return;}
  if(!project){notice.textContent='Create or select a project first.';panel.scrollIntoView({block:'nearest'});return;}
  const input=document.createElement('input');input.type='file';input.multiple=true;
  input.accept=drop.dataset.drop==='audio'?'audio/*,.m4a':'video/*,image/*';
  input.onchange=()=>upload([...input.files],drop.dataset.drop);input.click();
 }
 function showFrames(data){
  baseReview=data;const box=q('#coreFrameList');box.replaceChildren();q('#coreFrames').hidden=false;
  for(const shot of data.review.shots){
   const row=document.createElement('figure');row.className='frame'+(data.kind==='push'?' reel-frame':'');row.dataset.index=shot.index;
   const title=document.createElement('figcaption');const source=[...q('#coreSourceList').querySelectorAll('input[data-id]')].find(i=>i.dataset.id===shot.source);title.textContent=(source?.dataset.kind==='photo'?'Photo':'Frame')+' '+(shot.index+1)+' · '+(shot.duration_ms/1000).toFixed(2)+' s';const thumb=document.createElement('div');thumb.className='thumb';
   if(data.review.thumbnails?.some(t=>t.index===shot.index)){
    const img=document.createElement('img');img.alt='Frame '+(shot.index+1);img.loading='lazy';img.src='/api/product/jobs/'+encodeURIComponent(data.job)+'/frames/'+shot.index;thumb.append(img);
   }else thumb.textContent='Preview unavailable';
   row.append(thumb,title);
   const actions=document.createElement('div');actions.className='frame-actions';row.append(actions);
   const controls=document.createElement('div');controls.hidden=true;row.append(controls);
   const swap=document.createElement('button');swap.type='button';swap.className='btn ghost small swap';swap.textContent='Swap';swap.dataset.control='swap';swap.disabled=!features.has('swap');swap.setAttribute('aria-pressed','false');swap.onclick=()=>{const value=swap.getAttribute('aria-pressed')!=='true';swap.setAttribute('aria-pressed',String(value));swap.textContent=value?'Swap selected':'Swap';};actions.append(swap);
   const editButton=document.createElement('button');editButton.type='button';editButton.className='btn ghost small shot-edit';editButton.textContent='Edit';editButton.onclick=()=>{controls.hidden=!controls.hidden;};actions.append(editButton);
   function ctl(label,name,type,opts={}){
    const l=document.createElement('label'),i=document.createElement('input');i.type=type;i.dataset.control=name;Object.assign(i,opts);l.append(label+' ',i);controls.append(l);return i;
   }
   const move=document.createElement('select');move.dataset.control='movement';for(const [v,t] of [['','Keep movement'],['true','Movement on'],['false','Movement off']]){const o=document.createElement('option');o.value=v;o.textContent=t;move.append(o);}move.disabled=!features.has('camera_motion_edit');controls.append(move);
   ctl('Change framing','framing','checkbox',{disabled:!features.has('manual_zoom')});
   for(const [k,min,max,value] of [['zoom',1,3,1],['x',0,1,.5],['y',0,1,.5]])ctl(k,k,'number',{min,max,value,step:.05,disabled:!features.has('manual_zoom')});
   box.append(row);
  }
 }
 async function render(revision=false){
  if(!project||activeJob)return;
  const kind=({'Push':'push','Stage':'stage','Mix a song':'mixer'})[q('#modeLabel').textContent];
  const status=q('#coreJobStatus'),button=q('#coreRender');
  if(!kind){status.textContent='Select Push, Stage or Mix a song.';return;}
  const selected=[...q('#coreSourceList').querySelectorAll('input:checked')];
  let recipe={visuals:selected.filter(i=>i.dataset.kind!=='audio').map(i=>i.dataset.id),
   audio:selected.filter(i=>i.dataset.kind==='audio').map(i=>i.dataset.id),
   duration_ms:Math.round(Number(q('#coreDuration').value)*1000),start_ms:Math.round(Number(q('#coreStart').value)*1000),
   aspect:kind==='stage'?'16:9':q('#coreAspect').value,quality:Number(q('#coreQuality').value)};
  if(!revision){baseReview=null;q('#coreFrames').hidden=true;}
  if(revision){
   if(!baseReview||baseReview.kind!==kind)return;
   recipe={...baseReview.recipe};const shots=[];
   for(const row of q('#coreFrameList').children){
    const c=k=>row.querySelector('[data-control="'+k+'"]');const shot={index:Number(row.dataset.index)};
    if(c('swap').getAttribute('aria-pressed')==='true')shot.swap=true;
    if(c('movement').value)shot.movement=c('movement').value==='true';
    if(c('framing').checked)shot.framing={zoom:Number(c('zoom').value),x:Number(c('x').value),y:Number(c('y').value)};
    if(Object.keys(shot).length>1)shots.push(shot);
   }
   recipe.edit={review:{job:baseReview.job,sha256:baseReview.sha256}};if(shots.length)recipe.edit.shots=shots;
  }
  const preparing=!revision&&kind!=='mixer';
  if(preparing)recipe.prepare=true;
  if(kind==='mixer'){
   const mix=[...q('#coreFaders').children].filter(g=>recipe.audio.includes(g.dataset.source)).map(g=>({source:g.dataset.source,fader_db:Number(g.querySelector('[data-role=fader]').value),mute:g.querySelector('[data-role=mute]').checked})).filter(t=>t.fader_db||t.mute);
   if(mix.length)recipe.edit={mix};
  }else if(!preparing&&features.has('captions')){
   try{const captions=captionRecipe(recipe.duration_ms);if(captions)recipe.edit={...recipe.edit,captions};}
   catch(e){status.textContent=e.message;return;}
  }
  if(revision&&!recipe.edit){status.textContent='Choose an edit first.';return;}
  activeJob='submitting';button.disabled=true;q('#coreRenderEdits').disabled=true;clearResult();
  try{
   const job=await productFetch(productPath()+'/jobs',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({key:crypto.randomUUID(),kind,recipe,session_context:context})});
   activeJob=job.id;const path='/api/product/jobs/'+encodeURIComponent(job.id);
   for(;;){
    const current=await productFetch(path);
    status.textContent=({queued:'Your project is queuing…',running:preparing?'Preparing frames…':'Rendering…',succeeded:'Your project is ready.',failed:'Render failed.',cancelled:'Render cancelled.'})[current.state]||current.state;
    if(current.state==='succeeded'){if(preparing){showFrames(await productFetch(path+'/review'));status.textContent='Frames ready.';q('#coreFrames').scrollIntoView({block:'start'});}else{playResult(path,kind);}break;}
    if(['failed','cancelled'].includes(current.state))break;
    await new Promise(resolve=>setTimeout(resolve,1500));
   }
  }catch(e){status.textContent=e.message;}
  finally{activeJob=null;button.disabled=false;q('#coreRenderEdits').disabled=false;}
 }
 if(product){
  q('#coreCaptionAdd').addEventListener('click',()=>{const rows=q('#coreCaptionCues').children;const end=rows.length?Number(rows[rows.length-1].querySelector('[data-role=end]').value):0;addCaption(end,Math.min(end+3,baseReview?baseReview.recipe.duration_ms/1000:Number(q('#coreDuration').value)));});
  q('#corePlans').addEventListener('click',()=>window.montaraCommercialOpen(
   async plan=>{const result=await productFetch('/api/product/billing/checkout',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({plan,session_context:context})});location.assign(result.url);},
   async()=>{const result=await productFetch('/api/product/billing/portal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_context:context})});location.assign(result.url);}
  ).catch(e=>{notice.textContent=e.message;}));
  q('#coreRender').addEventListener('click',()=>render(false));
  q('#coreRenderEdits').addEventListener('click',()=>render(true));
  const updateMode=()=>{const mix=q('#modeLabel').textContent==='Mix a song';q('#coreRender').textContent=mix?'Render':'Continue';q('#coreMixControls').hidden=!mix;q('#coreCaptionControls').hidden=mix||!features.has('captions');};
  new MutationObserver(updateMode).observe(q('#modeLabel'),{childList:true,subtree:true,characterData:true});updateMode();
 }
 async function loadProjects(){
  const res=await fetch('/api/projects',{credentials:'same-origin',cache:'no-store'});
  if(!res.ok)throw Error('Cannot read projects');
  const projects=await res.json();
  list.replaceChildren();
  for(const project of projects){
   const item=document.createElement('li');
   if(product){const button=document.createElement('button');button.type='button';button.className='btn ghost';button.textContent=project.name;button.onclick=()=>selectProject(project).catch(e=>{notice.textContent=e.message});item.append(button);}else item.textContent=project.name;list.append(item);
  }
 }
 async function start(){
  const res=await fetch('/api/me',{credentials:'same-origin',cache:'no-store'});
  if(res.status===401)return;
  if(!res.ok)throw Error('Account unavailable');
  context=(await res.json()).session_context;
  if(typeof context!=='string')throw Error('Invalid session');
  panel.hidden=false;
  for(const drop of document.querySelectorAll('.guest-drop')){
   for(const eventName of ['click','drop'])drop.addEventListener(eventName,event=>{event.preventDefault();event.stopImmediatePropagation();drop.classList.remove('over');if(product)chooseFiles(event,drop);else{notice.textContent='Editing and rendering are not connected in this local integration preview.';panel.scrollIntoView({block:'nearest'});}},true);
  }
  const login=q('#guestLogin');login.textContent='Log out';
  login.addEventListener('click',async event=>{
   event.stopImmediatePropagation();
   try{
    const result=await fetch('/auth/logout',{method:'POST',credentials:'same-origin',
     headers:{'Content-Type':'application/json'},body:JSON.stringify({session_context:context})});
    if(!result.ok)throw Error('Logout unavailable');location.reload();
   }catch(_){notice.textContent='Could not log out. Try again.';}
  },true);
  const account=await fetch('/urano/v1/native/commercial-ui/account',{credentials:'same-origin',cache:'no-store'});
  if(account.ok){
   const data=await account.json();
   q('#corePlan').textContent=data.plan?data.plan.name:(data.private_plan?'Private plan':'No assigned plan');
   if(product&&data.plan){features=new Set(data.plan.features||[]);q('#coreCaptionControls').hidden=!features.has('captions');const options=[...q('#coreQuality').options];for(const option of options)option.disabled=Number(option.value)>data.plan.max_output_short_edge;q('#coreQuality').value=String(data.plan.max_output_short_edge);}
  }else q('#corePlan').textContent='Plan unavailable';
  await loadProjects();
 }
 q('#coreProjectForm').addEventListener('submit',async event=>{
  event.preventDefault();
  if(!context)return;
  const button=q('#coreCreate');
  button.disabled=true;
  try{
   const name=q('#coreProjectName').value;
   const res=await fetch('/api/projects',{method:'POST',credentials:'same-origin',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({name,session_context:context})});
   if(!res.ok)throw Error('Cannot create project');
   if(product)await selectProject(await res.json());
   q('#coreProjectName').value='';notice.textContent='Project saved.';
   await loadProjects();
  }catch(_){notice.textContent='Project could not be saved. Check your session and try again.';}
  finally{button.disabled=false;}
 });
 start().catch(()=>{notice.textContent='Could not load your account.';});
})();
