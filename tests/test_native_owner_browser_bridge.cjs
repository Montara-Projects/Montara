/* H3: native Chema browser bridge is tested without jsdom or a second UI.
 * Node's built-in VM supplies only the actual browser primitives it needs.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

async function main() {
  const source = fs.readFileSync(
    path.join(__dirname,'../urano/native_owner_browser_bridge.js'),'utf8');
  const calls = [];
  const csrf = 'a'.repeat(64);
  const footage = {hidden:true};
  let observed = null;
  class FakeObserver {
    constructor(callback) { this.callback=callback; }
    observe(target, options) {
      assert.equal(target,footage);
      assert.deepEqual(Array.from(options.attributeFilter),['hidden']);
      observed=this.callback;
    }
    disconnect() {observed=null;}
  }

  async function network(url,options={}) {
    calls.push({url,options});
    if(url==='/urano/v1/native/rpc/api/v1/wizard/cancel')return new Response(JSON.stringify({ok:true}),{headers:{'Content-Type':'application/json'}});
    if(url.startsWith('/urano/v1/native/rpc/api/v1/show/source?')) return new Response('video-qa',{headers:{'Content-Type':'video/mp4'}});
    if(url==='/urano/v1/native/rpc/montara/master/aaaaaaaaaaaa/result') return new Response('audio-qa',{headers:{'Content-Type':'audio/mpeg'}});
    if (/^\/urano\/v1\/native\/rpc\/montara\/mix\/a{12}\/(result|track\/)/.test(url)) return new Response('audio-qa',{headers:{'Content-Type':'audio/mpeg'}});
    if(url==='/urano/v1/session/refresh') {
      return new Response(JSON.stringify({csrf}),{
        status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/ensure') {
      return new Response(JSON.stringify({state:'ready',generation:4}),{
        status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/rpc/montara/recovery/latest') {
      return new Response(JSON.stringify({error:'No saved project'}),{
        status:404,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/wizard/projects/new') {
      return new Response(JSON.stringify({ok:true}),{
        status:200,headers:{'Content-Type':'application/json',
                            'X-Montara-Engine-Generation':'4'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/wizard/review?render=0') {
      return new Response(JSON.stringify({
        items:[{index:0,
          thumbnail:'/api/v1/wizard/review/thumbnail/assets-v2/frame-0.jpg',
          preview:'/api/v1/wizard/review/preview/0?v=123abc'}],
        platform:'youtube'
      }),{status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/wizard/review/thumbnail/assets-v2/frame-0.jpg') {
      return new Response(new Uint8Array([255,216,255,217]),{
        status:200,headers:{'Content-Type':'image/jpeg'}});
    }
    if(url.startsWith('/urano/v1/native/rpc/montara/audio?path=')) {
      return new Response(new Uint8Array([82,73,70,70,0,0,0,0]),{
        status:200,headers:{'Content-Type':'audio/x-wav'}});
    }
    if(url==='/urano/v1/native/rpc/montara/branding') {
      return new Response(JSON.stringify({mode:'montara',has_logo:false}),{
        status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url.startsWith('/urano/v1/native/rpc/api/v1/edit/native-recipe?')) {
      return new Response(JSON.stringify({version:1,engine:'a'.repeat(40),
        revision:'a'.repeat(20),sources:[],segments:[]}),
        {status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url.startsWith('/urano/v1/native/rpc/api/v1/edit/native-master?')) {
      return new Response(new Uint8Array([82,73,70,70]),
        {status:200,headers:{'Content-Type':'audio/x-wav'}});
    }
    if(url.startsWith('/urano/v1/native/rpc/api/v1/edit/native-source/0?')) {
      return new Response(options.method==='HEAD'?null:
        new Uint8Array([0,0,0,1]),{
        status:200,headers:{'Content-Type':'video/mp4'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/edit/shot?index=3') {
      return new Response(JSON.stringify({index:3,revision:'a'.repeat(20)}),
        {status:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/edit/shot/preview') {
      assert.equal(options.method,'POST');
      assert.equal(options.headers.get('X-Urano-CSRF'),csrf);
      return new Response('draft-mp4',{headers:{'Content-Type':'video/mp4'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/edit/shot/save') {
      return new Response(JSON.stringify({ok:true}),
        {status:200,headers:{'Content-Type':'application/json'}});
    }
    if(/^\/urano\/v1\/native\/rpc\/api\/v1\/edit\/shot\/frame\?index=3&choice=(0|100|131|4095)&revision=[a]{20}$/.test(url)) {
      return new Response(new Uint8Array([255,216,255,217]),
        {status:200,headers:{'Content-Type':'image/jpeg'}});
    }
    if (/^\/urano\/v1\/native\/rpc\/api\/v1\/wizard\/(result|compose-base)(\?|$)/.test(url)) {
      return new Response(new Uint8Array([0,0,0,1]), {
        status:200,headers:{'Content-Type':'video/mp4'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/wizard/compose') {
      return new Response(JSON.stringify(options.method==='POST'?{ok:true}:{cue_track:{cues:[]}}),{status:options.method==='POST'?202:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/urano/v1/native/rpc/api/v1/captions/auto-read' || url==='/urano/v1/native/rpc/api/v1/captions/auto-read/status') {
      return new Response(JSON.stringify({status:'idle',available_models:['small']}),{status:options.method==='POST'?202:200,headers:{'Content-Type':'application/json'}});
    }
    if(url==='/montara/companion/version') {
      return new Response(JSON.stringify({version:'0.6.5'}),{status:200});
    }
    throw Error('Unexpected real network call '+url);
  }

  class FakeMediaElement {
    constructor() {this._src='';this.loaded=false;}
    load(){this.loaded=true;}
    pause(){}
    removeAttribute(name){if(name==='src')this._src='';}
    dispatchEvent(){}
  }
  Object.defineProperty(FakeMediaElement.prototype,'src',{
    configurable:true,get(){return this._src;},set(v){this._src=v;}
  });
  class FakeVideoElement extends FakeMediaElement {}
  class FakeAudioElement extends FakeMediaElement {}
  class FakeImageElement extends FakeMediaElement {}
  Object.defineProperty(FakeImageElement.prototype,'src',{
    configurable:true,get(){return this._src;},set(v){this._src=v;}
  });
  const window = {fetch:network};
  const context = {
    window, location:{
      origin:'https://montara.test',
      href:'https://montara.test/urano/v1/native/'
    },
    document:{addEventListener(){},getElementById:id => id==='footage'?footage:null},
    MutationObserver:FakeObserver,URL,Response,Headers,
    XMLHttpRequest:undefined,
    HTMLMediaElement:FakeMediaElement,HTMLAudioElement:FakeAudioElement,
    HTMLVideoElement:FakeVideoElement,
    HTMLImageElement:FakeImageElement,
  };
  vm.runInNewContext(source,context,{filename:'native_owner_browser_bridge.js'});
  assert.equal(typeof window.fetch,'function');
  assert.equal(window.MONTARA_STAGE_CONTINUOUS_REVIEW,true,'Reviewed Owner release enables Stage review without console steps');

  // Chema calls Latest on startup: neither Google CSRF nor the Engine may
  // be contacted until Chema itself shows its original Footage/Stage screen.
  const startup = window.fetch('/montara/recovery/latest');
  await Promise.resolve();
  assert.equal(calls.length,0);
  assert.equal(typeof observed,'function');

  // Original Home version is a lightweight local label, not an Engine start.
  const version=await window.fetch('/montara/version');
  assert.equal(version.status,200);
  assert.equal(calls.length,0);

  footage.hidden=false;
  observed();
  const latest=await startup;
  assert.equal(latest.status,404);
  assert.deepEqual(calls.map(c=>c.url),[
    '/urano/v1/session/refresh','/urano/v1/native/ensure',
    '/urano/v1/native/rpc/montara/recovery/latest']);
  assert.equal(calls[2].options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal(calls[2].options.headers.get('X-Montara-Engine-Generation'),'4');

  const created=await window.fetch('/api/v1/wizard/projects/new',{
    method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  assert.equal(created.status,200);
  assert.equal(calls.length,4); // same worker and same rotating CSRF
  assert.equal(calls[3].url,
    '/urano/v1/native/rpc/api/v1/wizard/projects/new');
  assert.equal(calls[3].options.method,'POST');

  const review=await window.fetch('/api/v1/wizard/review?render=0');
  assert.equal(review.status,200);
  const reviewResult=await review.json();
  assert.equal(reviewResult.items[0].thumbnail,'/api/v1/wizard/review/thumbnail/assets-v2/frame-0.jpg');
  assert.equal(calls[4].url,
    '/urano/v1/native/rpc/api/v1/wizard/review?render=0');
  assert.equal(calls.length,5,'Review metadata must not await any image download');
  const thumbnail=new FakeImageElement();
  thumbnail.src=reviewResult.items[0].thumbnail;
  for(let i=0;i<20&&!thumbnail._src.startsWith('blob:');i++)
    await new Promise(resolve=>setImmediate(resolve));
  assert.ok(thumbnail._src.startsWith('blob:'));
  assert.equal(calls[5].url,
    '/urano/v1/native/rpc/api/v1/wizard/review/thumbnail/assets-v2/frame-0.jpg');
  assert.equal(calls[5].options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal(calls[5].options.headers.get('X-Montara-Engine-Generation'),'4');
  const project='/private/Projects/test.zuckervid';
  const recipeUrl='/api/v1/edit/native-recipe?project_id='+encodeURIComponent(project);
  const mediaQuery=new URLSearchParams({project_id:project,revision:'a'.repeat(20)});
  const recipe=await window.fetch(recipeUrl);
  assert.equal(recipe.status,200);
  assert.equal((await recipe.json()).engine,'a'.repeat(40));
  const master=await window.fetch('/api/v1/edit/native-master?'+mediaQuery);
  assert.equal(master.status,200);
  assert.equal((await master.blob()).size,4);
  const sourceCheck=await window.fetch('/api/v1/edit/native-source/0?'+mediaQuery,
    {method:'HEAD'});
  assert.equal(sourceCheck.status,200);
  assert.equal(calls.at(-1).options.method,'HEAD');
  for(const c of calls.slice(-3))
    assert.equal(c.options.headers.get('X-Urano-CSRF'),csrf);
  const framePath='/api/v1/edit/shot/frame?index=3&choice=0&revision='+('a'.repeat(20));
  const shot=await window.fetch('/api/v1/edit/shot?index=3');
  assert.equal(shot.status,200);
  assert.equal((await shot.json()).index,3);
  const shotPatch=await window.fetch('/api/v1/edit/shot',{
    method:'PATCH',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({project_id:'/owner/Projects/test',revision:'a'.repeat(20),
      index:3,choice:0,apply_to_source:false,edit_component:'movement'})
  });
  assert.equal(shotPatch.status,200);
  const patchWire=calls.at(-1);
  assert.equal(patchWire.url,'/urano/v1/native/rpc/api/v1/edit/shot/save');
  assert.equal(patchWire.options.method,'POST');
  assert.equal(patchWire.options.headers.has('X-Montara-Shot-Method'),false);
  assert.equal(patchWire.options.headers.get('X-Urano-CSRF'),csrf);
  const image=new FakeImageElement();
  image.src=framePath;
  await new Promise(resolve=>setImmediate(resolve));
  assert.ok(image._src.startsWith('blob:'),image._src);
  assert.equal(image.src,framePath);
  assert.equal(calls.at(-1).url,'/urano/v1/native/rpc/'+framePath.slice(1));
  const branding=await window.fetch('/montara/branding',{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mode:'montara'})
  });
  assert.equal(branding.status,200);
  assert.equal(calls.at(-1).url,'/urano/v1/native/rpc/montara/branding');
  assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal(calls.at(-1).options.headers.get('X-Montara-Engine-Generation'),'4');

  await assert.rejects(
    () => window.fetch('/api/v1/internal/other'),
    /not enabled/);
  await assert.rejects(
    () => window.fetch('/montara/session/secret'),
    /not enabled/);
  assert.equal(calls.length,13);
  const sound = new FakeAudioElement();
  sound.src='/montara/audio?path='+encodeURIComponent('/private/WizardUploads/song.wav');
  await new Promise(resolve=>setTimeout(resolve,30));
  assert.ok(sound.loaded,'Original song player must load its private audio blob');
  assert.ok(sound._src.startsWith('blob:'),'Audio bytes must use a browser-local blob');
  assert.equal(calls.at(-1).url,'/urano/v1/native/rpc/montara/audio?path='+encodeURIComponent('/private/WizardUploads/song.wav'));
  assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
  for (const endpoint of ['compose-base','result']) {
    const video=new FakeVideoElement();
    video.src='/api/v1/wizard/'+endpoint+'?t=123';
    await new Promise(resolve=>setTimeout(resolve,30));
    assert.ok(video._src.startsWith('blob:'),'Rendered MP4 must use authenticated private bytes');
    assert.ok(video.loaded);
    assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
    assert.equal(calls.at(-1).options.headers.get('X-Montara-Engine-Generation'),'4');
  }
  for (const bad of ['/api/v1/wizard/result?source=/etc/passwd',
      '/api/v1/wizard/result?download_name=../escape.mp4',
      '/api/v1/wizard/result?t=1&t=2']) {
    await assert.rejects(()=>window.fetch(bad),/not enabled/);
  }
  assert.equal((await window.fetch('/api/v1/wizard/result?t=123&download_name=R%C3%A9el.mp4')).status,200);
  const composed=await window.fetch('/api/v1/wizard/compose',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cues:[]})});
  assert.equal(composed.status,202);
  assert.equal(calls.at(-1).url,'/urano/v1/native/rpc/api/v1/wizard/compose');
  assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal(calls.at(-1).options.headers.get('X-Montara-Engine-Generation'),'4');
  assert.equal((await window.fetch('/api/v1/wizard/compose')).status,200);
  await assert.rejects(()=>window.fetch('/api/v1/wizard/compose?project_id=other'),/not enabled/);
  await assert.rejects(()=>window.fetch('/api/v1/wizard/compose',{method:'DELETE'}),/not enabled/);
  assert.equal((await window.fetch('/api/v1/captions/auto-read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:'small'})})).status,202);
  assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal((await window.fetch('/api/v1/captions/auto-read/status')).status,200);
  await assert.rejects(()=>window.fetch('/api/v1/captions/auto-read?path=foreign',{method:'POST'}),/not enabled/);
  for (const path of ['/montara/mix/aaaaaaaaaaaa/result','/montara/mix/aaaaaaaaaaaa/track/Voix%20%C3%A9.mp3']) {
    const sound=new FakeAudioElement(); sound.src=path;
    await new Promise(resolve=>setTimeout(resolve,30));
    assert.ok(sound._src.startsWith('blob:'),'Mixer playback needs authenticated media');
    assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
    assert.equal(calls.at(-1).url,'/urano/v1/native/rpc'+path);
  }
  const showSource='/api/v1/show/source?path='+encodeURIComponent('/private/Uploads/'+ 'a'.repeat(32)+'/film.mp4');
  const showVideo=new FakeVideoElement();showVideo.src=showSource;
  const masterSound=new FakeAudioElement();masterSound.src='/montara/master/aaaaaaaaaaaa/result';
  await new Promise(resolve=>setTimeout(resolve,30));
  assert.ok(showVideo._src.startsWith('blob:'));
  assert.ok(masterSound._src.startsWith('blob:'));
  for(const choice of [100,131,4095]) {
    const image=new FakeImageElement();
    image.src='/api/v1/edit/shot/frame?index=3&choice='+choice+'&revision='+('a'.repeat(20));
    await new Promise(resolve=>setImmediate(resolve));
    assert.ok(calls.at(-1).url.includes('choice='+choice+'&revision='));
  }
  const beforeInvalidChoice=calls.length;
  await assert.rejects(window.fetch('/api/v1/edit/shot/frame?index=3&choice=4096&revision='+('a'.repeat(20))),/not enabled/);
  assert.equal(calls.length,beforeInvalidChoice);

  const beforeClosing = calls.length;
  const closingBody = {project_id:'/private/Projects/current.zuckervid',page_id:'12345678-1234-1234-1234-123456789abc',if_idle:true};
  window.montaraCancelPageWork(closingBody);
  assert.equal(calls.length,beforeClosing+1,'Closure must not wait for admission or session refresh');
  assert.equal(calls.at(-1).url,'/urano/v1/native/rpc/api/v1/wizard/cancel');
  assert.equal(calls.at(-1).options.keepalive,true);
  assert.equal(calls.at(-1).options.headers.get('X-Urano-CSRF'),csrf);
  assert.equal(calls.at(-1).options.headers.get('X-Montara-Engine-Generation'),'4');
  assert.deepEqual(JSON.parse(calls.at(-1).options.body),closingBody);
  console.log('H3_NATIVE_BROWSER_BRIDGE_PASS startup-lazy, csrf, owner-worker, new, secured-thumbnail-blob, blocked-routes, page-close');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
