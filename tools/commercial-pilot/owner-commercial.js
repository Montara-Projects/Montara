'use strict';
window.montaraCommercialOpen=async function(checkout,portal){
 const old=document.getElementById('ownerCommercialOffer');if(old){old.close();old.remove();}
 const res=await fetch('/urano/v1/native/commercial-ui/account',{cache:'no-store'});
 if(!res.ok)throw Error('Plans unavailable');
 const a=await res.json();
 const dlg=document.createElement('dialog');dlg.id='ownerCommercialOffer';dlg.className='pilot-dialog pilot-offer';
 dlg.innerHTML='<div class="pilot-head"><h2>Make it yours.</h2><button class="btn ghost small" type="button" aria-label="Close">×</button></div><p class="pilot-offer-reason"></p><div class="pilot-offer-grid"></div><p class="pilot-checkout-note" role="status"></p>';
 document.body.append(dlg);
 const close=()=>dlg.close();dlg.querySelector('.pilot-head button').onclick=close;
 dlg.addEventListener('click',e=>{if(e.target!==dlg)return;const b=dlg.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)close();});
 const note=dlg.querySelector('.pilot-checkout-note');
 const current=a.plan?.name||(a.private_plan?'Private beta access':'Current beta access');
 dlg.querySelector('.pilot-offer-reason').textContent=current+' · '+(a.checkout_enabled?'Stripe test checkout. No real charges.':'Plans preview. Billing is not yet available.');
 note.textContent=a.enforcement?'Plan limits are applied to your beta account.':'The existing beta access remains unchanged while server limits are validated.';
 if(a.prices_exclude_tax){const tax=document.createElement('p');tax.className='pilot-checkout-note';tax.textContent='Prices exclude applicable taxes.';dlg.querySelector('.pilot-offer-reason').after(tax);}
 if(a.subscription?.managed && typeof portal==='function'){
  const manage=document.createElement('button');manage.type='button';manage.className='btn secondary';manage.textContent='Manage subscription';
  manage.onclick=async()=>{try{await portal();}catch(e){note.textContent=e.message||'Billing portal unavailable.';}};
  dlg.append(manage);
 }

 const choose=async p=>{
  if(!a.checkout_enabled){note.textContent=p.name+' · Checkout is not available yet.';return;}
  try{if(a.subscription?.managed&&a.subscription.subscription!=='none'&&typeof portal==='function')await portal();else await checkout(p.id);}catch(e){note.textContent=e.message||'Checkout unavailable.';}
 };
 a.plans.forEach(p=>dlg.querySelector('.pilot-offer-grid').append(window.montaraPlanCard(p,{plan:a.plan||{id:null}},choose)));
 dlg.showModal();
};
