const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');
const extract=(from,to)=>source.slice(source.indexOf(from),source.indexOf(to,source.indexOf(from)));

test('cached synchronization still starts the page heartbeat for the new edit',async()=>{
 const events=[],state={projectId:'/saved',platform:'youtube'},data={master:'/master',videos:['/camera']};
 const make=vm.runInNewContext(extract('async function make()','async function status(')+';make',{
  state,beginWork:()=>1,$:()=>({value:'Saved'}),inputs:()=>data,setProgress:()=>{},show:()=>{},initIngestIndicator:()=>{},
  prepareStageSources:async()=>({input:data,sync:{master_duration_sec:800,clips:{}}}),videos:()=>[{path:'/camera'}],range:{start:0,end:30},
  SyncSelection:{windowCoverage:()=>({valid:true,covered:true})},mix:{},workRequest:async(_g,path)=>{events.push(path);},
  pageWork:{id:'page'},followPageWork:p=>events.push(['heartbeat',p]),startPolling:()=>events.push('poll')
 });
 await make();assert.deepEqual(events,['/settings/stage-performers','/wizard/start',['heartbeat','/saved'],'poll']);
});

test('page heartbeat remains active beyond the two-minute cancellation deadline',async()=>{
 let now=0,deadline=120000,beat,requests=0;
 const ctx={crypto:{randomUUID:()=> 'page'},clearInterval:()=>{},setInterval:(callback,ms)=>{assert.equal(ms,30000);beat=callback;return 1;},
  api:async(path,body)=>{assert.equal(path,'/wizard/heartbeat');assert.equal(body.project_id,'/saved');requests++;deadline=now+120000;}};
 vm.createContext(ctx);vm.runInContext(extract('const pageWork =','window.addEventListener(\'pagehide\'')+';followPageWork("/saved");',ctx);
 for(now=30000;now<=300000;now+=30000){assert.ok(now<deadline);beat();}
 assert.equal(requests,11);
});

test('cancelled shot preparation stops the spinner before asking for previews',async()=>{
 const state={},calls=[];
 const open=vm.runInNewContext(extract('async function checkReviewJob()','// A long concert can contain')+';openFrames',{
  showNavigating:false,state,work:{generation:1},$:()=>({innerHTML:''}),setProgress:()=>{},show:()=>{},
  status:async()=>({status:'cancelled'}),refreshFrames:async()=>calls.push('preview'),loadMusicCuts:async()=>{},pollFrames:()=>{}
 });
 await assert.rejects(open(),/Shot preparation stopped/);assert.equal(calls.length,0);
});

test('opening an edit still preparing thumbnails keeps tracking its real job',async()=>{
 const state={},calls=[];
 const open=vm.runInNewContext(extract('async function checkReviewJob()','// A long concert can contain')+';openFrames',{
  showNavigating:false,state,work:{generation:1},$:()=>({innerHTML:''}),setProgress:()=>{},show:()=>{},
  status:async()=>({status:'running'}),refreshFrames:async()=>calls.push('preview'),startPolling:()=>calls.push('job'),WorkCancelled:class extends Error{}
 });
 await open();assert.deepEqual(calls,['job']);assert.equal(state.framesPending,false);
});

test('a cancellation during preview preparation ends polling with a visible error',async()=>{
 const failures=[],state={waitingFrames:true,framesPending:true},work={generation:1};let pending;
 const ctx={state,work,editedShotRefreshes:0,musicShotOpening:false,clearTimeout:()=>{},setTimeout:callback=>{pending=callback;},
  $:()=>({hidden:true}),document:{querySelector:()=>null},checkReviewJob:async()=>{throw new Error('Shot preparation stopped');},
  refreshFrames:async()=>assert.fail('cancelled job must not keep fetching previews'),fail:e=>failures.push(e.message)};
 vm.createContext(ctx);vm.runInContext(extract('function pollFrames()','async function checkReviewJob()')+';pollFrames();',ctx);
 await pending();assert.deepEqual(failures,['Shot preparation stopped']);assert.equal(state.waitingFrames,false);assert.equal(state.framesPending,false);
});

test('review handoff failures remain visible after the ordinary poll is stopped',async()=>{
 const failures=[],state={pollGeneration:0,platform:'youtube'};let callback;
 const ctx={state,stopPolling:()=>{state.pollGeneration++;},status:async()=>({status:'waiting_review'}),renderStatus:()=>{},
  setTimeout:fn=>{callback=fn;},openFrames:async()=>{throw new Error('Shot preparation stopped');},fail:e=>failures.push(e.message),console};
 vm.createContext(ctx);vm.runInContext(extract('function startPolling()','function stopPolling()')+';startPolling();',ctx);
 await callback();assert.deepEqual(failures,['Shot preparation stopped']);
});


test('restoring a saved review does not add a loading step to browser history',async()=>{
 const history=[],ctx={showNavigating:false,state:{},work:{generation:1},$:()=>({innerHTML:''}),setProgress:()=>{},
  status:async()=>({status:'waiting_review'}),loadMusicCuts:async()=>{},pollFrames:()=>{},WorkCancelled:class extends Error{}};
 ctx.show=step=>{if(!ctx.showNavigating)history.push(step);};
 ctx.refreshFrames=async()=>{ctx.state.framesPending=false;ctx.show('frames');};
 vm.createContext(ctx);vm.runInContext(extract('async function checkReviewJob()','// A long concert can contain')+';var open=openFrames;',ctx);
 await ctx.open();assert.deepEqual(history,['frames']);assert.equal(ctx.showNavigating,false);
});

test('reloading a tab keeps its navigation flow, while a fresh tab gets a new one',()=>{
 const line=source.slice(source.indexOf('let navigationFlow ='),source.indexOf('let navigationFlow =')+source.slice(source.indexOf('let navigationFlow =')).indexOf('\n'));
 for(const saved of [null,{montaraFlow:'existing-flow'}]){
  const result=vm.runInNewContext(line+';navigationFlow',{history:{state:saved},crypto:{randomUUID:()=> 'new-flow'}});
  assert.equal(result,saved?'existing-flow':'new-flow');
 }
});


test('loading a recovered project leaves its existing history entry intact',()=>{
 const from=source.indexOf('  if (!showNavigating',source.indexOf('function show(id)'));
 const block=source.slice(from,source.indexOf('  $$(".screen")',from));
 for(const restoring of [true,false]){
  const writes=[],history={state:{montaraFlow:'flow',montaraStep:'frames'},replaceState:()=>writes.push('replace'),pushState:()=>writes.push('push')};
  vm.runInNewContext(block,{id:'making',showNavigating:false,recovery:{restoring},history,navigationFlow:'flow',state:{platform:'youtube',projectId:'p'},modeQuestion:'root',location:{href:'https://example.test'}});
  assert.deepEqual(writes,restoring?[]:['push']);
 }
});
