const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=require('node:fs').readFileSync('web/cut-editor.js','utf8');

test('Stage starts video before master audio and survives a normal buffering pause',async()=>{
  const elements=[];
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.paused=true;this.currentTime=0;this.plays=0;elements.push(this);}
    setAttribute(){} append(...children){this.children.push(...children);} prepend(child){this.children.unshift(child);}
    removeAttribute(){} load(){if(this.tag==='video'&&this._src)queueMicrotask(()=>{this.readyState=1;this.onloadedmetadata?.();});} pause(){const wasPlaying=!this.paused;this.paused=true;if(this.tag==='audio'&&wasPlaying)queueMicrotask(()=>this.ontimeupdate?.());}
    set src(value){this._src=value;if(this.tag==='video')queueMicrotask(()=>this.onloadedmetadata?.());}
    play(){this.plays++;this.paused=false;if(this.tag==='video'){this.onwaiting?.();this.onplaying?.();}return Promise.resolve();}
  }
  const listeners=new Map();
  const context={
    MONTARA_STAGE_CONTINUOUS_REVIEW:true,
    document:{createElement:tag=>new Element(tag),querySelector:()=>({dataset:{preview:'/api/v1/wizard/review/preview/0?v=valid'}}),addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:name=>listeners.delete(name)},
    state:{platform:'youtube',files:[{kind:'master',path:'/owner/song.wav'}]},
    audioUrl:()=>'/montara/audio?path=private',location:{href:'https://example.test/'},
    Audio:class extends Element{constructor(){super('audio');}},
    URL:class extends URL{static createObjectURL(){return 'blob:test';}static revokeObjectURL(){}},
    fetch:async()=>({ok:true,blob:async()=>new Blob(['video'])}),
    console
  };
  vm.createContext(context);
  const from=source.indexOf('let stageReviewCleanup=null;'),to=source.indexOf('function renderMusicCuts(){',from);
  vm.runInContext(source.slice(from,to)+';globalThis.mount=mountStageReview;globalThis.cleanup=()=>stageReviewCleanup();',context);
  const host=new Element('host');context.mount(host,{fps:30,shots:[{start:10,end:15},{start:15,end:20},{start:20,end:25}]});
  const video=elements.find(e=>e.tag==='video'),audio=elements.find(e=>e.tag==='audio'),button=elements.find(e=>e.tag==='button');
  assert.equal(video.hidden,true);
  button.onclick();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(video.hidden,false);assert.equal(audio.plays,1);assert.equal(audio.paused,false);
  video.onwaiting();assert.equal(audio.paused,true);
  video.onplaying();await new Promise(resolve=>setImmediate(resolve));assert.equal(audio.paused,false);
  audio.currentTime=15.1;audio.ontimeupdate();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(audio.currentTime,15);assert.equal(audio.paused,false);
  // A final timeupdate from Pause at a cut must not restart the transport.
  audio.currentTime=20;button.onclick();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(button.textContent,'Play edit');assert.equal(audio.paused,true);
  context.cleanup();assert.equal(audio.paused,true);assert.equal(video.paused,true);assert.equal(listeners.size,0);
});


test('uncertified continuous review creates no player, audio or network work by default',()=>{
  const context={state:{platform:'youtube'},document:{createElement(){throw new Error('Uncertified player mounted');}}};
  vm.createContext(context);
  const from=source.indexOf('let stageReviewCleanup=null;'),to=source.indexOf('function renderMusicCuts(){',from);
  vm.runInContext(source.slice(from,to)+';globalThis.mount=mountStageReview;',context);
  context.mount({},{});
});
