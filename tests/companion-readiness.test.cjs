const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
const main=fs.readFileSync('web/montara.js','utf8');
function ui(agent='Mozilla/5.0 (X11; Linux x86_64)',permission='prompt') {
 const calls=[],nodes={};
 function element(id){return nodes[id]||=( {id,hidden:false,textContent:'',listeners:{},addEventListener(k,v){this.listeners[k]=v;},after(button){nodes[button.id]=button;},append(...children){for(const child of children)if(child.id)nodes[child.id]=child;}} );}
 for(const id of ['companionOffer','companionNote','footage','sampleNote','restoreNote'])element(id);
 const context=vm.createContext({navigator:{userAgent:agent,maxTouchPoints:0,permissions:{query:async()=>({state:permission})}},
  document:{createElement:()=>element('new-button'),createTextNode:text=>({textContent:text})},$:selector=>nodes[selector.slice(1)],
  fetch:async url=>{calls.push(url);return{ok:true,json:async()=>url.startsWith('http:')?{app:'montara-companion',ffmpeg:true,local_video:{engine:'pin'},lossless_audio:true}:{engine:'pin'}}},
  AbortController,clearTimeout,setTimeout:()=>1,console,toast:()=>{},renderFiles:()=>{},state:{platform:'youtube',audioTask:'session',files:[]},
  rejectRaw360:()=>false,crypto:{randomUUID:()=> 'fixture-id'},remember:()=>{}});
 vm.runInContext(fs.readFileSync('web/companion.js','utf8'),context);
 vm.runInContext(main.slice(main.indexOf('const isDesktopMac ='),main.indexOf('\nfunction remember(',main.indexOf('const isDesktopMac ='))),context);
 vm.runInContext(main.slice(main.indexOf('async function addFiles('),main.indexOf('// An untouched tab')),context);
 vm.runInContext('globalThis.client=montaraCompanion;globalThis.upload=(file)=>globalThis.uploads.push({name:file.name,connected:!!montaraCompanion.info});',context);context.uploads=[];
 return{context,calls,nodes};
}
for(const agent of ['Mozilla/5.0 (X11; Linux x86_64)','Mozilla/5.0 (Windows NT 10.0; Win64; x64)','Mozilla/5.0 (Macintosh; Intel Mac OS X)']) {
 test('explicit connection action is available without probing on '+agent,async()=>{
  const {context:c,calls,nodes}=ui(agent);await c.watchCompanion();
  assert.equal(calls.filter(x=>x.includes('/health')).length,0);
  const b=nodes.companionConnect;assert.ok(b);assert.equal(b.hidden,false);
  await b.listeners.click();assert.equal(c.client.info.app,'montara-companion');assert.ok(b.hidden || nodes.companionOffer.hidden);
  assert.equal(calls.filter(x=>x.includes('/health')).length,1);
 });
}
test('audio selection establishes readiness before Full Session upload',async()=>{
 const{context:c,calls}=ui();await c.addFiles([{name:'Master.wav',type:'audio/wav',size:4096,lastModified:0}]);
 assert.equal(calls.filter(x=>x.includes('/health')).length,1);
 assert.deepEqual(JSON.parse(JSON.stringify(c.uploads)),[{name:'Master.wav',connected:true}]);
});
test('audio selection establishes readiness for Music/Mixer song mode',async()=>{
 const{context:c,calls}=ui();c.state.audioTask='song';await c.addFiles([{name:'Track.wav',type:'audio/wav',size:4096,lastModified:0}]);
 assert.equal(calls.filter(x=>x.includes('/health')).length,1);assert.equal(c.uploads[0].connected,true);
});
test('denied permission does not create background network traffic',async()=>{
 const{context:c,calls,nodes}=ui(undefined,'denied');await c.watchCompanion();await c.watchCompanion();
 assert.equal(calls.filter(x=>x.includes('/health')).length,0);assert.equal(c.client.status(),'blocked');assert.equal(nodes.companionConnect.hidden,false);
});
test('Show audio does not acquire a new Companion dependency',async()=>{
 const{context:c,calls}=ui();c.state.platform='show';await c.addFiles([{name:'asset.wav',type:'audio/wav',size:4096,lastModified:0}]);
 assert.equal(calls.filter(x=>x.includes('/health')).length,0);
});
