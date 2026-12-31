'use strict';
(()=> {
const q=s=>document.querySelector(s),qa=s=>[...document.querySelectorAll(s)];
const dialog=q('#guestAuth');
let intent='root', selection='';
function modes(next='root'){
 intent=next;q('#mode').hidden=false;q('#footage').hidden=true;
 q('#intentChoices').hidden=next!=='root';q('#musicChoices').hidden=next!=='music';q('#videoChoices').hidden=next!=='video';q('#modeQuestionBack').hidden=next==='root';
 q('#modeQuestion').textContent=next==='root'?'What would you like to make?':next==='music'?'What does your music need?':'What kind of video?';
}
const names={youtube:'Stage',reel:'Push',song:'Mix a song',session:'Full session',master:'Master a mix'};
function footage(mode){
 if(!Object.hasOwn(names,mode))return;selection=mode;
 q('#mode').hidden=true;q('#footage').hidden=false;
 q('#modeLabel').textContent=names[mode];
 q('#guestVisual').hidden=['song','session','master'].includes(mode);
 q('#guestBoxes').classList.toggle('audio-only',q('#guestVisual').hidden);
 q('#guestVisualLabel').textContent=mode==='reel'?'Drop your videos and photos':'Drop your videos';
 q('#guestVisualHint').textContent=mode==='reel'?'Choose clips, photos or both.':'Every camera of the performance.';
 q('#taskHelp').textContent=mode==='reel'?'Choose your clips, photos and the music for your reel.':mode==='youtube'?'Add the cameras and a finished mix of the same performance.':'Add your audio tracks to get started.';
 q('#audioSub').textContent=mode==='master'?'One finished mix.':mode==='reel'?'Choose the music for your reel.':'One track per instrument or microphone, or a finished mix.';
}
function auth(){
 q('#guestAuthNote').textContent='Sign in to add your files and start editing.';
 if(!dialog.open)dialog.showModal();
}
q('#guestLogin').addEventListener('click',()=>{auth();q('#guestAuthNote').textContent='Log in to your Montara account.'});
q('#guestAuthClose').onclick=()=>dialog.close();
dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
qa('[data-intent]').forEach(b=>b.onclick=()=>modes(b.dataset.intent));
qa('[data-platform]').forEach(b=>b.onclick=()=>footage(b.dataset.platform));
qa('[data-audio-task]').forEach(b=>b.onclick=()=>footage(b.dataset.audioTask));
q('#newVideo').onclick=()=>modes();q('#modeQuestionBack').onclick=()=>modes();q('#guestBack').onclick=()=>modes(intent);
q('.brand').onclick=e=>{e.preventDefault();modes()};
qa('.guest-drop').forEach(b=>{b.onclick=auth;b.addEventListener('dragover',e=>{e.preventDefault();b.classList.add('over')});b.addEventListener('dragleave',()=>b.classList.remove('over'));b.addEventListener('drop',e=>{e.preventDefault();b.classList.remove('over');auth()})});
window.addEventListener('dragover',e=>e.preventDefault());window.addEventListener('drop',e=>e.preventDefault());
modes();
})();
