'use strict';
(async()=>{
 const res=await fetch('/montara/pilot/account',{cache:'no-store'});if(!res.ok)return;
 const a=await res.json(); const btn=document.createElement('button');btn.className='btn ghost small';btn.id='pilotAccount';btn.textContent=a.name+' · '+a.plan.name;
 const top=document.querySelector('header.top');top.insertBefore(btn,document.getElementById('newVideo'));
 const badge=document.createElement('div');badge.id='pilotQueueBanner';badge.hidden=true;badge.setAttribute('role','status');document.body.append(badge);
 const dialog=document.createElement('dialog');dialog.id='pilotDialog';dialog.className='pilot-dialog';document.body.append(dialog);
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const fmt=n=>n===null?'Fair use':String(n);
 dialog.innerHTML='<div class="pilot-head"><h2>Montara · My account</h2><button type="button" class="btn ghost" id="pilotClose">Close</button></div><p class="pilot-warning">Local pilot · no Stripe charges · independent test projects. Not Google sign-in.</p><div class="pilot-current"><h3>'+esc(a.name)+' · '+esc(a.plan.name)+'</h3><p><b>'+a.plan.storage_bytes/1e9+' GB</b> storage · '+fmt(a.plan.push_limit)+' Push · '+a.plan.stage_limit+' Stage · '+(a.plan.features.includes('mixer_full')?'Full Mixer':'Basic Mixer')+'</p><p>Server queue: '+a.priority+' s minimum</p><p id="pilotUsage"></p><p id="pilotState"></p><button class="btn ghost small" id="pilotCancel" hidden>Cancel waiting render</button></div><h3>Switch local test account</h3><div class="pilot-accounts">'+a.accounts.map(x=>'<a class="btn ghost" href="'+esc(x.url)+'">'+esc(x.name)+' · '+esc(x.plan)+'</a>').join('')+'</div><h3>Commercial plans</h3><div class="pilot-plans">'+a.plans.map(p=>'<article><h3>'+esc(p.name)+'</h3><strong>'+((p.cents/100).toLocaleString('en',{style:'currency',currency:'EUR'}))+'</strong><p>'+p.storage_bytes/1e9+' GB · '+fmt(p.push_limit)+' Push · '+p.stage_limit+' Stage</p></article>').join('')+'</div>';
 btn.onclick=()=>dialog.showModal();dialog.querySelector('#pilotClose').onclick=()=>dialog.close();
 dialog.querySelector('#pilotCancel').onclick=()=>fetch('/montara/pilot/cancel',{method:'POST'}).catch(()=>{});
 function status(q){
  dialog.querySelector('#pilotUsage').textContent='Successful productions in this pilot: '+(q.counts.push||0)+' Push · '+(q.counts.stage||0)+' Stage';
  const text=q.state==='queued'?(q.minimum_remaining?'Waiting for your plan · '+q.minimum_remaining+' s minimum':'Waiting for a free render slot') : q.state==='running'?'Rendering on this Mac':q.state==='done'?'Render completed':q.state==='failed'?'Render failed · allowance returned':q.state==='cancelled'?'Queue request cancelled':'Ready';
  dialog.querySelector('#pilotState').textContent=text+' · '+q.queued+' in queue · '+q.running+' running';
  dialog.querySelector('#pilotCancel').hidden=q.state!=='queued';
  badge.hidden=!['queued','running'].includes(q.state);
  if(!badge.hidden){badge.textContent=text+' · '+a.plan.name;badge.append(Object.assign(document.createElement('button'),{textContent:'Details',onclick:()=>dialog.showModal()}));}
 }
 status(a.queue);setInterval(async()=>{try{const r=await fetch('/montara/pilot/queue',{cache:'no-store'});if(r.ok)status(await r.json());}catch{}},1000);
 const old=document.querySelector('a[href="/montara/plans"]');if(old){old.removeAttribute('target');old.onclick=e=>{e.preventDefault();dialog.showModal();};old.textContent='My plan';}
 if(a.plan.id==='free'){
   const lock=()=>['#packReadLyrics','#packSyncWords','#packSaveCaptions','#packAddCue'].forEach(sel=>{const el=document.querySelector(sel);if(el){el.disabled=true;el.title='Requires Create';}});
   lock();setInterval(lock,1000);
 }
})().catch(console.error);
