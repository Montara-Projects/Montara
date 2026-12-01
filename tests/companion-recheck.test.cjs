const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
function client({permission='prompt',health={app:'montara-companion',ffmpeg:true,local_video:{engine:'pin'}},fail=false}={}) {
 const calls=[];const context=vm.createContext({navigator:{permissions:{query:async()=>({state:permission})}},fetch:async(url,opts)=>{calls.push({url,opts});if(fail)throw new TypeError('Failed to fetch');return {ok:true,json:async()=>health}},AbortController,setTimeout,clearTimeout,console});
 vm.runInContext(fs.readFileSync('web/companion.js','utf8')+';globalThis.client=montaraCompanion',context);
 return {c:context.client,calls,setPermission(state){context.navigator.permissions.query=async()=>({state});}};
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
test('central status distinguishes connected, incompatible, blocked and unreachable',async()=>{
 const {c}=client();await c.detect({userInitiated:true});
 assert.equal(c.status('pin'),'connected');assert.equal(c.status('different-pin'),'incompatible');
 for(const [permission,status] of [['denied','blocked'],['granted','unreachable']]){
  const {c}=client({permission,fail:true});await c.detect({userInitiated:true});assert.equal(c.status('pin'),status);
 }
 assert.equal(client().c.status(),'unverified');
});
test('only the central connection action remains and export keeps compatibility checks',()=>{
 const s=fs.readFileSync('web/montara.js','utf8');
 for(const file of ['web/montara.js','web/index.html','web/montara.css','urano/native_owner_browser_bridge.js'])
  assert.doesNotMatch(fs.readFileSync(file,'utf8'),/companionUpdate|checkCompanionUpdate|companion-update-notice|do not reinstall staging236/);
 assert.match(s,/montaraCompanion.status\(release\?\.engine\)/);
 assert.match(s,/companion.local_video\?\.engine !== recipe.engine/);
 assert.match(s,/detect\(\{userInitiated:true\}\)/);
});

test('revoked browser permission clears a previously connected cached health without probing',async()=>{
 const {c,calls,setPermission}=client({permission:'granted'});await c.detect();assert.equal(c.status('pin'),'connected');
 setPermission('denied');assert.equal(await c.detect(),null);assert.equal(c.info,null);assert.equal(c.status('pin'),'blocked');assert.equal(calls.length,1);
});
