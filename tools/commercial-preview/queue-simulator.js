/* Deterministic demo only. No real workers, payments, or server requests. */
(function(root){
  'use strict';
  const policy = Object.freeze({
    pro: {rank:0, delay:0}, developer:{rank:0,delay:0},
    plus:{rank:1,delay:10}, starter:{rank:2,delay:25}, free:{rank:3,delay:60}
  });
  const agingSeconds=300;
  function simulate({plan,slots=2,load='idle',kind='push',backlog=0}){
    if(!Object.hasOwn(policy,plan)||!Number.isInteger(slots)||slots<1||slots>8 ||
      !['idle','busy','overload','cold'].includes(load)||!['push','stage'].includes(kind) ||
      !Number.isInteger(backlog)||backlog<0||backlog>24) throw new Error('Invalid scenario');
    const warmup=load==='cold'?45:0;
    const workers=Array.from({length:slots},(_,i)=>warmup+(load==='overload'?80+i*35:load==='busy'&&i===0?40:0));
    const sample=['starter','plus','free','pro','starter','free','plus','pro'];
    const initial=load==='overload'?6:load==='busy'?2:0;
    const jobs=Array.from({length:initial+backlog},(_,i)=>({
      id:'job-'+i,plan:sample[i%sample.length],arrival:-Math.min(180,20+i*12),
      duration:i%3===0?100:45,seq:i
    }));
    const target={id:'target',plan,arrival:0,duration:kind==='stage'?120:35,seq:jobs.length};
    jobs.push(target);
    const ordered=[];let now=0,ahead=0;
    const readyAt=j=>j.arrival+policy[j.plan].delay;
    const priority=(j,t)=>Math.max(0,policy[j.plan].rank-Math.floor((t-j.arrival)/agingSeconds));
    while(jobs.length){
      const index=workers.indexOf(Math.min(...workers));
      now=Math.max(now,workers[index]);
      let ready=jobs.filter(j=>readyAt(j)<=now);
      if(!ready.length){now=Math.min(...jobs.map(readyAt));ready=jobs.filter(j=>readyAt(j)<=now);}
      ready.sort((a,b)=>priority(a,now)-priority(b,now)||a.arrival-b.arrival||a.seq-b.seq);
      const j=ready[0];jobs.splice(jobs.indexOf(j),1);
      const start=Math.max(0,now);workers[index]=start+j.duration;
      ordered.push({plan:j.plan,start,finish:workers[index],target:j.id==='target'});
      if(j.id==='target')return {plan,baseline:policy[plan].delay,warmup,
        wait:start,extra:Math.max(0,start-policy[plan].delay),duration:j.duration,
        finish:workers[index],ahead,slots,load,ordered};
      ahead++;
    }
  }
  const api={policy,simulate,agingSeconds};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.MontaraQueue=api;
})(typeof globalThis!=='undefined'?globalThis:this);
