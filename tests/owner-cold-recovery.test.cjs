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
test('authenticated close helper waits for cold readiness before sending generation',async()=>{
 const gateway=fs.readFileSync('urano/native_owner_web_gateway.py','utf8');const inline=gateway.match(/<script nonce="NONCE">([\s\S]*?)<\/script>/)[1];const button={},out={},calls=[];let ensures=0;
 const ctx={document:{getElementById:id=>id==='close'?button:out},setTimeout:fn=>fn(),fetch:async(url,options)=>{
  calls.push(url);
  if(url.endsWith('/refresh'))return new Response(JSON.stringify({csrf:'a'.repeat(64)}));
  if(url.endsWith('/ensure'))return ++ensures===1?new Response(JSON.stringify({state:'preparing'}),{status:202}):new Response(JSON.stringify({state:'ready',generation:3}));
  assert.equal(options.headers['X-Montara-Engine-Generation'],'3');return new Response(JSON.stringify({state:'stopped'}));
 }};vm.createContext(ctx);vm.runInContext(inline,ctx);await button.onclick();assert.equal(ensures,2);assert.match(out.textContent,/closed safely/);assert.equal(calls.at(-1),'/urano/v1/native/close');
});
