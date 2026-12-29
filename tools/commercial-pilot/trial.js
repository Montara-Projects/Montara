'use strict';
(()=>{
 const plan=window.MONTARA_PILOT_PLAN;if(!plan)return;
 const free=plan.id==='free',has=f=>plan.features.includes(f);
 const general=free?'label:has(input[name="branding"][value="none"]),label:has(input[name="branding"][value="mine"]),label:has(input[name="format"][value="mix"]),label:has(input[name="format"][value="mix_vertical_horizontal"]),#pickLogo,#reelDuration,#packReadLyrics,#packSyncWords,#packSaveCaptions,#packAddCue,#packAdjustFrame,#packUseDetected,#capApply':'';
 const framing='.flat-frame,.flat-zoom-row,.flat-pan,.flat-reset,.music-spherical,[name="yaw"],[name="pitch"],[name="fov"],.cut-dialog [name="zoom"],.cut-dialog [name="x"],.cut-dialog [name="y"],.cut-aim,#packFrameZoom,#packFrameStage';
 const advanced='[name="movement"],[name="stabilization"],[name="playback_speed"],[name="markMusician"],[name="rememberMusician"],.music-keyframes';
 const rules=[];
 if(general)rules.push([general,'This option is included in a paid plan.']);
 if(!has('manual_zoom'))rules.push([framing,'Manual framing is included in Starter, Plus and Premium.']);
 if(!has('camera_motion_edit'))rules.push([advanced,'Manual camera movement and advanced shot controls are included in Plus and Premium.']);
 function match(el){for(const [selector,reason] of rules){const target=el.closest(selector);if(target)return {target,reason};}return null;}
 function note(dialog,message){
  let box=dialog.querySelector('.pilot-frame-note');
  if(!box){box=document.createElement('div');box.className='pilot-frame-note';box.setAttribute('role','status');const span=document.createElement('span'),b=document.createElement('button');b.type='button';b.className='btn ghost small';b.textContent='Plans';b.onclick=()=>window.montaraPlanOffer?.(span.textContent);box.append(span,b);(dialog.querySelector('.flat-zoom-row')||dialog.querySelector('.cut-error')||dialog.querySelector('h3')||dialog).after(box);}
  box.querySelector('span').textContent=message;
 }
 function block(e){
  if(!(e.target instanceof Element))return;
  const m=match(e.target);if(!m)return;
  if(e.type==='keydown'&&!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' ','Enter','+','=','-','Home','End','PageUp','PageDown'].includes(e.key))return;
  e.preventDefault();e.stopImmediatePropagation();const d=m.target.closest('dialog.cut-dialog');
  const why=m.target.id==='reelDuration'?'Free includes a 30-second reel target.':m.reason;
  if(d)note(d,why);else window.montaraPlanOffer?.(why);
 }
 ['click','pointerdown','keydown','wheel','beforeinput'].forEach(type=>document.addEventListener(type,block,{capture:true,passive:false}));
 if(free){
  document.addEventListener('submit',e=>{if(e.target.closest('dialog.cut-dialog')&&(/save shot/i.test(e.submitter?.textContent||'')||e.target.querySelector('.music-flat'))){e.preventDefault();e.stopImmediatePropagation();note(e.target.closest('dialog.cut-dialog'),'Manual shot adjustments require a paid plan.');}},true);
  document.addEventListener('click',e=>{const el=e.target.closest('[data-pack-export],#packExport');if(!el)return;const checked=document.querySelectorAll('[data-pack-export]:checked').length;if(checked>2){e.preventDefault();e.stopImmediatePropagation();window.montaraPlanOffer?.('Free includes two Push exports.');}},true);
  const duration=document.querySelector('#reelDuration');if(duration){duration.value=30;document.querySelector('#reelDurationOut').textContent='30 s';}
 }
 function labels(){for(const [selector] of rules)document.querySelectorAll(selector).forEach(e=>{e.classList.add('trial-locked');e.setAttribute('aria-disabled','true');});}
 labels();new MutationObserver(labels).observe(document.body,{childList:true,subtree:true});
})();
