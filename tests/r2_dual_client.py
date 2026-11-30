"""Fresh unprivileged Owner client; no S3 credentials or inherited SDK."""
import sys,json,time,socket,concurrent.futures
from pathlib import Path
from urano.owner_broker_preview import broker_request
from urano.owner_private_http_client import authenticated_owner_media,authenticated_private_jm_connection
p=json.loads(sys.stdin.read());a=p['a'];b=p['b'];report={'operations':[]}
def media(who,ws,gen,refs):return authenticated_owner_media(who['token'],who['csrf'],ws,gen,'archive',refs,control_socket=Path(p['socket']))
c=p['c']
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
 futures=[pool.submit(media,a,p['workspace'],1,[p['source']]),pool.submit(media,b,p['workspace_b'],1,[p['source_b']])]
 until=time.monotonic()+60
 while not(Path(p['marker_a']).exists()and Path(p['marker_b']).exists())and time.monotonic()<until:time.sleep(.001)
 assert all(not f.done()for f in futures),'streams did not run simultaneously'
 for i in range(24):
  if any(f.done()for f in futures):break
  start=time.monotonic()
  if i%2==0:
   r=broker_request('status_owner',c['token'],c['csrf'],p['workspace_c'],control_socket=p['socket']);assert r['ok']and r['state']=='on'
  else:
   conn=authenticated_private_jm_connection(c['token'],c['csrf'],p['workspace_c'],1,control_socket=Path(p['socket']))
   try:conn.request('GET','/montara/version');r=conn.getresponse();assert r.status==200;r.read()
   finally:conn.close()
  end=time.monotonic();report['operations'].append(dict(start=start,end=end,seconds=end-start));time.sleep(.05)
 start=time.monotonic();r=broker_request('close_owner',c['token'],c['csrf'],p['workspace_c'],control_socket=p['socket']);assert r['state']=='stopped';report['close_c_seconds']=time.monotonic()-start
 start=time.monotonic();r=broker_request('ensure_owner',c['token'],c['csrf'],p['workspace_c'],control_socket=p['socket']);assert r['ok'];report['reopen_c_seconds']=time.monotonic()-start
 assert all(f.result()['ok']for f in futures)
report['pass']=True
print(json.dumps(report))
