#!/usr/bin/env python3
"""Build reproducible LOCAL source acceptance bundle, never a deployable release."""
import argparse
import gzip
import io
import json
import subprocess
import tarfile
from pathlib import Path

CORE_PIN="4049ce0ceadb02c4a710da45e81769b31e17065f"

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()

def verify(root):
    if git(root,"status","--porcelain","--untracked-files=no"):
        raise SystemExit(f"Tracked changes in {root.name}; commit a local candidate first")
    return git(root,"rev-parse","HEAD")

def add_bytes(out,name,data):
    item=tarfile.TarInfo(name);item.mode=0o644;item.size=len(data);item.mtime=0
    out.addfile(item,io.BytesIO(data))

def add_source(out,root,revision,prefix):
    proc=subprocess.Popen(["git","-C",str(root),"archive","--format=tar",revision],stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=proc.stdout,mode="r|") as source:
            for member in source:
                if not (member.isdir() or member.isreg()):
                    raise ValueError("unsupported archive entry: "+member.name)
                item=tarfile.TarInfo(prefix+"/"+member.name.rstrip("/"))
                item.type=member.type;item.size=member.size;item.mode=member.mode
                item.uid=item.gid=item.mtime=0;item.uname=item.gname=""
                out.addfile(item,source.extractfile(member) if member.isreg() else None)
    finally:
        proc.stdout.close()
        if proc.wait():raise RuntimeError("git archive failed")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--jm",type=Path,required=True);ap.add_argument("--core",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    jm,core=verify(args.jm),verify(args.core)
    if core!=CORE_PIN:raise SystemExit("unexpected Core revision")
    manifest=dict(kind="local source acceptance, NOT installable",jm=jm,core=core,
          engine=git(args.jm,"ls-tree",jm,"engine"),mixer=git(args.jm,"ls-tree",jm,"mixer"),
          no_runtime=["Google production","R2","Stripe","renderer","Windows","deployment"])
    with args.out.open("xb") as raw,gzip.GzipFile(filename="",fileobj=raw,mtime=0,compresslevel=6) as compressed:
        with tarfile.open(fileobj=compressed,mode="w|",format=tarfile.PAX_FORMAT) as out:
            add_bytes(out,"manifest.json",(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode())
            add_source(out,args.jm,jm,"product")
            add_source(out,args.core,core,"core")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":main()
