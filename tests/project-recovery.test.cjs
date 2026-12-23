const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const source=fs.readFileSync('web/montara.js','utf8');
function harness(){
 const saved=new Map(),requests=[];let rev=0;const data={projectId:'/owner/a',audioTask:null};const cap={list:[{text:'Stay',start:1,end:4,x:20,y:80,size:52,color:null,font:'',effect:'fade'}],style:'clean_bottom',timed:true};
 const ctx={crypto:require('node:crypto').webcrypto,state:data,cap,mix:{plan:null,sources:[]},JSON,Promise,setTimeout,clearTimeout,window:{addEventListener(){}},document:{addEventListener(){}},$(){return {value:'Encore'}},toast(){},audioSaveQueue:Promise.resolve(),api:async(path,body)=>{requests.push({path,body});if(!body)return {project_id:data.projectId,revision:String(rev),state:saved.get(data.projectId)||{}};assert.equal(body.project_id,data.projectId);assert.equal(body.revision,String(rev));saved.set(data.projectId,body.state);return {revision:String(++rev)};}};
 vm.createContext(ctx);vm.runInContext(source.slice(source.indexOf('const recovery ='),source.indexOf('function rememberOpenEdit')),ctx);
 return {ctx,requests,saved,run:s=>vm.runInContext(s,ctx)};
}
test('phase recovery follows last valid phase, never starts finished work',()=>{
 const h=harness();for(const step of ['frames','captions','result','mix'])assert.equal(h.run(`recoveryPhase('${step}','done',true)`),step);
 assert.equal(h.run("recoveryPhase('captions','waiting_review',false)"),'frames');
 assert.equal(h.run("recoveryPhase('result','running',true)"),'making');
});
test('draft survives save and fresh UI state; project and revisions accompany writes',async()=>{
 const h=harness();h.run("recovery.captionProject=state.projectId;recovery.step='captions'");await h.run('flushRecovery()');
 const stored=h.saved.get('/owner/a');assert.equal(stored.captions.list[0].text,'Stay');assert.equal(stored.captions.title,'Encore');
 h.ctx.cap.list[0].start=2;await h.run('flushRecovery()');assert.equal(h.saved.get('/owner/a').captions.list[0].start,2);
 h.ctx.state.projectId='/owner/b';h.run("recovery.captionProject=null;recovery.step='frames'");await h.run('flushRecovery()');assert.equal(h.saved.get('/owner/b').captions,undefined);assert.equal(h.saved.get('/owner/a').captions.list[0].start,2);
});
test('reopening does not save loading phase or overwrite saved captions',async()=>{
 const h=harness();h.run("recovery.restoring=true;recovery.step='result'");await h.run('flushRecovery()');assert.equal(h.requests.length,0);
 assert.ok(source.includes("if(phase==='captions'){openCaptions();return;}"));
 assert.ok(source.includes("showResult(current,{restored:true})"));
 assert.ok(source.includes("recovery.restoring=false;state.projectId=null; show('home')"));
 assert.ok(source.includes('async function openMixer(sessionTracks = null, restoredProject = null, previewKey = null)'));
 const bridge=fs.readFileSync('urano/native_owner_browser_bridge.js','utf8');assert.ok(bridge.includes("?resume=saved"));assert.ok(!bridge.includes("step:'footage',name:loaded.name"));
});
