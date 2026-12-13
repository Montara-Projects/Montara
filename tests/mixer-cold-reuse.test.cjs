const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const js=fs.readFileSync('web/full-session.js','utf8');
test('phase labels report actual stage, never a fabricated percentage or ETA',()=>{
 const start=js.indexOf('function sessionMixPhase('),end=js.indexOf('function paintSessionRender(',start);
 const c={};vm.createContext(c);vm.runInContext(js.slice(start,end),c);
 assert.equal(c.sessionMixPhase({phase:'persisting'}),'Saving verified result');
 assert.equal(c.sessionMixPhase({phase:'ready'}),'Receiving mix');
 assert.equal(c.sessionMixPhase({phase:'mixing'}),'Mixing DSP');
 assert.equal(c.sessionMixPhase({phase:'missing'}),'');
});
test('verified existing excerpt skips prepare, mismatch uses existing preparation',async()=>{
 const start=js.indexOf('async function openSongMixer('),end=js.indexOf('// Audition a different moment',start);
 async function run(match){
  const nodes=new Map();const $=k=>{if(!nodes.has(k))nodes.set(k,{classList:{add(){}},textContent:'',hidden:false,disabled:false});return nodes.get(k)};
  const song={id:2,start:10,end:20,name:'QA'};let requests=0,opened=[];
  const data={songs:[song],preview_tracks:['bounded.wav'],prepared_preview:{key:'verified',song:2,start:10,end:match?20:19,at:null}};
  const c={songList:()=>[song],fullSession:{data,id:'session',mixCache:{},mixes:{},forVideo:false},mix:{plan:{tracks:[]}},
   stopSongPreview(){},mixLoadingScreen:()=>()=>{},waitSession:async a=>a,sessionRequest:async()=>{requests++;return {...data,prepared_preview:{...data.prepared_preview,end:20}}},
   openMixer:async(...args)=>opened.push(args),applySavedMix(){},renderStrips(){},checkSessionCancel(){},$: $, $$:()=>[],toast(){},show(){},songKey:()=>'',clock:()=>''};
  vm.createContext(c);vm.runInContext(js.slice(start,end),c);await c.openSongMixer(0);
  assert.equal(requests,match?0:1);assert.equal(opened[0][2],'verified');
 }
 await run(true);await run(false);
});
test('render feedback is populated before the first network await; tracks finish only after result bytes',()=>{
 const block=js.slice(js.indexOf('async function renderFullSession('),js.indexOf('// ---------- songs mixed'));
 assert.ok(block.indexOf("phase:'checking'")<block.indexOf('await sessionRequest'));
 assert.ok(block.indexOf('showSessionProgress(')<block.indexOf('await sessionRequest'));
 const local=js.slice(js.indexOf('async function mixSongsLocally('),js.indexOf('function drawSessionResults('));
 assert.ok(local.indexOf('const {blob,seconds}=await')<local.indexOf('media_verified:true'));
 assert.match(local,/await sessionRequest\(.*local-result/);
});
test('cached analysis bypasses only the decorative fader replay, not buffer loading',()=>{
 const app=fs.readFileSync('web/montara.js','utf8');
 const begin=app.indexOf('const dance2 = ready.analysis_cache_hit');
 const block=app.slice(begin,app.indexOf('async function',begin));
 assert.match(block,/await loadBuffers\(\)/);
 assert.match(block,/if \(ready.analysis_cache_hit === true\) \{\s*renderStrips\(\)/);
 const cached=block.slice(block.indexOf('if (ready.analysis_cache_hit'),block.indexOf('$("#mixStatus")'));
 const nodes=Object.fromEntries(['#playMix','#resetMix','#mixBack'].map(id=>[id,{disabled:true}]));
 const c={ready:{analysis_cache_hit:true},renderStrips(){},$:id=>nodes[id]};vm.createContext(c);
 vm.runInContext('(async()=>{'+cached+'})()',c);
 assert.ok(Object.values(nodes).every(n=>n.disabled===false));
});
