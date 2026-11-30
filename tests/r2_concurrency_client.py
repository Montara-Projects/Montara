"""Fresh unprivileged Owner client; no S3 credentials or inherited SDK."""
import sys,json,time,socket,concurrent.futures
from pathlib import Path
from urano.owner_broker_preview import broker_request
from urano.owner_private_http_client import authenticated_owner_media,authenticated_private_jm_connection
p=json.loads(sys.stdin.read());a=p['a'];b=p['b'];report={'operations':[]}
def media(who,ws,gen,refs):return authenticated_owner_media(who['token'],who['csrf'],ws,gen,'archive',refs,control_socket=Path(p['socket']))
with concurrent.futures.ThreadPoolExecutor(max_workers=1)as pool:
 transfer=pool.submit(media,a,p['workspace'],1,[p['source']])
 until=time.monotonic()+30
 while not Path(p['marker']).exists()and not transfer.done()and time.monotonic()<until:time.sleep(.001)
 assert not transfer.done()and Path(p['marker']).exists()
 for i in range(16):
  if transfer.done():break
  start=time.monotonic()
  if i%2==0:
   r=broker_request('status_owner',b['token'],b['csrf'],p['workspace_b'],control_socket=p['socket']);assert r['ok']and r['state']=='on'
  else:
   c=authenticated_private_jm_connection(b['token'],b['csrf'],p['workspace_b'],1,control_socket=Path(p['socket']))
   try:c.request('GET','/montara/version');r=c.getresponse();assert r.status==200;r.read()
   finally:c.close()
  end=time.monotonic();report['operations'].append(dict(start=start,end=end,seconds=end-start))
 assert transfer.result()['ok']
for who,ws,gen,refs in ((b,p['workspace'],1,[p['source']]),(a,p['workspace'],2,[p['source']]),(b,p['workspace_b'],1,[p['source']])):
 try:media(who,ws,gen,refs)
 except (RuntimeError,PermissionError):pass
 else:raise AssertionError('Owner/generation isolation failed')
report['isolation']=True
# Exercise the actual production pool admission/queue with incomplete frames.
sockets=[]
try:
 for _ in range(8):
  s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);s.connect(p['socket']);sockets.append(s)
 time.sleep(.2)
 extra=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);extra.settimeout(2);extra.connect(p['socket']);assert extra.recv(1)==b'';extra.close()
 report['bounded_admission_rejected_ninth']=True
finally:
 for s in sockets:s.close()
start=time.monotonic();r=broker_request('status_owner',b['token'],b['csrf'],p['workspace_b'],control_socket=p['socket']);assert r['ok'];report['queue_recovery_seconds']=time.monotonic()-start
print(json.dumps(report))
