const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');

const source=fs.readFileSync('web/full-session.js','utf8');
const begin=source.indexOf('function sessionSongFlow(');
const end=source.indexOf('\nasync function loadSessionWave()',begin);
assert.ok(begin>=0&&end>begin);
const flow=vm.runInNewContext(source.slice(begin,end)+'\nsessionSongFlow');
const song={id:1,start:1,end:300,selected:true};

assert.equal(flow({songs:[song]}, {}, false).button,'Mix One Song');
assert.equal(flow({songs:[song]}, {}, false).openMixer,true);
assert.equal(flow({songs:[song]}, {1:{faders:{}}}, false).button,'Export song');
assert.equal(flow({songs:[song]}, {1:{faders:{}}}, false).openMixer,false);
assert.match(flow({songs:[{...song,end:900,needs_review:true}],detection:{needs_review:true}}, {}, false).hint,/confirm its boundaries/);
assert.equal(flow({songs:[song,{...song,id:2,start:301,end:600}]}, {}, false).button,'Export selected songs');
assert.equal(flow({songs:[song],cut_only:true}, {}, false).button,'Export cut');
assert.equal(flow({songs:[song]}, {}, true).button,'Review this song’s mix');
