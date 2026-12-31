'use strict';
(() => {
 const q=s=>document.querySelector(s);
 const panel=q('#coreProjectPanel'), list=q('#coreProjectList'), notice=q('#coreStatus');
 let context=null, project=null, activeJob=null;
 const product=document.body.dataset.coreProduct==='true';
 const productPath=()=>'/api/product/projects/'+encodeURIComponent(project.id);
 async function productFetch(path,options={}){
  const res=await fetch(path,{credentials:'same-origin',cache:'no-store',...options});
  if(!res.ok)throw Error(res.status===409?'Your plan, quota or current job does not allow this action.':res.status===413?'File exceeds the local upload limit.':'Request failed ('+res.status+')');
  return res.json();
 }
 async function sources(){
  const rows=await productFetch(productPath()+'/sources');
  const list=q('#coreSourceList');list.replaceChildren();
  for(const [index,row] of rows.entries()){
   const item=document.createElement('li'),label=document.createElement('label'),input=document.createElement('input');
   input.type='checkbox';input.checked=true;input.dataset.id=row.id;input.dataset.kind=row.kind;
   label.append(input,document.createTextNode(' '+row.kind+' '+(index+1)+' · '+(row.size/1000000).toFixed(2)+' MB'));
   item.append(label);list.append(item);
  }
 }
 async function selectProject(selected){
  project=selected;q('#coreSelectedProject').textContent=project.name;
  q('#coreRenderPanel').hidden=false;await sources();
 }
 async function upload(files,expected){
  if(!project){notice.textContent='Create or select a project first.';panel.scrollIntoView({block:'nearest'});return;}
  if(!files.length)return;
  const destination=productPath();
  try{
   for(const file of files){
    notice.textContent='Importing '+file.name+'…';
    const row=await productFetch(destination+'/sources',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Montara-Session-Context':context},body:file});
    if((expected==='audio')!==(row.kind==='audio'))notice.textContent='File recognized as '+row.kind+'.';
   }
   if(productPath()===destination)await sources();notice.textContent='Files imported.';
  }catch(e){notice.textContent=e.message;}
 }
 function chooseFiles(event,drop){
  if(event.type==='drop'){upload([...event.dataTransfer.files],drop.dataset.drop);return;}
  if(!project){notice.textContent='Create or select a project first.';panel.scrollIntoView({block:'nearest'});return;}
  const input=document.createElement('input');input.type='file';input.multiple=true;
  input.accept=drop.dataset.drop==='audio'?'audio/*,.m4a':'video/*,image/*';
  input.onchange=()=>upload([...input.files],drop.dataset.drop);input.click();
 }
 async function render(){
  if(!project||activeJob)return;
  const kind=({'Push':'push','Stage':'stage','Mix a song':'mixer'})[q('#modeLabel').textContent];
  const status=q('#coreJobStatus'),button=q('#coreRender');
  if(!kind){status.textContent='Select Push, Stage or Mix a song.';return;}
  const selected=[...q('#coreSourceList').querySelectorAll('input:checked')];
  const recipe={visuals:selected.filter(i=>i.dataset.kind!=='audio').map(i=>i.dataset.id),
   audio:selected.filter(i=>i.dataset.kind==='audio').map(i=>i.dataset.id),
   duration_ms:Math.round(Number(q('#coreDuration').value)*1000),start_ms:Math.round(Number(q('#coreStart').value)*1000),
   aspect:kind==='stage'?'16:9':q('#coreAspect').value,quality:Number(q('#coreQuality').value)};
  button.disabled=true;q('#coreDownload').hidden=true;
  try{
   const job=await productFetch(productPath()+'/jobs',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({key:crypto.randomUUID(),kind,recipe,session_context:context})});
   activeJob=job.id;const path='/api/product/jobs/'+encodeURIComponent(job.id);
   for(;;){
    const current=await productFetch(path);
    status.textContent=({queued:'Your project is queuing…',running:'Rendering…',succeeded:'Your project is ready.',failed:'Render failed.',cancelled:'Render cancelled.'})[current.state]||current.state;
    if(current.state==='succeeded'){q('#coreDownload').href=path+'/download';q('#coreDownload').hidden=false;break;}
    if(['failed','cancelled'].includes(current.state))break;
    await new Promise(resolve=>setTimeout(resolve,1500));
   }
  }catch(e){status.textContent=e.message;}
  finally{activeJob=null;button.disabled=false;}
 }
 if(product)q('#coreRender').addEventListener('click',render);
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
   if(product&&data.plan){const options=[...q('#coreQuality').options];for(const option of options)option.disabled=Number(option.value)>data.plan.max_output_short_edge;q('#coreQuality').value=String(data.plan.max_output_short_edge);}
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
