from pathlib import Path
import uuid
from urano.commercial_owner_ledger import OwnerLedger
from urano.native_owner_app import create_native_owner_api
from urano.google_flow import OIDCSettings
from urano.session_auth import SessionStore,SESSION_COOKIE
ORIGIN='https://montara.test'
def test_owner_ui_opt_in_isolated(tmp_path):
 ledger=OwnerLedger(tmp_path/'commercial.sqlite3')
 a,b=str(uuid.uuid4()),str(uuid.uuid4())
 ledger.assign(a,'plus')
 app=create_native_owner_api(tmp_path,settings=OIDCSettings(client_id='test',client_secret='test',redirect_uri=ORIGIN+'/urano/v1/google/callback',allowed_emails=frozenset({'a@example.test'})),chema_web_root=Path(__file__).resolve().parents[1]/'web',commercial_ledger=ledger)
 sessions=SessionStore(tmp_path/'sessions.sqlite3')
 def client(owner=None):
  c=app.test_client()
  if owner:
   session=sessions.issue(owner);c.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
  return c
 endpoint='/urano/v1/native/commercial-ui/account'
 assert client().get(endpoint,base_url=ORIGIN).status_code==401
 ca=client(a);cb=client(b)
 info=ca.get(endpoint,base_url=ORIGIN).json
 assert info['plan']['id']=='plus' and not info['enforcement'] and not info['checkout_enabled']
 assert [p['cents'] for p in info['plans']]==[1499,2999,4990]
 assert cb.get(endpoint,base_url=ORIGIN).json['plan'] is None
 assert ca.get(endpoint,base_url=ORIGIN,headers={'Origin':'https://evil.test'}).status_code==403
 assert b'owner-commercial.js' in ca.get('/urano/v1/native/',base_url=ORIGIN).data
 assert ca.get('/urano/v1/native/commercial-ui/assets/owner-commercial.js',base_url=ORIGIN).status_code==200
 assert client().get('/urano/v1/native/commercial-ui/assets/owner-commercial.js',base_url=ORIGIN).status_code==401
 assert ca.get('/urano/v1/native/commercial-ui/assets/serve.py',base_url=ORIGIN).status_code==404
def test_operator_disallows_other_environments(tmp_path):
 from urano.commercial_operator import operator_commercial
 import pytest
 assert operator_commercial(tmp_path,'main',{})=={}
 with pytest.raises(ValueError):operator_commercial(tmp_path,'main',{'MONTARA_COMMERCIAL_UI':'reviewed-preview'})
 assert operator_commercial(tmp_path,'jmlab',{'MONTARA_COMMERCIAL_UI':'reviewed-preview'})['commercial_ledger']
