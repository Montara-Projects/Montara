'use strict';
(async()=>{
 const res=await fetch('/montara/pilot/account',{cache:'no-store'});if(!res.ok)return;
 const a=await res.json();window.montaraPilotAccount=a;
 const plans=document.createElement('dialog');plans.id='pilotPlanOffer';plans.className='pilot-dialog pilot-offer';
 plans.innerHTML='<div class="pilot-head"><h2>Make it yours.</h2><button class="btn ghost small" type="button" aria-label="Close">×</button></div><p class="pilot-offer-reason"></p><div class="pilot-offer-grid"></div><p class="pilot-checkout-note" hidden></p>';
 document.body.append(plans);
 const close=()=>plans.close();plans.addEventListener('cancel',e=>{e.preventDefault();close();});plans.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close();}},true);plans.querySelector('.pilot-head button').onclick=close;
 plans.addEventListener('click',e=>{if(e.target!==plans)return;const b=plans.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)close();});
 const showPlans=message=>{
  plans.querySelector('.pilot-offer-reason').textContent=message||'Choose the creative freedom you need.';
  plans.querySelector('.pilot-checkout-note').hidden=true;
  if(!plans.open)plans.showModal();
 };
 a.plans.filter(p=>p.cents>0).forEach(p=>plans.querySelector('.pilot-offer-grid').append(montaraPlanCard(p,a,plan=>{const note=plans.querySelector('.pilot-checkout-note');note.textContent=plan.name+' · Checkout is not active in this local pilot.';note.hidden=false;})));
 window.montaraPlanOffer=showPlans;window.montaraTrialOffer=showPlans;
 const btn=document.createElement('button');btn.className='btn ghost small';btn.id='pilotAccount';btn.textContent=a.name+' · '+a.plan.name;
 document.body.append(btn);
 const badge=document.createElement('div');badge.id='pilotQueueBanner';badge.hidden=true;badge.setAttribute('role','status');document.body.append(badge);
 const dialog=document.createElement('dialog');dialog.id='pilotDialog';dialog.className='pilot-dialog';document.body.append(dialog);
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const fmt=n=>n===null?'Fair use':String(n);
 dialog.innerHTML='<div class="pilot-head"><h2>Montara · My account</h2><button type="button" class="btn ghost" id="pilotClose">Close</button></div><p class="pilot-warning">Local pilot · no Stripe charges · independent test projects. Not Google sign-in.</p><div class="pilot-current"><h3>'+esc(a.name)+' · '+esc(a.plan.name)+'</h3><p><b>'+a.plan.storage_bytes/1e9+' GB</b> storage · '+fmt(a.plan.push_limit)+' Push · '+a.plan.stage_limit+' Stage · '+(a.plan.features.includes('mixer_full')?'Full Mixer':'Basic Mixer')+'</p><p>Server queue: '+a.priority+' s minimum</p><p id="pilotUsage"></p><p id="pilotState"></p><button class="btn ghost small" id="pilotCancel" hidden>Cancel waiting render</button></div><h3>Switch local test account</h3><div class="pilot-accounts">'+a.accounts.map(x=>'<a class="btn ghost" href="'+esc(x.url)+'">'+esc(x.name)+' · '+esc(x.plan)+'</a>').join('')+'</div><p><button class="btn primary" id="pilotPlans">Plans</button></p>';
 btn.onclick=()=>dialog.showModal();dialog.querySelector('#pilotPlans').onclick=()=>{dialog.close();showPlans();};dialog.querySelector('#pilotClose').onclick=()=>dialog.close();
 dialog.querySelector('#pilotCancel').onclick=()=>fetch('/montara/pilot/cancel',{method:'POST'}).catch(()=>{});
 function status(q){
  dialog.querySelector('#pilotUsage').textContent='Successful productions in this pilot: '+(q.counts.push||0)+' Push · '+(q.counts.stage||0)+' Stage';
  const text=q.state==='queued'?(q.minimum_remaining?'Queuing your project…':'Queuing your project…') : q.state==='running'?'Rendering on this Mac':q.state==='done'?'Render completed':q.state==='failed'?'Render failed · allowance returned':q.state==='cancelled'?'Queue request cancelled':'Ready';
  dialog.querySelector('#pilotState').textContent=text+' · '+q.queued+' in queue · '+q.running+' running';
  dialog.querySelector('#pilotCancel').hidden=q.state!=='queued';
  badge.hidden=!['queued','running'].includes(q.state);
  if(!badge.hidden){badge.textContent=q.state==='queued'?'Queuing your project…':'Rendering your project…';}
 }
 status(a.queue);setInterval(async()=>{try{const r=await fetch('/montara/pilot/queue',{cache:'no-store'});if(r.ok)status(await r.json());}catch{}},1000);
 const old=document.querySelector('a[href="/montara/plans"]');if(old){old.href='/montara/pilot/plans';old.target='_blank';old.textContent='Plans';}
})().catch(console.error);
