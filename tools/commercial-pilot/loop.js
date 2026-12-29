'use strict';
(()=>{
 const button=document.querySelector('#rangeReset'),bar=document.querySelector('#rangeBar'),audio=document.querySelector('#rangeAudio');
 if(!button||!bar||!audio)return;
 const marks=document.createElement('div');marks.id='pilotLoopMarks';bar.append(marks);
 const status=document.createElement('p');status.className='hint pilot-loop-status';status.hidden=true;bar.after(status);
 bar.removeAttribute('aria-hidden');
 let seq=0,selected=null,groups=[];
 const reset=()=>{++seq;selected=null;range.lockedLoop=null;groups=[];marks.replaceChildren();status.hidden=true;};
 audio.addEventListener('emptied',reset);
 document.querySelector('#rangeTrack').addEventListener('change',reset);
 const deselect=()=>{selected=null;range.lockedLoop=null;marks.querySelectorAll('.chosen').forEach(x=>x.classList.remove('chosen'));};
 for(const id of ['rangeStart','rangeEnd'])document.querySelector('#'+id).addEventListener('click',deselect);
 bar.addEventListener('click',e=>{if(!e.target.closest('.pilot-loop-mark'))deselect();},true);
 audio.addEventListener('timeupdate',()=>{if(selected&&!audio.paused&&audio.currentTime>=selected.end)audio.currentTime=selected.start;});
 function plot(){
  const d=audio.duration;if(!Number.isFinite(d)||d<=0)return;
  marks.replaceChildren();
  groups.forEach((g,i)=>{
   if(g.end>d+.05)return;
   const mark=document.createElement('button');mark.type='button';mark.className='pilot-loop-mark';
   mark.style.left=(100*g.start/d)+'%';mark.style.width=(100*(g.end-g.start)/d)+'%';
   mark.title='8 bars · '+clock(g.start)+' – '+clock(g.end);mark.setAttribute('aria-label',mark.title);
   mark.textContent=String(i+1);mark.onclick=e=>{
    e.preventDefault();e.stopPropagation();
    if(window.MONTARA_PILOT_FREE&&g.end-g.start>30.05){window.montaraTrialOffer?.('This phrase exceeds your 30-second Free allowance. Choose another phrase or view available plans.');return;}
    selected=g;range.lockedLoop={start:g.start,end:g.end};range.manual=true;range.start=g.start;range.end=g.end;audio.currentTime=g.start;drawRange();
    marks.querySelectorAll('.chosen').forEach(x=>x.classList.remove('chosen'));mark.classList.add('chosen');
    status.textContent='Selected 8 bars · '+(g.end-g.start).toFixed(1)+' s. Play to audition the loop.';
   };marks.append(mark);
  });
 }
 audio.addEventListener('loadedmetadata',plot);
 button.addEventListener('click',async e=>{
  if(state.platform!=='reel')return;
  e.preventDefault();e.stopImmediatePropagation();
  const track=rangeSourcesList[Number(document.querySelector('#rangeTrack').value)];
  const path=track?.path||track?.cameraEntry?.path;
  if(!path){status.hidden=false;status.textContent='Upload the audio before analysing its musical phrases.';return;}
  reset();const token=seq;status.hidden=false;status.textContent='Listening for musical phrase boundaries…';button.disabled=true;
  try{
   const res=await fetch('/montara/pilot/loop-marks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path})});
   const doc=await res.json();if(!res.ok)throw new Error(doc.error?.message||'Music analysis unavailable.');
   if(token!==seq)return;groups=doc.groups||[];plot();
   status.textContent=groups.length?'Select an estimated 8-bar phrase to set both ends of your loop.':'No reliable 8-bar phrase detected. Choose the range manually.';
  }catch(err){if(token===seq)status.textContent=err.message;}
  finally{button.disabled=false;}
 },true);
})();
