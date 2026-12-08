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
test('unsupported saved pan retains server route',async()=>{
  const {ctx,state}=context('new','new');
  const result=await ctx.mixSongsLocally([{id:1,start:0,end:1}],{1:{pans:{voice:0.5}}});
  assert.equal(result.length,1);assert.equal(state.mixed,0);
});
