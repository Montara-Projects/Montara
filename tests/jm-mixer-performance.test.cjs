const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const src=fs.readFileSync(path.join(__dirname,'../web/full-session.js'),'utf8');
test('Apply All issues one atomic request and reports pending before completion',async()=>{
 const a=src.indexOf("$('#mixAll').addEventListener('click'");
 const b=src.indexOf('\nasync function saveSongMix',a);
 const buttons=new Map(),calls=[],events=[];
 let handler,release;
 const pending=new Promise(resolve=>{release=resolve;});
 const songs=Array.from({length:13},(_,i)=>({id:i+1,start:i,end:i+1}));
 const ctx={fullSession:{id:'qa',mixes:{},data:{}},mix:{job:'x'},mixChanges:()=>({pans:{voice:.5}}),songList:()=>songs,
   nextMixSection:{},stopMix(){},show:s=>events.push(s),drawSessionSongs(){},forgetSavedMixWave(){},queueSavedAuditions(){},toast(){},
   $:s=>{if(!buttons.has(s))buttons.set(s,{textContent:'Apply',addEventListener:(_,fn)=>{handler=fn;}});return buttons.get(s);},
   api:async()=>{throw Error('redundant reference GET');},sessionRequest:async(...args)=>{calls.push(args);await pending;return {saved_song_mixes:Object.fromEntries(songs.map(s=>[s.id,{pans:{voice:.5},has_reference:true}])),results:[]};}};
 vm.runInNewContext(src.slice(a,b),ctx);
 const save=handler();assert.match(buttons.get('#mixAll').textContent,/Saving all 13/);
 await new Promise(setImmediate);assert.equal(calls.length,1);assert.equal(calls[0][1].windows.length,13);assert.equal(events.length,0);
 release();await save;assert.equal(Object.keys(ctx.fullSession.mixes).length,13);assert.deepEqual(events,['sessionReview']);assert.equal(buttons.get('#mixAll').disabled,false);
 assert.equal(calls[0][1].mixer_job,'x');assert.equal(ctx.fullSession.mixes[1].has_reference,true);
});

test('Save Mix uses one POST, awaits persistence and retains server reference',async()=>{
 const a=src.indexOf('async function saveSongMix()');const b=src.indexOf('\nasync function renderFullSession',a);
 const buttons=new Map(),calls=[],events=[];let release;
 const pending=new Promise(resolve=>{release=resolve;});
 const ctx={fullSession:{id:'qa',mixSong:1,mixes:{},data:{}},mix:{job:'a'.repeat(12),plan:{tracks:[]}},mixChanges:()=>({pans:{voice:.5}}),songList:()=>[{id:1,start:0,end:10}],
 nextMixSection:{},stopMix(){},show:s=>events.push(s),drawSessionSongs(){},forgetSavedMixWave(){},queueSavedAuditions(){},toast(){},
 $:s=>{if(!buttons.has(s))buttons.set(s,{textContent:'Save'});return buttons.get(s);},
 api:async()=>{throw Error('redundant reference GET');},sessionRequest:async(...args)=>{calls.push(args);await pending;return {saved_song_mixes:{1:{pans:{voice:.5},has_reference:true}},results:[]};}};
 vm.runInNewContext(src.slice(a,b)+'\nthis.saveSongMix=saveSongMix;',ctx);
 const save=ctx.saveSongMix();assert.match(buttons.get('#useMix').textContent,/Saving/);
 assert.equal(calls.length,1);assert.equal(calls[0][1].mixer_job,'a'.repeat(12));assert.equal(events.length,0);
 release();await save;assert.deepEqual(events,['sessionReview']);assert.equal(ctx.fullSession.mixes[1].has_reference,true);
});

test('pending folder picker blocks a second download and cancellation releases it',async()=>{
 const a=src.indexOf('async function downloadSessionMasters(');const b=src.indexOf('\nconst sessionResultCache',a);
 let pickers=0,reject;const messages=[];
 const ctx={sessionDownloads:{busy:false},fullSession:{id:'qa'},toast:m=>messages.push(m),
 chooseSessionDownloadDestination:()=>{pickers++;return new Promise((_,r)=>{reject=r;});}};
 vm.runInNewContext(src.slice(a,b)+'\nthis.downloadSessionMasters=downloadSessionMasters;',ctx);
 const first=ctx.downloadSessionMasters([{id:1}]);assert.equal(ctx.sessionDownloads.busy,true);
 await ctx.downloadSessionMasters([{id:1}]);assert.equal(pickers,1);assert.match(messages[0],/already saving/);
 reject(Object.assign(Error('cancel'),{name:'AbortError'}));await first;assert.equal(ctx.sessionDownloads.busy,false);
 const retry=ctx.downloadSessionMasters([{id:1}]);assert.equal(pickers,2);
 reject(Error('picker failed'));await retry;assert.equal(ctx.sessionDownloads.busy,false);assert.equal(messages.at(-1),'picker failed');
});
test('transfer progress is keyed to session, window and track; only receipt is complete',()=>{
 const a=src.indexOf('const uploader =');const b=src.indexOf('// Queue the original ranges',a);
 const ctx={fullSession:{id:'A'}};
 vm.createContext(ctx);vm.runInContext(src.slice(a,b),ctx);
 const result=vm.runInContext(`(()=>{
 const w={file:'voice.wav',window:[0,2]},song={start:0,end:2};
 setTransferTrack(w,'preparing');const p=transferTracksFor(song,['voice.wav','kick.wav']);
 setTransferTrack(w,'sending',.5);const s=transferTracksFor(song,['voice.wav']);
 setTransferTrack(w,'registering',.99);const r=transferTracksFor(song,['voice.wav']);
 setTransferTrack(w,'ready',1);const d=transferTracksFor(song,['voice.wav']);
 fullSession.id='B';return [p[0].active,p[1].phase??null,s[0].progress,r[0].progress,d[0].progress,transferTracksFor(song,['voice.wav'])];
 })()`,ctx);
 assert.deepEqual(JSON.parse(JSON.stringify(result)),[true,null,.5,.99,1,null]);
});
