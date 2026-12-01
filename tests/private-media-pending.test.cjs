const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('urano/native_owner_browser_bridge.js','utf8');
function section(a,b){return source.slice(source.indexOf(a),source.indexOf(b,source.indexOf(a)));}
for(const kind of ['video','image','audio'])test(kind+' private media does not emit unavailable while authorized bytes are pending',async()=>{
 class Native{constructor(){this._src='';this.hasSrc=false;this.errors=0;}load(){if(this.hasSrc&&!this._src)this.dispatchEvent({type:'error'});}pause(){}removeAttribute(name){assert.equal(name,'src');this.hasSrc=false;this._src='';}dispatchEvent(e){if(e.type==='error')this.errors++;}}
 const descriptor={configurable:true,get(){return this._src;},set(v){this._src=v;this.hasSrc=true;if(!v)this.dispatchEvent({type:'error'});}};
 Object.defineProperty(Native.prototype,'src',descriptor);class Video extends Native{}class Audio extends Native{}class Image extends Native{}Object.defineProperty(Image.prototype,'src',descriptor);
 const pending=[],prefix='/urano/v1/native/rpc/';const suffix=kind==='video'?'api/v1/wizard/review/preview/5?v=a':kind==='image'?'api/v1/edit/shot/frame?index=0&choice=5&revision=a':'montara/audio?path=%2Fprivate%2Fa.mp3';
 const ctx={HTMLMediaElement:Native,HTMLVideoElement:Video,HTMLAudioElement:Audio,HTMLImageElement:Image,nativePrefix:prefix,Event:class{constructor(type){this.type=type}},URL,location:{href:'https://test/urano/v1/native/'},privateProductAudio:()=>false,privateMixMedia:()=>false,route:()=>({kind:'worker',path:prefix+suffix}),reviewBlob:()=>new Promise((resolve,reject)=>pending.push({resolve,reject}))};vm.createContext(ctx);
 const blocks={video:section("  if (typeof HTMLVideoElement",'  // The original cut editor loads'),image:section("  if (typeof HTMLImageElement",'  // These paths are already constrained'),audio:section("  if (typeof HTMLAudioElement",'  // new Audio(url)')};vm.runInContext(blocks[kind],ctx);
 const player=new ({video:Video,image:Image,audio:Audio}[kind])();player.src='/'+suffix;player.load();assert.equal(player.errors,0,'empty native src caused a false unavailable error');
 pending[0].resolve('blob:authorized');await Promise.resolve();await Promise.resolve();assert.equal(player._src,'blob:authorized');assert.equal(player.errors,0);
 player.src='/'+suffix+'&second=1';player.load();assert.equal(player.errors,0);pending[1].reject(new Error('HTTP 403'));await Promise.resolve();await Promise.resolve();assert.equal(player.errors,1,'real authorization failure must stay visible');
});
