'use strict';
// Inspect the actual bridge classifier without sending network requests.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
let source=fs.readFileSync(path.join(__dirname,'../../urano/native_owner_browser_bridge.js'),'utf8');
source=source.replace(/\}\)\(\);\s*$/, 'window.__auditRoute=route;})();');
const window={fetch:async()=>{throw Error('Audit must not use network')}};
vm.runInNewContext(source,{window,location:{origin:'https://montara.test',href:'https://montara.test/urano/v1/native/'},document:{addEventListener(){},getElementById(){return null}},URL,Headers,Response,XMLHttpRequest:undefined});
const samples=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(samples.map(s=>window.__auditRoute(s.url,s.method)?.kind||'outside')));
