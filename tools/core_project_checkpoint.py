#!/usr/bin/env python3
"""Offline private MAIN recovery checkpoint; no legacy roots or live overwrites."""
import argparse, fcntl, hashlib, json, os, shutil, sqlite3
from pathlib import Path, PurePosixPath
from uuid import UUID
from urano.modular_product_worker import native_snapshot_digest

def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def safe_rel(value):
    p=PurePosixPath(value)
    if not p.parts or p.is_absolute() or ".." in p.parts or str(p)!=value:raise ValueError("invalid checkpoint path")
    return p

def private_dir(path):
    if path.resolve()!=path or not path.is_dir() or path.stat().st_uid!=os.getuid() or path.stat().st_mode&0o077:
        raise ValueError("absolute private directory required")
    return path

def copy_tree(src,dst):
    if src.is_symlink() or not src.is_dir():raise ValueError("invalid source directory")
    dst.mkdir(mode=0o700)
    for child in sorted(src.iterdir()):
        if child.is_symlink():raise ValueError("checkpoint symlink refused")
        target=dst/child.name
        if child.is_dir():copy_tree(child,target)
        elif child.is_file():
            shutil.copy2(child,target);target.chmod(0o600)
        else:raise ValueError("checkpoint non-file entry refused")

def inventory(root):
    result={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("checkpoint symlink refused")
        if path.is_dir():continue
        if not path.is_file():raise ValueError("checkpoint non-file entry refused")
        rel=str(path.relative_to(root))
        if rel=="checkpoint.json":continue
        result[rel]={"size":path.stat().st_size,"sha256":digest(path)}
    return result

def sqlite_copy(src,dst):
    if src.is_symlink() or not src.is_file():raise ValueError("database missing or invalid")
    fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    with sqlite3.connect(src.as_uri()+"?mode=ro",uri=True) as original,sqlite3.connect(dst) as out:
        original.backup(out)
        if out.execute("PRAGMA integrity_check").fetchone()!=("ok",):raise ValueError("database integrity failure")

def reviews(dbpath):
    with sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True) as db:
        if db.execute("PRAGMA user_version").fetchone()not in ((15,),(16,)):raise ValueError("MAIN product schema 15 or 16 required")
        if db.execute("SELECT 1 FROM jobs WHERE state='running' LIMIT 1").fetchone():raise ValueError("reconcile running attempts before checkpoint")
        rows=db.execute("""SELECT a.id,v.document FROM product_reviews v JOIN jobs j ON j.id=v.job_id
                           JOIN attempts a ON a.job_id=j.id AND a.generation=j.generation
                           WHERE j.state='succeeded' AND a.state='succeeded'""").fetchall()
    return [(str(UUID(attempt)),json.loads(doc)["native_snapshot"]) for attempt,doc in rows if "native_snapshot" in json.loads(doc)]

def create(root,dest,*,stopped):
    if not stopped:raise ValueError("stop all MAIN API, billing and worker writes first")
    root=private_dir(root)
    if not (root/"sources").is_dir() or not (root/"artifacts").is_dir() or not (root/"core.sqlite").is_file():raise ValueError("isolated MAIN root required")
    if dest.exists() or dest.is_symlink() or dest.resolve()!=dest or dest.is_relative_to(root) or root.is_relative_to(dest):
        raise ValueError("fresh separate checkpoint destination required")
    private_dir(dest.parent)
    with (root/"product-supervisor.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        # Never write to an existing checkpoint or include credentials.
        dest.mkdir(mode=0o700)
        sqlite_copy(root/"core.sqlite",dest/"core.sqlite")
        if (root/"stripe-core-sandbox.sqlite3").exists():sqlite_copy(root/"stripe-core-sandbox.sqlite3",dest/"stripe-core-sandbox.sqlite3")
        for name in ("sources","artifacts","r2-journals"):
            if (root/name).exists():copy_tree(root/name,dest/name)
        workers=dest/"workers";workers.mkdir(mode=0o700)
        for attempt,sha in reviews(dest/"core.sqlite"):
            origin=root/"workers"/attempt
            if origin.resolve()!=origin or native_snapshot_digest(origin)!=sha:raise ValueError("approved review integrity failure")
            target=workers/attempt;target.mkdir(mode=0o700)
            copy_tree(origin/"data",target/"data")
            shutil.copy2(origin/"native-review.json",target/"native-review.json");(target/"native-review.json").chmod(0o600)
            if native_snapshot_digest(target)!=sha:raise ValueError("copied review differs")
        info={"version":1,"root":str(root),"files":inventory(dest)}
        manifest=dest/"checkpoint.json"
        with manifest.open("x") as f:json.dump(info,f,sort_keys=True,separators=(",",":"))
        manifest.chmod(0o600)
        return digest(manifest)

def verify(checkpoint,sha):
    checkpoint=private_dir(checkpoint);manifest=checkpoint/"checkpoint.json"
    if manifest.is_symlink() or not manifest.is_file() or digest(manifest)!=sha:raise ValueError("checkpoint manifest digest mismatch")
    data=json.loads(manifest.read_text())
    if data.get("version")!=1 or not isinstance(data.get("root"),str) or not isinstance(data.get("files"),dict):
        raise ValueError("checkpoint schema")
    for name in data["files"]:safe_rel(name)
    if inventory(checkpoint)!=data["files"]:raise ValueError("checkpoint content mismatch")
    for attempt,key in reviews(checkpoint/"core.sqlite"):
        if native_snapshot_digest(checkpoint/"workers"/attempt)!=key:raise ValueError("review digest mismatch")
    return data

def restore(checkpoint,root,sha):
    data=verify(checkpoint,sha)
    if root.exists() or root.is_symlink() or root.resolve()!=root or root.is_relative_to(checkpoint) or checkpoint.is_relative_to(root):
        raise ValueError("restore only to fresh separate root")
    private_dir(root.parent)
    if str(root)!=data["root"]:
        for attempt,_ in reviews(checkpoint/"core.sqlite"):
            manifest=json.loads((checkpoint/"workers"/attempt/"native-review.json").read_text())
            if not manifest.get("data_origin"):raise ValueError("legacy review requires original absolute root")
    root.mkdir(mode=0o700)
    for child in checkpoint.iterdir():
        if child.name=="checkpoint.json":continue
        dst=root/child.name
        if child.is_dir():copy_tree(child,dst)
        else:shutil.copy2(child,dst);dst.chmod(0o600)
    if inventory(root)!=data["files"]:raise ValueError("restored content mismatch")
    return root

def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=("create","verify","restore"))
    p.add_argument("--root",type=Path);p.add_argument("--checkpoint",required=True,type=Path);p.add_argument("--sha256");p.add_argument("--service-stopped",action="store_true")
    a=p.parse_args()
    if a.action=="create":
        if a.root is None:p.error("--root required")
        print("Checkpoint manifest SHA-256:",create(a.root,a.checkpoint,stopped=a.service_stopped))
    elif a.action=="verify":verify(a.checkpoint,a.sha256);print("Verified checkpoint")
    else:
        if a.root is None:p.error("--root required")
        restore(a.checkpoint,a.root,a.sha256);print("Verified restored root")
if __name__=="__main__":main()
