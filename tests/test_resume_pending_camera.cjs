const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');

test('Continue starts automatic timing without a draft or a manual timing form',async()=>{
  const file={path:'/silent.mp4',syncPending:true};
  const calls=[],shown=[];
  const start=source.indexOf('async function resumePendingCameraTiming('),end=source.indexOf('\nlet automaticSyncPromise',start);
  const resume=vm.runInNewContext(source.slice(start,end)+';resumePendingCameraTiming',{
    state:{platform:'youtube',projectId:'/project'},videos:()=>[file],inputs:()=>({master:'/master.wav',videos:[file.path]}),
    api:async path=>{calls.push(path);return path==='/project'?{inputs:{master:{path:'/master.wav'},videos:[file]}}:{clips:{}};},
    updateCameraTiming:()=>[file],synchronizeCamerasAutomatically:async()=>{shown.push('automatic');return false;}
  });
  assert.equal(await resume(),true);
  assert.deepEqual(calls,['/project','/artifacts/sync']);
  assert.deepEqual(shown,['automatic']);
});

test('automatic synchronization is single flight and does not ask for timing values',async()=>{
  const start=source.indexOf('let automaticSyncPromise'),end=source.indexOf('\nfunction updateCameraTiming(',start);
  let requests=0,release;
  const pending=new Promise(resolve=>release=resolve);
  const state={projectId:'/project'};
  const sync=vm.runInNewContext(source.slice(start,end)+';synchronizeCamerasAutomatically',{
    state,pageWork:{id:'page'},beginWork:()=>1,show:()=>{},setProgress:()=>{},
    workRequest:async(_generation,path,body)=>{requests++;assert.equal(path,'/wizard/recover-sync');assert.equal(body.page_id,'page');await pending;},
    followPageWork:()=>{},waitFor:async predicate=>assert.ok(predicate({status:'waiting_choice'})),
    api:async()=>({clips:{}}),videos:()=>[],updateCameraTiming:()=>[],checkWork:()=>{},
    renderFiles:()=>{},queueRecoverySave:()=>{},toast:()=>{}
  });
  const first=sync(),second=sync();
  assert.equal(first,second);assert.equal(requests,1);
  release();assert.equal(await first,true);assert.equal(state.automaticSyncReady,'/project');
});

test('restored legacy camera roles map to supported types',()=>{
  const start=source.indexOf('function cameraTypeOf('),end=source.indexOf('\nfunction renderCameras(',start);
  const type=vm.runInNewContext(source.slice(start,end)+';cameraTypeOf',{state:{roles:{}}});
  assert.equal(type({cameraType:'fixed_rear'}),'fixed');
  assert.equal(type({cameraType:'handheld'}),'moving');
  assert.equal(type({cameraType:'obsolete'}),'auto');
  assert.equal(type({cameraType:'auto'}),'auto');
});

test('automatic camera classification keeps the detected fixed roles',async()=>{
  const start=source.indexOf('async function saveCameras('),end=source.indexOf('// ---------- making ----------',start);
  const file={path:'/camera.mp4',cameraType:'auto'};const calls=[];
  const project={inputs:{videos:[file]},settings:{edit:{camera_type_modes:{[file.path]:'auto'},camera_types:{[file.path]:'fixed'},camera_roles:{[file.path]:'fixed_rear'}}}};
  const save=vm.runInNewContext(source.slice(start,end)+';saveCameras',{
    state:{platform:'youtube',projectId:'/project',roles:{},subjects:{},viewpoints:{},syncExcluded:new Set()},
    videos:()=>[file],isSphere:()=>false,cameraTypeOf:()=> 'auto',guessRole:()=> 'handheld',
    api:async(path,body)=>{calls.push({path,body});return project;}
  });
  await save();
  assert.equal(calls.some(call=>call.path==='/settings/camera-roles'),false);
  assert.equal(calls.some(call=>call.path==='/settings/camera-types'),false);
  assert.equal(project.settings.edit.camera_roles[file.path],'fixed_rear');
});

test('multiple named musicians are saved once per project without changing legacy subjects',async()=>{
  const start=source.indexOf('async function saveCameras('),end=source.indexOf('// ---------- making ----------',start);
  const file={path:'/camera.mp4',cameraType:'fixed'};const calls=[];
  const project={inputs:{videos:[file]},settings:{edit:{camera_type_modes:{[file.path]:'fixed'},camera_roles:{[file.path]:'fixed_rear'},camera_subjects:{[file.path]:'general'}}}};
  const profile={version:1,musicians:[{id:'m_aaaaaaaaaaaa',name:'Alex',instrument:'Guitar'},{id:'m_bbbbbbbbbbbb',name:'Sam',instrument:'Drums'}],cameras:{[file.path]:['m_aaaaaaaaaaaa','m_bbbbbbbbbbbb']},views:{}};
  const save=vm.runInNewContext(source.slice(start,end)+';saveCameras',{
    state:{platform:'youtube',projectId:'/project',roles:{[file.path]:'fixed_rear'},subjects:{},viewpoints:{},cameraMusicians:profile,syncExcluded:new Set()},
    videos:()=>[file],isSphere:()=>false,cameraTypeOf:()=> 'fixed',guessRole:()=> 'fixed_rear',
    api:async(path,body)=>{calls.push({path,body});return project;}
  });
  await save();
  const saved=calls.find(call=>call.path==='/settings/camera-musicians');
  assert.ok(saved);
  assert.deepEqual(saved.body.camera_musicians.cameras[file.path],profile.cameras[file.path]);
  assert.equal(calls.some(call=>call.path==='/settings/camera-subjects'),false);
});
