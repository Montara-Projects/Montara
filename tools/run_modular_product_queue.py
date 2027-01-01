#!/usr/bin/env python3
"""One local product worker supervisor, explicit isolated root only."""
import argparse
import os
import sys
import fcntl
import signal
import time
from pathlib import Path
from urano.modular_product_r2 import open_product_store
from urano.modular_product_billing import billing_from_env,claim_verified
from urano.modular_product_worker import commercial_policy,storage_policy,render_claim

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--once",action="store_true")
    args=p.parse_args()
    root=args.root.resolve(strict=True)
    if not (root/"core.sqlite").is_file() or not (root/"sources").is_dir() or not (root/"artifacts").is_dir():
        raise SystemExit("explicit existing isolated product root required")
    with (root/"product-supervisor.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("product supervisor already active")
        store=open_product_store(root)
        billing=billing_from_env(root)
        if store.running_attempt() is not None:
            raise SystemExit("unreconciled attempt: prove old worker scope stopped before recovery")
        stopping=False
        def stop(*_):
            nonlocal stopping
            stopping=True
        signal.signal(signal.SIGTERM,stop)
        signal.signal(signal.SIGINT,stop)
        while not stopping:
            claim=claim_verified(store,billing)
            if claim:
                try:
                    job=render_claim(store,claim,root/"workers")
                    print(job.id,job.state,flush=True)
                except Exception as exc:
                    print(claim.attempt.job_id,type(exc).__name__,flush=True)
                    if store.running_attempt() is not None:
                        raise SystemExit("worker state unresolved; refusing new claim")
            if claim and os.environ.get("MONTARA_AUTO_CLEANUP")=="1":
                from urano.worker_dispatch import independent_enabled
                if independent_enabled(claim):
                    sys.path.insert(0, "/opt/montara-main/runtime/production/scripts")
                    from worker_finalize_storage import finalize_storage
                    try:
                        finalize_storage(claim.attempt.id)
                    except Exception as exc:
                        print("Storage retained", claim.attempt.id,
                              type(exc).__name__, flush=True)
                        raise SystemExit("Cleanup unresolved")
            if args.once:break
            if not claim:time.sleep(.5)
if __name__=="__main__":main()
