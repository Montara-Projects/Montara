const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');

test('one unverified camera stops Stage before edit and keeps every input',async()=>{
  const source=fs.readFileSync('web/montara.js','utf8');
  const policy=vm.runInNewContext(fs.readFileSync('web/sync-selection.js','utf8')+';SyncSelection');
  const ready={id:'a',path:'/ready.mp4',name:'Ready'},silent={id:'b',path:'/silent.mp4',name:'Silent'};
  const clips={ready:{source_path:ready.path,offset_sec:0,duration_sec:30},silent:{source_path:silent.path,unstable_sync:true,low_confidence:true}};
  const state={projectId:'/project',syncExcluded:new Set()},resolved=[];
  class Cancelled extends Error{}
  const context={state,pageWork:{id:'page'},videos:()=>[ready,silent],SyncSelection:policy,WorkCancelled:Cancelled,
    saveFillerRoles:async()=>{},workRequest:async()=>({}),followPageWork:()=>{},waitFor:async()=>{},
    api:async()=>({clips,master_duration_sec:30}),checkWork:()=>{},renderFiles:()=>{},
    showCameraTiming:pending=>resolved.push(...pending)};
  const a=source.indexOf('function updateCameraTiming('),b=source.indexOf('function showCameraTiming(',a);
  vm.runInNewContext(source.slice(a,b),context);
  const c=source.indexOf('async function prepareStageSources('),d=source.indexOf('\nasync function make()',c);
  const prepare=vm.runInNewContext(source.slice(c,d)+';prepareStageSources',context);
  const input={videos:[ready.path,silent.path]};
  await assert.rejects(()=>prepare(1,input,'Stage'),Cancelled);
  assert.deepEqual(input.videos,[ready.path,silent.path]);
  assert.deepEqual(resolved,[silent]);
  assert.equal(silent.syncClipId,'silent');
  assert.equal(state.syncExcluded.has(silent.path),true);
  clips.silent={source_path:silent.path,offset_sec:0,duration_sec:30,manual_override:true};
  await prepare(2,input,'Stage');
  assert.equal(state.syncExcluded.has(silent.path),false);
});
