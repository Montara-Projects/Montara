const assert=require('node:assert/strict');const {simulate:s}=require('./queue-simulator');
assert.deepEqual(['pro','plus','starter','free'].map(plan=>s({plan}).wait),[0,10,25,60]);
assert.equal(s({plan:'developer'}).wait,0);
for(const plan of ['pro','plus','starter','free','developer']){
 let r=s({plan,load:'overload'});assert(r.wait>=r.baseline);assert(r.extra>0);assert(r.finish>r.wait);
 assert(s({plan,load:'cold'}).wait>=45);
}
assert(s({plan:'pro',load:'overload'}).wait<=s({plan:'free',load:'overload'}).wait);
assert.throws(()=>s({plan:'unknown'}));console.log('Queue policy demo: PASS');
