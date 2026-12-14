const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {test}=require('node:test'),assert=require('node:assert/strict');
const full=fs.readFileSync(path.join(__dirname,'../web/full-session.js'),'utf8');
const mixer=fs.readFileSync(path.join(__dirname,'../web/montara.js'),'utf8');
test('restored EQ overrides survive even when identical to a new automatic baseline',()=>{
 const track={file:'voice.wav',auto_fader_db:-10,fader_db:-10,pan:0,mute:false,eq:{mid:{db:2}}};
 const ctx={mix:{plan:{tracks:[track]}}};
 const start=full.indexOf('function applySavedMix('),end=full.indexOf('async function openSongMixer',start);
 const a=mixer.indexOf('function eqIsEdited('),b=mixer.indexOf('// Solo is for listening only',a);
 vm.runInNewContext(full.slice(start,end)+mixer.slice(a,b)+';this.applySavedMix=applySavedMix;this.eqChanges=eqChanges;',ctx);
 ctx.applySavedMix({eq:{'voice.wav':{eq_mid_gain_db:2}},effects:{'voice.wav':{reverb:.8}},pans:{'voice.wav':-.7},mutes:{'voice.wav':true},faders:{'voice.wav':3}});
 assert.equal(track.fx.reverb.enabled,true);assert.equal(track.fx.reverb.amount,80);
 assert.equal(track.fader_db,-7);assert.equal(track.pan,-.7);assert.equal(track.mute,true);
 assert.equal(ctx.eqChanges()['voice.wav'].eq_mid_gain_db,2);
});
test('same saved revision plays twice with one audio download; new revision downloads again',async()=>{
 const song={id:1,start:0,end:8};let revision='a'.repeat(64),reads=0,plays=0;
 const player={generation:0,controllers:new Set(),urls:new Set()};
 const ctx={fullSession:{id:'test',mixes:{1:{}}},songList:()=>[song],sessionPlayer:player,
 stopSongPreview(){player.generation++;player.index=null;player.controllers.clear();player.urls.clear();},
 document:{querySelector:()=>null},$:()=>({textContent:''}),paintSong(){},
 api:async()=>({status:'ready',source:'final',media_revision:revision}),
 fetch:async()=>{reads++;return new Response(new Uint8Array([1,2,3]),{status:206,headers:{'X-Montara-Mix-Media':revision,'Content-Type':'audio/mpeg','Content-Range':'bytes 0-2/3'}})},
 Audio:class{addEventListener(){} async play(){plays++;}pause(){}},
 URL:{createObjectURL:()=> 'blob:fake'},Blob,AbortController,requestAnimationFrame:()=>1,toast:m=>{throw Error(m)},setTimeout};
 const a=full.indexOf('const savedMixBlobs='),b=full.indexOf('// Show the actual Companion',a);
 vm.runInNewContext(full.slice(a,b)+';this.playSavedSongMix=playSavedSongMix;',ctx);
 await ctx.playSavedSongMix(0);await ctx.playSavedSongMix(0);
 assert.equal(reads,1);assert.equal(plays,2);
 revision='b'.repeat(64);await ctx.playSavedSongMix(0);
 assert.equal(reads,2);assert.equal(plays,3);
});

test('Apply All prepares every saved song regardless of export checkbox, without Play',async()=>{
 const songs=[{id:1,start:0,end:8,selected:false},{id:2,start:8,end:16,selected:true},{id:3,start:16,end:24,selected:false}];
 const calls=[],ready=new Set();
 const ctx={fullSession:{id:'test',active:true,busy:false,data:{songs},mixes:{1:{},2:{},3:{}}},songList:()=>songs,
 document:{querySelector:()=>null},$:key=>key==='#sessionReview'?{hidden:false}:null,
 paintSong(){},console,setTimeout:fn=>queueMicrotask(fn),
 api:async(url,body)=>{
   if(body){calls.push(body);ready.add(body.song);return {status:'rendering'};}
   const id=Number(url.split('song=')[1]);return {status:ready.has(id)?'ready':'not-started'};
 }};
 const a=full.indexOf('const savedMixBlobs='),b=full.indexOf('async function playSavedSongMix(',a);
 vm.runInNewContext(full.slice(a,b)+';this.enqueue=queueSavedAuditions;this.running=()=>auditionQueueRunning;this.states=()=>songsForTest();function songsForTest(){return songList().map(song=>auditionStates.get(savedMixWaveKey(song)));}',ctx);
 ctx.enqueue(songs);
 for(let i=0;i<100&&ctx.running();i++)await new Promise(resolve=>setImmediate(resolve));
 assert.equal(ctx.running(),false);
 assert.deepEqual(calls.map(v=>v.song),[1,2,3]);
 assert.ok(calls.every(v=>v.background===true));
 assert.deepEqual(Array.from(ctx.states()),['ready','ready','ready']);
 ctx.enqueue(songs);assert.equal(ctx.running(),false);
 assert.equal(calls.length,3);
});
