"""Reviewable native Chema New/Latest boundary inside a private Owner worker.

Do not mount on a public WSGI server. Authentication, CSRF, owner->worker
admission, OS isolation and the trusted data_root are enforced by the
surrounding Owner/broker. This module only fences project paths and media
arguments before handing requests to Chema's ORIGINAL handlers.

Crucially:
  - New is forwarded untouched; it never deletes saved native projects.
  - The native /montara/recovery/latest handler runs unchanged and searches
    Projects AND Sessions within the worker's private data_root.
  - A browser must not open a project or use media outside that data_root.

This first gate covers the New/Latest/Stage draft transition. Other original
API families (Music, Push, Show, native export, etc.) require a separate
route-by-route review before the complete UI can be published.
"""
from __future__ import annotations

import io
import json
import re
import os
import fcntl
from pathlib import Path

from werkzeug.wrappers import Response

from urano.native_owner_project_scope import (
    UnsafeNativeProject,
    verified_native_project,
)

_MAX_BODY = 256_000
_SESSION_ID = re.compile(r"[a-f0-9]{12}\Z")
_UPLOAD_ID = re.compile(r"[a-f0-9]{32}\Z")
_PROJECT_BODY = {
    "/api/v1/wizard/projects/open",
    "/api/v1/wizard/projects/delete",
}
_MEDIA_BODY = {
    "/api/v1/wizard/draft",
    "/api/v1/wizard/prepare",
    "/api/v1/wizard/start",
    "/api/v1/wizard/review/replace",
    "/api/v1/wizard/review/render",
    *{
        "/api/v1/settings/" + key for key in (
            "fillers", "video-light", "camera-types", "camera-subjects",
            "camera-roles", "spherical-landmarks", "stage-performers"
        )
    },
}
_GUARDED_POST = _PROJECT_BODY | _MEDIA_BODY | {
    "/api/v1/wizard/projects/new",
}
_GUARDED_GET = {"/api/v1/wizard/status"}


class UntrustedNativeWorkspace(ValueError):
    """An incoming JM request references a different workspace."""


class MissingPrivateMedia(UntrustedNativeWorkspace):
    """A registered Owner-local source has no recoverable local bytes."""


def verified_private_media(data_root: Path, supplied: str) -> Path:
    """Require a regular local file inside a reviewed Owner-owned data area.

    Uploads created by Chema's unmodified upload endpoints and files generated
    inside the private Sessions/Projects folders are legitimate. No arbitrary
    fixture roots, host absolute paths, symlinks, ../, or browser file paths.
    """
    if (not isinstance(supplied, str) or not supplied or len(supplied) > 4096
            or "\x00" in supplied):
        raise UntrustedNativeWorkspace("Untrusted private media")
    try:
        root = Path(data_root).resolve(strict=True)
        path = Path(supplied)
        if (not path.is_absolute() or "." in path.parts or ".." in path.parts
                or path.is_symlink()):
            raise UntrustedNativeWorkspace("Untrusted private media")
        relative = path.relative_to(root)
        parts = relative.parts
        if len(parts) < 2 or parts[0] not in (
                "WizardUploads", "Uploads", "Sessions", "Projects", "Mixer"):
            raise UntrustedNativeWorkspace("Untrusted private media")
        # Reject a linked intermediate folder even when the canonical file
        # appears to be regular or points back into this owner namespace.
        current = root
        for component in parts:
            current = current / component
            if current.is_symlink():
                raise UntrustedNativeWorkspace("Linked private media")
        if path.resolve(strict=False) != root.joinpath(*parts):
            raise UntrustedNativeWorkspace("Untrusted private media")
        if parts[0] == "WizardUploads":
            if len(parts) != 2:
                raise UntrustedNativeWorkspace("Invalid wizard upload")
        elif parts[0] == "Uploads":
            if len(parts) != 3 or not _UPLOAD_ID.fullmatch(parts[1]):
                raise UntrustedNativeWorkspace("Invalid completed upload")
            metadata = root / "Uploads" / parts[1] / "upload.json"
            if metadata.is_symlink() or not metadata.is_file():
                raise UntrustedNativeWorkspace("Unverified upload")
            if not 1 <= metadata.stat().st_size <= 8192:
                raise UntrustedNativeWorkspace("Unverified upload")
            info = json.loads(metadata.read_text(encoding="utf-8"))
            if (not isinstance(info, dict) or info.get("complete") is not True
                    or parts[2] != info.get("restored", info.get("name"))):
                raise UntrustedNativeWorkspace("Unverified upload")
        elif parts[0] == "Mixer":
            if len(parts)!=3 or not _SESSION_ID.fullmatch(parts[1]) or parts[2]!='mix.mp3':
                raise UntrustedNativeWorkspace("Unknown saved mix")
            projects=root/'AudioProjects'
            if projects.is_symlink():raise UntrustedNativeWorkspace("Untrusted audio projects")
            records=list(projects.glob('*.json'))
            if len(records)>2000:raise UntrustedNativeWorkspace("Audio project limit")
            matched=False
            for record in records:
                if record.is_symlink() or not 0<record.stat().st_size<=256*1024:continue
                doc=json.loads(record.read_text())
                if (isinstance(doc,dict) and doc.get('kind')=='audio' and
                        _UPLOAD_ID.fullmatch(record.stem) and doc.get('id')==record.stem and
                        doc.get('master_path')==str(path)):
                    matched=True;break
            if not matched:raise UntrustedNativeWorkspace("Mix is not referenced by a saved project")
        elif parts[0] == "Sessions":
            if len(parts) < 3 or not _SESSION_ID.fullmatch(parts[1]):
                raise UntrustedNativeWorkspace("Unknown private session")
            metadata = root / "Sessions" / parts[1] / "session.json"
            if (metadata.is_symlink() or not metadata.is_file()
                    or not 1 <= metadata.stat().st_size <= 8 * 1024 * 1024):
                raise UntrustedNativeWorkspace("Unknown private session")
            session = json.loads(metadata.read_text(encoding="utf-8"))
            if not isinstance(session, dict) or session.get("id") != parts[1]:
                raise UntrustedNativeWorkspace("Unknown private session")
        else:
            if len(parts) < 3:
                raise UntrustedNativeWorkspace("Invalid saved media source")
            verified_native_project(root, str(root / "Projects" / parts[1]))
        if not path.exists():
            raise MissingPrivateMedia("Registered private media is missing")
        if not path.is_file() or path.stat().st_size <= 0:
            raise UntrustedNativeWorkspace("Invalid private media file")
        return path
    except MissingPrivateMedia:
        raise
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise UntrustedNativeWorkspace("Untrusted private media") from exc


class NativeOwnerWorkspaceGate:
    """Minimal request validation; do not replace Chema's New/Latest logic."""

    def __init__(self, application, *, data_root: Path, private_media=None, current_project=lambda:None):
        root = Path(data_root)
        if root.is_symlink() or not root.is_dir():
            raise UntrustedNativeWorkspace("Private workspace unavailable")
        self.root = root.resolve(strict=True)
        if self.root.stat().st_mode & 0o077:
            raise UntrustedNativeWorkspace("Private workspace permissions")
        if not callable(application):
            raise TypeError("A native WSGI application is required")
        self.app = application
        self.private_media = private_media
        self.current_project = current_project

    def __call__(self, environ, start_response):
        deleting=(environ.get('REQUEST_METHOD')=='POST' and (
            environ.get('PATH_INFO')=='/api/v1/wizard/projects/delete' or
            re.fullmatch(r'/montara/mix/projects/[a-f0-9]{32}/delete',environ.get('PATH_INFO',''))))
        # Mixer status reads the already owner-scoped in-memory job/plan.
        # Like Session status, it does not open an audio source. Hydrating
        # every track here serializes polling and the Save Mix preflight.
        # Track/FX/result handlers still require the normal media recovery.
        status_only=(environ.get('REQUEST_METHOD')=='GET' and
            (re.fullmatch(r'/montara/(?:session|mix)/[a-f0-9]{12}',environ.get('PATH_INFO','')) or
             re.fullmatch(r'/montara/session/[a-f0-9]{12}/local-plan',environ.get('PATH_INFO',''))))
        if self.private_media is None or deleting or status_only:
            return self._dispatch(environ,start_response)
        def serve():
            with self.private_media.workspace_lock():
                needed=[]
                try:
                    path=environ.get('PATH_INFO','')
                    product_job=re.match(r'/montara/(?:mix|master|session)/[a-f0-9]{12}(?:/|$)',path)
                    selected=None if product_job or (environ.get('REQUEST_METHOD')=='POST' and path=='/montara/mix') else self.current_project()
                    if selected:needed.append(selected)
                    metadata_save=False
                    from urllib.parse import parse_qs
                    query=parse_qs(environ.get('QUERY_STRING',''))
                    needed.extend(v for values in query.values()for v in values if v.startswith(str(self.root)+'/'))
                    if environ.get('CONTENT_TYPE','').startswith('application/json'):
                        size=int(environ.get('CONTENT_LENGTH') or 0)
                        if 0<size<=_MAX_BODY:
                            raw=environ['wsgi.input'].read(size);environ['wsgi.input']=io.BytesIO(raw)
                            def refs(value):
                                if isinstance(value,str) and value.startswith(str(self.root)+'/'):needed.append(value)
                                elif isinstance(value,dict):
                                    for item in value.values():refs(item)
                                elif isinstance(value,list):
                                    for item in value:refs(item)
                            document=json.loads(raw)
                            refs(document)
                            metadata_save=(environ.get('REQUEST_METHOD')=='POST' and
                                re.fullmatch(r'/montara/session/[a-f0-9]{12}/save-mix',environ.get('PATH_INFO','')) and
                                isinstance(document,dict) and isinstance(document.get('mix'),dict) and
                                not document['mix'].get('reference'))
                            if (environ.get('REQUEST_METHOD')=='POST' and isinstance(document,dict) and
                                    re.fullmatch(r'/montara/session/[a-f0-9]{12}/songs',path)):
                                metadata_save=True
                    path=environ.get('PATH_INFO','')
                    for mode,area in (('mix','Mixer'),('master','Mastering'),('session','Sessions')):
                        match=re.match('/montara/'+mode+'/([a-f0-9]{12})(?:/|$)',path)
                        if match:needed.append(self.root/area/match.group(1))
                    audio_project=re.fullmatch('/montara/mix/projects/([a-f0-9]{32})',path)
                    if audio_project:needed.append(self.root/'AudioProjects'/(audio_project[1]+'.json'))
                    if path=='/montara/music' or path.startswith('/montara/music/'):
                        needed.append(self.root/'library')
                    track=re.fullmatch(r'/montara/mix/([a-f0-9]{12})/track/([^/]+)',path)
                    if environ.get('REQUEST_METHOD')=='GET' and track and track[2] not in ('.','..'):
                        # The broker verifies this alias against the current
                        # Session preview/completed upload. Restore just that
                        # source, never all tracks or every job JSON reference.
                        needed=[self.root/'Mixer'/track[1]/'tracks'/track[2]]
                        if not environ.get('QUERY_STRING'):
                            work=self.root/'Mixer'/track[1]
                            cache=work/'preview-cache.json'
                            light_root=work
                            if cache.exists():
                                if cache.is_symlink() or cache.stat().st_size>128:
                                    raise UntrustedNativeWorkspace('Invalid Mixer preview cache')
                                item=json.loads(cache.read_text())
                                if set(item)!={'key'} or not re.fullmatch('[a-f0-9]{64}',str(item['key'])):
                                    raise UntrustedNativeWorkspace('Invalid Mixer preview cache key')
                                light_root=self.root/'Mixer'/'preview-cache'/item['key']
                            needed.append(light_root/'preview-light'/(Path(track[2]).stem+'.webm'))
                    if environ.get('REQUEST_METHOD')=='GET':
                        session_read=re.fullmatch(r'/montara/session/([a-f0-9]{12})/(waveform|result/([1-9][0-9]{0,3}))',path)
                        if session_read:
                            work=self.root/'Sessions'/session_read[1]
                            if session_read[2]=='waveform':
                                # Missing cache retains the normal source recovery
                                # for waveform generation; a valid saved waveform
                                # needs no audio decoding or original recovery.
                                waveform=work/'waveform.json'
                                if waveform.is_file():needed=[waveform]
                            else:
                                manifest=work/'session.json'
                                if manifest.is_symlink() or not 0<manifest.stat().st_size<=8*1024**2:
                                    raise UntrustedNativeWorkspace('Invalid Session result manifest')
                                state=json.loads(manifest.read_text())
                                result=next((v for v in state.get('results',[]) if v.get('id')==int(session_read[3])),None)
                                needed=[]
                                if result:
                                    source=Path(result['path'])
                                    if not source.is_absolute() or not source.is_relative_to(work) or '..' in source.parts:
                                        raise UntrustedNativeWorkspace('Invalid Session result source')
                                    needed=[source]
                                # Signature/current-mix checks remain in the
                                # normal result handler after exact hydration.
                        elif path=='/montara/logo':
                            needed=[self.root/'Branding']
                    # Keep the workspace lock and the normal handler's
                    # exact song/window/track validation. No recovery of
                    # unrelated previews is necessary to save controls.
                    if not metadata_save:self.private_media.hydrate_workspace(needed)
                except Exception:
                    yield from Response('Private cloud media could not be recovered. Retry; no local fallback.',status=503)(environ,start_response)
                    return
                response=self._dispatch(environ,start_response)
                try:yield from response
                finally:
                    close=getattr(response,'close',None)
                    if close:close()
        return serve()

    def _dispatch(self, environ, start_response):
        method = environ.get("REQUEST_METHOD")
        path = environ.get("PATH_INFO")
        if method == "GET" and path == "/montara/audio":
            from urllib.parse import parse_qs
            try:
                args = parse_qs(environ.get("QUERY_STRING", ""),
                                keep_blank_values=False, strict_parsing=True,
                                max_num_fields=1)
                if set(args) != {"path"} or len(args["path"]) != 1:
                    raise UntrustedNativeWorkspace("Invalid audio query")
                media = verified_private_media(self.root, args["path"][0])
                if media.suffix.lower() not in {
                    ".wav", ".mp3", ".m4a", ".aif", ".aiff",
                    ".flac", ".ogg", ".opus"
                }:
                    raise UntrustedNativeWorkspace("Not private audio")
            except MissingPrivateMedia:
                return self._missing(environ, start_response)
            except (ValueError, TypeError, OSError):
                return self._deny(environ, start_response)
            return self.app(environ, start_response)
        if method in ("GET","HEAD") and (path in (
                "/api/v1/edit/native-recipe","/api/v1/edit/native-master")
                or re.fullmatch(r"/api/v1/edit/native-source/[0-9]{1,3}",path)):
            from urllib.parse import parse_qs
            try:
                args=parse_qs(environ.get("QUERY_STRING",""),
                              strict_parsing=True,max_num_fields=2)
                keys={"project_id"} if path.endswith("native-recipe") else {
                    "project_id","revision"}
                if (set(args)!=keys or any(len(v)!=1 for v in args.values())
                        or not self._safe_project(args["project_id"][0])
                        or ("revision" in keys and not re.fullmatch(
                             r"[a-f0-9]{20}",args["revision"][0]))):
                    raise UntrustedNativeWorkspace("Untrusted export request")
            except (ValueError,TypeError,KeyError):
                return self._deny(environ,start_response)
            return self.app(environ,start_response)
        if method == "GET" and path in _GUARDED_GET:
            # Chema may poll another *saved* project while a new video starts.
            # The query's project_id must still be owner-local.
            from urllib.parse import parse_qs
            query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
            ids = query.get("project_id", [])
            if (len(ids) > 1 or
                    (ids and ids[0] not in ("", None)
                     and not self._safe_project(ids[0]))):
                return self._deny(environ, start_response)
            return self.app(environ, start_response)
        if method=="PATCH" and path=="/api/v1/edit/shot":
            try:
                length=int(environ.get("CONTENT_LENGTH") or "")
                if not 2<=length<=8192:
                    raise UntrustedNativeWorkspace("Invalid shot edit size")
                data=environ["wsgi.input"].read(length)
                if len(data)!=length:
                    raise UntrustedNativeWorkspace("Incomplete shot edit")
                body=json.loads(data)
                if not isinstance(body,dict):
                    raise UntrustedNativeWorkspace("Invalid shot edit")
                verified_native_project(self.root,body["project_id"])
                if (type(body.get("index")) is not int or
                        type(body.get("choice")) is not int or
                        not 0<=body["index"]<=9999 or
                        not 0<=body["choice"]<=4095 or
                        body.get("apply_to_source") is not False):
                    raise UntrustedNativeWorkspace("Invalid private shot selection")
            except (ValueError,KeyError,TypeError,OSError,json.JSONDecodeError,
                    UnsafeNativeProject):
                return self._deny(environ,start_response)
            copy=dict(environ)
            copy["wsgi.input"]=io.BytesIO(data)
            copy["CONTENT_LENGTH"]=str(len(data))
            return self.app(copy,start_response)
        if method != "POST" or path not in _GUARDED_POST:
            # All other APIs require review at the *outer* CSRF/Owner gateway.
            return self.app(environ, start_response)
        try:
            length = int(environ.get("CONTENT_LENGTH") or "")
            if not 0 <= length <= _MAX_BODY:
                raise UntrustedNativeWorkspace("Invalid body size")
            data = environ["wsgi.input"].read(length)
            if len(data) != length:
                raise UntrustedNativeWorkspace("Incomplete request")
            body = json.loads(data) if data else {}
            if not isinstance(body, dict):
                raise UntrustedNativeWorkspace("Invalid native request")
            if path == "/api/v1/wizard/projects/new":
                if body:
                    raise UntrustedNativeWorkspace("New needs no client project")
            elif path in _PROJECT_BODY:
                keys = set(body)
                if (not {"path"} <= keys
                        or keys - ({"path", "keep_exports"}
                                   if path.endswith("/delete") else {"path"})
                        or ("keep_exports" in body and
                            type(body["keep_exports"]) is not bool)):
                    raise UntrustedNativeWorkspace("Invalid project selection")
                verified_native_project(self.root, body["path"])
            else:
                self._validate_media_request(path, body)
        except MissingPrivateMedia:
            return self._missing(environ, start_response)
        except (KeyError, ValueError, TypeError, OSError,
                json.JSONDecodeError, UnsafeNativeProject):
            return self._deny(environ, start_response)
        copy = dict(environ)
        copy["wsgi.input"] = io.BytesIO(data)
        copy["CONTENT_LENGTH"] = str(len(data))
        if path=='/api/v1/wizard/projects/delete':
            # Same lock as Engine pipelines, held through the response. No
            # media hydration or parsing of large edit_plan.json is required.
            def delete_locked():
                lock=Path(body['path'])/'.pipeline.lock'
                try:
                    fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
                    with os.fdopen(fd,'a')as handle:
                        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        except BlockingIOError:
                            yield from Response('Project has active work; deletion postponed',status=409)(environ,start_response)
                            return
                        response=self.app(copy,start_response)
                        try:yield from response
                        finally:
                            close=getattr(response,'close',None)
                            if close:close()
                except OSError:
                    yield from self._deny(environ,start_response)
            return delete_locked()
        return self.app(copy, start_response)

    def _safe_project(self, path: str) -> bool:
        try:
            verified_native_project(self.root, path)
            return True
        except (ValueError, UnsafeNativeProject):
            return False

    def _validate_media_request(self, path: str, body: dict):
        project = body.get("project_id")
        if path == "/api/v1/wizard/draft":
            # The original Chema handler creates a new project for null ID.
            if project not in (None, ""):
                verified_native_project(self.root, project)
        elif path in ("/api/v1/wizard/prepare","/api/v1/wizard/start"):
            # The original Engine must have an active saved private edit.
            if not isinstance(project,str) or not project:
                raise UntrustedNativeWorkspace("Selected project unavailable")
            verified_native_project(self.root, project)
        elif project not in (None,""):
            # Native setting/review endpoints may omit project_id, but if
            # supplied it must never refer to a different Owner workspace.
            verified_native_project(self.root, project)
        videos = body.get("videos", [])
        if (not isinstance(videos, list) or len(videos) > 200
                or any(not isinstance(x, str) for x in videos)):
            raise UntrustedNativeWorkspace("Invalid video sources")
        for item in videos:
            verified_private_media(self.root, item)
        audio_paths = body.get("audio_paths", [])
        if (not isinstance(audio_paths, list) or len(audio_paths) > 128
                or any(not isinstance(x, str) for x in audio_paths)):
            raise UntrustedNativeWorkspace("Invalid audio sources")
        for item in (body.get("master"), body.get("songs"),
                     body.get("spherical_source_path"), *audio_paths):
            if item not in (None, ""):
                verified_private_media(self.root, item)
        if path == "/api/v1/settings/fillers":
            for key in ("fillers","cutaways"):
                collection=body.get(key,[])
                if not isinstance(collection,list) or len(collection)>200:
                    raise UntrustedNativeWorkspace("Untrusted media selection")
                for item in collection:
                    verified_private_media(self.root,item)
        if path in (
            "/api/v1/settings/camera-types",
            "/api/v1/settings/camera-subjects",
            "/api/v1/settings/camera-roles",
        ):
            for key in ("camera_types","camera_subjects","camera_roles"):
                mapping=body.get(key,{})
                if not isinstance(mapping,dict) or len(mapping)>200:
                    raise UntrustedNativeWorkspace("Untrusted camera settings")
                for native_path in mapping:
                    verified_private_media(self.root,native_path)

    @staticmethod
    def _missing(environ, start_response):
        return Response(json.dumps({"error": {
            "code": "private_media_missing",
            "message": "A saved media file is unavailable. Return to footage; your project and edits are preserved. The source must be recovered before continuing."
        }}), status=409, content_type="application/json",
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})(environ, start_response)

    @staticmethod
    def _deny(environ, start_response):
        return Response(
            json.dumps({"error": {"code": "private_workspace",
                                   "message": "Private workspace resource unavailable"}}),
            status=403,
            content_type="application/json",
            headers={"Cache-Control": "no-store",
                     "X-Content-Type-Options": "nosniff"},
        )(environ, start_response)
