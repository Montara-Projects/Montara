"""Conservative union of R2 objects, local bytes and unfinished allocations.

Only subtract a local copy when its verified receipt and actual SHA256 match
the observed remote object. No remote deletion or project modification.
"""
import hashlib,json,os,stat
from pathlib import Path
from contextlib import contextmanager
from urano.commercial_owner_ledger import byte_count,QuotaError

@contextmanager
def open_regular(root,relative):
    # Root broker must never follow links in worker-controlled directories.
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        parts=Path(relative).parts
        for part in parts[:-1]:
            sub=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=sub
        handle=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(handle,'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise QuotaError('Invalid quota media')
            yield stream
    finally:os.close(fd)

def allocated_bytes(root,remote,catalogue):
    root=Path(root)
    receipts=catalogue['files']
    local=0; mirrored=0; pending=0; counted={}
    for dirname,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if not (Path(dirname)/d).is_symlink()]
        for name in files:
            path=Path(dirname)/name
            try: st=path.lstat()
            except FileNotFoundError: continue
            if not stat.S_ISREG(st.st_mode):continue
            relative=path.relative_to(root).as_posix()
            size=byte_count(st.st_size);local+=size;counted[relative]=size
            receipt=receipts.get(relative)
            if not receipt or receipt['size']!=size or remote.object_sizes.get(receipt['key'])!=size:continue
            # Never credit purely by name, size or an unverified user receipt.
            with open_regular(root,relative) as stream:
                opened=os.fstat(stream.fileno())
                if (opened.st_ino,opened.st_dev,opened.st_mtime_ns,opened.st_size)!=(st.st_ino,st.st_dev,st.st_mtime_ns,size):raise QuotaError('Media changed during quota scan')
                digest=hashlib.file_digest(stream,'sha256').hexdigest()
                after=os.fstat(stream.fileno())
            if (after.st_mtime_ns,after.st_size)!=(st.st_mtime_ns,size):raise QuotaError('Media changed during quota scan')
            if digest==receipt['sha256']:mirrored+=size
    for record in (root/'Uploads').glob('*/upload.json'):
        if record.is_symlink() or record.parent.is_symlink():raise QuotaError('Linked allocation record')
        with open_regular(root,record.relative_to(root)) as stream:
            data=json.loads(stream.read(65537))
        size=byte_count(data['size'])
        name=data.get('name')
        if not isinstance(name,str) or Path(name).name!=name or not name:raise QuotaError('Invalid allocation name')
        if data.get('complete'):
            target=data.get('restored',name)
            if not isinstance(target,str) or Path(target).name!=target or not target:raise QuotaError('Invalid registered name')
            rel=(record.parent/target).relative_to(root).as_posix()
            receipt=receipts.get(rel)
            if rel not in counted and not (receipt and remote.object_sizes.get(receipt['key'])==receipt['size']):
                pending+=size # never credit a missing original
        else:
            part=(record.parent/'source.part').relative_to(root).as_posix()
            staged=(record.parent/name).relative_to(root).as_posix()
            pending+=max(0,size-max(counted.get(part,0),counted.get(staged,0)))
    return dict(quota_bytes=byte_count(remote.total+local-mirrored+pending),local_bytes=local,mirrored_bytes=mirrored,pending_bytes=pending)

def selected_bytes(media, references):
    """Count trusted Owner paths without hydrating cold originals.
    Deduplicate registered aliases; verified R2 receipts are required for cold files.
    """
    catalogue=media._catalogue()['files']
    selected=set();total=0
    for supplied in references:
        raw=Path(supplied)
        relative=raw.relative_to(media._root)
        path=media.referenced_media_path(str(relative))
        rel=path.relative_to(media._root).as_posix()
        if rel in selected:continue
        selected.add(rel)
        if path.is_file() and not path.is_symlink():
            with open_regular(media._root,rel) as stream:
                size=byte_count(os.fstat(stream.fileno()).st_size)
        else:
            receipt=catalogue.get(rel)
            if not receipt:raise QuotaError('Selected media unavailable')
            size=byte_count(receipt['size'])
            media._verify_head(receipt['key'],size,receipt['sha256'])
        total=byte_count(total+size)
    return total
