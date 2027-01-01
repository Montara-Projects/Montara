#!/usr/bin/env python3
"""Import a downloaded Google web-client JSON privately; never print secrets."""
import argparse
from pathlib import Path
from urano.modular_main_google import provision,google_provider,CALLBACK

def main():
    app=argparse.ArgumentParser()
    app.add_argument("--private-dir",type=Path,required=True)
    app.add_argument("download",type=Path)
    args=app.parse_args()
    try:
        target=provision(args.private_dir,args.download)
        google_provider(target)
    except Exception as exc:
        print("Google provisioning failed:",type(exc).__name__,"(no credentials printed)")
        return 1
    print("MAIN Google OAuth configuration saved; local validation only.")
    print("Exact callback:",CALLBACK)
    print("Actual Google login still requires deployed HTTPS endpoint.")
    return 0
if __name__=="__main__":raise SystemExit(main())
