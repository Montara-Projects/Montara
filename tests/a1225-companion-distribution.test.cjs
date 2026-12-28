const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const editor=fs.readFileSync('web/montara.js','utf8');
const helper=editor.slice(editor.indexOf('const isDesktopMac ='),editor.indexOf('let companionWatch ='));
function run(ua,arch,entries){
 const status={textContent:'',children:[],append(...items){this.children.push(...items)}};
 const link={hidden:true,removeAttribute(){}};
 const context={navigator:{userAgent:ua,maxTouchPoints:0,userAgentData:arch?{getHighEntropyValues:async()=>({architecture:arch,bitness:'64'})}:undefined},
 document:{createElement:()=>({}),createTextNode:s=>s},fetch:async()=>({ok:true,json:async()=>({releases:entries})})};
 vm.createContext(context);vm.runInContext(helper+';globalThis.configure=configureCompanionDownload;globalThis.platform=companionPlatform;',context);
 return {status,link,context};
}
const mac={os:'macos',arch:'arm64',download:'/urano/v1/companion/download/mac?arch=arm64'};
const win={os:'windows',arch:'x64',download:'/urano/v1/companion/download/windows?arch=x64'};
test('Mac and Windows use only stable verified same-origin paths',async()=>{
 for(const [ua,arch,entry] of [['Macintosh','arm',mac],['Windows NT 10.0','x86',win]]){
  const t=run(ua,arch,[mac,win]);await t.context.configure(t.link,t.status);
  assert.equal(t.link.hidden,false);assert.equal(t.link.href,entry.download);
 }
});
test('unknown architecture offers explicit processor; unavailable and foreign URLs stay hidden',async()=>{
 const t=run('Macintosh',null,[mac]);await t.context.configure(t.link,t.status);assert.equal(t.link.hidden,true);assert.equal(t.status.children[0].href,mac.download);
 for(const entries of [[],[{...mac,download:'https://elsewhere.test/installer.pkg'}]]){
  const t=run('Macintosh','arm',entries);await t.context.configure(t.link,t.status);assert.equal(t.link.hidden,true);
 }
});
