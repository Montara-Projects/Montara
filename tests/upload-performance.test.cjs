'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
for (const name of ['companion.js', 'resumable-upload.js']) {
  test(name + ' parses', () => {
    const source = fs.readFileSync(path.join(__dirname,'..','web',name),'utf8');
    assert.doesNotThrow(() => new vm.Script(source));
  });
  test(name + ' records phase durations without source filenames', () => {
    const source = fs.readFileSync(path.join(__dirname,'..','web',name),'utf8');
    assert(source.includes("'[Montara upload timing]'"));
    assert(source.includes('total_sec'));
    assert(!source.includes('filename: file.name'));
  });
}

test('a dropped response body retries only the ready proxy read', async () => {
  const source = fs.readFileSync(path.join(__dirname, '..', 'web', 'companion.js'), 'utf8');
  let reads = 0;
  const context = vm.createContext({
    AbortController, Blob, TypeError, setTimeout: resolve => resolve(),
    fetch: async url => {
      assert.match(url, /\/proxies\/ready\/file$/);
      reads++;
      return {ok: true, status:200, headers: new Headers({'Content-Length':'3'}), blob: async () => {
        if (reads === 1) throw new TypeError('Failed to fetch');
        return new Blob(['mp4']);
      }};
    },
  });
  vm.runInContext(source.replace('  async function fingerprint', '  globalThis.readProxy = readProxy;\n  async function fingerprint'), context);
  const received = await context.readProxy('ready', () => false);
  assert.equal(received.blob.size, 3);
  assert.equal(received.retries, 1);
  assert.equal(reads, 2);
  assert.equal(await context.readProxy('ready', () => true), null);
  assert.equal(reads, 2);
});

test('pending local mix polls do not fabricate progress or request unknown jobs',async()=>{
  const source=fs.readFileSync(path.join(__dirname,'..','web','companion.js'),'utf8');
  const calls=[],snapshots=[];
  let finish;
  const result=new Promise(resolve=>{finish=resolve;});
  let polls=0;
  const context=vm.createContext({
    navigator:{permissions:{query:async()=>({state:'granted'})}},crypto:{randomUUID:()=> '12345678-1234-1234-1234-123456789abc'},
    AbortController,Blob,Headers,setTimeout,clearTimeout,console,
    fetch:async(url,options)=>{
      calls.push(url);
      if(url.endsWith('/health'))return {ok:true,json:async()=>({app:'montara-companion',ffmpeg:true,mix_progress:true,mix_progress_pending:true})};
      if(url.endsWith('/mix-song'))return result;
      assert.match(url,/\/mix-progress\/[a-f0-9]{32}\?pending=1$/);
      polls++;
      if(polls===1)return {ok:true,json:async()=>({status:'not-registered',progress:0,tracks:[]})};
      return {ok:true,json:async()=>({status:'working',progress:0.25,tracks:[]})};
    }
  });
  vm.runInContext(source+';globalThis.client=montaraCompanion',context);
  await context.client.detect();
  const received=await context.client.mixSong({}, {}, snapshot=>{
    snapshots.push(snapshot);
    finish({ok:true,blob:async()=>new Blob(['mp3']),headers:new Headers({'X-Mix-Seconds':'1'})});
  });
  assert.equal(calls[1],'http://127.0.0.1:47820/mix-song');
  assert.equal(polls,2);assert.equal(snapshots.length,1);
  assert.equal(snapshots[0].progress,0.25);assert.equal(received.blob.size,3);
});
