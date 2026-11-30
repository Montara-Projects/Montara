"""Private R2 S3 object transport; never import into public browser assets.

Not wired to MAIN/Worker. Inject an authorized server-side S3 client; its secret
keys are obtained exclusively by the service configuration and are never
returned to the user. Bucket credentials must be scoped to the pilot bucket.
The object authorization happens in r2_owner_bridge before calling this class.
"""
from __future__ import annotations

import io
import os
import json
import hashlib
import tempfile
import fcntl
from pathlib import Path
from contextlib import contextmanager
import re
from typing import Any

class R2StorageConfigurationError(ValueError):
    pass


class PrivateR2S3Storage:
    """Implements the synthetic bridge protocol against the private S3 API.

    Byte fixtures remain bounded; file transport uses resumable multipart.
    """
    def __init__(self, client: Any, bucket: str):
        if not isinstance(bucket, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]', bucket):
            raise R2StorageConfigurationError('invalid private bucket')
        self._client = client
        self._bucket = bucket

    @staticmethod
    def _key(key: str) -> str:
        if not isinstance(key, str) or not re.fullmatch(r'pilot/(?:fergardel|amehc|t4t)/[0-9a-f]{32}', key):
            raise R2StorageConfigurationError('invalid private object key')
        return key

    def put(self, key: str, content: bytes) -> None:
        self._key(key)
        if not isinstance(content, bytes) or not 0 < len(content) <= 1024 * 1024:
            raise R2StorageConfigurationError('only bounded synthetic fixture supported')
        self._client.put_object(Bucket=self._bucket, Key=key, Body=content,
                                ContentType='application/octet-stream',
                                Metadata={'sha256': __import__('hashlib').sha256(content).hexdigest()})

    def get(self, key: str) -> bytes | None:
        self._key(key)
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
        except Exception as exc:
            # Do not hide transport/authentication errors as missing objects.
            response_code = getattr(exc, 'response', {}).get('Error', {}).get('Code')
            if response_code in ('NoSuchKey', '404'):
                return None
            raise
        body = response['Body']
        # A bounded fixture must never read unbounded server-selected content.
        length = response.get('ContentLength')
        if length is not None and (type(length) is not int or length > 1024*1024):
            raise R2StorageConfigurationError('private object too large for synthetic readback')
        result = body.read(1024*1024+1)
        if len(result) > 1024*1024:
            raise R2StorageConfigurationError('private object too large for synthetic readback')
        return result

    def delete(self, key: str) -> None:
        self._key(key)
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def put_file(self, key, source, journal, *, part_bytes=16*1024**2):
        """Bounded S3 multipart; durable private journal permits retry after disconnect.

        Caller must authorize owner/project before selecting the opaque key.
        Never deletes or modifies the source. No VM-storage fallback.
        """
        self._key(key)
        source, journal = Path(source), Path(journal)
        if source.is_symlink() or not source.is_file():
            raise R2StorageConfigurationError('regular source file required')
        if not 5*1024**2 <= part_bytes <= 128*1024**2:
            raise R2StorageConfigurationError('invalid multipart size')
        journal.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if journal.is_symlink():
            raise R2StorageConfigurationError('invalid journal')
        def save(value):
            fd, name = tempfile.mkstemp(dir=journal.parent, prefix='.r2-journal-')
            try:
                with os.fdopen(fd, 'w') as out:
                    json.dump(value, out); out.flush(); os.fsync(out.fileno())
                os.replace(name, journal)
            finally:
                if os.path.exists(name): os.unlink(name)
        with source.open('rb') as stream, (journal.parent/(journal.name+'.lock')).open('a') as lock:
            os.chmod(lock.name, 0o600); fcntl.flock(lock, fcntl.LOCK_EX)
            before = os.fstat(stream.fileno())
            if not 0 < before.st_size <= 128*1024**3 or (before.st_size+part_bytes-1)//part_bytes > 10000:
                raise R2StorageConfigurationError('unsupported object size')
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024**2), b''): digest.update(chunk)
            sha = digest.hexdigest(); stream.seek(0)
            identity = dict(key=key, size=before.st_size, sha256=sha, part_bytes=part_bytes)
            if journal.exists():
                state=json.loads(journal.read_text())
                if any(state.get(k)!=v for k,v in identity.items()):
                    raise R2StorageConfigurationError('resume source changed')
            else:
                upload=self._client.create_multipart_upload(Bucket=self._bucket, Key=key,
                    ContentType='application/octet-stream', Metadata={'sha256':sha})
                state=dict(identity, upload_id=upload['UploadId'], parts=[]);save(state)
            if state.get('aborted'):
                raise R2StorageConfigurationError('multipart was explicitly cancelled')
            if state.get('complete'):
                self._verify_head(key, before.st_size, sha)
                return identity
            # The persisted parts must also exist remotely with their exact ETags.
            remote={}; marker=0
            while True:
                try:
                    r=self._client.list_parts(Bucket=self._bucket,Key=key,UploadId=state['upload_id'],PartNumberMarker=marker)
                except Exception as exc:
                    if getattr(exc, 'response', {}).get('Error', {}).get('Code') != 'NoSuchUpload':
                        raise
                    # Complete may have succeeded before a network disconnect.
                    # Reconcile only the exact size/hash recorded before upload.
                    self._verify_head(key,before.st_size,sha)
                    state['complete']=True;save(state)
                    return identity
                remote.update({p['PartNumber']:p['ETag'] for p in r.get('Parts',[])})
                if not r.get('IsTruncated'): break
                marker=r['NextPartNumberMarker']
            for number,chunk in enumerate(iter(lambda: stream.read(part_bytes),b''),1):
                known=next((p for p in state['parts'] if p['PartNumber']==number),None)
                part_sha=hashlib.sha256(chunk).hexdigest()
                if known and known.get('sha256')==part_sha and remote.get(number)==known['ETag']:
                    continue
                result=self._client.upload_part(Bucket=self._bucket,Key=key,UploadId=state['upload_id'],
                    PartNumber=number,Body=chunk)
                state['parts']=[p for p in state['parts'] if p['PartNumber']!=number]
                state['parts'].append(dict(PartNumber=number,ETag=result['ETag'],sha256=part_sha));save(state)
            after=os.fstat(stream.fileno())
            if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):
                raise R2StorageConfigurationError('source changed during transfer')
            self._client.complete_multipart_upload(Bucket=self._bucket,Key=key,UploadId=state['upload_id'],
                MultipartUpload={'Parts':[{k:p[k] for k in ('PartNumber','ETag')}
                    for p in sorted(state['parts'],key=lambda p:p['PartNumber'])]})
            self._verify_head(key,before.st_size,sha)
            state['complete']=True;save(state)
            return identity

    def abort_upload(self,key,journal):
        """Explicit cancellation of this incomplete upload only; no object purge."""
        self._key(key); journal=Path(journal)
        if journal.is_symlink(): raise R2StorageConfigurationError('invalid journal')
        lock=journal.parent/(journal.name+'.lock')
        with lock.open('a') as handle:
            os.chmod(lock,0o600);fcntl.flock(handle,fcntl.LOCK_EX)
            state=json.loads(journal.read_text())
            if state.get('key')!=key or state.get('complete'):
                raise R2StorageConfigurationError('cannot cancel a different or completed object')
            if state.get('aborted'): return
            self._client.abort_multipart_upload(Bucket=self._bucket,Key=key,UploadId=state['upload_id'])
            state['aborted']=True
            fd,name=tempfile.mkstemp(dir=journal.parent,prefix='.r2-journal-')
            try:
                with os.fdopen(fd,'w') as out:
                    json.dump(state,out);out.flush();os.fsync(out.fileno())
                os.replace(name,journal)
            finally:
                if os.path.exists(name):os.unlink(name)

    def _verify_head(self,key,size,sha):
        head=self._client.head_object(Bucket=self._bucket,Key=key)
        if head['ContentLength']!=size or head.get('Metadata',{}).get('sha256')!=sha:
            raise R2StorageConfigurationError('remote object metadata mismatch')

    def download_file(self,key,destination,*,sha256,size):
        self._key(key); destination=Path(destination)
        if destination.exists() or destination.is_symlink():
            raise R2StorageConfigurationError('destination already exists')
        self._verify_head(key,size,sha256)
        response=self._client.get_object(Bucket=self._bucket,Key=key)
        fd,name=tempfile.mkstemp(dir=destination.parent,prefix='.r2-download-')
        try:
            digest=hashlib.sha256(); received=0
            with os.fdopen(fd,'wb') as out:
                while True:
                    chunk=response['Body'].read(1024**2)
                    if not chunk: break
                    received+=len(chunk)
                    if received>size: raise R2StorageConfigurationError('object exceeds expected size')
                    digest.update(chunk);out.write(chunk)
                out.flush();os.fsync(out.fileno())
            if received!=size or digest.hexdigest()!=sha256:
                raise R2StorageConfigurationError('download integrity mismatch')
            os.link(name,destination) # atomic no-overwrite publication
        finally:
            response['Body'].close()
            os.unlink(name)

    @contextmanager
    def processing_file(self,key,*,sha256,size,scratch):
        """Only this operation's private scratch is removed, including on errors.

        Scope must cover the entire job, not merely HTTP request dispatch.
        Originals and persistent project metadata are never cleanup targets.
        """
        with tempfile.TemporaryDirectory(dir=scratch,prefix='montara-r2-job-') as root:
            target=Path(root)/'media'
            self.download_file(key,target,sha256=sha256,size=size)
            yield target


def build_private_r2_s3_client(*, account_id: str, access_key_id: str, secret_access_key: str, jurisdiction: str = "default"):
    """Server-only factory. Requires optional boto3 dependency in deploy image.

    Credentials must come from Worker secret bindings/secret manager, never
    query strings, request bodies, URLs, HTML, logs or repository files.
    """
    if not isinstance(account_id, str) or not re.fullmatch(r'[a-f0-9]{32}', account_id):
        raise R2StorageConfigurationError('invalid Cloudflare account')
    if jurisdiction not in ('default', 'eu'):
        raise R2StorageConfigurationError('unsupported bucket jurisdiction')
    if not access_key_id or not secret_access_key:
        raise R2StorageConfigurationError('missing service-only credentials')
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise R2StorageConfigurationError('server boto3 dependency unavailable') from exc
    domain = 'r2.cloudflarestorage.com' if jurisdiction == 'default' else 'eu.r2.cloudflarestorage.com'
    return boto3.client('s3', endpoint_url=f'https://{account_id}.{domain}',
        aws_access_key_id=access_key_id, aws_secret_access_key=secret_access_key,
        region_name='auto', config=Config(signature_version='s3v4',
                                           retries={'mode':'standard','max_attempts':3}))
