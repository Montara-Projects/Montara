const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../web/full-session.js'),'utf8');
const code=source.slice(source.indexOf('async function mixSongsLocally('),source.indexOf('\n}',source.indexOf('async function mixSongsLocally('))+2);
function context(adapter,planAdapter){
  const session={data:{uses_previews:true},localProgress:{},localResults:[],id:'qa'};
  const state={mixed:0,uploads:0};
  const ctx={fullSession:session,URLSearchParams,console:{info(){},warn(){}},
    montaraCompanion:{detect:async()=>{},localMixer:()=> 'mixer',localMixerAdapter:()=>adapter,
      mixSong:async()=>{state.mixed++;return {blob:{},seconds:1};}},
    checkSessionCancel(){},paintSessionRender(){},drawSessionResults(){},
    $:()=>({}),api:async()=>({mixer:'mixer',adapter:planAdapter,tracks:[],window:[0,1]}),
    AbortController,File:class{},sendResumableUpload:async()=>{state.uploads++;},
    sessionRequest:async()=>{},toast(){}};
  vm.createContext(ctx);vm.runInContext(code,ctx);
  return {ctx,state};
}
test('adapter mismatch stops before any upload or local mix',async()=>{
  const {ctx,state}=context('old','new');
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{}),/Original transfers were not started/);
  assert.equal(state.mixed,0);assert.equal(state.uploads,0);
});
test('matching adapter retains local result path',async()=>{
  const {ctx,state}=context('new','new');
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1,name:'Song'}],{});
  assert.equal(result.length,0);assert.equal(state.mixed,1);assert.equal(state.uploads,1);
});
test('reviewed pans require matching plan and adapter, never implicit server transfer',async()=>{
  const {ctx,state}=context('new','new');
  const settings={pans:{voice:0.5}};
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:settings}),/Original transfers were not started/);
  assert.equal(state.mixed,0);
  ctx.api=async()=>({mixer:'mixer',adapter:'new',pans:settings.pans,tracks:[],window:[0,1]});
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:settings});
  assert.equal(result.length,0);assert.equal(state.mixed,1);assert.equal(state.uploads,1);
});
test('reference retains the explicitly unsupported server route',async()=>{
  const {ctx,state}=context('new','new');
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{reference:'reference.wav'}});
  assert.equal(result.length,1);assert.equal(state.mixed,0);
});
test('private reference marker retains server route without exposing its path',async()=>{
  const {ctx,state}=context('new','new');
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{has_reference:true}});
  assert.equal(result.length,1);assert.equal(state.mixed,0);assert.equal(state.uploads,0);
});

test('reviewed base gains are sent to a compatible local mixer and registered',async()=>{
  const {ctx,state}=context('new','new');
  const settings={base_gains:{voice:-7}};
  ctx.api=async()=>({mixer:'mixer',adapter:'new',base_gains:settings.base_gains,tracks:[],window:[0,1]});
  ctx.montaraCompanion.mixSong=async(plan,mix)=>{assert.equal(plan.base_gains.voice,-7);assert.equal(mix.base_gains.voice,-7);state.mixed++;return {blob:{},seconds:1};};
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:settings});
  assert.equal(result.length,0);assert.equal(state.mixed,1);assert.equal(state.uploads,1);
});
test('old server plan cannot silently discard saved base gains or transfer originals',async()=>{
  const {ctx,state}=context('new','new');
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{base_gains:{voice:-7}}}),/Original transfers were not started/);
  assert.equal(state.mixed,0);assert.equal(state.uploads,0);
});

test('reviewed local DSP failure must not fall back to original transfer',async()=>{
  const {ctx,state}=context('new','new');
  ctx.api=async()=>({mixer:'mixer',adapter:'new',base_gains:{voice:-7},tracks:[],window:[0,1]});
  ctx.montaraCompanion.mixSong=async()=>{throw new Error('DSP error');};
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{base_gains:{voice:-7}}}),/Original transfers were not started/);
  assert.equal(state.uploads,0);
});
test('reviewed local result failure must not fall back to original transfer',async()=>{
  const {ctx}=context('new','new');
  ctx.api=async()=>({mixer:'mixer',adapter:'new',base_gains:{voice:-7},tracks:[],window:[0,1]});
  ctx.sessionRequest=async()=>{throw new Error('receipt rejected');};
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{base_gains:{voice:-7}}}),/Original transfers were not started/);
});

test('missing local mixer cannot silently trigger original transfers for saved mixes',async()=>{
  const {ctx,state}=context('new','new');
  ctx.montaraCompanion.localMixer=()=>null;
  await assert.rejects(ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{base_gains:{voice:-7}}}),/Original transfers were not started/);
  assert.equal(state.mixed,0);assert.equal(state.uploads,0);
});
test('already verified local capability is not reset by a silent permission probe',async()=>{
  const {ctx,state}=context('new','new');
  ctx.montaraCompanion.detect=async()=>{throw Error('Unexpected background health probe');};
  const left=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{});
  assert.equal(left.length,0);assert.equal(state.mixed,1);assert.equal(state.uploads,1);
});
