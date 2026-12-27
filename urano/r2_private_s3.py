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
import uuid
import threading
import shutil
import errno
import stat
from pathlib import Path
from contextlib import contextmanager, ExitStack
import re
from typing import Any
from functools import lru_cache

class R2StorageConfigurationError(ValueError):
    pass


def _metadata_stamp(path):
    st=path.stat()
    return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns


@lru_cache(maxsize=128)
def _cached_metadata_references(path, prefix, stamp):
    # Cache only compact reference lists, never waveform arrays or media.
    # A replace, content edit, permission/owner change or another workspace
    # produces a different key. Every path is still validated by hydration.
    values=[json.loads(path.read_text())];found=set()
    while values:
        item=values.pop()
        if isinstance(item,str):
            if item.startswith(prefix):found.add(item)
        elif isinstance(item,dict):
            values.extend(item.keys());values.extend(v for v in item.values()if isinstance(v,(str,dict,list)))
        elif isinstance(item,list):
            values.extend(v for v in item if isinstance(v,(str,dict,list)))
    if _metadata_stamp(path)!=stamp:
        raise R2StorageConfigurationError('project metadata changed during recovery; retry')
    # At most ~8 MiB retained across all Owners in this existing broker.
    if sum(len(value.encode()) for value in found)>65536:return None
    return tuple(found)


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
        if not isinstance(key, str) or not re.fullmatch(r'(?:pilot/(?:fergardel|amehc|t4t)/[0-9a-f]{32}|workspaces/[0-9a-f]{32}/[0-9a-f]{64})', key):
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

    def bind_workspace(self, root, workspace_id, *, validate_catalogue=True):
        """Namespace comes ONLY from broker-verified Owner workspace registry.

        This reuses the existing Owner UUID; no email map or second identity DB.
        Call before constructing the app or its path-existence guards.
        """
        parsed=uuid.UUID(workspace_id)
        if str(parsed)!=workspace_id: raise R2StorageConfigurationError('noncanonical workspace')
        root=Path(root)
        if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o077:
            raise R2StorageConfigurationError('private Owner root required')
        self._root=root.resolve(strict=True);self._workspace=parsed.hex
        self._workspace_mutex=threading.RLock();self._workspace_depth=0
        if validate_catalogue:self._catalogue() # admission rejects a foreign catalogue
        return self

    # Engine persists normalized video/reel_framing sources under Owner Cache.
    # These remain fenced by the same workspace, symlink and media-type guards.
    _MEDIA_ROOTS=frozenset(('AudioProjects','library','Cache','Projects','Exports','Uploads','Sessions','Mastering','Music','Mixer','WizardUploads','Branding','PushPacks'))
    _MEDIA_SUFFIXES=frozenset(('.mp4','.mov','.insv','.mkv','.webm','.wav','.mp3','.flac','.ogg','.opus','.wv','.m4a','.aif','.aiff','.png','.jpg','.jpeg'))

    def archivable_workspace_file(self, path):
        """Only the exact Owner-local Photo Reel manifest and media extensions."""
        path=Path(path)
        if path.suffix.lower() in self._MEDIA_SUFFIXES:
            return True
        parts=path.relative_to(self._root).parts
        # WebP is admitted only as an uploaded still or legacy Photo Reel input.
        if path.suffix.lower()=='.webp' and (
            (len(parts)==2 and parts[0]=='WizardUploads') or
            (len(parts)==3 and parts[0]=='Uploads' and re.fullmatch(r'[a-f0-9]{32}',parts[1]))):
            return not path.exists() or path.stat().st_size<=10*1024**2
        if len(parts)<3 or parts[0]!='PushPacks' or not re.fullmatch(r'[a-f0-9]{32}',parts[1]):
            return False
        if len(parts)==3 and parts[2]=='pack.json':
            return not path.exists() or path.stat().st_size<=1024**2
        return len(parts)==4 and parts[2]=='inputs' and path.suffix.lower() in ('.webp','.aac')

    def _media_path(self, relative):
        path=Path(relative)
        if path.is_absolute() or not path.parts or any(p in ('.','..') for p in path.parts) or path.parts[0] not in self._MEDIA_ROOTS:
            raise R2StorageConfigurationError('media outside Owner workspace')
        # Keep every ancestor lstat, including on repeated calls. Building a
        # Path object for every shared ancestor dominated catalogue checks;
        # strings avoid that allocation without caching filesystem proofs.
        current=os.fspath(self._root)
        for part in path.parts:
            current=os.path.join(current,part)
            try:
                linked=stat.S_ISLNK(os.lstat(current).st_mode)
            except OSError as exc:
                if exc.errno not in (errno.ENOENT,errno.ENOTDIR,errno.EBADF,errno.ELOOP):raise
                linked=False
            if linked:raise R2StorageConfigurationError('linked media path')
        return Path(current)


    def referenced_media_path(self, relative):
        referenced=self._root/relative
        relative=Path(relative)
        # Mixer and Full Session link tracks to registered uploads instead
        # of duplicating originals. Resolve only that exact internal
        # alias, never arbitrary symlinks supplied by a browser.
        if (len(relative.parts)==4 and relative.parts[0] in ('Mixer','Sessions') and
                re.fullmatch('[a-f0-9]{12}',relative.parts[1]) and
                relative.parts[2]=='tracks' and referenced.is_symlink()):
            self._media_path(str(relative.parent))
            session_alias=relative.parts[0]=='Sessions'
            if session_alias:
                manifest=referenced.parents[1]/'session.json'
                if manifest.is_symlink()or not manifest.is_file()or manifest.stat().st_size>8*1024**2:
                    raise R2StorageConfigurationError('unsafe Session source manifest')
                state=json.loads(manifest.read_text())
                if (state.get('id')!=relative.parts[1] or not isinstance(state.get('tracks'),list) or
                        not any(isinstance(t,dict)and t.get('path')==str(referenced)and
                                t.get('file') in (referenced.name,referenced.stem+'.wav')
                                for t in state['tracks'])):
                    raise R2StorageConfigurationError('unregistered Session source')
                # Session inspection names the extracted mixer track <stem>.wav
                # even when its exact registered source remains compact .ogg
                # (or MP3/FLAC). The source path, completed upload and Owner
                # checks below remain authoritative; this is not a free alias.
            target=referenced.resolve(strict=False)
            try:target_relative=target.relative_to(self._root)
            except ValueError:raise R2StorageConfigurationError('foreign Mixer source')
            # Full Session's Mixer reads a bounded, server-generated preview,
            # not an Uploads original. Accept only the exact current preview
            # attested by that same Owner's Session manifest, never a free link.
            parts=target_relative.parts
            if (not session_alias and len(parts)==6 and parts[0]=='Sessions' and
                    re.fullmatch('[a-f0-9]{12}',parts[1]) and parts[2]=='preview' and
                    re.fullmatch('[1-9][0-9]*',parts[3]) and parts[4]=='tracks' and
                    target.name==referenced.name and target.suffix.lower() in
                    ('.wav','.mp3','.flac','.ogg','.opus','.wv','.m4a','.aif','.aiff')):
                self._media_path(str(target_relative))
                manifest=self._media_path(str(Path(*parts[:2])/'session.json'))
                if not manifest.is_file() or not 0<manifest.stat().st_size<=8*1024**2:
                    raise R2StorageConfigurationError('unsafe Session preview manifest')
                state=json.loads(manifest.read_text())
                if (state.get('id')!=parts[1] or type(state.get('preview_song')) is not int or
                        str(state['preview_song'])!=parts[3] or
                        not isinstance(state.get('preview_tracks'),list) or
                        str(target) not in state['preview_tracks']):
                    raise R2StorageConfigurationError('unregistered Session preview')
                return target
            if (len(target_relative.parts)!=3 or target_relative.parts[0]!='Uploads' or
                    not re.fullmatch('[a-f0-9]{32}',target_relative.parts[1]) or
                    (not session_alias and target.name!=referenced.name)):
                raise R2StorageConfigurationError('unregistered Mixer source')
            self._media_path(str(target_relative))
            record=target.parent/'upload.json'
            if record.is_symlink() or record.stat().st_size>256*1024:raise R2StorageConfigurationError('unsafe upload record')
            upload=json.loads(record.read_text())
            if upload.get('complete') is not True or upload.get('restored',upload.get('name'))!=target.name:
                raise R2StorageConfigurationError('incomplete Mixer source')
            referenced=target
        return self._media_path(str(referenced.relative_to(self._root)))

    def read_operation_paths(self, target):
        """Expand an exact Owner read at the credential-holding broker.

        The isolated runtime need not hold an R2 client. The existing Owner
        IPC proves identity/generation before these metadata selections run.
        No unregistered source, arbitrary endpoint or new control operation.
        """
        from urllib.parse import unquote
        path,sep,query=target.partition('?')
        if path in ('/api/v1/edit/shot','/api/v1/edit/shot/frame'):
            valid=(re.fullmatch(r'index=[0-9]{1,4}',query) if path.endswith('/shot') else
                   re.fullmatch(r'index=[0-9]{1,4}&choice=[0-9]{1,4}&revision=[a-f0-9]{20}',query))
            if not valid or (path.endswith('/frame') and int(query.split('&')[1].split('=')[1])>4095):
                raise R2StorageConfigurationError('invalid shot read query')
            config=self._root/'config.json'
            if config.is_symlink() or not config.is_file() or config.stat().st_size>1024*1024:
                raise R2StorageConfigurationError('invalid active project configuration')
            selected=Path(json.loads(config.read_text()).get('last_project_path') or '')
            if not selected.is_absolute() or not selected.is_relative_to(self._root):
                raise R2StorageConfigurationError('invalid active project')
            relative=selected.relative_to(self._root)
            if len(relative.parts)!=2 or relative.parts[0]!='Projects' or relative.suffix!='.zuckervid':
                raise R2StorageConfigurationError('invalid active video project')
            # hydrate_workspace follows the registered references and verifies
            # mandatory primary sources from project.json, even for this file-
            # scoped selection. No unrelated previews/exports/cache metadata.
            paths=[self._media_path(str(relative/name)) for name in (
                'project.json','artifacts/edit_plan.json','artifacts/coverage.json')]
            if not paths[0].is_file() or not paths[1].is_file():
                raise R2StorageConfigurationError('active edit metadata unavailable')
            return paths
        thumbnail=re.fullmatch(r'/api/v1/wizard/review/thumbnail/(assets-v2|[a-f0-9]{16,128})/([A-Za-z0-9_.-]{1,180}\.jpg)',path)
        if thumbnail:
            if query and not re.fullmatch(r'v=[A-Za-z0-9_.-]{0,80}',query):
                raise R2StorageConfigurationError('invalid review thumbnail query')
            config=self._root/'config.json'
            if config.is_symlink() or not config.is_file() or config.stat().st_size>1024*1024:
                raise R2StorageConfigurationError('invalid active project configuration')
            selected=Path(json.loads(config.read_text()).get('last_project_path') or '')
            if not selected.is_absolute() or not selected.is_relative_to(self._root):
                raise R2StorageConfigurationError('invalid active project')
            relative=selected.relative_to(self._root)
            if len(relative.parts)!=2 or relative.parts[0]!='Projects' or relative.suffix!='.zuckervid':
                raise R2StorageConfigurationError('invalid active video project')
            project=self._media_path(str(relative))
            if not (project/'project.json').is_file() or (project/'project.json').is_symlink():
                raise R2StorageConfigurationError('active project metadata unavailable')
            # The Engine serves this exact cache path; do not hydrate an
            # entire concert and scan all historical edits for each JPEG.
            return [self._media_path(str(relative/'cache'/'shot_review'/thumbnail[1]/thumbnail[2]))]
        track=re.fullmatch(r'/montara/mix/([a-f0-9]{12})/track/([^/]+)',path)
        if track:
            name=unquote(track[2],encoding='utf-8',errors='strict')
            if (not 1<=len(name)<=180 or name.startswith('.') or
                    any(c in name for c in ('/','\\','\x00','\r','\n')) or
                    query not in ('','format=wav')):
                raise R2StorageConfigurationError('invalid Mixer read')
            relative='Mixer/'+track[1]
            paths=[self.referenced_media_path(relative+'/tracks/'+name)]
            if query!='format=wav':
                work=self._media_path(relative);root=work
                record=self._media_path(relative+'/preview-cache.json')
                if record.exists():
                    if record.stat().st_size>128:raise R2StorageConfigurationError('invalid preview cache record')
                    item=json.loads(record.read_text())
                    if set(item)!={'key'} or not re.fullmatch('[a-f0-9]{64}',str(item['key'])):
                        raise R2StorageConfigurationError('invalid preview cache key')
                    root=self._media_path('Mixer/preview-cache/'+item['key'])
                light=root/'preview-light'/(Path(name).stem+'.webm')
                paths.append(self._media_path(str(light.relative_to(self._root))))
            return paths
        session=re.fullmatch(r'/montara/session/([a-f0-9]{12})/(waveform|result/([1-9][0-9]{0,3}))',path)
        if session and not sep:
            relative='Sessions/'+session[1];work=self._media_path(relative)
            if session[2]=='waveform':
                cached=self._media_path(relative+'/waveform.json')
                return [cached] if cached.is_file() else [work]
            manifest=self._media_path(relative+'/session.json')
            if not 0<manifest.stat().st_size<=8*1024**2:
                raise R2StorageConfigurationError('invalid Session result manifest')
            state=json.loads(manifest.read_text())
            if state.get('id')!=session[1]:raise R2StorageConfigurationError('Session identity mismatch')
            result=next((v for v in state.get('results',[]) if v.get('id')==int(session[3])),None)
            if not result:return []
            source=Path(result['path'])
            if not source.is_absolute() or not source.is_relative_to(work) or '..'in source.parts:
                raise R2StorageConfigurationError('invalid Session result source')
            return [self._media_path(str(source.relative_to(self._root)))]
        audition=re.fullmatch(r'/montara/session/([a-f0-9]{12})/mix-preview(?:/result/([1-9][0-9]{0,3}))?',path)
        if audition:
            from mixer_adapter.session import render_signature,audition_folder,used_tracks
            preparing=False
            if audition[2]:
                if sep:raise R2StorageConfigurationError('invalid saved mix query')
                song_id=int(audition[2])
            else:
                selected=re.fullmatch(r'(prepare=1&)?song=([1-9][0-9]{0,3})',query)
                if not sep or not selected:raise R2StorageConfigurationError('invalid saved mix query')
                preparing=bool(selected[1])
                song_id=int(selected[2])
            relative='Sessions/'+audition[1];work=self._media_path(relative)
            manifest=self._media_path(relative+'/session.json')
            if not 0<manifest.stat().st_size<=8*1024**2:
                raise R2StorageConfigurationError('invalid Session manifest')
            state=json.loads(manifest.read_text())
            if state.get('id')!=audition[1]:raise R2StorageConfigurationError('Session identity mismatch')
            song=next((item for item in state.get('songs',[]) if item.get('id')==song_id),None)
            if song is None or not 1<=song_id<=30:return []
            settings=state.get('settings')or{}
            mine=(settings.get('per_song')or{}).get(str(song_id))
            if mine is None:return []
            def sources():
                if not preparing:return []
                # Derived ONLY from the verified Owner's session manifest.
                paths=[]
                for track in used_tracks(state):
                    source=Path(track['path'])
                    if not source.is_absolute() or not source.is_relative_to(self._root) or '..'in source.parts:
                        raise R2StorageConfigurationError('foreign Session source')
                    paths.append(self.referenced_media_path(str(source.relative_to(self._root))))
                reference=mine.get('reference') or settings.get('reference')
                if reference:
                    source=Path(reference)
                    if not source.is_absolute() or not source.is_relative_to(self._root) or '..'in source.parts:
                        raise R2StorageConfigurationError('foreign Session reference')
                    paths.append(self.referenced_media_path(str(source.relative_to(self._root))))
                return list(dict.fromkeys(paths))
            def result_or_sources(source):
                if source.is_file() or not preparing:return [source]
                relative=str(source.relative_to(self._root))
                if relative in self._catalogue()['files']:return [source]
                return sources()
            signature=render_signature(state,song)
            final=next((item for item in state.get('results',[]) if item.get('id')==song_id
                        and item.get('signature')==signature and item.get('start')==song['start']
                        and item.get('end')==song['end']),None)
            if final:
                source=Path(final['path'])
                if not source.is_absolute() or not source.is_relative_to(work) or '..'in source.parts or source.suffix.lower()!='.mp3':
                    raise R2StorageConfigurationError('invalid saved mix result')
                return result_or_sources(self._media_path(str(source.relative_to(self._root))))
            folder=audition_folder(work,song_id,signature)
            record=self._media_path(str((folder/'status.json').relative_to(self._root)))
            if not record.is_file():return sources()
            if not 0<record.stat().st_size<=256*1024:
                raise R2StorageConfigurationError('invalid saved mix status')
            status=json.loads(record.read_text())
            source=self._media_path(str((folder/'preview-mix.mp3').relative_to(self._root)))
            if (status.get('signature')==signature and status.get('status')=='ready'
                    and status.get('path')==str(source)):return result_or_sources(source)
            return sources()
        if target in ('/montara/logo','/montara/branding'):return [self._media_path('Branding')]
        raise R2StorageConfigurationError('unsupported private read selection')

    def _object_key(self,relative,sha):
        return 'workspaces/'+self._workspace+'/'+hashlib.sha256((relative+'\0'+sha).encode()).hexdigest()

    def _catalogue(self):
        path=self._root/'.r2-media.json'
        if path.is_symlink():raise R2StorageConfigurationError('linked catalogue')
        if not path.exists():return dict(workspace=self._workspace,files={})
        if path.stat().st_size>16*1024**2:raise R2StorageConfigurationError('catalogue exceeds limit')
        data=json.loads(path.read_text())
        if data.get('workspace')!=self._workspace or not isinstance(data.get('files'),dict):
            raise R2StorageConfigurationError('catalogue Owner mismatch')
        for relative,receipt in data['files'].items():
            self._media_path(relative)
            if 'mtime_ns' in receipt and (type(receipt['mtime_ns']) is not int or not 0<=receipt['mtime_ns']<2**63):
                raise R2StorageConfigurationError('invalid media timestamp')
            if not re.fullmatch('[a-f0-9]{64}',str(receipt.get('sha256'))) or type(receipt.get('size')) is not int or receipt['size']<=0 or receipt.get('key')!=self._object_key(relative,receipt['sha256']):
                raise R2StorageConfigurationError('invalid Owner object reference')
        retired=data.get('retired_projects',{})
        if not isinstance(retired,dict)or len(retired)>10000:
            raise R2StorageConfigurationError('invalid retired project catalogue')
        for project,records in retired.items():
            self._retirable_project(project)
            if not isinstance(records,dict):raise R2StorageConfigurationError('invalid retired receipts')
            for object_key,receipt in records.items():
                relative=receipt.get('relative','') if isinstance(receipt,dict)else ''
                if not isinstance(relative,str)or not relative.startswith(project+'/'):raise R2StorageConfigurationError('foreign retired receipt')
                self._media_path(relative)
                if (not isinstance(receipt,dict) or type(receipt.get('size'))is not int or receipt['size']<=0 or
                        not re.fullmatch('[a-f0-9]{64}',str(receipt.get('sha256'))) or
                        receipt.get('key')!=self._object_key(relative,receipt['sha256'])or object_key!=receipt['key']):
                    raise R2StorageConfigurationError('invalid retired object reference')
        return data

    def _retirable_project(self,relative):
        path=Path(relative)
        if not (len(path.parts)==2 and (
                path.parts[0]=='Projects'and path.suffix=='.zuckervid' or
                path.parts[0]=='AudioProjects'and re.fullmatch(r'[a-f0-9]{32}\.json',path.name))):
            raise R2StorageConfigurationError('invalid retired project')
        return self._media_path(relative)

    def retire_project(self,relative):
        """Retire receipts only after the existing handler removed its record.

        Keep every remote object and receipt for originals/exports/recovery.
        These objects must no longer be replayed as an active project. Uses
        the same Owner catalogue/lock; no object purge or second database.
        """
        with self.workspace_lock():
            path=self._retirable_project(relative)
            if path.exists():raise R2StorageConfigurationError('project still exists; retirement refused')
            data=self._catalogue();retired=data.setdefault('retired_projects',{}).setdefault(relative,{})
            for key in list(data['files']):
                if key.startswith(relative+'/'):
                    receipt=data['files'].pop(key);retired[receipt['key']]=dict(receipt,relative=key)
            self._save_catalogue(data)
            return dict(retired=relative,protected_objects=len(retired))

    def _save_catalogue(self,data):
        fd,name=tempfile.mkstemp(dir=self._root,prefix='.r2-catalogue-')
        try:
            with os.fdopen(fd,'w')as out:
                json.dump(data,out);out.flush();os.fsync(out.fileno())
            os.replace(name,self._root/'.r2-media.json')
        finally:
            if os.path.exists(name):os.unlink(name)

    @contextmanager
    def workspace_lock(self):
        with self._workspace_mutex:
            if self._workspace_depth:
                yield
                return
            path=self._root/'.r2-media.lock'
            if path.is_symlink():raise R2StorageConfigurationError('linked workspace lock')
            with path.open('a')as lock:
                os.chmod(path,0o600);fcntl.flock(lock,fcntl.LOCK_EX)
                self._workspace_depth+=1
                try:yield
                finally:self._workspace_depth-=1

    def archive_workspace_media(self, path):
        """Publish one completed upload into the existing workspace catalogue."""
        with self.workspace_lock():
            path=Path(path);relative=str(path.relative_to(self._root));self._media_path(relative)
            original=path.stat()
            sha=hashlib.sha256()
            with path.open('rb')as src:
                for chunk in iter(lambda:src.read(1024**2),b''):sha.update(chunk)
            key=self._object_key(relative,sha.hexdigest())
            data=self._catalogue();existing=data['files'].get(relative)
            if existing and existing['key']==key and existing['size']==path.stat().st_size:
                self._verify_head(key,existing['size'],existing['sha256'])
                existing['mtime_ns']=original.st_mtime_ns
                self._save_catalogue(data)
                return existing
            receipt=self.put_file(key,path,self._root/'.r2-journals'/key.rsplit('/',1)[1])
            after=path.stat()
            if receipt['sha256']!=sha.hexdigest() or (original.st_ino,original.st_size,original.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
                raise R2StorageConfigurationError('media changed while archiving; retry')
            receipt['mtime_ns']=original.st_mtime_ns
            self.verify_remote_file(key,sha256=receipt['sha256'],size=receipt['size'])
            data=self._catalogue();data['files'][relative]=receipt;self._save_catalogue(data)
            return receipt

    def _primary_sources(self, project):
        """Only selected source inputs are mandatory, not historical cache hints."""
        project=Path(project)
        self._media_path(str(project.relative_to(self._root)))
        record=project/'project.json' if project.is_dir() else project
        if record.name!='project.json' or not record.is_file():return []
        if record.is_symlink() or record.stat().st_size>8*1024**2:
            raise R2StorageConfigurationError('unsafe project metadata')
        inputs=json.loads(record.read_text()).get('inputs') or {};sources=[]
        for key in ('master','songs','videos','audio','additional_audio'):
            values=inputs.get(key) or []
            if not isinstance(values,list):values=[values]
            for value in values:
                value=value.get('path') if isinstance(value,dict) else value
                if not value:continue
                supplied=Path(value)
                relative=str(supplied.relative_to(self._root)) if supplied.is_absolute() else str(supplied)
                sources.append(self.referenced_media_path(relative))
        return sources

    def _require_primary_sources(self, projects, data, *, cold_allowed):
        for project in projects:
            for path in self._primary_sources(project):
                if path.is_file():continue
                relative=str(path.relative_to(self._root));receipt=data['files'].get(relative)
                if cold_allowed and receipt:
                    self._verify_head(receipt['key'],receipt['size'],receipt['sha256'])
                    continue
                raise R2StorageConfigurationError('saved primary media unavailable: '+relative)

    def checkpoint_workspace(self, *, idle, evict=True):
        """Persist all managed audiovisual outputs and remove verified idle cache.

        Caller must hold the existing job/admission barrier for this whole call.
        HTTP response completion alone is NOT proof that async work is idle.
        No metadata, captions, edits, original external files or symlinks removed.
        """
        if not callable(idle):raise R2StorageConfigurationError('idle proof required')
        with self.workspace_lock(), ExitStack() as barriers:
            if not idle():raise R2StorageConfigurationError('workspace has active work')
            for area in self._MEDIA_ROOTS:
                folder=self._root/area
                if not folder.exists():continue
                for name in ('worker.lock','.pipeline.lock'):
                    for lock_path in folder.rglob(name):
                        self._media_path(str(lock_path.relative_to(self._root)))
                        handle=barriers.enter_context(lock_path.open('a'))
                        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        except BlockingIOError as exc:raise R2StorageConfigurationError('active processing lock')from exc
            for group,filename in (('Sessions','session.json'),('Mastering','job.json')):
                for record in (self._root/group).glob('*/'+filename):
                    if record.is_symlink() or record.stat().st_size>8*1024**2:raise R2StorageConfigurationError('unsafe job metadata')
                    job=json.loads(record.read_text())
                    if job.get('status') in ('detecting','preparing','rendering','running','queued','cancelling'):
                        raise R2StorageConfigurationError('persisted job remains active')
            # The optional audition DSP memo is private disposable scratch,
            # not a saved project or media receipt. Release it only on the
            # existing verified idle/evict path, never during an active mix.
            audition_cache=self._root/'Sessions'/'.audition-dsp-cache'
            audition_source=self._root/'Sessions'/'.audition-source-cache'
            if evict and (audition_cache.exists() or audition_source.exists()):
                self._media_path('Sessions/.audition-dsp-cache')
                self._media_path('Sessions/.audition-source-cache')
                compute_path=self._media_path('Sessions/compute.lock')
                compute=barriers.enter_context(compute_path.open('a'))
                try:fcntl.flock(compute,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError as exc:raise R2StorageConfigurationError('active audition processing lock')from exc
                if not idle():raise R2StorageConfigurationError('workspace became busy')
                if audition_cache.is_dir():
                    for item in audition_cache.iterdir():
                        if (not item.is_symlink() and item.is_file() and
                                (re.fullmatch(r'[a-f0-9]{64}\.npz',item.name) or item.name.startswith('.dsp-'))):
                            item.unlink()
                if audition_source.is_dir():
                    for item in audition_source.iterdir():
                        if not item.is_symlink() and item.is_dir() and re.fullmatch('[a-f0-9]{64}',item.name):
                            shutil.rmtree(item)
            data=self._catalogue();candidates=[]
            config=self._root/'config.json'
            if config.is_symlink():raise R2StorageConfigurationError('linked project configuration')
            if config.exists():
                if config.stat().st_size>8*1024**2:raise R2StorageConfigurationError('unsafe project configuration')
                selected=json.loads(config.read_text()).get('last_project_path')
                if selected:self._require_primary_sources([selected],data,cold_allowed=True)
            for area in sorted(self._MEDIA_ROOTS):
                folder=self._root/area
                if folder.is_symlink():raise R2StorageConfigurationError('linked media root')
                if not folder.exists():continue
                for directory,dirs,files in os.walk(folder,followlinks=False):
                    dirs[:]=[d for d in dirs if not (Path(directory)/d).is_symlink()
                             and Path(directory)/d not in (audition_cache,audition_source)]
                    for name in files:
                        path=Path(directory)/name
                        if path.is_symlink():continue
                        relative_path=path.relative_to(self._root)
                        identity_profile=(len(relative_path.parts)==3 and relative_path.parts[:2]==('Cache','musician_evidence')
                            and re.fullmatch(r'stage-map-[a-f0-9]{32}\.json',name) is not None
                            and path.stat().st_size<=8*1024**2)
                        if (not self.archivable_workspace_file(path) and not identity_profile) or not path.stat().st_size:continue
                        relative=str(path.relative_to(self._root));self._media_path(relative)
                        candidates.append((relative,path))
            if len(candidates)>50000:raise R2StorageConfigurationError('workspace media limit')
            removed=0
            for relative,path in candidates:
                if not idle():raise R2StorageConfigurationError('workspace became busy')
                before=path.stat();sha=hashlib.sha256()
                with path.open('rb')as src:
                    for chunk in iter(lambda:src.read(1024**2),b''):sha.update(chunk)
                key=self._object_key(relative,sha.hexdigest())
                journal=self._root/'.r2-journals'/key.rsplit('/',1)[1]
                receipt=self.put_file(key,path,journal)
                # Full remote readback precedes any local deletion; HEAD alone
                # is insufficient proof that a recoverable copy was saved.
                if evict:
                    self.verify_remote_file(key,sha256=receipt['sha256'],size=receipt['size'])
                receipt['mtime_ns']=before.st_mtime_ns
                data['files'][relative]=receipt;self._save_catalogue(data)
                if evict and path.suffix.lower()!='.json' and self.archivable_workspace_file(path):
                    after=path.stat()
                    if not idle() or (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
                        raise R2StorageConfigurationError('media changed; local cache retained')
                    self._media_path(relative);path.unlink();removed+=before.st_size
            return dict(files=len(candidates),removed_bytes=removed)

    def hydrate_workspace(self, paths):
        """Restore selected projects/media and their JSON references, before guards."""
        with self.workspace_lock():
            data=self._catalogue();wanted=set();seen=set()
            projects=[self.referenced_media_path(str(Path(p).relative_to(self._root)))
                      if Path(p).is_symlink() else Path(p) for p in paths]
            pending=list(projects)
            prefix=str(self._root)+os.sep
            reference_strings=set()
            def refs(value):
                # Waveform/analysis arrays contain millions of scalar samples.
                # Inspect all possible references, including dictionary keys,
                # without recursively calling Python for every numeric sample
                # or revalidating the same source thousands of times.
                values=[value]
                while values:
                    item=values.pop()
                    if isinstance(item,str):
                        if item.startswith(prefix) and item not in reference_strings:
                            reference_strings.add(item)
                            pending.append(self.referenced_media_path(item[len(prefix):]))
                    elif isinstance(item,dict):
                        values.extend(item.keys())
                        values.extend(v for v in item.values() if isinstance(v,(str,dict,list)))
                    elif isinstance(item,list):
                        values.extend(v for v in item if isinstance(v,(str,dict,list)))
            while pending:
                value=Path(pending.pop())
                try:relative=str(value.relative_to(self._root))
                except ValueError:raise R2StorageConfigurationError('foreign workspace reference')
                if relative in seen:continue
                seen.add(relative);path=self._media_path(relative)
                wanted.update(k for k in data['files'] if k==relative or k.startswith(relative+os.sep))
                records=[path] if path.suffix=='.json' and path.is_file() else list(path.rglob('*.json')) if path.is_dir() else []
                if len(records)>10000:raise R2StorageConfigurationError('project metadata limit')
                for record in records:
                    # FFmpeg removes its hidden per-render segment directory
                    # on completion. It is scratch, never project metadata.
                    if any(p.startswith('.') and p.endswith('-segments')
                           for p in record.relative_to(self._root).parts[:-1]):
                        continue
                    # Long edits include detailed per-shot analysis in this artifact.
                    metadata_limit = 8 * 1024**2
                    if record.name == 'edit_plan.json' and record.parent.name == 'artifacts':
                        metadata_limit = 64 * 1024**2
                    try:
                        if record.is_symlink() or record.stat().st_size > metadata_limit:
                            raise R2StorageConfigurationError('unsafe project metadata')
                        stamp=_metadata_stamp(record)
                        cached=_cached_metadata_references(record,prefix,stamp)
                        if _metadata_stamp(record)!=stamp:
                            raise R2StorageConfigurationError('project metadata changed during recovery; retry')
                        refs(list(cached) if cached is not None else json.loads(record.read_text()))
                    except FileNotFoundError:
                        # A successful preview can remove its error sidecar.
                        # Never ignore missing saved project metadata.
                        if record.name.endswith('.error.json') and not record.is_symlink() and not record.exists():
                            continue
                        raise
            missing=[(r,self._media_path(r),data['files'][r])for r in wanted if not self._media_path(r).exists()]
            required=sum(v['size']for _,_,v in missing)
            if shutil.disk_usage(self._root).free<required+512*1024**2:raise R2StorageConfigurationError('insufficient processing scratch')
            def restore(item):
                relative,path,receipt=item
                path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                self._media_path(relative)
                self.download_file(receipt['key'],path,sha256=receipt['sha256'],size=receipt['size'])
                if 'mtime_ns' in receipt:
                    self._media_path(relative)
                    os.utime(path,ns=(path.stat().st_atime_ns,receipt['mtime_ns']),follow_symlinks=False)
                if os.geteuid()==0:
                    # Restore before app construction. A reused DynamicUser UID
                    # does not trigger systemd's recursive StateDirectory chown.
                    # Keep all grants inside the already verified private root.
                    owner=self._root.stat()
                    for restored in (path,*path.parents):
                        if restored==self._root:break
                        self._media_path(str(restored.relative_to(self._root)))
                        os.chown(restored,owner.st_uid,owner.st_gid,follow_symlinks=False)
            # Only this operation's required files. The measured 14-track batch
            # uses <180 MiB including page cache; four 1 MiB streams fit the
            # existing 512 MiB cap. Large restores retain the two-stream bound.
            # Keep the Owner lock/generation barrier; no speculative prefetch.
            if len(missing)>1:
                from concurrent.futures import ThreadPoolExecutor
                workers=4 if required<=128*1024**2 else 2
                with ThreadPoolExecutor(max_workers=workers,thread_name_prefix='jm-r2-read') as pool:
                    list(pool.map(restore,missing))
            else:
                for item in missing:restore(item)
            self._require_primary_sources(projects,data,cold_allowed=False)
            return dict(files=len(missing),bytes=required)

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

    def verify_remote_file(self,key,*,sha256,size):
        """Full readback without a second disk copy; never a HEAD-only receipt."""
        self._key(key)
        self._verify_head(key,size,sha256)
        body=self._client.get_object(Bucket=self._bucket,Key=key)['Body']
        try:
            digest=hashlib.sha256();received=0
            while True:
                chunk=body.read(1024**2)
                if not chunk:break
                received+=len(chunk)
                if received>size:raise R2StorageConfigurationError('object exceeds expected size')
                digest.update(chunk)
            if received!=size or digest.hexdigest()!=sha256:
                raise R2StorageConfigurationError('download integrity mismatch')
        finally:body.close()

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


def broker_private_r2_factory(path, *, instance):
    """Root broker only; no S3 secret is mounted or forwarded into workers."""
    path=Path(path)
    if instance.name!='jmlab' or str(path)!='/etc/montara-jmlab/r2.json':
        raise R2StorageConfigurationError('R2 configuration restricted to LAB-JM broker')
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file() or path.stat().st_uid!=0 or path.stat().st_mode & 0o077:
        raise R2StorageConfigurationError('private root-owned R2 configuration required')
    cfg=json.loads(path.read_text())
    if cfg.get('bucket')!='montara-media-weur-pilot':raise R2StorageConfigurationError('unexpected pilot bucket')
    client=build_private_r2_s3_client(account_id=cfg['account_id'],access_key_id=cfg['access_key_id'],secret_access_key=cfg['secret_access_key'],jurisdiction=cfg.get('jurisdiction','default'))
    return lambda:PrivateR2S3Storage(client,cfg['bucket'])
