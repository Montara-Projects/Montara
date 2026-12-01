const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const source=fs.readFileSync('urano/native_owner_browser_bridge.js','utf8');const code=source.slice(source.indexOf('  const ensure ='),source.indexOf('  // The full-session editor',source.indexOf('  const ensure =')));
function harness(responses){let requests=0,delays=[];const c={token:async()=> 'csrf',location:{origin:'https://test'},window:{},setTimeout:(fn,ms)=>{delays.push(ms);fn()},originalFetch:async()=>{requests++;return responses.shift()}};vm.createContext(c);vm.runInContext('let ensurePromise=null,generation=null;'+code+';window.ensure=ensure;',c);return {c,requests:()=>requests,delays};}
test('cold recovery polls real pending state and shares admission with concurrent calls',async()=>{
 const h=harness([new Response(JSON.stringify({state:'preparing'}),{status:202}),new Response(JSON.stringify({state:'preparing'}),{status:202}),new Response(JSON.stringify({state:'ready',generation:8}),{status:200})]);
 assert.deepEqual(await Promise.all([h.c.window.ensure(),h.c.window.ensure()]),[8,8]);assert.equal(h.requests(),3);assert.deepEqual(h.delays,[1000,1000]);
});
test('real failure is surfaced; no unqualified 503 is silently retried',async()=>{
 const h=harness([new Response(JSON.stringify({error:'Private cloud recovery unavailable'}),{status:503})]);await assert.rejects(h.c.window.ensure(),/Private cloud recovery unavailable/);assert.equal(h.requests(),1);
});
