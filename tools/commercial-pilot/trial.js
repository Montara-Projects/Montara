'use strict';
(()=>{
 if(!window.MONTARA_PILOT_FREE)return;
 const dialog=document.createElement('dialog');dialog.className='pilot-dialog';dialog.id='trialUpgrade';
 dialog.innerHTML='<div class="pilot-head"><h2>Make it yours.</h2><button type="button" class="btn ghost small" id="trialClose" aria-label="Close">×</button></div><p id="trialReason"></p><p class="pilot-warning">Keep exploring Montara for free. Upgrade to unlock more creative control and HD exports.</p><div class="actions"><button class="btn ghost" id="trialContinue">Keep creating</button><button class="btn primary" id="trialPlans">Compare plans</button></div>';
 document.body.append(dialog);
 dialog.querySelector('#trialContinue').onclick=dialog.querySelector('#trialClose').onclick=()=>dialog.close();
 dialog.querySelector('#trialPlans').onclick=()=>{dialog.close();window.open('/montara/pilot/plans','_blank','noopener');};
 dialog.addEventListener('click',e=>{if(e.target!==dialog)return;const b=dialog.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)dialog.close();});
 function offer(message){dialog.querySelector('#trialReason').textContent=message;if(!dialog.open)dialog.showModal();}
 window.montaraTrialOffer=offer;
 const locked='label:has(input[name="branding"][value="none"]),label:has(input[name="branding"][value="mine"]),label:has(input[name="format"][value="mix"]),label:has(input[name="format"][value="mix_vertical_horizontal"]),#pickLogo,#reelDuration,#packReadLyrics,#packSyncWords,#packSaveCaptions,#packAddCue,#packAdjustFrame,#packUseDetected,#capApply';
 const feature=e=>{const el=e.target.closest(locked);if(!el)return false;e.preventDefault();e.stopImmediatePropagation();offer(el.id==='reelDuration'?'Your free reel is 30 seconds. Unlock other durations with a paid plan.':'This creative option is available on paid plans.');return true;};
 document.addEventListener('click',feature,true);
 document.addEventListener('pointerdown',e=>{if(e.target.id==='reelDuration')feature(e);},true);
 document.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' ','Enter'].includes(e.key))feature(e);},true);
 document.addEventListener('submit',e=>{if(e.target.closest('dialog.cut-dialog')&&(/save shot/i.test(e.submitter?.textContent||'')||e.target.querySelector('.music-flat'))){e.preventDefault();e.stopImmediatePropagation();offer('You can explore your shot framing. Upgrade to save camera movement, zoom and stabilization.');}},true);
 document.addEventListener('click',e=>{const el=e.target.closest('[data-pack-export]');if(!el)return;const checked=document.querySelectorAll('[data-pack-export]:checked').length;if(el.checked&&checked>2){e.preventDefault();e.stopImmediatePropagation();offer('Choose up to two free reels. Upgrade to export all four.');}},true);
 document.addEventListener('click',e=>{const el=e.target.closest('#packExport');if(!el)return;const checked=document.querySelectorAll('[data-pack-export]:checked').length;if(checked>2){e.preventDefault();e.stopImmediatePropagation();offer('Choose up to two free reels. Upgrade to export all four.');}},true);
 const labels=()=>{document.querySelectorAll(locked).forEach(e=>{e.classList.add('trial-locked');if(!e.title)e.title='Upgrade to unlock';});};
 labels();
 const observer=new MutationObserver(labels);observer.observe(document.body,{childList:true,subtree:true});
 const duration=document.querySelector('#reelDuration');duration.value=30;document.querySelector('#reelDurationOut').textContent='30 s';
 const result=document.querySelector('#resultInfo');const text=document.createElement('p');text.className='hint';text.textContent='Free export · 400 px short edge · Montara watermark. Upgrade for HD and local Companion exports.';result.after(text);
})();
