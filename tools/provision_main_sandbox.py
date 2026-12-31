#!/usr/bin/env python3
"""Run on the operator computer; credentials never printed or placed in source."""
import argparse, getpass, json, os, tempfile
from pathlib import Path
from uuid import uuid4
from urano.modular_product_r2 import BUCKET,CoreR2Storage,build_private_r2_s3_client
from urano.commercial import Billing,StripeSandbox
from hashlib import sha256

ACCOUNT="37db5e5f7ce32628852f0f5abef9fb66"
PRICES={"starter":"price_1UsZXSLoYZzdyr6G7SAJgDzn","plus":"price_1UsZXTLoYZzdyr6G9KB8xWrI","pro":"price_1UsZXTLoYZzdyr6Gw80NoykM"}

def save(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:json.dump(data,f);f.write("\n")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--private-dir",type=Path,required=True)
    p.add_argument("service",choices=("r2","stripe"))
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
            data=b"Montara MAIN restricted S3 transport verification"
            key="qa/credential-"+uuid4().hex
            with tempfile.TemporaryDirectory(dir=root) as d:
                f=Path(d)/"sample";f.write_bytes(data)
                backend=CoreR2Storage(client,ACCOUNT,BUCKET,Path(d)/"journals")
                try:
                    backend.storage.put_file(key,f,Path(d)/"upload.json")
                    backend.storage.verify_remote_file(key,sha256=sha256(data).hexdigest(),size=len(data))
                    backend.storage.download_file(key,Path(d)/"restored",sha256=sha256(data).hexdigest(),size=len(data))
                    if (Path(d)/"restored").read_bytes()!=data:raise ValueError("R2 readback")
                finally:client.delete_object(Bucket=BUCKET,Key=key)
            save(target,dict(account=ACCOUNT,access=access,secret=secret,bucket=BUCKET))
            print("MAIN S3 multipart + verified download: PASS")
        else:
            key=getpass.getpass("MAIN Sandbox restricted key (rk_test_): ").strip()
            hook=getpass.getpass("MAIN Sandbox webhook secret (whsec_): ").strip()
            if not key.startswith("rk_test_") or not hook.startswith("whsec_"):raise ValueError("test credentials required")
            with tempfile.TemporaryDirectory(dir=root) as d:
                provider=StripeSandbox(key,hook,automatic_tax=True,return_path="/urano/v1/public/",integration_identifier="montara-core-qwvkmhps")
                Billing(Path(d)/"billing.sqlite",provider,PRICES)
            save(target,dict(key=key,webhook_secret=hook,prices=PRICES,automatic_tax=True))
            print("Three approved Sandbox prices verified. Webhook delivery still pending.")
    except Exception as exc:
        raise SystemExit("Verification failed: "+type(exc).__name__+". No credentials printed.") from None
    print("Private configuration saved:",target)
if __name__=="__main__":main()
