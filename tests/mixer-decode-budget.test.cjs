const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const app=fs.readFileSync('web/montara.js','utf8');
const code=app.slice(app.indexOf('async function loadBuffers()'),app.indexOf('function startMix(',app.indexOf('async function loadBuffers()')));
function setup({warm=false,failFirst=false}={}){
 let running=0,peak=0,requests=0,rejected=false;
 const mix={job:'a'.repeat(12),buffers:{},plan:{duration:41,tracks:Array.from({length:14},(_,i)=>({file:String(i)+'.wav'}))},ctx:{async decodeAudioData(data){
  running++;peak=Math.max(peak,running);
  try{await new Promise(r=>setTimeout(r,3));if(failFirst&&!rejected){rejected=true;throw Error('Unsupported compressed data')};return {id:new Uint8Array(data)[0]};}finally{running--}
 }}};
 if(warm)for(let i=0;i<14;i++)mix.buffers[i+'.wav']={id:i};
 const seek={};const c={mix,$:()=>seek,console,setTimeout:r=>setImmediate(r),fetch:async url=>{requests++;const match=url.match(/\/([0-9]+)\.wav/);return {ok:true,arrayBuffer:async()=>new Uint8Array([Number(match[1])]).buffer}}};
 vm.createContext(c);vm.runInContext(code,c);
 return {c,mix,seek,stats:()=>({running,peak,requests})};
}
test('all previews download concurrently but at most two codec calls run; readiness waits for all',async()=>{
 const {c,mix,seek,stats}=setup();let ready=false;const promise=c.loadBuffers().then(()=>ready=true);
 await new Promise(r=>setImmediate(r));assert.equal(stats().requests,14);assert.equal(ready,false);assert.ok(stats().peak<=2);
 await promise;assert.equal(stats().peak,2);assert.equal(stats().running,0);assert.equal(seek.max,'41');
 for(let i=0;i<14;i++)assert.equal(mix.buffers[i+'.wav'].id,i);
});
test('valid decoded previews require no download or decoding',async()=>{
 const {c,mix,stats}=setup({warm:true});const before=JSON.stringify(mix.buffers);await c.loadBuffers();
 assert.equal(stats().requests,0);assert.equal(stats().peak,0);assert.equal(JSON.stringify(mix.buffers),before);
});
test('a failed codec lane releases its slot and keeps the existing WAV retry',async()=>{
 const {c,mix,stats}=setup({failFirst:true});await c.loadBuffers();
 assert.equal(stats().requests,15);assert.equal(stats().peak,2);assert.equal(Object.keys(mix.buffers).length,14);assert.equal(stats().running,0);
});
