const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');

test('a rejected new-project request waits for cancellation then retries once',async()=>{
  const source=fs.readFileSync('web/montara.js','utf8');
  const begin=source.indexOf('async function api('),end=source.indexOf('\nfunction showPausedPreview',begin);
  let posts=0,polls=0,notices=0;
  const api=vm.runInNewContext(source.slice(begin,end)+';api',{
    fetch:async(url,options)=>{
      if(options.method==='POST'){
        posts++;
        return {ok:posts>1,status:posts>1?200:409,json:async()=>posts>1?{ok:true}:{error:{code:'wizard_busy',message:'still cancelling'}}};
      }
      polls++;
      return {ok:true,status:200,json:async()=>({status:polls===1?'cancelling':'cancelled'})};
    },
    toast:()=>notices++,Date,setTimeout:callback=>callback(),console,location:{hostname:'localhost'}
  });
  assert.equal((await api('/wizard/projects/new',{})).ok,true);
  assert.equal(posts,2);assert.equal(polls,2);assert.equal(notices,1);
});
