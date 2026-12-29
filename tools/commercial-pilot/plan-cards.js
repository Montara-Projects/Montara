'use strict';
window.montaraPlanCard=(p,a,onChoose)=>{
 const el=document.createElement('article');el.className='plan'+(p.id===a.plan.id?' current':'');
 const f=p.features,has=x=>f.includes(x),money=new Intl.NumberFormat('en-IE',{style:'currency',currency:'EUR'}).format(p.cents/100),size=n=>n>=1e9?n/1e9+' GB':n/1e6+' MB';
 const items=[size(p.storage_bytes)+' storage',size(p.cloud_file_bytes)+' per file',size(p.cloud_project_bytes)+' per project',p.lifetime_trial?'2 Push or 1 Stage · one-time trial':(p.push_limit??'Unlimited')+' Push · '+p.stage_limit+' Stage / month',p.max_reel_seconds+' s reel target',p.max_stage_seconds/60+' min Stage maximum',({free:'Trial queue',starter:'Standard queue',plus:'Priority queue',pro:'Highest priority'})[p.id],p.lifetime_trial?'400 px · Montara watermark':p.max_output_short_edge===2160?'4K target · custom branding':'Full HD · custom branding',has('mixer_full')?'Full Mixer':'Basic Mixer',has('companion')?'Companion':'Online export',has('manual_zoom')?'Manual framing':'Automatic framing · 1 Swap',has('camera_motion_edit')?'Motion · keyframes · stabilization':'Automatic camera motion',has('captions')?'Captions and lyrics':'No saved captions'];
 const title=document.createElement('h3');title.textContent=p.name;el.append(title);
 const price=document.createElement('div');price.className='price';price.textContent=money;
 if(!p.lifetime_trial){const small=document.createElement('small');small.textContent=' / month';price.append(small);}el.append(price);
 const list=document.createElement('ul');for(const item of items){const li=document.createElement('li');li.textContent=item;list.append(li);}el.append(list);
 const btn=document.createElement('button');btn.type='button';btn.className='btn '+(p.id===a.plan.id?'secondary':'primary');btn.textContent=p.id===a.plan.id?'Current plan':'Choose '+p.name;btn.disabled=p.id===a.plan.id;btn.onclick=()=>onChoose(p);el.append(btn);
 return el;
};
