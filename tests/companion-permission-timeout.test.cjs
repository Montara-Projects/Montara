const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
function fixture(initial='prompt', supported=true) {
  let now=0,next=0,request;
  const timers=new Map(), listeners=new Set();
  const permission={state:initial,
    addEventListener:(event,fn)=>listeners.add(fn),
    removeEventListener:(event,fn)=>listeners.delete(fn)};
  const context=vm.createContext({AbortController,
    navigator:{permissions:{query:async()=>{if(!supported)throw new TypeError();return permission;}}},
    setTimeout:(fn,ms)=>{const id=++next;timers.set(id,{at:now+ms,fn});return id;},
    clearTimeout:id=>timers.delete(id),
    fetch:(url,options)=>new Promise((resolve,reject)=>{
      request={url,options,resolve,reject};
      options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError')),{once:true});
    })});
  vm.runInContext(fs.readFileSync('web/companion.js','utf8')+';globalThis.client=montaraCompanion;',context);
  return {client:context.client,listeners,timers,get request(){return request;},
    async flush(){for(let i=0;i<8;i++)await Promise.resolve();},
    async tick(ms){now+=ms;for(const [id,t]of [...timers])if(t.at<=now){timers.delete(id);t.fn();}await this.flush();},
    decide(state){permission.state=state;for(const fn of listeners)fn();},
    respond(data={app:'montara-companion',ffmpeg:true}){request.resolve({ok:true,json:async()=>data});}};
}
test('human permission wait does not consume the 2500ms health deadline',async()=>{
 const f=fixture();const pending=f.client.detect({userInitiated:true});await f.flush();
 assert.ok(f.request);assert.equal(f.request.options.targetAddressSpace,'loopback');
 await f.tick(10000);assert.equal(f.request.options.signal.aborted,false);assert.equal(f.timers.size,0);
 f.decide('granted');await f.tick(2499);assert.equal(f.request.options.signal.aborted,false);
 f.respond();assert.equal((await pending).app,'montara-companion');assert.equal(f.listeners.size,0);assert.equal(f.timers.size,0);
});
test('unresponsive Companion remains bounded after permission grant',async()=>{
 const f=fixture();const pending=f.client.detect({userInitiated:true});await f.flush();
 await f.tick(10000);f.decide('granted');await f.tick(2500);
 assert.equal(await pending,null);assert.equal(f.client.detection,'unreachable');assert.equal(f.listeners.size,0);
});
test('denial aborts the request and preserves blocked state',async()=>{
 const f=fixture();const pending=f.client.detect({userInitiated:true});await f.flush();
 f.decide('denied');assert.equal(await pending,null);assert.equal(f.client.detection,'blocked');assert.equal(f.listeners.size,0);
});
test('deadline covers body reading as well as health headers',async()=>{
 const f=fixture('granted');const pending=f.client.detect({userInitiated:true});await f.flush();
 f.request.resolve({ok:true,json:()=>new Promise((resolve,reject)=>f.request.options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError'))))});
 await f.flush();await f.tick(2500);assert.equal(await pending,null);assert.equal(f.timers.size,0);
});
test('unsupported Permissions API retains bounded fallback',async()=>{
 const f=fixture('prompt',false);const pending=f.client.detect({userInitiated:true});await f.flush();
 await f.tick(2500);assert.equal(await pending,null);assert.equal(f.client.detection,'unreachable');
});
test('invalid health payload never authorizes Companion',async()=>{
 const f=fixture('granted');const pending=f.client.detect({userInitiated:true});await f.flush();
 f.respond({app:'other',ffmpeg:true});assert.equal(await pending,null);assert.equal(f.client.detection,'invalid_response');
});
