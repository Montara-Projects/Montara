'use strict';
(()=>{
 const plan=window.MONTARA_PILOT_PLAN;if(!plan)return;
 const d=document.createElement('dialog');d.id='pilotDownload';d.className='pilot-dialog';
 d.innerHTML='<div class="pilot-head"><h2>Download video</h2><button type="button" class="btn ghost small" aria-label="Close">×</button></div><div class="pilot-quality-list"></div><p class="pilot-download-status" role="status"></p>';
 document.body.append(d);d.addEventListener('cancel',e=>{e.preventDefault();d.close();});d.querySelector('.pilot-head button').onclick=()=>d.close();
 d.addEventListener('click',e=>{if(e.target!==d)return;const b=d.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)d.close();});
 const list=d.querySelector('.pilot-quality-list'),status=d.querySelector('.pilot-download-status');
 async function choices(link,pack){
  let query=pack?'?'+new URLSearchParams(pack):'',native=!pack&&new URL(link.href,location.href).origin!==location.origin;
  list.replaceChildren();status.textContent='Checking video quality…';if(!d.open)d.showModal();
  let source=0,available=[];
  if(native){const video=document.querySelector('#resultVideo');source=Math.min(video.videoWidth,video.videoHeight);available=[source];}
  else try{const r=await fetch('/montara/pilot/download-options'+query);if(r.ok){const data=await r.json();source=data.source_edge;available=data.allowed;}}catch{}
  status.textContent=source?'':'Render the project before downloading.';
  for(const [edge,title,desc] of [[2160,'4K','2160 px short edge'],[1080,'Full HD','1080 px short edge'],[400,'Standard','400 px short edge']]){
   const b=document.createElement('button');b.type='button';b.className='btn pilot-quality';const heading=document.createElement('strong'),small=document.createElement('small');heading.textContent=title;small.textContent=desc;b.append(heading,small);
   if(edge>plan.max_output_short_edge){b.classList.add('trial-locked');b.setAttribute('aria-disabled','true');b.onclick=()=>{d.close();window.montaraPlanOffer?.(title+' is included in a higher plan.');};}
   else if(!available.includes(edge)){b.classList.add('trial-locked');b.setAttribute('aria-disabled','true');b.onclick=()=>{status.textContent=native?'Render online to choose a different download quality.':'This result has not been rendered at this resolution.';};}
   else b.onclick=()=>{const a=document.createElement('a');a.href=native?link.href:'/montara/pilot/download/'+edge+query;a.download=native?link.download:'';document.body.append(a);a.click();a.remove();d.close();};
   list.append(b);
  }
 }
 document.addEventListener('click',e=>{
  const link=e.target.closest('a');if(!link)return;
  if(link.id==='download'&&!document.querySelector('#resultVideo').hidden){e.preventDefault();e.stopImmediatePropagation();void choices(link,null);return;}
  const m=new URL(link.href,location.href).pathname.match(/^\/montara\/push\/packs\/([a-f0-9]{32})\/reels\/(\d+)\/file$/);
  if(m){e.preventDefault();e.stopImmediatePropagation();void choices(link,{pack:m[1],reel:m[2]});}
 },true);
})();
