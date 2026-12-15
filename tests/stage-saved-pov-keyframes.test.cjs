const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=require('node:fs').readFileSync('web/cut-editor.js','utf8');

test('recalling a saved POV restores its independent curve and clears stale motion',()=>{
  const fields=new Map(['camera','movement','yaw','pitch','fov'].map(k=>[k,{}]));
  const error={textContent:''};let refreshes=0;
  const context={
    choices:[{source_path:'camera-a',spherical:true},{source_path:'camera-b',spherical:false}],
    field:key=>fields.get(key),dialog:{querySelector:()=>error},
    selectedViewName:'',curve:[{t:0,yaw:99}],keyframeEnabled:{checked:true},
    update(){},updateStabilization(){},drawSphere(){},flatUI:{set(){}},structuredClone,
    renderKeyframes(){refreshes++;},refreshKeyframeVisibility(){}
  };
  vm.createContext(context);
  const start=source.indexOf('    const applyRemembered='),end=source.indexOf('    for(const saved of viewNames)',start);
  vm.runInContext(source.slice(start,end)+';globalThis.apply=applyRemembered;',context);
  const curve=[{t:0,yaw:166,pitch:-21,fov:169},{t:8.5333333333,yaw:169,pitch:-20,fov:165}];
  context.apply({name:'Test view',source_path:'camera-a',motion_enabled:true,spherical_shot:{type:'recorded_move',yaw:166,pitch:-21,fov:169,curve}});
  assert.equal(context.selectedViewName,'Test view');assert.equal(context.keyframeEnabled.checked,true);
  assert.deepEqual(context.curve,curve);assert.notEqual(context.curve,curve);
  context.curve[0].yaw=10;assert.equal(curve[0].yaw,166,'A saved preset must not share mutable shot state');
  context.apply({name:'Static',source_path:'camera-a',spherical_shot:{yaw:1,pitch:2,fov:95}});
  assert.equal(context.keyframeEnabled.checked,false);assert.equal(context.curve.length,0);
  context.apply({name:'Flat',source_path:'camera-b',flat_framing:{zoom:2,x:.4,y:.6}});
  assert.equal(context.keyframeEnabled.checked,false);assert.equal(context.curve.length,0);assert.equal(refreshes,3);
  context.apply({name:'Unavailable',source_path:'camera-c',spherical_shot:{yaw:1}});
  assert.equal(context.selectedViewName,'Flat');assert.equal(refreshes,3);assert.match(error.textContent,/not available/);
});
