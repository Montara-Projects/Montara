const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const source=fs.readFileSync('web/montara.js','utf8');const code=source.slice(source.indexOf('function savedEditMatches('),source.indexOf('async function afterCameras'));
function fixture(){return {settings:{wizard:{platform:'reel',audio_trim:{start_sec:43.836498,end_sec:78.836498},reel_duration_sec:35,reel_aspect:'mix_vertical_horizontal',reel_mix_vertical_ratio:'auto'}},stages:{edit:{status:'done'},cut:{status:'done'}}};}
const selected={platform:'reel',start:43.836498,end:78.836498,duration:35,aspect:'mix_vertical_horizontal',ratio:'auto'};
function check(p,s){const ctx={p,s};vm.createContext(ctx);return vm.runInContext(code+';savedEditMatches(p,s)',ctx);}
test('saved 35 second reel preserves existing plan and camera settings',()=>assert.equal(check(fixture(),selected),true));
test('changed range, aspect or invalidated edit cannot bypass preparation',()=>{
 for(const change of [{start:0},{end:73.8},{duration:30},{aspect:'9:16'},{platform:'youtube'}])assert.equal(check(fixture(),{...selected,...change}),false);
 const p=fixture();p.stages.edit.status='stale';assert.equal(check(p,selected),false);
});
test('cold recovery reads canonical camera settings and does not reset saved master range',()=>{
 assert.ok(source.includes('...(edit.camera_roles || {})')); 
 assert.ok(source.includes('range.savedSource!==rangeSourcesList[Number(select.value)]?.path'));
 const from=source.indexOf('for(const camera of serverVideos)camera.cameraType='),to=source.indexOf('    const syncSnapshot=',from);
 const cameras=[{path:'auto',cameraType:'moving'},{path:'fixed'},{path:'legacy'}];
 const edit={camera_type_modes:{auto:'auto'},camera_types:{auto:'fixed',fixed:'fixed'},camera_roles:{legacy:'handheld'}};
 vm.runInNewContext(source.slice(from,to),{serverVideos:cameras,edit});
 assert.deepEqual(cameras.map(camera=>camera.cameraType),['auto','fixed','moving']);
});

test('unchanged legacy camera defaults do not invalidate an existing edit',async()=>{
 const start=source.indexOf('async function saveCameras()'),end=source.indexOf('// ---------- making ----------',start);
 const calls=[],files=[{path:'/owner/Uploads/camera.mp4',camera_role:'handheld'}];
 const project={inputs:{videos:files},settings:{edit:{}}};
 const ctx={state:{platform:'reel',projectId:'edit',roles:{'/owner/Uploads/camera.mp4':'handheld'},subjects:{},syncExcluded:new Set(),viewpoints:{}},videos:()=>files,isSphere:()=>false,cameraTypeOf:()=> 'moving',guessRole:()=> 'handheld',api:async(p,b)=>{if(b)calls.push(p);return project}};
 vm.createContext(ctx);await vm.runInContext(source.slice(start,end)+';saveCameras()',ctx);assert.deepEqual(calls,[]);
 ctx.state.subjects[files[0].path]='drummer';await vm.runInContext('saveCameras()',ctx);assert.deepEqual(calls,['/settings/camera-subjects']);
});
