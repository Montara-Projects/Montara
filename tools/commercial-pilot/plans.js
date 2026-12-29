'use strict';
(async()=>{
 const r=await fetch('/montara/pilot/account');if(!r.ok)return;
 const a=await r.json(),names={free:'Free',starter:'Starter',plus:'Plus',pro:'Premium'};
 document.querySelector('#current').textContent='Current: '+names[a.plan.id];
 const card=p=>{
  const el=document.createElement('article');el.className='plan'+(p.id===a.plan.id?' current':'');
  const f=p.features,has=x=>f.includes(x),euro=new Intl.NumberFormat('en-IE',{style:'currency',currency:'EUR'}).format(p.cents/100);
  const items=[(p.storage_bytes/1e9)+' GB storage', (p.cloud_file_bytes/1e6>=1000?p.cloud_file_bytes/1e9+' GB':p.cloud_file_bytes/1e6+' MB')+' per uploaded file', (p.cloud_project_bytes/1e9)+' GB per project',p.lifetime_trial?'2 Push or 1 Stage · one-time trial':(p.push_limit??'Unlimited')+' Push · '+p.stage_limit+' Stage / month',p.max_reel_seconds+' s reel target'+(p.lifetime_trial?' · fixed':' maximum'),(p.max_stage_seconds/60)+' min Stage maximum',({free:'Standard trial queue',starter:'Standard queue',plus:'Priority queue',pro:'Highest priority queue'})[p.id],p.lifetime_trial?'400 px · Montara watermark':p.max_output_short_edge===2160?'Up to 4K · custom branding':'Up to Full HD · custom branding',has('mixer_full')?'Full Mixer':'Basic Mixer',has('companion')?'Companion':'Online export only',has('manual_zoom')?'Save manual framing':'Explore framing · 1 Swap',has('camera_motion_edit')?'Motion · keyframes · stabilization':has('manual_zoom')?'Automatic motion':'Automatic motion only',has('captions')?'Captions and lyrics':'No saved captions'];
  const title=document.createElement('h2');title.textContent=names[p.id];el.append(title);
  const price=document.createElement('div');price.className='price';price.textContent=euro;el.append(price);
  if(!p.lifetime_trial){const m=document.createElement('small');m.textContent=' / month';price.append(m);}
  const list=document.createElement('ul');for(const item of items){const li=document.createElement('li');li.textContent=item;list.append(li);}el.append(list);
  const btn=document.createElement('button');btn.className='btn'+(p.id===a.plan.id?' secondary':'');btn.textContent=p.id===a.plan.id?'Current plan':p.lifetime_trial?'Free trial':'Choose '+names[p.id];btn.disabled=p.id===a.plan.id;btn.onclick=()=>{document.querySelector('#choice').textContent=names[p.id];document.querySelector('#checkout').showModal();};el.append(btn);return el;
 };
 a.plans.forEach(p=>document.querySelector('#plans').append(card(p)));
})().catch(console.error);
