const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/full-session.js','utf8');
const start=source.indexOf("document.addEventListener('DOMContentLoaded',()=>{",source.indexOf('// Keep the exact session through a refresh;'));
const end=source.indexOf('\n});',start)+4;
function resume(savedSession,savedEdit){
 let boot,phase='home',cleared=false,requested=false;
 const c=vm.createContext({document:{addEventListener:(event,fn)=>boot=fn},
 sessionStorage:{getItem:key=>key==='montara-open-session'?savedSession:savedEdit},
 clearTimeout:()=>cleared=true,introTimer:1,state:{},show:value=>phase=value,
 $:()=>({click:()=>{assert.equal(phase,'footage','existing bridge waits for visible Footage');requested=true;}})});
 vm.runInContext(source.slice(start,end),c);boot();return{phase,cleared,requested};
}
test('saved Full Session enters the existing readiness gate before requesting recovery',()=>{
 assert.deepEqual(resume('a'.repeat(12),null),{phase:'footage',cleared:true,requested:true});
});
test('normal Home and explicit video recovery keep their existing startup',()=>{
 assert.deepEqual(resume(null,null),{phase:'home',cleared:false,requested:false});
 assert.deepEqual(resume('a'.repeat(12),'saved-video'),{phase:'home',cleared:false,requested:false});
});
