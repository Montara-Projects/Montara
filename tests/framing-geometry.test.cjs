'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),test=require('node:test');
const source=fs.readFileSync('web/flat-camera.js','utf8');
function control(initial,options={}){
 const draw=[];const elements={};
 for(const key of ['img','.flat-frame','.flat-crop','.flat-quality-warning','input','.flat-loading','output','.flat-out','.flat-in','.flat-reset','[data-axis="x"]','[data-axis="y"]'])elements[key]={style:{},value:'',naturalWidth:320,naturalHeight:180,hidden:true,classList:{toggle(name,on){this[name]=on;}},removeAttribute(){}};
 const host={classList:{add(){}},querySelector:key=>elements[key],append(){}};
 const document={createElement:()=>({getContext:()=>({fillRect(){},drawImage(...args){draw.push(args.slice(1));}})})};
 const ctx=vm.createContext({document});vm.runInContext(source,ctx);
 const ui=vm.runInContext('mountFlatCamera',ctx)(host,initial,options);
 return {ui,elements,draw};
}
test('Push pans horizontally at zoom 1 inside the actual 9:16 crop',()=>{
 const c=control({zoom:1,x:.2,y:.5},{aspect:9/16});
 const left=c.draw.at(-1);c.elements['[data-axis="x"]'].oninput({target:{value:.8}});
 const right=c.draw.at(-1);
 assert.ok(right[0]-left[0]>150);assert.equal(left[1],right[1]);
 assert.ok(Math.abs(left[2]/left[3]-9/16)<1e-8);
 assert.equal(c.ui.get().zoom,1);
});
test('horizontal and vertical controls preserve zoom and each other',()=>{
 const c=control({zoom:2,x:.4,y:.4},{aspect:9/16});
 c.elements['[data-axis="x"]'].oninput({target:{value:.7}});
 assert.equal(c.ui.get().y,.4);assert.equal(c.ui.get().zoom,2);
 c.elements['[data-axis="y"]'].oninput({target:{value:.7}});
 assert.equal(c.ui.get().x,.7);assert.ok(c.draw.at(-1)[1]>40);
 c.elements.input.value='3';c.elements.input.oninput();
 assert.equal(c.ui.get().x,.7);assert.equal(c.ui.get().y,.7);
});
test('changing one framing controller does not change another shot',()=>{
 const a=control({zoom:2,x:.3,y:.4}),b=control({zoom:1.5,x:.6,y:.5});
 const before=JSON.stringify(b.ui.get());a.elements['.flat-in'].onclick();
 a.elements['[data-axis="y"]'].oninput({target:{value:.8}});
 assert.equal(JSON.stringify(b.ui.get()),before);
});
test('Stage warns in red from verified original geometry while keeping the full zoom range',()=>{
 const c=control({zoom:1,x:.5,y:.5},{qualityWarning:true});
 c.ui.setSourceQuality({width:1440,height:1080,mbps:12,movement:true});
 assert.equal(c.elements['.flat-quality-warning'].hidden,true);
 c.elements.input.value='1.3';c.elements.input.oninput();
 assert.equal(c.ui.get().zoom,1.3);
 assert.equal(c.elements['.flat-quality-warning'].hidden,false);
 assert.equal(c.elements['.flat-crop'].classList['quality-risk'],true);
 assert.match(c.elements['.flat-quality-warning'].textContent,/original/);
 c.elements.input.value='6';c.elements.input.oninput();assert.equal(c.ui.get().zoom,6);
 c.elements.input.value='1';c.elements.input.oninput();
 assert.equal(c.elements['.flat-quality-warning'].hidden,true);
 assert.equal(c.elements['.flat-crop'].classList['quality-risk'],false);
});
test('360 projection uses the selected output aspect, not fixed landscape',()=>{
 const sphere=fs.readFileSync('web/spherical-preview.js','utf8');new vm.Script(sphere);
 assert.match(sphere,/uniform float aspect/);assert.doesNotMatch(sphere,/q\.y\*h[x]?\/\(16\.\/9\.\)/);
 assert.match(sphere,/gl\.uniform1f\(this\.aspect,aspect\)/);
 const editor=fs.readFileSync('web/cut-editor.js','utf8');assert.match(editor,/aspect:doc\.platform==='reel'&&!doc\.reel_contain\?9\/16:16\/9/);
});
