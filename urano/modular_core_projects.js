'use strict';
(() => {
 const q=s=>document.querySelector(s);
 const panel=q('#coreProjectPanel'), list=q('#coreProjectList'), notice=q('#coreStatus');
 let context=null;
 async function loadProjects(){
  const res=await fetch('/api/projects',{credentials:'same-origin',cache:'no-store'});
  if(!res.ok)throw Error('Cannot read projects');
  const projects=await res.json();
  list.replaceChildren();
  for(const project of projects){
   const item=document.createElement('li');item.textContent=project.name;list.append(item);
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
   for(const eventName of ['click','drop'])drop.addEventListener(eventName,event=>{event.preventDefault();event.stopImmediatePropagation();drop.classList.remove('over');notice.textContent='Editing and rendering are not connected in this local integration preview.';panel.scrollIntoView({block:'nearest'});},true);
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
   q('#coreProjectName').value='';notice.textContent='Project saved.';
   await loadProjects();
  }catch(_){notice.textContent='Project could not be saved. Check your session and try again.';}
  finally{button.disabled=false;}
 });
 start().catch(()=>{notice.textContent='Could not load your account.';});
})();
