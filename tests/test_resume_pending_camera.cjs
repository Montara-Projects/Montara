const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');

test('Continue returns to pending timing without submitting a draft or camera settings',async()=>{
  const file={path:'/silent.mp4',syncPending:true};
  const calls=[],shown=[];
  const start=source.indexOf('async function resumePendingCameraTiming('),end=source.indexOf('\nfunction updateCameraTiming(',start);
  const resume=vm.runInNewContext(source.slice(start,end)+';resumePendingCameraTiming',{
    state:{platform:'youtube',projectId:'/project'},videos:()=>[file],inputs:()=>({master:'/master.wav',videos:[file.path]}),
    api:async path=>{calls.push(path);return path==='/project'?{inputs:{master:{path:'/master.wav'},videos:[file]}}:{clips:{}};},
    updateCameraTiming:()=>[file],showCameraTiming:files=>shown.push(...files)
  });
  assert.equal(await resume(),true);
  assert.deepEqual(calls,['/project','/artifacts/sync']);
  assert.deepEqual(shown,[file]);
});

test('restored legacy camera roles map to supported types',()=>{
  const start=source.indexOf('function cameraTypeOf('),end=source.indexOf('\nfunction renderCameras(',start);
  const type=vm.runInNewContext(source.slice(start,end)+';cameraTypeOf',{state:{roles:{}}});
  assert.equal(type({cameraType:'fixed_rear'}),'fixed');
  assert.equal(type({cameraType:'handheld'}),'moving');
  assert.equal(type({cameraType:'obsolete'}),'auto');
  assert.equal(type({cameraType:'auto'}),'auto');
});
