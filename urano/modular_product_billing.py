"""Dedicated Stripe Sandbox config and verified queue admission for MAIN Core."""
import json,os,stat
from pathlib import Path
from urano.commercial import Billing,StripeSandbox

MAIN_SANDBOX_PORTAL="bpc_1UsuYVLoYZzdyr6GzVhA0Vfi"

def billing_from_env(root):
    file=os.getenv("MONTARA_CORE_STRIPE_CONFIG")
    if not file:return None
    path=Path(file)
    if not path.is_absolute() or path.is_symlink() or path.resolve()!=path:raise ValueError("absolute private Stripe config required")
    st=path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid not in (0,os.getuid()) or st.st_mode&0o077 or not 0<st.st_size<16384:raise ValueError("private Stripe config required")
    config=json.loads(path.read_text())
    if set(config)!={"key","webhook_secret","prices","automatic_tax","portal_configuration"} or not config["key"].startswith("rk_test_") or config["portal_configuration"]!=MAIN_SANDBOX_PORTAL:
        raise ValueError("restricted Sandbox configuration required")
    provider=StripeSandbox(config["key"],config["webhook_secret"],automatic_tax=config["automatic_tax"],
        return_path="/urano/v1/public/",integration_identifier="montara-core-qwvkmhps",portal_configuration=config["portal_configuration"])
    return Billing(Path(root)/"stripe-core-sandbox.sqlite3",provider,config["prices"])

def claim_verified(store,billing):
    if billing is not None:
        # Fail closed if live Sandbox reads fail; never execute paid work on a stale browser claim.
        for owner in store.eligible_product_owners():
            billing.reconcile_core(owner,store)
    return store.claim_product()
