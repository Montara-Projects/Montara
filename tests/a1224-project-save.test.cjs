const {test}=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const editor=fs.readFileSync('web/montara.js','utf8');
const helper=editor.slice(editor.indexOf('function readLocalFolder('),editor.indexOf('function showResult('));
test('old project prompts once, retries rejected save, remembers latest only',async()=>{
 const store=new Map, state={projectId:'owner-project',files:[],localProject:null}, calls=[];
 let failed=true;
 const companion={info:{},projectFolder:async()=>{calls.push('picker');return {id:'0123456789abcdef',folder:'/qa/project'}},saveInProject:async(id,name,blob,opts)=>{
   assert.equal(opts.versioned,true);calls.push(name);if(failed)throw new Error('disk');return '/qa/project/Reel.mp4';
 }};
 const ctx={state,montaraCompanion:companion,localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)},$:()=>({value:'Reel'}),todayName:()=>'',projectDownloadName:()=> 'Reel.mp4',toast:()=>{},window:{montaraReadRender:async()=>new Blob(['real'])},URL,location:new URL('https://montara.test/')};
 vm.createContext(ctx);vm.runInContext(helper,ctx);
 const s={result:{path:'render1.mp4'}};
 await ctx.saveFinishedRender(s);assert.equal(state.savedLocally,undefined);assert.equal(calls.filter(x=>x==='picker').length,1);
 failed=false;await ctx.saveFinishedRender(s);assert.equal(state.savedLocally,true);
 await ctx.saveFinishedRender(s);assert.equal(calls.filter(x=>x==='Reel.mp4').length,2);
 state.localProject=null;state.resultSave=null;assert.equal((await ctx.ensureLocalFolder()).id,'0123456789abcdef');
 await ctx.saveFinishedRender(s,{restored:true});assert.equal(calls.filter(x=>x==='Reel.mp4').length,2);
 await ctx.saveFinishedRender({result:{path:'render2.mp4'}});assert.equal(calls.filter(x=>x==='Reel.mp4').length,3);
 assert.equal(JSON.parse(store.get('montara-render-receipt:owner-project')).key,'render2.mp4');
});
