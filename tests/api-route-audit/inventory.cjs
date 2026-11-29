'use strict';
const fs=require('node:fs'),path=require('node:path');
let acorn;try{acorn=require('acorn')}catch{acorn=require(process.env.MONTARA_ACORN_PATH || '/usr/local/lib/node_modules/vercel/node_modules/acorn')}
const root=path.resolve(__dirname,'../..');const rows=[];
function pattern(n,source){if(!n)return '<dynamic>';if(n.type==='Literal'&&typeof n.value==='string')return n.value;if(n.type==='TemplateLiteral')return n.quasis.map(q=>q.value.cooked).join('{}');if(n.type==='BinaryExpression'&&n.operator==='+')return pattern(n.left,source)+pattern(n.right,source).replace('<dynamic>','{}');return '<dynamic>'}
function walk(n,fn){if(!n||typeof n!=='object')return;fn(n);for(const [k,v]of Object.entries(n)){if(k==='loc')continue;if(Array.isArray(v))v.forEach(x=>walk(x,fn));else if(v&&typeof v==='object')walk(v,fn)}}
for(const file of fs.readdirSync(path.join(root,'web')).filter(f=>f.endsWith('.js'))){const source=fs.readFileSync(path.join(root,'web',file),'utf8');const tree=acorn.parse(source,{ecmaVersion:'latest',sourceType:'script',locations:true});
walk(tree,n=>{let callee,idx=0,method='GET',arg;
if(n.type==='CallExpression'){
callee=n.callee.type==='Identifier'?n.callee.name:n.callee.type==='MemberExpression'?n.callee.property.name:'';
if(!['api','fetch','workRequest','sessionRequest','showPatch','call','open'].includes(callee))return;
if(callee==='call'&&file!=='companion.js')return;
if(callee==='open'&&!(n.arguments[0]?.type==='Literal'&&/^(GET|POST|PUT|PATCH|DELETE|HEAD)$/.test(n.arguments[0].value)))return;
if(callee==='workRequest')idx=1;
if(callee==='open'){method=n.arguments[0].value;idx=1;}
else if(callee==='showPatch')method='PATCH';
else if(['api','workRequest','sessionRequest'].includes(callee))method=n.arguments[idx+1]&&n.arguments[idx+1].name!=='undefined'?'POST':'GET';
else {const o=n.arguments[1];if(o?.type==='ObjectExpression'){const m=o.properties.find(p=>p.key?.name==='method'||p.key?.value==='method');if(m)method=m.value.value||'<dynamic>';else if(o.properties.some(p=>p.type==='SpreadElement'&&p.argument.callee?.name==='json'))method='POST';}else if(o?.type==='CallExpression'&&o.callee.name==='json')method='POST';}
arg=n.arguments[idx];
}else if(n.type==='AssignmentExpression'&&n.left.type==='MemberExpression'&&['src','href'].includes(n.left.property.name)){callee='media:'+n.left.property.name;arg=n.right;}
else if(n.type==='NewExpression'&&n.callee.name==='Audio'){callee='media:Audio';arg=n.arguments[0]}
else return;
let p=pattern(arg,source);if(!p.startsWith('/')&&p!=='<dynamic>')return;
if(['api','workRequest','sessionRequest','showPatch'].includes(callee)&&p.startsWith('/')&&!p.startsWith('/montara'))p='/api/v1'+p;
const transport=file==='companion.js'&&callee==='call'?'companion':p==='<dynamic>'?'dynamic':'server';
rows.push({file:'web/'+file,line:n.loc.start.line,callee,method,pattern:p,transport,expression:source.slice(arg?.start||n.start,arg?.end||n.end)});
});}
rows.sort((a,b)=>a.file.localeCompare(b.file)||a.line-b.line);process.stdout.write(JSON.stringify(rows,null,2)+'\n');
