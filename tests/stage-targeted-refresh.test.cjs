const assert=require('node:assert/strict');
const {test}=require('node:test');
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');
const from=source.indexOf('async function refreshEditedStageShot(');
const to=source.indexOf('async function swap(',from);
assert.ok(from>0&&to>from);
function fixture({platform='youtube',ready=false,failed=false,cancel=false,busy=false,dialog=false,readFails=false}={}){
 const calls=[],timers=[],state={platform,projectId:'p',framesPending:false,framesPoll:12,frameMutationBusy:false};
 const work={generation:1,cancelled:false};
 let polls=0;
 const ctx={state,work,editedShotRefreshes:0,document:{querySelector:()=>dialog?{}:null},
 clearTimeout:t=>timers.push(t),
 setTimeout:(fn,ms)=>{assert.equal(ms,300);if(cancel){work.generation++;state.framesPending=false;}if(busy)state.frameMutationBusy=true;fn();},
 pollFrames:()=>{assert.equal(ctx.editedShotRefreshes,0);polls++},
 refreshFrames:async(render,index)=>{calls.push([render,index]);if(!render&&readFails)throw new Error('503');
  return {items:[{index:3,thumbnail:ready||!render?'new.jpg':null,thumbnail_status:failed?'failed':'missing',preview_ready:ready||!render}]};}};
 vm.createContext(ctx);const readySource=source.slice(source.indexOf("const stageMediaReady="),source.indexOf("function stageReadyPrefix("));vm.runInContext(readySource+source.slice(from,to),ctx);
 return {ctx,calls,state,polls:()=>polls};
}
test('ready Stage shot needs one render-scoped request only',async()=>{
 const f=fixture({ready:true});await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);
});
test('pending shot gets one early read-only scoped check and fallback poll',async()=>{
 const f=fixture();await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3],[false,3]]);assert.equal(f.polls(),1);
});
test('failed picture does not trigger another request',async()=>{
 const f=fixture({failed:true});await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);
});
test('new project/generation cannot receive the delayed check',async()=>{
 const f=fixture({cancel:true});await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);assert.equal(f.polls(),0);
});
test('concurrent mutation or reopened dialog suppresses early read',async()=>{
 for(const options of [{busy:true},{dialog:true}]){const f=fixture(options);await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);assert.equal(f.ctx.editedShotRefreshes,0);}
});
test('transient failure releases the refresh guard and retains polling',async()=>{
 const f=fixture({readFails:true});await assert.rejects(f.ctx.refreshEditedStageShot(3),/503/);assert.equal(f.ctx.editedShotRefreshes,0);assert.equal(f.polls(),1);
});
test('Push retains existing single refresh semantics',async()=>{
 const f=fixture({platform:'reel'});await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);
});

test('new project with pending frames regains ordinary polling',async()=>{
 const f=fixture({cancel:true});
 f.ctx.setTimeout=(fn,ms)=>{f.ctx.work.generation++;f.state.projectId='next';f.state.framesPending=true;fn();};
 await f.ctx.refreshEditedStageShot(3);assert.deepEqual(f.calls,[[true,3]]);assert.equal(f.polls(),1);
});
test('queued scoped refresh cannot cross project identity',async()=>{
 const calls=[];let release;
 const ctx={framesRequest:new Promise(r=>release=r),work:{generation:1,cancelled:false},state:{projectId:'p'},updateFrames:async(...a)=>calls.push(a)};
 vm.createContext(ctx);const a=source.indexOf('async function refreshFrames('),b=source.indexOf('async function updateFrames(',a);
 vm.runInContext(source.slice(a,b),ctx);
 const pending=ctx.refreshFrames(true,3);ctx.state.projectId='next';release();
 await pending;assert.deepEqual(calls,[]);
});
