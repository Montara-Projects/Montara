#!/usr/bin/env python3
"""Reproducible source-only local lab bundle, NOT a release installer."""
import argparse,gzip,json,tarfile
from pathlib import Path
from build_modular_local_bundle import git,verify,add_bytes,add_source

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--jm",type=Path,required=True)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--core-pin",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    jm,core=verify(a.jm),verify(a.core)
    if core!=a.core_pin:raise SystemExit("unexpected Core candidate")
    parts=[("product",a.jm,jm),("core",a.core,core)]
    for name in ("engine","mixer"):
        pin=git(a.jm,"ls-tree",jm,name).split()[2]
        root=a.jm/name
        if verify(root)!=pin:raise SystemExit("submodule pin mismatch: "+name)
        parts.append(("product/"+name,root,pin))
    manifest={"kind":"isolated product lab source; NOT production installer",
              "pins":{name:revision for name,_,revision in parts},
              "core_schema":14,"runtime_certification":"local only",
              "excluded":["runtime data","original media","secrets","live migration"]}
    with a.out.open("xb") as raw,gzip.GzipFile(filename="",fileobj=raw,mtime=0,compresslevel=6) as compressed:
        with tarfile.open(fileobj=compressed,mode="w|",format=tarfile.PAX_FORMAT) as out:
            add_bytes(out,"manifest.json",(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode())
            for prefix,root,rev in parts:add_source(out,root,rev,prefix)
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":main()
