const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');
const start=source.indexOf('  const frame = new Image();',source.indexOf('function setupSphere(file, root)'));
const end=source.indexOf('\n  function wrap(v)',start);
const snippet=source.slice(start,end);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
test('360 source failure exposes retry and success recovers the panorama without a reload',async()=>{
 let calls=0,revoked=[];const status={hidden:false,textContent:'Loading 360 frame…',after(button){this.button=button}};
 const pano={querySelector:()=>status},panoImg={style:{},dataset:{}},root={isConnected:true};
 const context={pano,panoImg,root,file:{path:'/safe/360.mp4'},place(){},preview(){},
  document:{createElement:()=>({hidden:true})},URL:{createObjectURL:()=>`blob:${calls}`,revokeObjectURL:u=>revoked.push(u)},
  Image:class {set src(value){this._src=value;this.onload()}get src(){return this._src}},
  fetch:async()=>{calls++;return calls===1?{ok:false}:{ok:true,blob:async()=>({})}}};
 vm.runInNewContext(snippet,context);await tick();
 assert.equal(status.textContent,'Could not load the 360 frame.');assert.equal(status.button.hidden,false);
 await status.button.onclick();assert.equal(calls,2);
 assert.equal(status.hidden,true);assert.equal(status.button.hidden,true);
 assert.equal(panoImg.dataset.objectUrl,'blob:2');
 await status.button.onclick();assert.equal(calls,3);assert.deepEqual(revoked,['blob:2']);
});
