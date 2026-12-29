'use strict';
(async()=>{
 const r=await fetch('/montara/pilot/account');if(!r.ok)return;
 const a=await r.json();document.querySelector('#current').textContent='Current: '+a.plan.name;
 a.plans.forEach(p=>document.querySelector('#plans').append(montaraPlanCard(p,a,p=>{document.querySelector('#choice').textContent=p.name;document.querySelector('#checkout').showModal();})));
})().catch(console.error);
