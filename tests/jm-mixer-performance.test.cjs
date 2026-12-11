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
   nextMixSection:{},stopMix(){},show:s=>events.push(s),drawSessionSongs(){},toast(){},
   $:s=>{if(!buttons.has(s))buttons.set(s,{textContent:'Apply',addEventListener:(_,fn)=>{handler=fn;}});return buttons.get(s);},
   api:async()=>({}),sessionRequest:async(...args)=>{calls.push(args);await pending;return {saved_song_mixes:Object.fromEntries(songs.map(s=>[s.id,{pans:{voice:.5}}])),results:[]};}};
 vm.runInNewContext(src.slice(a,b),ctx);
 const save=handler();assert.match(buttons.get('#mixAll').textContent,/Saving all 13/);
 await new Promise(setImmediate);assert.equal(calls.length,1);assert.equal(calls[0][1].windows.length,13);assert.equal(events.length,0);
 release();await save;assert.equal(Object.keys(ctx.fullSession.mixes).length,13);assert.deepEqual(events,['sessionReview']);assert.equal(buttons.get('#mixAll').disabled,false);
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
