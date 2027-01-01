#!/usr/bin/env python3
"""Run on the operator computer; credentials never printed or placed in source."""
import argparse, getpass, json, os, tempfile, stat
from pathlib import Path
from uuid import uuid4
from urano.modular_product_r2 import BUCKET,CoreR2Storage,build_private_r2_s3_client
from urano.commercial import Billing,StripeSandbox
from urano.modular_product_billing import MAIN_SANDBOX_PORTAL
from hashlib import sha256

ACCOUNT="37db5e5f7ce32628852f0f5abef9fb66"
PRICES={"starter":"price_1UsZXSLoYZzdyr6G7SAJgDzn","plus":"price_1UsZXTLoYZzdyr6G9KB8xWrI","pro":"price_1UsZXTLoYZzdyr6Gw80NoykM"}

def save(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:json.dump(data,f);f.write("\n")

def verify_r2_transport(client,root):
    data=b"Montara MAIN restricted S3 transport verification"
    owner,project=str(uuid4()),str(uuid4())
    digest=sha256(data).hexdigest()
    key=CoreR2Storage.key("source",owner,project,project+"/credential-probe",digest)
    with tempfile.TemporaryDirectory(dir=root) as d:
        d=Path(d); f=d/"sample"; f.write_bytes(data)
        storage=CoreR2Storage(client,ACCOUNT,BUCKET,d/"journals").storage
        journal=d/"upload.json"
        try:
            storage.put_file(key,f,journal)
            storage.verify_remote_file(key,sha256=digest,size=len(data))
            storage.download_file(key,d/"restored",sha256=digest,size=len(data))
            if (d/"restored").read_bytes()!=data:raise ValueError("R2 readback")
        except Exception:
            # Abort only this random test upload if there is a durable journal.
            if journal.exists():
                try:
                    if not json.loads(journal.read_text()).get("complete"):
                        storage.abort_upload(key,journal)
                except Exception:pass
                try:storage.delete(key)
                except Exception:pass
            raise
        else:storage.delete(key)

def verify_stripe_key(key,root):
    """Read-only catalogue proof; no signing secret or network write required."""
    if not isinstance(key,str) or not key.startswith("rk_test_"):
        raise ValueError("restricted sandbox key required")
    import stripe
    from types import SimpleNamespace
    client=stripe.StripeClient(key,max_network_retries=2)
    provider=SimpleNamespace(automatic_tax=True,price=lambda id:client.v1.prices.retrieve(id).to_dict())
    with tempfile.TemporaryDirectory(dir=root) as d:
        Billing(Path(d)/"billing.sqlite",provider,PRICES)

def load_stripe_key(path):
    if path.is_symlink():raise ValueError("private staging key required")
    st=path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_mode&0o077 or st.st_uid!=os.getuid() or st.st_size>8192:
        raise ValueError("private staging key required")
    data=json.loads(path.read_text())
    if set(data)!={"key"} or not isinstance(data["key"],str) or not data["key"].startswith("rk_test_"):
        raise ValueError("restricted sandbox key required")
    return data["key"]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--private-dir",type=Path,required=True)
    p.add_argument("service",choices=("r2","stripe","stripe-key"))
    a=p.parse_args()
    if not a.private_dir.is_absolute():p.error("absolute private directory required")
    a.private_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    root=a.private_dir.resolve(strict=True)
    if root!=a.private_dir or root.stat().st_mode&0o077 or root.stat().st_uid!=os.getuid():p.error("private operator directory required")
    target=root/(a.service+".json")
    if target.exists() or target.is_symlink():p.error("configuration already exists: no overwrite")
    try:
        if a.service=="r2":
            access=getpass.getpass("MAIN bucket S3 Access Key ID: ").strip()
            secret=getpass.getpass("MAIN bucket S3 Secret Access Key: ").strip()
            if not access or not secret:raise ValueError("empty input")
            client=build_private_r2_s3_client(account_id=ACCOUNT,access_key_id=access,secret_access_key=secret,jurisdiction="eu")
            verify_r2_transport(client,root)
            save(target,dict(account=ACCOUNT,access=access,secret=secret,bucket=BUCKET))
            print("MAIN S3 multipart + verified download: PASS")
        elif a.service=="stripe-key":
            key=getpass.getpass("MAIN Sandbox restricted key (rk_test_, hidden): ").strip()
            verify_stripe_key(key,root)
            save(target,dict(key=key))
            print("MAIN Stripe Sandbox key and three approved prices verified. Webhook secret still required.")
        else:
            staged=root/"stripe-key.json"
            key=load_stripe_key(staged) if staged.exists() or staged.is_symlink() else getpass.getpass("MAIN Sandbox restricted key (rk_test_): ").strip()
            hook=getpass.getpass("MAIN Sandbox webhook secret (whsec_): ").strip()
            if not key.startswith("rk_test_") or not hook.startswith("whsec_"):raise ValueError("test credentials required")
            with tempfile.TemporaryDirectory(dir=root) as d:
                provider=StripeSandbox(key,hook,automatic_tax=True,return_path="/urano/v1/public/",integration_identifier="montara-core-qwvkmhps",portal_configuration=MAIN_SANDBOX_PORTAL)
                Billing(Path(d)/"billing.sqlite",provider,PRICES)
            save(target,dict(key=key,webhook_secret=hook,prices=PRICES,automatic_tax=True,portal_configuration=MAIN_SANDBOX_PORTAL))
            print("Three approved Sandbox prices verified. Webhook delivery still pending.")
    except Exception as exc:
        raise SystemExit("Verification failed: "+type(exc).__name__+". No credentials printed.") from None
    print("Private configuration saved:",target)
if __name__=="__main__":main()
