const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
function client({permission='prompt',health={app:'montara-companion',ffmpeg:true,local_video:{engine:'pin'}},fail=false}={}) {
 const calls=[];const context=vm.createContext({navigator:{permissions:{query:async()=>({state:permission})}},fetch:async(url,opts)=>{calls.push({url,opts});if(fail)throw new TypeError('Failed to fetch');return {ok:true,json:async()=>health}},AbortController,setTimeout,clearTimeout,console});
 vm.runInContext(fs.readFileSync('web/companion.js','utf8')+';globalThis.client=montaraCompanion',context);
 return {c:context.client,calls};
}
test('Check again explicitly probes loopback even when permission is prompt',async()=>{
 const {c,calls}=client();assert.equal(await c.detect(),null);assert.equal(calls.length,0);
 assert.equal((await c.detect({userInitiated:true})).app,'montara-companion');
 assert.equal(calls.length,1);assert.equal(calls[0].url,'http://127.0.0.1:47820/health');
 assert.equal(calls[0].opts.targetAddressSpace,'loopback');assert.equal(c.detection,'connected');
});
test('blocked permission and inaccessible connection are distinct',async()=>{
 for(const [permission,status] of [['denied','blocked'],['granted','unreachable']]){
 const {c}=client({permission,fail:true});assert.equal(await c.detect({userInitiated:true}),null);assert.equal(c.detection,status);
 }
});
test('invalid health is not a connected renderer',async()=>{
 const {c}=client({health:{app:'different-service',ffmpeg:true}});assert.equal(await c.detect({userInitiated:true}),null);assert.equal(c.detection,'invalid_response');
});
test('existing Check again action supplies a user gesture and refreshes upload state',()=>{
 const s=fs.readFileSync('web/montara.js','utf8');
 assert.match(s,/checkCompanionUpdate\(\{force:true,userInitiated:true\}\)\.then\(\(\)=>watchCompanion\(\)\)/);
 assert.match(s,/installed!==expectedCompanionEngine/);
 assert.doesNotMatch(s,/title\.textContent=!info\?"Companion is not running"/);
});
