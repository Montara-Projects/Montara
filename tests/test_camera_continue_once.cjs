const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('double Continue starts one preparation and unlocks after it settles', async () => {
  const source = fs.readFileSync('web/montara.js','utf8');
  const start = source.indexOf('$("#continueCameras").addEventListener');
  const end = source.indexOf('\n\nfunction savedEditMatches',start);
  let handler, release, saves=0, prepares=0;
  const button = {disabled:false, addEventListener:(_,callback)=>handler=callback};
  const pending = new Promise(resolve=>release=resolve);
  vm.runInNewContext(source.slice(start,end), {
    $:()=>button,
    saveCameras:async()=>{saves++; await pending;},
    afterCameras:async()=>{prepares++;},
    fail:error=>{throw error;}
  });
  const first = handler();
  await handler();
  assert.equal(saves,1);
  assert.equal(button.disabled,true);
  release(); await first;
  assert.equal(prepares,1);
  assert.equal(button.disabled,false);
});
