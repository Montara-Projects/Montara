const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');
test('saved shot pictures publish while their videos are still preparing',()=>{
 const a=source.indexOf('const stageMediaReady='),b=source.indexOf('function waitCardMedia(',a);
 const ready=vm.runInNewContext(source.slice(a,b)+';stageReadyPrefix');
 assert.equal(ready([{thumbnail:'a.jpg',preview_ready:false},{thumbnail:'b.jpg',preview_ready:false},{thumbnail:'c.jpg',preview_ready:false}]),3);
 assert.equal(ready([{thumbnail:null},{thumbnail:'b.jpg'},{thumbnail:'c.jpg'}]),0);
});
test('a prepared picture is never delayed by a video fetch',async()=>{
 const a=source.indexOf('async function prepareStageCard('),b=source.indexOf('let framesRequest=',a);
 const img={complete:true,naturalWidth:640,dataset:{loadedThumbnail:'a.jpg'}},video={dataset:{}},thumb={dataset:{preview:'a.mp4'},querySelector:s=>s==='img'?img:video};
 const fig={dataset:{},querySelector:()=>thumb};let videos=0;
 const prepare=vm.runInNewContext(source.slice(a,b)+';prepareStageCard',{waitCardMedia:async()=>{videos++;await new Promise(()=>{});}});
 await prepare(fig,{thumbnail:'a.jpg',preview_ready:true});
 assert.equal(fig.dataset.prepared,'a.mp4');assert.equal(videos,1);
});


test('a recovered picture clears its stale failure message and blank cancellation is not a failure',()=>{
 const a=source.indexOf('      img.onload=()=>{',source.indexOf('async function updateFrames('));
 const b=source.indexOf('      img.hidden = false;',a);
 const hint={textContent:'Picture unavailable · Edit to retry',hidden:false},removed=[];
 const img={dataset:{},getAttribute:()=>null},fig={classList:{remove:value=>removed.push(value)}},thumb={querySelector:()=>hint};
 vm.runInNewContext(source.slice(a,b),{img,fig,thumb,item:{thumbnail:'ready.jpg'}});
 img.onload();assert.equal(hint.hidden,true);assert.equal(img.dataset.loadedThumbnail,'ready.jpg');
 img.onerror({isTrusted:true});assert.equal(hint.hidden,true);
 img.onerror({isTrusted:false});assert.equal(hint.hidden,false);
 assert.equal(hint.textContent,'Picture unavailable · Edit to retry');
});
