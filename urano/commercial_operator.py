"""Opt-in commercial beta configuration; no live Stripe credentials accepted."""
import json,stat
from pathlib import Path
from urano.commercial_owner_ledger import OwnerLedger
from urano.commercial import Billing,StripeSandbox

def operator_commercial(root,instance,env):
    mode=env.get('MONTARA_COMMERCIAL_UI')
    if not mode:return {}
    if instance!='jmlab' or mode!='reviewed-preview':
        raise ValueError('Commercial UI is restricted to JM Beta')
    ledger=OwnerLedger(Path(root)/'commercial-owner.sqlite3')
    result={'commercial_ledger':ledger}
    limits=env.get('MONTARA_COMMERCIAL_LIMITS')
    if limits:
        if limits!='reviewed-opt-in':raise ValueError('Invalid commercial limits mode')
        result['commercial_limits']=True
    config=env.get('MONTARA_STRIPE_SANDBOX_CONFIG')
    if config:
        path=Path(config)
        if str(path)!='/etc/montara-jmlab/stripe-sandbox.json':
            raise ValueError('Dedicated JM sandbox config required')
        st=path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=0 or st.st_mode & 0o027 or path.parent.is_symlink():
            raise ValueError('Stripe config must be root-owned, private and read-only to portal')
        if not 0<st.st_size<16384:raise ValueError('Invalid Stripe config file')
        doc=json.loads(path.read_text())
        if set(doc)-{'key','webhook_secret','prices','automatic_tax'} or not {'key','webhook_secret','prices'}<=set(doc):raise ValueError('Invalid Stripe config schema')
        result['commercial_billing']=Billing(Path(root)/'commercial-billing-sandbox.sqlite3',
                                              StripeSandbox(doc['key'],doc['webhook_secret'],automatic_tax=doc.get('automatic_tax',False)),doc['prices'])
    return result
