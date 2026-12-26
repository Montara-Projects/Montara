const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=require('node:fs').readFileSync(process.env.MONTARA_STAGE_REVIEW_SOURCE||'web/cut-editor.js','utf8');

async function exercise({delayMaster=false,stopBeforeReady=false,failMaster=false,roundedCuts=false,deferAhead=false,readyQuery=false,remembered=false}={}){
  const elements=[];
  class Element {
    constructor(tag){this.tag=tag;this.children=[];this.paused=true;this.currentTime=0;this.plays=0;elements.push(this);}
    setAttribute(){} append(...children){this.children.push(...children);} prepend(child){this.children.unshift(child);}
    removeAttribute(){} load(){if(this.tag==='video'&&this._src)queueMicrotask(()=>{this.readyState=2;this.onloadedmetadata?.();this.onloadeddata?.();});} pause(){const wasPlaying=!this.paused;this.paused=true;if(this.tag==='audio'&&wasPlaying)queueMicrotask(()=>this.ontimeupdate?.());}
    set src(value){this._src=value;if(this.tag==='audio'&&delayMaster)return;queueMicrotask(()=>{this.readyState=2;this.onloadedmetadata?.();this.onloadeddata?.();});}
    play(){this.plays++;this.paused=false;if(this.tag==='video'){this.onwaiting?.();this.onplaying?.();}return Promise.resolve();}
  }
  const listeners=new Map();let releaseAhead;const aheadReady=new Promise(resolve=>releaseAhead=resolve);const requests=[];
  const context={
    MONTARA_STAGE_CONTINUOUS_REVIEW:true,
    document:{createElement:tag=>new Element(tag),querySelector:selector=>({dataset:{preview:'/api/v1/wizard/review/preview/'+(selector.match(/data-index="(\d+)"/)?.[1]||0)+'?v=valid'+(readyQuery?'&ready=1':'' )}}),addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:name=>listeners.delete(name)},
    state:{projectId:'p',platform:'youtube',files:[{kind:'master',path:'/owner/song.wav'}]},
    audioUrl:()=>'/montara/audio?path=private',location:{href:'https://example.test/'},
    Audio:class extends Element{constructor(){super('audio');}},
    URL:class extends URL{static createObjectURL(){return 'blob:test';}static revokeObjectURL(){}},
    fetch:async url=>{requests.push(url);if(url.includes('ready=1'))return {ok:false,status:409};if(deferAhead&&url.includes('/preview/2?'))await aheadReady;return{ok:true,blob:async()=>new Blob(['video'])};},
    montaraStageReviewPositions:new Map(remembered?[['p',10.25]]:[]),
    console
  };
  vm.createContext(context);
  const from=source.indexOf('let stageReviewCleanup=null;'),to=source.indexOf('function renderMusicCuts(){',from);
  vm.runInContext(source.slice(from,to)+';globalThis.mount=mountStageReview;globalThis.cleanup=()=>stageReviewCleanup();',context);
  const host=new Element('host');const shots=roundedCuts?[{start:165.533333,end:175.333333},{start:175.33333333333334,end:183.46666733333333},{start:183.466667,end:192.066667}]:[{start:10,end:15},{start:15,end:20},{start:20,end:25}];context.mount(host,{fps:30,shots});
  let video=elements.find(e=>e.tag==='video');const audio=elements.find(e=>e.tag==='audio'),button=elements.find(e=>e.tag==='button');
  assert.equal(video.hidden,true);
  button.onclick();await new Promise(resolve=>setImmediate(resolve));
  if(deferAhead){assert.equal(video.plays,0,'A cold third shot must be buffered before starting');assert.equal(requests.length,3);releaseAhead();await new Promise(resolve=>setImmediate(resolve));}
  if(delayMaster){
    assert.equal(video.plays,0,'The real private master may still be resolving; do not advance video');
    if(stopBeforeReady)button.onclick();
    if(failMaster)audio.onerror();else{audio.readyState=1;audio.onloadedmetadata();}
    await new Promise(resolve=>setImmediate(resolve));
    if(stopBeforeReady||failMaster){
      assert.equal(video.plays,0);assert.equal(audio.plays,0);assert.equal(button.textContent,'Play edit');
      if(failMaster)assert.match(elements.find(e=>e.tag==='p').textContent,/master audio could not be loaded/);
      context.cleanup();return;
    }
  }
  if(remembered)assert.equal(audio.currentTime,10.25,'Rebuilding the review retains its master-clock position');
  assert.equal(video.hidden,false);assert.equal(audio.plays,1);assert.equal(audio.paused,false);
  video.onwaiting();assert.equal(audio.paused,true);
  video.onplaying();await new Promise(resolve=>setImmediate(resolve));assert.equal(audio.paused,false);
  audio.currentTime=shots[0].end+.1;audio.ontimeupdate();await new Promise(resolve=>setImmediate(resolve));
  video=elements.find(e=>e.tag==='video'&&!e.hidden);assert.ok(audio.currentTime>=shots[1].start && audio.currentTime<=shots[1].start+.11);assert.equal(audio.paused,false);
  audio.currentTime=shots[1].end;video.onended();await new Promise(resolve=>setImmediate(resolve));
  video=elements.find(e=>e.tag==='video'&&!e.hidden);assert.ok(Math.abs(video.currentTime)<.001,'Natural transition must select the next shot, not the overlapping end of the previous shot');
  assert.match(elements.find(e=>e.tag==='p').textContent,/Playing shot 3 of 3/);
  // A final timeupdate from Pause at a cut must not restart the transport.
  audio.currentTime=shots[2].start;button.onclick();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(button.textContent,'Play edit');assert.equal(audio.paused,true);assert.equal(Number(elements.find(e=>e.tag==='input').value),shots[2].start,'Pause keeps the current master position rather than a stale timeupdate');
  context.cleanup();assert.equal(audio.paused,true);assert.ok(elements.filter(e=>e.tag==='video').every(e=>e.paused));assert.equal(listeners.size,0);
}
test('Stage starts the ready master and video and survives normal buffering',()=>exercise());
test('Startup buffers a bounded three-shot lead before playback',()=>exercise({deferAhead:true}));
test('Rounded real Stage cut endpoints cannot loop the previous shot',()=>exercise({roundedCuts:true}));
test('Private master metadata must arrive before video playback starts',()=>exercise({delayMaster:true}));
test('Stop while the private master loads never starts playback later',()=>exercise({delayMaster:true,stopBeforeReady:true}));
test('Private master failure stays visible and never starts silent video',()=>exercise({delayMaster:true,failMaster:true}));


test('uncertified continuous review creates no player, audio or network work by default',()=>{
  const context={state:{platform:'youtube'},document:{createElement(){throw new Error('Uncertified player mounted');}}};
  vm.createContext(context);
  const from=source.indexOf('let stageReviewCleanup=null;'),to=source.indexOf('function renderMusicCuts(){',from);
  vm.runInContext(source.slice(from,to)+';globalThis.mount=mountStageReview;',context);
  context.mount({},{});
});

test('Full-shot playback drops the hover-only ready token',()=>exercise({readyQuery:true}));
test('Review rebuild keeps the selected master position',()=>exercise({remembered:true}));
