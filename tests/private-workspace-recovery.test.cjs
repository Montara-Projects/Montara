const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
const source=fs.readFileSync('web/montara.js','utf8');
function body(from,to){return source.slice(source.indexOf(from),source.indexOf(to,source.indexOf(from)));}
test('error return reveals retained Footage even when optional cleanup fails',()=>{
 const screens=[{id:'failed',hidden:false},{id:'footage',hidden:true}];
 const state={platform:'reel',projectId:'saved-private-project',files:[{path:'retained-camera'}]};
 const saved=JSON.stringify(state);let stopped=0,warned=0;
 const context=vm.createContext({state,work:{generation:4},frameHover:{},stopPolling(){stopped++},
  stopFrameHover(){throw Error('preview detached')},stopTrackAudition(){},
  $$(){return screens},show(){throw Error('history unavailable')},console:{warn(){warned++}},toast(){}});
 vm.runInContext(body('function returnToFootage(', '\nconst AUDIO_TASKS'),context);
 vm.runInContext('returnToFootage()',context);
 assert.equal(screens[0].hidden,true);assert.equal(screens[1].hidden,false);
 assert.equal(context.work.generation,5);assert.equal(context.frameHover,null);assert.equal(stopped,1);assert.equal(warned,1);
 assert.equal(JSON.stringify(state),saved);
});
test('Continue on a reopened private edit updates that edit and never creates another project',async()=>{
 const calls=[];const nodes={'#continueFootage':{},'#videoName':{value:'Saved edit'}};
 const context=vm.createContext({state:{platform:'reel',projectId:'saved-private-project',files:[],syncExcluded:new Set(),branding:'none'},
  work:{cancelling:false},$:(id)=>nodes[id],videos:()=>[{path:'camera'}],audioTracks:()=>[{path:"master"}],mixerMode:()=>false,
  resumePendingCameraTiming:async()=>false,audioOnly:()=>false,inputs:()=>({videos:['camera'],master:'master'}),montaraCompanion:{info:null},
  api:async(path,data)=>{calls.push({path,data});return{project_id:data.project_id}},
  renderCameras(){},openSongRange(){},show(){},isSphere:()=>false});
 vm.runInContext(body('async function registerProject(', '\n// ---------- cameras'),context);
 await vm.runInContext('registerProject()',context);
 assert.equal(context.state.projectId,'saved-private-project');
 assert.ok(!calls.some(c=>c.path==='/wizard/projects/new'));
 assert.equal(calls.find(c=>c.path==='/wizard/draft').data.project_id,'saved-private-project');
});
