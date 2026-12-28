const {test}=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const code=fs.readFileSync('urano/native_owner_browser_bridge.js','utf8');
const helper=code.slice(code.indexOf('  window.montaraReadRender ='),code.indexOf('  // Full-session audio/result links'));
test('private render range reader preserves all bytes and rejects invalid range',async()=>{
 let source=process.env.QA_MP4?fs.readFileSync(process.env.QA_MP4):Buffer.alloc(17*1024*1024,17), calls=0, bad=false;
 const window={fetch:async(url,opts)=>{
   calls++;const [,a,b]=/^bytes=(\d+)-(\d+)$/.exec(opts.headers.Range);
   const end=Math.min(+b,source.length-1);
   return new Response(source.subarray(+a,end+1),{status:206,headers:{'Content-Type':'video/mp4','Content-Range':`bytes ${bad?1:a}-${end}/${source.length}`}});
 }};
 const location=new URL('https://montara.test/');
 vm.runInNewContext(helper,{window,location,URL,Blob,route:()=>({kind:'worker'})});
 const result=await window.montaraReadRender('/api/v1/wizard/result?download_name=Reel.mp4');
 assert.deepEqual(Buffer.from(await result.arrayBuffer()),source);
 assert.ok(calls>1);bad=true;await assert.rejects(window.montaraReadRender('/api/v1/wizard/result'),/Invalid private video range/);
 await assert.rejects(window.montaraReadRender('https://anything.test/api/v1/wizard/result'),/Invalid private render address/);
});
