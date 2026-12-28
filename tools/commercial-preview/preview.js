'use strict';
const $=id=>document.getElementById(id);
const plans=Object.fromEntries(MontaraCatalogue.plans.map(p=>[p.id,p]));
plans.developer={...plans.pro,...MontaraCatalogue.developer,id:'developer',cents:0};
const format=s=>s<60?s+' s':Math.floor(s/60)+' min '+(s%60? s%60+' s':'');
const price=n=>(n/100).toLocaleString('es-ES',{style:'currency',currency:'EUR'});
const label=p=>plans[p].name;
const baseline=p=>MontaraQueue.policy[p].delay;
let timer=null;
function show(view){document.querySelectorAll('.view').forEach(e=>e.hidden=e.id!==view);document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===view));if(view==='queue')refreshQueue();window.scrollTo(0,0);}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>show(b.dataset.view));
for(const p of Object.values(plans).filter(p=>p.cents>0)){
 const card=document.createElement('article');card.className='plan'+(p.id==='pro'?' featured':'');
 card.innerHTML='<h2>'+p.name+'</h2><div class="price">'+price(p.cents)+' <small>/mes</small></div><div class="storage">'+p.storage_bytes/1e9+' GB</div><ul class="list"><li>'+(p.push_limit===null?'Push ilimitado · uso razonable':p.push_limit+' Reels al mes')+'</li><li>'+p.stage_limit+' vídeos Stage al mes</li><li>Mixer completo</li><li>'+p.max_output_short_edge+'p de exportación</li><li>'+(baseline(p.id)===0?'Prioridad máxima · sin espera de plan':'Espera mínima de plan: '+format(baseline(p.id)))+'</li></ul><button class="'+(p.id==='pro'?'primary':'')+'">Elegir '+p.name+'</button>';
 card.querySelector('button').onclick=()=>{$('account-plan').value=p.id;account();show('account');};$('plans-grid').append(card);
}
$('trial').innerHTML='<div><h2>Prueba Montara gratis</h2><p>2 Reels o 1 Stage · 2 GB temporales · 400p · Sin tarjeta</p></div><button>Empezar gratis</button>';
$('trial').querySelector('button').onclick=()=>{$('account-plan').value='free';account();show('account');};
function account(){
 const p=plans[$('account-plan').value],gb=p.storage_bytes/1e9, used=Math.min(gb*.32,42);
 const vals=[['Push',p.push_limit===null?'Sin límite':(p.id==='free'?'0 de 2':'0 de '+p.push_limit),'Producciones disponibles'],['Stage','0 de '+p.stage_limit,'Producciones utilizadas'],['Cloud Storage',used.toFixed(1)+' / '+gb+' GB','Almacenamiento simulado']];
 $('stats').innerHTML=vals.map((x,i)=>'<div class="stat"><p>'+x[0]+'</p><strong>'+x[1]+'</strong><p>'+x[2]+'</p><div class="bar"><i style="width:'+(i===2?used/gb*100:0)+'%"></i></div></div>').join('');
}
$('account-plan').onchange=account;account();
function goQueue(kind='push'){$('queue-plan').value=$('account-plan').value;$('kind').value=kind;show('queue');}
$('render').onclick=()=>goQueue();
document.querySelectorAll('[data-open-queue]').forEach(b=>b.onclick=()=>goQueue(b.dataset.kind||'push'));
function config(plan=$('queue-plan').value){return{plan,slots:Number($('slots').value),load:$('load').value,kind:$('kind').value,backlog:Number($('backlog').value)};}
function refreshQueue(){
 if(timer!==null){clearInterval(timer);timer=null;}
 $('cancel').disabled=true;$('progress-fill').style.width='0%';$('elapsed').textContent='Simulación acelerada. No se enciende ninguna VM.';
 $('backlog-value').value=$('backlog').value;
 const cfg=config(),r=MontaraQueue.simulate(cfg);
 $('queue-tag').textContent=label(r.plan);
 $('queue-state').textContent=r.wait?'En espera':'Listo para procesar';
 $('queue-message').textContent=r.wait===0?'Tu render puede comenzar ahora':r.load==='cold'?'El servidor se está preparando':r.extra>0?'Tu render está en cola':'Tu render tiene una espera de plan';
 $('queue-detail').textContent=r.extra>0?'Hay recursos ocupados o trabajos pendientes. Tu estimación incluye ese tiempo.':r.baseline?'La espera mínima corresponde a tu plan.':'Prioridad máxima con capacidad disponible.';
 $('queue-eta').textContent=format(r.wait);$('base').textContent=format(r.baseline);$('extra').textContent=format(r.extra);$('duration').textContent=format(r.duration);
 const rows=['pro','plus','starter','free','developer'].map(p=>MontaraQueue.simulate({...cfg,plan:p})),max=Math.max(1,...rows.map(x=>x.wait));
 $('comparison').innerHTML=rows.map(x=>'<div class="comparison-row"><span>'+label(x.plan)+'</span><div class="bar"><i style="width:'+x.wait/max*100+'%"></i></div><strong>'+format(x.wait)+'</strong></div>').join('');
 $('order').innerHTML=r.ordered.map(x=>'<div class="order-item '+(x.target?'target':'')+'"><span>'+label(x.plan)+(x.target?' · Tu render':' · Trabajo simulado')+'</span><span>Inicio +'+format(x.start)+'</span></div>').join('');
 return r;
}
['load','slots','kind','queue-plan','backlog'].forEach(id=>$(id).addEventListener('input',refreshQueue));
$('simulate').onclick=()=>{const r=refreshQueue();let t=0;const step=Math.max(1,Math.ceil(r.finish/90));$('cancel').disabled=false;timer=setInterval(()=>{t=Math.min(r.finish,t+step);$('progress-fill').style.width=t/r.finish*100+'%';$('elapsed').textContent='Tiempo simulado: '+format(t)+' / '+format(r.finish);if(t<r.wait){$('queue-state').textContent='En espera';$('queue-eta').textContent=format(r.wait-t);}else if(t<r.finish){$('queue-state').textContent='Renderizando';$('queue-message').textContent='Tu vídeo se está procesando';$('queue-eta').textContent=format(r.finish-t);}else{clearInterval(timer);timer=null;$('queue-state').textContent='Terminado';$('queue-message').textContent='Tu vídeo está listo (simulación)';$('queue-eta').textContent='0 s';$('cancel').disabled=true;}},100);};
$('cancel').onclick=()=>{refreshQueue();$('queue-state').textContent='Cancelado';$('queue-message').textContent='Simulación cancelada. No se ha consumido ninguna producción.';};
refreshQueue();
