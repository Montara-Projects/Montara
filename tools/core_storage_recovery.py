#!/usr/bin/env python3
"""Private MAIN operator commands. Never access an active JM/FER root."""
import argparse, fcntl, os, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from urano.modular_product_r2 import open_product_store

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("action",choices=("pending","resume-source","resume-artifact","backup-metadata"))
    p.add_argument("--locator")
    p.add_argument("--previous-scope-stopped",action="store_true")
    p.add_argument("--service-stopped",action="store_true")
    p.add_argument("--destination",type=Path)
    a=p.parse_args()
    root=a.root.resolve(strict=True)
    if not (root/"core.sqlite").is_file() or not (root/"sources").is_dir() or not (root/"artifacts").is_dir():
        p.error("explicit existing isolated MAIN root required")
    with (root/"product-supervisor.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("supervisor active")
        if a.action=="backup-metadata":
            if not a.service_stopped or not a.destination:p.error("stop API, workers and billing writes; specify a private backup directory")
            dest=a.destination.resolve(strict=True)
            if not dest.is_dir() or dest.stat().st_mode&0o077:p.error("private backup directory required")
            folder=dest/("core-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
            folder.mkdir(mode=0o700)
            for name in ("core.sqlite","stripe-core-sandbox.sqlite3"):
                src=root/name
                if not src.is_file():continue
                target=folder/name
                fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
                with sqlite3.connect(src.as_uri()+"?mode=ro",uri=True) as original,sqlite3.connect(target) as copy:
                    original.backup(copy)
                    if copy.execute("PRAGMA integrity_check").fetchone()!=("ok",):raise SystemExit("backup integrity failure")
            print("Verified metadata snapshots:",folder)
            return
        store=open_product_store(root)
        if a.action=="pending":
            for row in store.pending_remote_objects():print(row["role"],row["locator"],row["size"])
            return
        if not a.locator:p.error("exact pending locator required")
        if a.action=="resume-source":store.recover_pending_source(a.locator)
        else:
            if not a.previous_scope_stopped:p.error("prove previous renderer scope stopped first")
            store.recover_pending_artifact(a.locator)
        print("Verified remote receipt.")

if __name__=="__main__":main()
