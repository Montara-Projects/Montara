"""Authenticated Owner -> private Chema New/Latest gateway, no project picker.

Owner verifies Google session + rotating CSRF + stable workspace ID.
The root broker independently verifies those same credentials, generation,
project ownership and the DynamicUser/cgroup before granting a worker FD.
The worker then validates native project and media paths against its own
per-owner data_root. No shared Engine or public native JM endpoints.

Only a small, explicitly reviewed set of original Chema JSON routes is
forwarded here. Uploads, previews, native exports, Music/Push/Show APIs and
large media are NOT enabled by this first H3 gate.
"""
from __future__ import annotations

import io
import os
import json
import re
import math
import time
from contextlib import closing
from pathlib import Path
from http.client import HTTPException
from urllib.parse import parse_qs

from flask import Blueprint, Response, current_app, g, jsonify, request

from urano.native_owner_new_latest_http import native_new_latest_target
from urano.native_owner_stage_http import native_stage_route
from urano.native_owner_captions import valid_caption_composition
from urano.native_owner_full_session_http import full_session_target
from urano.native_owner_mix_http import native_mix_target
from urano.native_owner_product_http import product_target,valid_product_body,registered_upload,completed_source_matches
from urano.first_valid_upload_gate import valid_first_upload
from urano.jm_private_proxy_overlay import private_proxy_limit_mib
from urano.native_owner_workspace_registry import (
    NativeOwnerWorkspaceRegistry, ExistingOwnerProjects,
)
from urano.owner_broker_preview import broker_request
from urano.owner_private_http_client import authenticated_private_jm_connection
from urano.session_auth import SESSION_COOKIE, SessionStore

_GEN = re.compile(r"[1-9][0-9]{0,9}\Z")
_MAX_BODY = 256_000
_MAX_REPLY = 1_000_000
_MAX_SESSION_JSON = 8 * 1024 * 1024
_MAX_PREVIEW = 128 * 1024 * 1024
_MAX_DIRECT_MEDIA = 256_000_000
_MAX_CHUNK = 16 * 1024 * 1024

def native_owner_gateway_blueprint(
        sessions: SessionStore, registry: NativeOwnerWorkspaceRegistry,
        *, https_origin: str, ensure_worker=broker_request,
        connect_worker=authenticated_private_jm_connection,
        private_preview_limit_mib: int = 256, media_worker=None, private_media_root=None,
        commercial_plan_resolver=None, commercial_lock_root=None,
) -> Blueprint:
    proxy_cap=private_proxy_limit_mib(private_preview_limit_mib)*1024**2
    bp = Blueprint("urano_native_chema_owner_gateway", __name__,
                   url_prefix="/urano/v1/native")

    @bp.teardown_request
    def release_commercial_lock(_exc):
        fd=g.pop("commercial_admission_fd",None)
        if fd is not None:os.close(fd)

    @bp.after_request
    def stage_response_trace(response):
        # One sanitized diagnostic marker: a remote 503/409 received intact
        # from the worker is distinct from the Owner gateway's own 503/409.
        # A Cloudflare-generated response has neither marker nor Timing.
        if (request.endpoint in {
                "urano_native_chema_owner_gateway.native_rpc",
                "urano_native_chema_owner_gateway.ensure"}):
            if response.status_code in (409,503):
                response.headers.setdefault(
                    "X-Montara-Stage-Origin","owner-gateway")
            started=getattr(g,"_montara_stage_start",None)
            if started is not None:
                elapsed=max(0.0,(time.monotonic()-started)*1000)
                # Do not emit original path, owner, project, token or file.
                timings=[f"owner;dur={elapsed:.1f}"]
                started_connect=getattr(g,"_montara_stage_connect",None)
                connected=getattr(g,"_montara_stage_connected",None)
                worker_done=getattr(g,"_montara_stage_worker_done",None)
                if started_connect is not None and connected is not None:
                    timings.append(
                        f"broker;dur={max(0,(connected-started_connect)*1000):.1f}")
                if connected is not None and worker_done is not None:
                    timings.append(
                        f"engine;dur={max(0,(worker_done-connected)*1000):.1f}")
                response.headers["Server-Timing"]=", ".join(timings)
        return response

    def verified():
        if request.host_url.rstrip("/") != https_origin:
            return None, None, (jsonify(error="Trusted HTTPS origin required"),403)
        origin = request.headers.get("Origin")
        if (request.method not in ("GET","HEAD") and origin != https_origin or
                request.method in ("GET","HEAD") and origin not in (None,https_origin)):
            return None, None, (jsonify(error="Trusted HTTPS origin required"),403)
        token = request.cookies.get(SESSION_COOKIE)
        session = sessions.verify(token)
        if session is None:
            return None,None,(jsonify(error="Authentication required"),401)
        csrf = request.headers.get("X-Urano-CSRF")
        if not session.matches_csrf(csrf):
            return None,None,(jsonify(error="Invalid private session"),403)
        return token,csrf,None

    def owned_workspace(token):
        session = sessions.verify(token)
        if session is None:
            return None
        return registry.get(session.owner_id)

    @bp.get("/close")
    def close_page():
        # A normal authenticated browser can use the existing Owner channel;
        # no operator filesystem permissions or credentials are changed.
        if request.host_url.rstrip("/")!=https_origin or request.query_string:
            return jsonify(error="Trusted HTTPS origin required"),403
        token=request.cookies.get(SESSION_COOKIE);session=sessions.verify(token)
        if session is None:return jsonify(error="Authentication required"),401
        if owned_workspace(token)is None:return jsonify(error="Private workspace unavailable"),409
        import secrets
        nonce=secrets.token_urlsafe(20)
        html="""<!doctype html><html lang="en"><meta charset="utf-8"><title>Close saved JM editor session</title><h1>Close saved editor session</h1><p>Your saved projects and files remain available. Save your current edits first.</p><button id="close">Close saved editor session</button><p id="status" role="status"></p><script nonce="NONCE">document.getElementById('close').onclick=async function(){this.disabled=true;const out=document.getElementById('status');try{const refreshed=await fetch('/urano/v1/session/refresh',{method:'POST',credentials:'same-origin'});const account=await refreshed.json();if(!refreshed.ok||!/^([a-f0-9]{64})$/.test(account.csrf||''))throw Error('Session expired');const headers={'X-Urano-CSRF':account.csrf};let state;for(;;){const ready=await fetch('/urano/v1/native/ensure',{method:'POST',credentials:'same-origin',headers});state=await ready.json();if(!ready.ok)throw Error(state.error||'Editor unavailable');if(ready.status===202&&state.state==='preparing'){out.textContent='Recovering private media…';await new Promise(resolve=>setTimeout(resolve,1000));continue;}if(state.state!=='ready'||!Number.isSafeInteger(state.generation))throw Error('Editor unavailable');break;}headers['X-Montara-Engine-Generation']=String(state.generation);for(;;){const response=await fetch('/urano/v1/native/close',{method:'POST',credentials:'same-origin',headers});const result=await response.json();if(response.status===202&&result.state==='closing'){out.textContent='Saving verified private media to cloud storage…';await new Promise(resolve=>setTimeout(resolve,1000));continue;}if(!response.ok||result.state!=='stopped')throw Error(result.error||'Could not confirm editor closure');break;}out.textContent='Editor session closed safely. Saved projects preserved.';}catch(error){out.textContent=error.message;this.disabled=false;}};</script></html>""".replace('NONCE',nonce)
        response=current_app.response_class(html,mimetype="text/html")
        response.headers['Cache-Control']='private, no-store'
        response.headers['Content-Security-Policy']="default-src 'none'; script-src 'nonce-"+nonce+"'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        response.headers['Referrer-Policy']='no-referrer'
        return response

    @bp.post("/close")
    def close_workspace():
        token,csrf,error=verified()
        if error is not None:return error
        if request.query_string or request.content_length not in (None,0) or request.headers.get('Transfer-Encoding'):
            return jsonify(error="Close accepts no project selector or body"),400
        workspace=owned_workspace(token)
        if workspace is None:return jsonify(error="Private workspace unavailable"),409
        generation=request.headers.get('X-Montara-Engine-Generation','')
        if not _GEN.fullmatch(generation)or int(generation)>=2**31:return jsonify(error="Private Engine generation required"),409
        try:
            close_state=ensure_worker('status_owner',token,csrf,workspace.workspace_id)
            if not isinstance(close_state,dict)or close_state.get('ok')is not True:
                raise RuntimeError('Owner closure state unavailable')
            off=close_state.get('state')=='off'and close_state.get('active_project_id')is None
            if not off and close_state.get('active_project_id')!=workspace.workspace_id:
                raise RuntimeError('Owner closure workspace mismatch')
            pending=close_state.get('closing')is True
            if pending and close_state.get('generation')!=int(generation):
                return jsonify(error="Private Engine generation changed"),409
            for path in (() if pending or off else ('/api/v1/wizard/status','/api/v1/captions/auto-read/status')+ (('/montara/push/private-photo/status',) if media_worker is not None else ())):
                with closing(connect_worker(token,csrf,workspace.workspace_id,int(generation)))as conn:
                    conn.request('GET',path);reply=conn.getresponse();raw=reply.read(_MAX_REPLY+1)
                    if reply.status!=200 or len(raw)>_MAX_REPLY:return jsonify(error="Could not verify idle editor"),409
                    state=json.loads(raw)
                if not isinstance(state,dict):return jsonify(error="Could not verify idle editor"),409
                if path.endswith('/wizard/status'):
                    if state.get('status')not in ('done','completed','waiting_review','waiting_choice','idle','failed') or state.get('background_ingest')or state.get('project_lock'):
                        return jsonify(error="Editor has active work; close postponed"),409
                elif state.get('status')=='running':return jsonify(error="Background media work is active; close postponed"),409
            result=ensure_worker('close_owner_generation',token,csrf,workspace.workspace_id,generation=int(generation))
            if not isinstance(result,dict) or result.get('ok')is not True or result.get('state')not in('closing','stopped') or result.get('project_id')!=workspace.workspace_id:
                return jsonify(error="Broker did not confirm closure"),503
            if result['state']=='closing':return jsonify(ok=True,state='closing'),202
            return jsonify(ok=True,state='stopped')
        except (OSError,ValueError,RuntimeError,TimeoutError):
            return jsonify(error="Authenticated closure unavailable; editor was not forced to stop"),503

    @bp.post("/ensure")
    def ensure():
        token,csrf,error = verified()
        if error is not None:
            return error
        if request.content_length not in (None,0) or request.headers.get("Transfer-Encoding"):
            return jsonify(error="Body unsupported"),400
        session = sessions.verify(token)
        try:
            workspace = registry.get(session.owner_id)
            if workspace is None:
                # Only new Owners can be enrolled automatically. Existing beta
                # projects must be reconciled by the operator, never silently
                # chosen or modified by browser login.
                workspace = registry.reserve_new(session.owner_id)
        except ExistingOwnerProjects:
            return jsonify(error=(
                "Existing private projects require a safe one-time migration; "
                "nothing has been changed")),409
        try:
            result = ensure_worker("ensure_owner",token,csrf,workspace.workspace_id)
        except (OSError,ValueError,RuntimeError,TimeoutError) as exc:
            # This used to return an unqualified 503 for every socket/JSON/
            # broker failure, making unrelated incidents look identical.
            # Log ONLY the exception class and numeric OS errno: never the
            # exception message, URI, project, session cookie, CSRF or owner.
            errno = getattr(exc,"errno",None)
            current_app.logger.warning(
                "private_owner_ensure_failed exception=%s errno=%s",
                type(exc).__name__,errno if type(errno) is int else "none")
            return jsonify(error="Private Engine unavailable"),503
        if (isinstance(result,dict) and result.get('ok') is True
                and result.get('project_id')==workspace.workspace_id
                and result.get('state')=='preparing' and 'generation' not in result):
            response=jsonify(state='preparing')
            response.status_code=202;response.headers['Retry-After']='1'
            response.headers['Cache-Control']='no-store'
            return response
        if (not isinstance(result,dict) or result.get("ok") is not True or
                result.get("project_id") != workspace.workspace_id or
                result.get("state") != "ready" or
                type(result.get("generation")) is not int or
                not 1 <= result["generation"] < 2**31):
            # Broker returns only the exception class, not messages or IDs.
            # Keep the diagnostic server-side and constrain it to a class label.
            category=result.get('error') if isinstance(result,dict) else None
            category=category if isinstance(category,str) and category.isascii() and category.isidentifier() and len(category)<80 else 'InvalidReadiness'
            current_app.logger.warning('private_owner_ensure_rejected category=%s',category)
            return jsonify(error="Private Engine not ready"),503
        response = jsonify(state="ready",generation=result["generation"])
        response.headers["Cache-Control"] = "no-store"
        return response

    @bp.route("/rpc/<path:operation>",
              methods=["GET","POST","PUT","DELETE","PATCH"])
    def native_rpc(operation: str):
        g._montara_stage_start=time.monotonic()
        path = "/" + operation
        if not request.query_string.isascii():
            return jsonify(error="Unsupported original editor query"),404
        query=request.query_string.decode("ascii")
        # Companion version is the actual root-protected LAB-JM Engine pin, not
        # the installed Mac version and not a fabricated installer. This metadata
        # remains Owner/CSRF-protected even though it needs no worker RPC.
        if path == "/montara/companion/version" and request.method == "GET" and not query:
            token,csrf,error=verified()
            if error is not None:
                return error
            if owned_workspace(token) is None:
                return jsonify(error="Private workspace unavailable"),409
            pin=os.environ.get("MONTARA_JM_ENGINE_PIN","")
            if not re.fullmatch(r"[a-f0-9]{40}",pin):
                return jsonify(error="Owner Engine pin unavailable"),503
            # MAIN does not publish LAB-JM packages or unsigned installers.
            # Keep metadata tied to the operator-pinned Engine only.
            renderer=pin
            bundle=os.environ.get('MONTARA_JM_BUNDLE')
            if bundle:
                from renderer_compatibility import native_renderer_revision
                engine_root=(Path(bundle)/'engine').resolve()
                proof=engine_root.parent/'native-renderer-compatibility.json'
                if proof.exists():
                    try:
                        renderer=native_renderer_revision(engine_root,pin,proof_path=proof)
                    except (OSError,ValueError,KeyError):
                        return jsonify(error='Owner native renderer proof failed'),503
            response=jsonify(
                engine=renderer,server_engine=pin,installer_available=False,download=None)
            response.headers["Cache-Control"]="private, no-store"
            return response
        # H4 Cloudflare accepts POST but rejects PATCH and can strip custom
        # transport headers. Use one dedicated, non-generic save alias; only
        # the verified Owner gateway restores the original Engine PATCH.
        shot_tunnel=(request.method=="POST" and
                     path=="/api/v1/edit/shot/save" and not query)
        timeline_tunnel=(request.method=="POST" and
                         path=="/api/v1/edit/timeline/save" and not query)
        product_tunnel=(request.method=="POST" and path.endswith("/save") and not query and product_target("PATCH",path[:-5]) is not None)
        upstream_method="PATCH" if shot_tunnel or timeline_tunnel or product_tunnel else request.method
        upstream_path=("/api/v1/edit/shot" if shot_tunnel else
                       "/api/v1/edit/timeline" if timeline_tunnel else path[:-5] if product_tunnel else path)
        target = native_new_latest_target(upstream_method,upstream_path,query)
        extra = None if target is not None else (
            native_stage_route(upstream_method,upstream_path,query) or
            full_session_target(upstream_method,upstream_path,query) or
            native_mix_target(upstream_method,upstream_path,query) or
            product_target(upstream_method,upstream_path,query))
        if target is None and extra is None:
            return jsonify(error="Original editor operation not enabled"),404
        if extra is not None:
            target=extra.upstream
        kind="json" if extra is None else extra.kind
        token,csrf,error = verified()
        if error is not None:
            return error
        workspace = owned_workspace(token)
        if workspace is None:
            return jsonify(error="Private workspace unavailable"),409
        generation = request.headers.get("X-Montara-Engine-Generation","")
        if not _GEN.fullmatch(generation) or int(generation)>=2**31:
            return jsonify(error="Private Engine generation required"),409
        if request.headers.get("Transfer-Encoding"):
            return jsonify(error="Unsupported request framing"),400
        length = request.content_length
        value={}  # JSON value is replaced only by the validated parser below.
        if request.method in ("GET","HEAD","DELETE"):
            if length not in (None,0):
                return jsonify(error="Body unsupported"),400
            body=None
        elif kind=="photo-import":
            from urano.native_owner_product_http import (
                PHOTO_IMPORT_MAX_BYTES, valid_photo_story_upload
            )
            limit=PHOTO_IMPORT_MAX_BYTES
            size=request.content_length
            if type(size)is not int or not 0<size<=limit:
                return jsonify(error="Invalid photo upload size"),413
            if request.mimetype!="multipart/form-data" or not request.mimetype_params.get("boundary"):
                return jsonify(error="Multipart photo upload required"),400
            request.max_content_length=limit
            body=request.get_data(cache=True)
            if len(body)!=size or len(body)>limit:
                return jsonify(error="Invalid photo upload body"),400
            if not valid_photo_story_upload(request.files,request.form):
                return jsonify(error="Invalid photographs or audio"),400
            if media_worker is None:
                return jsonify(error="Private photo storage unavailable"),503
            # The exact validated multipart envelope is forwarded through the
            # owner- and generation-checked worker connection below.
        elif kind=="audio-import":
            limit=100*1024*1024
            if (type(length)is not int or not 0<length<=limit or request.mimetype!="multipart/form-data" or not request.mimetype_params.get("boundary")):
                return jsonify(error="Choose an audio file up to 100 MiB"),400
            request.max_content_length=limit
            body=request.get_data(cache=True)
            if len(body)!=length:return jsonify(error="Incomplete audio import"),400
            # Parse only for validation, forwarding the exact bounded envelope.
            if set(request.files)!={"file"} or len(request.files.getlist("file"))!=1 or request.form:
                return jsonify(error="One audio file is required"),400
            forwarded_content_type=request.content_type
        elif kind=="logo-upload":
            limit=10*1024*1024
            if (type(length) is not int or not 0 < length <= limit
                    or request.mimetype != "multipart/form-data"
                    or not request.mimetype_params.get("boundary")):
                return jsonify(error="A PNG, JPEG or WebP logo up to 10 MiB is required"),400
            request.max_content_length=limit
            body=request.stream
        elif kind=="upload-direct":
            if (type(length) is not int or not 0 < length <= _MAX_DIRECT_MEDIA
                    or request.mimetype!="application/octet-stream"):
                return jsonify(error="Invalid media transfer"),400
            meta={
                "PATH_INFO":"/api/v1/wizard/upload","REQUEST_METHOD":"POST",
                "CONTENT_LENGTH":str(length),
                "CONTENT_TYPE":request.content_type,
                "HTTP_X_ZUCKER_FILENAME":request.headers.get("X-Zucker-Filename",""),
            }
            if not valid_first_upload(meta):
                return jsonify(error="Invalid private media metadata"),400
            # Owner app defaults to a 300 KB control-plane cap; only reviewed
            # upload routes may widen Flask's per-request streaming limit.
            request.max_content_length=_MAX_DIRECT_MEDIA
            body=request.stream
        elif kind=="upload-chunk":
            offset=request.headers.get("Upload-Offset","")
            if (type(length) is not int or not 0 < length <= _MAX_CHUNK
                    or request.mimetype!="application/octet-stream"
                    or not offset.isascii() or not offset.isdecimal()
                    or len(offset)>16):
                return jsonify(error="Invalid private media chunk"),400
            request.max_content_length=_MAX_CHUNK
            body=request.stream
        else:
            limit=8192 if kind in ("upload-init","shot-preview") else _MAX_BODY
            if (type(length) is not int or length < 2 or
                    length > limit or request.mimetype != "application/json"):
                return jsonify(error="Expected bounded JSON body"),400
            body=request.get_data(cache=False)
            if len(body) != length:
                return jsonify(error="Incomplete native request"),400
            try:
                value=json.loads(body)
            except (ValueError,TypeError):
                return jsonify(error="Invalid native JSON"),400
            if not isinstance(value,dict):
                return jsonify(error="Invalid native JSON object"),400
            if kind in ("registered-source","product-write") and not valid_product_body(upstream_path,value):
                return jsonify(error="Invalid private product request"),400
            if upstream_path=="/montara/push/packs" and kind=="registered-source":
                return jsonify(error="Private Push pack preparation is pending installed-model-only and capacity checks. Existing packs remain available."),409
            if kind=="registered-source" and registered_upload(value,upstream_path) is None:
                return jsonify(error="Choose a completed upload from this private workspace"),403
            if kind=="caption-read":
                if set(value)!={"model"} or not isinstance(value.get("model"),str):
                    return jsonify(error="Choose an installed Whisper model"),400
                available=sorted(set(os.environ.get("MONTARA_JM_WHISPER_MODELS","small").split(",")) & {"small","medium"})
                if value["model"] not in available:
                    return jsonify(error="That Whisper model is not installed for LAB-JM; no download was started"),409
            if kind=="editor-state" and (set(value)!={"project_id","revision","state"} or not isinstance(value["project_id"],str) or not re.fullmatch(r"[a-f0-9]{20}",str(value["revision"])) or not isinstance(value["state"],dict)):
                return jsonify(error="Invalid editor recovery request"),400
            if kind=="captions-compose" and not valid_caption_composition(value):
                return jsonify(error="Invalid private captions composition"),400
            if kind=="timeline-patch":
                if (set(value)!={"kind","project_id","revision","index","at"} or
                        value.get("kind") not in ("music","show","podcast","story") or
                        not isinstance(value.get("project_id"),str) or
                        not 1<=len(value["project_id"])<=1800 or
                        not value["project_id"].startswith("/") or
                        not re.fullmatch(r"[a-f0-9]{20}",str(value.get("revision",""))) or
                        type(value.get("index")) is not int or
                        not 1<=value["index"]<=9999 or
                        type(value.get("at")) not in (int,float) or
                        not math.isfinite(value["at"]) or
                        not 0<=value["at"]<=86400):
                    return jsonify(error="Invalid private timeline edit"),400
            if kind in ("shot-patch","shot-preview"):
                keys=set(value)
                allowed={"project_id","revision","index","choice",
                         "edit_component","apply_to_source","movement",
                         "playback_speed","flat_framing","yaw","pitch","fov","stabilization",
                         "performer_roles","remember_musician","selected_musician_view","motion_keyframes"}
                if (keys-allowed or
                        not isinstance(value.get("project_id"),str) or
                        not re.fullmatch(r"[a-f0-9]{20}",
                                         str(value.get("revision",""))) or
                        type(value.get("index")) is not int or
                        not 0<=value["index"]<=9999 or
                        type(value.get("choice")) is not int or
                        not 0<=value["choice"]<=4095 or
                        value.get("apply_to_source") is not False or
                        value.get("edit_component") not in
                        ("framing","movement")):
                    return jsonify(error="Invalid private shot edit"),400
                if 'stabilization' in value and type(value['stabilization']) is not bool:
                    return jsonify(error='Invalid stabilization control'),400
                frames=value.get('motion_keyframes')
                if 'motion_keyframes' in value and (
                        not isinstance(frames,list) or len(frames)>32 or
                        any(not isinstance(frame,dict) or set(frame)!={'t','yaw','pitch','fov'} or
                            any(type(v) not in (int,float) or not math.isfinite(v) for v in frame.values())
                            for frame in frames)):
                    return jsonify(error="Invalid private movement keyframes"),400

            if kind=="branding":
                if set(value) != {"mode"} or value["mode"] not in ("montara","mine","none") or type(value["mode"]) is not str:
                    return jsonify(error="Unsupported branding mode"),400
            if kind=="upload-init":
                # Only the trusted gateway can request replacement of a cold
                # registration, after exact Owner-scoped recovery has failed.
                if "recover_unavailable" in value:
                    return jsonify(error="Unsupported private upload recovery field"),400
                validation={
                    "PATH_INFO":"/montara/uploads","REQUEST_METHOD":"POST",
                    "CONTENT_LENGTH":str(length),
                    "CONTENT_TYPE":request.content_type,
                    "wsgi.input":io.BytesIO(body),
                }
                if not valid_first_upload(validation,max_proxy_bytes=proxy_cap):
                    return jsonify(error="Private proxy metadata rejected"),400
        if commercial_plan_resolver is not None:
            from urano.commercial_gateway_policy import check_plan_request,Denied,selected_project_sources,is_render_start
            try:
                plan_id=commercial_plan_resolver(workspace.owner_id)
                if plan_id is not None:
                    check_plan_request(plan_id,upstream_method,upstream_path,kind,value,length)
                    allocation=kind in ('upload-init','upload-direct','logo-upload','audio-import','photo-import')
                    upload_mutation=kind in ('upload-chunk','upload-finish') or (upstream_method=='DELETE' and upstream_path.startswith('/montara/uploads/'))
                    selected=selected_project_sources(upstream_path,value) if upstream_method=='POST' else []
                    render_start=is_render_start(upstream_method,upstream_path)
                    if (allocation or upload_mutation or selected or render_start) and commercial_lock_root is not None:
                        import fcntl
                        from urano.commercial_catalog import PLANS
                        from urano.commercial_owner_ledger import identity
                        owner=identity(workspace.owner_id)
                        fd=os.open(Path(commercial_lock_root)/owner,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
                        g.commercial_admission_fd=fd
                        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    if selected and commercial_lock_root is not None:
                        selection=media_worker(token,csrf,workspace.workspace_id,int(generation),'quota-selection',selected)
                        if not isinstance(selection,dict) or not selection.get('ok') or type(selection.get('selected_bytes')) is not int or selection['selected_bytes']<0:
                            raise Denied('Could not verify selected project media.',503)
                        if selection['selected_bytes']>PLANS[plan_id].cloud_project_bytes:
                            raise Denied('Selected cloud media exceeds your project allowance.',413)
                    if (allocation or render_start) and commercial_lock_root is not None:
                        usage=media_worker(token,csrf,workspace.workspace_id,int(generation),'quota-admission',[])
                        if not isinstance(usage,dict) or not usage.get('ok') or type(usage.get('quota_bytes')) is not int or usage['quota_bytes']<0:
                            raise Denied('Could not verify account storage. Retry later.',503)
                        proposed=(value['size'] if kind=='upload-init' else length) if allocation else 1
                        if usage['quota_bytes']+proposed>PLANS[plan_id].storage_bytes:
                            raise Denied('Your account storage is full. Remove unused media or choose another plan.',413)
            except Denied as exc:
                return jsonify(error={'message':str(exc)}),exc.status
            except (ValueError,OSError,RuntimeError):
                return jsonify(error={'message':'Verified account plan unavailable'}),503
        # Chema's original GET /montara/uploads reports the real private
        # disk quota and negotiated chunk size. Never fabricate that reply.
        failure_phase="hydrate"
        project_delete=(upstream_method=='POST' and (
            upstream_path=='/api/v1/wizard/projects/delete' or
            re.fullmatch(r'/montara/mix/projects/[a-f0-9]{32}/delete',upstream_path)))
        # Save only control metadata; no media is created or read by this
        # handler unless a reference master is explicitly supplied.
        save_mix_metadata=(upstream_method=='POST' and
            re.fullmatch(r'/montara/session/[a-f0-9]{12}/save-mix',upstream_path) and
            isinstance(value.get('mix'),dict) and not value['mix'].get('reference'))
        session_status_metadata=(upstream_method=='GET' and
            (re.fullmatch(r'/montara/session/[a-f0-9]{12}',upstream_path) or
             upstream_path in ('/montara/session/latest','/montara/recovery/latest','/montara/push/packs/latest')))
        session_controls_metadata=(upstream_method=='POST' and
            re.fullmatch(r'/montara/session/[a-f0-9]{12}/songs',upstream_path))
        mixer_analysis_metadata=(upstream_method=='POST' and upstream_path=='/montara/mix')
        session_plan_metadata=(upstream_method=='GET' and
            re.fullmatch(r'/montara/session/[a-f0-9]{12}/local-plan',upstream_path))
        # The host broker resolves this exact registered alias before opening it.
        # Do not recover the complete Mixer directory for each track.
        # The real isolated worker has no S3 credentials or R2 client.
        worker_track_recovery=(upstream_method=='GET' and
            re.fullmatch(r'/montara/mix/[a-f0-9]{12}/track/[^/]+',upstream_path))
        audition_prepare=(upstream_method=='POST' and
            re.fullmatch(r'/montara/session/[a-f0-9]{12}/mix-preview',upstream_path))
        if audition_prepare and (not isinstance(value,dict) or set(value)-{'song','background'} or
                type(value.get('song')) is not int or not 1<=value['song']<=30 or
                type(value.get('background',False)) is not bool):
            return jsonify(error='Invalid listening preview request'),400
        worker_shot_recovery=(upstream_method=='GET' and (
            (upstream_path=='/api/v1/edit/shot' and re.fullmatch(r'index=[0-9]{1,4}',query)) or
            (upstream_path=='/api/v1/edit/shot/frame' and re.fullmatch(
                r'index=[0-9]{1,4}&choice=[0-9]{1,4}&revision=[a-f0-9]{20}',query))))
        worker_thumbnail_recovery=(upstream_method=='GET' and
            re.fullmatch(r'/api/v1/wizard/review/thumbnail/(?:assets-v2|[a-f0-9]{16,128})/[A-Za-z0-9_.-]{1,180}\.jpg',upstream_path))
        worker_session_recovery=(upstream_method=='GET' and
            (re.fullmatch(r'/montara/session/[a-f0-9]{12}/(?:waveform|result/[1-9][0-9]{0,3}|mix-preview(?:/result/[1-9][0-9]{0,3})?)',upstream_path) or upstream_path in ('/montara/logo','/montara/branding')))
        review_status_metadata=(upstream_method=='GET' and upstream_path=='/api/v1/wizard/review'
            and re.fullmatch(r'render=0(?:&shot=[0-9]{1,5})?',query))
        ready_review_media=(upstream_method=='GET' and kind=='review-media' and
            re.fullmatch(r'/api/v1/wizard/review/preview/[0-9]{1,5}',upstream_path) and
            re.fullmatch(r'v=[a-f0-9]{8}&ready=1',query))
        # These handlers read persistent owner-local documents, never media.
        # Session, CSRF, generation, project-path and worker guards still run.
        editor_control_metadata=(
            (upstream_method=='GET' and not query and upstream_path in (
                '/api/v1/project','/api/v1/wizard/projects','/api/v1/wizard/status','/api/v1/wizard/editor-state')) or
            (upstream_method=='GET' and upstream_path=='/api/v1/edit/timeline' and query=='kind=music') or
            (upstream_method=='POST' and kind=='editor-state' and not query))
        photo_pack=re.match(r'/montara/push/packs/([a-f0-9]{32})(?:/|$)',upstream_path)
        photo_operation=kind=='photo-import' or bool(photo_pack)
        photo_status=bool(photo_pack and upstream_method=='GET' and upstream_path.endswith('/'+photo_pack[1]))
        metadata_only=photo_status or kind=='photo-import' or editor_control_metadata or ready_review_media or review_status_metadata or session_status_metadata or save_mix_metadata or session_controls_metadata or session_plan_metadata or project_delete or (upstream_method=='GET' and
            re.fullmatch(r'/montara/(?:session|mix)/[a-f0-9]{12}',upstream_path))
        recovered_active=None
        try:
            if media_worker is not None:
                # A Music job has its own registered root. The active video
                # project is not an input/output of that independent job.
                product_job=re.match(r'/montara/(?:mix|master|session)/[a-f0-9]{12}(?:/|$)',upstream_path)
                explicit_project=(upstream_path=='/api/v1/wizard/projects/open' or
                    (upstream_path=='/api/v1/wizard/status' and 'project_id' in parse_qs(query)))
                upload_operation=upstream_path=='/montara/uploads' or upstream_path.startswith('/montara/uploads/')
                references=[] if product_job or photo_operation or explicit_project or upload_operation or (upstream_method=='POST' and upstream_path=='/montara/mix') else ['@active']
                # A resumable upload may be complete but cold in R2, even
                # when no project references it. The route has already passed
                # the exact upload-id, method, Owner and generation checks.
                # Restore only this upload's registered directory, never the
                # entire Uploads tree or a path supplied in the request body.
                if kind == 'upload-finish':
                    upload = re.fullmatch(r'/montara/uploads/([a-f0-9]{32})/finish', upstream_path)
                    if upload:
                        references.append('Uploads/' + upload[1])
                def cloud_references(value):
                    if isinstance(value,str) and value.startswith('/var/lib/'):references.append(value)
                    elif isinstance(value,dict):
                        for key,item in value.items():cloud_references(key);cloud_references(item)
                    elif isinstance(value,list):
                        for item in value:cloud_references(item)
                if isinstance(body,bytes) and request.mimetype=='application/json':cloud_references(json.loads(body))
                for values in parse_qs(query).values():
                    for value in values:
                        if value.startswith('/var/lib/'):references.append(value)
                match=re.match(r'/montara/(mix|master|session)/([a-f0-9]{12})(?:/|$)',upstream_path)
                if match:references.append({'mix':'Mixer','master':'Mastering','session':'Sessions'}[match[1]]+'/'+match[2])
                if photo_pack and not photo_status:references.append('PushPacks/'+photo_pack[1])
                audio_project=re.fullmatch(r'/montara/mix/projects/([a-f0-9]{32})',upstream_path)
                if audio_project:references.append('AudioProjects/'+audio_project[1]+'.json')
                if upstream_path=='/montara/music' or upstream_path.startswith('/montara/music/'):references.append('library')
                if worker_shot_recovery or worker_thumbnail_recovery:
                    references=['@read:'+upstream_path+('?' + query if query else '')]
                elif worker_track_recovery or worker_session_recovery:
                    read_query=('?'+query if (worker_track_recovery and query=='format=wav') or
                                (upstream_path.endswith('/mix-preview') and re.fullmatch(r'song=[1-9][0-9]{0,3}',query)) else '')
                    references=['@read:'+upstream_path+read_query]
                elif audition_prepare:
                    references=['@read:'+upstream_path+'?prepare=1&song='+str(value['song'])]
                # Reject another Owner's absolute path before any cloud I/O.
                # The root resolver is operator-supplied, never browser input.
                if private_media_root is not None:
                    root = Path(private_media_root(workspace.owner_id))
                    for reference in references:
                        candidate = Path(reference)
                        if not candidate.is_absolute():
                            continue
                        try:
                            relative = candidate.relative_to(root)
                            if any(part in ('.', '..') for part in relative.parts):
                                raise ValueError('Untrusted private reference')
                        except ValueError:
                            return jsonify(error='Private workspace resource forbidden'),403
                if kind in ('shot-patch','shot-preview'):
                    # The validated choice needs this edit's registered sources,
                    # not every historical preview/export under the project.
                    # Validate every supplied absolute reference above FIRST.
                    references=['@read:/api/v1/edit/shot?index='+str(value['index'])]
                # Retirement needs verified metadata/ownership, not recoverable
                # recordings or every historical edit/cache JSON in the folder.
                if not metadata_only:
                    recovered=media_worker(token,csrf,workspace.workspace_id,int(generation),'hydrate',list(dict.fromkeys(references)))
                    if isinstance(recovered,dict):recovered_active=recovered.get('active_project')
            failure_phase="worker_preflight"
            def private_json(method,url,payload=None,*,with_status=False):
                with closing(connect_worker(token,csrf,workspace.workspace_id,int(generation)))as proof:
                    proof.request(method,url,body=json.dumps(payload or {}).encode()if method=="POST"else None,headers={"Content-Type":"application/json"})
                    response=proof.getresponse();data=response.read(_MAX_REPLY+1)
                    if (not with_status and response.status!=200) or len(data)>_MAX_REPLY:raise ValueError("Upload unavailable")
                    document=json.loads(data)
                    if not isinstance(document,dict):raise ValueError("Unexpected private response")
                    return (response.status,document) if with_status else document
            if project_delete:
                for status_path in ('/api/v1/wizard/status','/api/v1/captions/auto-read/status'):
                    state=private_json('GET',status_path)
                    if (state.get('status') in ('running','rendering','queued','detecting','preparing','cancelling') or
                            state.get('background_ingest') or state.get('project_lock')):
                        return jsonify(error='Editor has active work; project deletion postponed'),409
            if kind=="registered-source":
                upload_id,source=registered_upload(value,upstream_path)
                state=private_json("GET","/montara/uploads/"+upload_id)
                if state.get("id")!=upload_id or state.get("complete")is not True:
                    return jsonify(error="Complete this private upload before processing"),409
                document=private_json("POST","/montara/uploads/"+upload_id+"/finish")
                if not completed_source_matches(source,document):
                    return jsonify(error="Source does not belong to this private workspace"),403
            if kind=="product-write" and "project_id"in value:
                active=private_json("GET","/api/v1/wizard/status")
                if active.get("project_path")!=value["project_id"]:
                    return jsonify(error="Reopen this private project before editing"),409
            failure_phase="connect"
            g._montara_stage_connect=time.monotonic()
            with closing(connect_worker(token,csrf,workspace.workspace_id,
                                         int(generation))) as conn:
                g._montara_stage_connected=time.monotonic()
                # Broker authorization retains its short timeout. Only after
                # obtaining the owner-checked FD may a bounded media operation
                # wait for slow upload chunks / local fsync / preview restore.
                # Never widen timeouts for ordinary JSON control-plane RPCs.
                if kind in ("upload-chunk", "upload-finish", "upload-direct", "shot-frame", "native-source", "native-master", "mix-media", "photo-import"):
                    conn.timeout = 95.0 if kind == "upload-finish" and upstream_method == "POST" else 35.0
                    if conn.sock is not None:
                        conn.sock.settimeout(35.0)
                headers={"Cache-Control":"no-store"}
                if body is not None:
                    headers["Content-Type"]=forwarded_content_type if kind=="audio-import" else request.content_type
                    headers["Content-Length"]=str(length)
                if kind=="upload-direct":
                    headers["X-Zucker-Filename"]=request.headers["X-Zucker-Filename"]
                if kind=="upload-chunk":
                    headers["Upload-Offset"]=request.headers["Upload-Offset"]
                if kind=="audio-media" and request.headers.get("Range"):
                    return jsonify(error="Audio range unsupported in private beta"),416
                # A 45s reviewed Mixer audition may take >6s to prepare from
                # 15 stems. The original Owner client defaults to 6s, falsely
                # returning 503 even if the worker later responds 200. Extend
                # ONLY a bounded, owner-checked listen request, never all RPCs.
                if (kind == "session-media" and upstream_method == "GET" and
                        re.fullmatch(r"/montara/session/[a-f0-9]{12}/listen", upstream_path.split("?", 1)[0])):
                    conn.timeout = 75.0
                    if conn.sock is not None:
                        conn.sock.settimeout(75.0)
                # Saved full-song MP3s can exceed the reliable single-response
                # payload of the HTTPS tunnel. Permit only authenticated,
                # tightly bounded byte ranges for this exact Owner song route.
                if (kind == "session-media" and upstream_method == "GET" and
                        (re.fullmatch(r"/montara/session/[a-f0-9]{12}/mix-preview/result/[1-9][0-9]{0,3}", upstream_path) or
                         (query == "download=1" and
                          re.fullmatch(r"/montara/session/[a-f0-9]{12}/result/[1-9][0-9]{0,3}", upstream_path)))):
                    ranged = request.headers.get("Range", "")
                    match = re.fullmatch(r"bytes=([0-9]{1,12})-([0-9]{1,12})", ranged)
                    if (match is None or int(match[2]) < int(match[1]) or
                            int(match[2]) - int(match[1]) >= 2 * 1024 * 1024):
                        return jsonify(error="A bounded audio byte range is required"),416
                    headers["Range"] = ranged
                    conn.timeout = 35.0
                    if conn.sock is not None:
                        conn.sock.settimeout(35.0)
                # Stage GET review?render=1 may generate shot previews before
                # returning JSON. Worker logs show 14.28s HTTP 200 while the
                # default 6s owner socket turned the same call into HTTP 503.
                # Extend ONLY this reviewed, owner-scoped route (render=0/1
                # optionally shot index). Do not change authorization or other
                # control-plane timeouts. Auth + worker generation checks have
                # already completed above.
                if (upstream_method == "GET" and
                        upstream_path.split("?",1)[0] == "/api/v1/wizard/review" and
                        re.fullmatch(r"render=[01](?:&shot=[0-9]{1,5})?", query)):
                    conn.timeout = 75.0
                    if conn.sock is not None:
                        conn.sock.settimeout(75.0)
                # On-demand hover previews are FFmpeg operations; the worker
                # recorded successful HTTP 200 responses after 19–34 s, but
                # the Owner default 6 s returned HTTP 503 first. Only allow
                # the strictly reviewed single-shot video preview endpoint
                # an extended socket read, AFTER authenticated worker lookup.
                if (kind=="review-media" and upstream_method=="GET" and
                        re.fullmatch(r"/api/v1/wizard/review/preview/[0-9]{1,5}",
                                     upstream_path.split("?",1)[0])):
                    conn.timeout=75.0
                    if conn.sock is not None:
                        conn.sock.settimeout(75.0)
                # Review actions are real Engine jobs, not static JSON. With
                # ~305 shots the Engine recorded GET edit/shot 9.8 s,
                # POST review/replace 89.6 s, and GET review 77.3 s, all 200.
                # The owner bridge's default 6 s and prior review 75 s cut
                # these off prematurely. Only exact authenticated routes and
                # narrowly validated query shapes get this longer read window.
                if ((upstream_method=="GET" and upstream_path=="/api/v1/edit/shot" and
                     re.fullmatch(r"index=[0-9]{1,4}",query)) or
                    (upstream_method=="GET" and upstream_path=="/api/v1/edit/timeline" and query=="kind=music") or
                    (upstream_method=="GET" and upstream_path=="/api/v1/edit/shot/frame" and
                     re.fullmatch(r"index=[0-9]{1,4}&choice=[0-9]{1,4}&revision=[a-f0-9]{20}",query)) or
                    (upstream_method=="POST" and upstream_path=="/api/v1/wizard/review/replace" and not query) or
                    (upstream_method=="POST" and kind=="shot-preview" and not query) or
                    (upstream_method=="PATCH" and upstream_path in ("/api/v1/edit/shot","/api/v1/edit/timeline") and not query) or
                    (upstream_method=="GET" and upstream_path=="/api/v1/wizard/review" and
                     re.fullmatch(r"render=[01](?:&shot=[0-9]{1,5})?",query))):
                    conn.timeout=95.0
                    if conn.sock is not None:
                        conn.sock.settimeout(95.0)
                if kind in ("review-media","render-media","mix-media") and request.headers.get("Range"):
                    ranged=request.headers["Range"]
                    if (len(ranged)>80 or
                            re.fullmatch(r"bytes=[0-9]{1,12}-[0-9]{0,12}",
                                         ranged) is None):
                        return jsonify(error="Unsupported private preview range"),416
                    headers["Range"]=ranged
                failure_phase="request"
                conn.request(upstream_method,target,body=body,headers=headers)
                failure_phase="response_headers"
                upstream=conn.getresponse()
                read_limit=(_MAX_PREVIEW if kind in (
                    "render-media","review-media","shot-preview","audio-media","shot-frame","native-master",
                    "native-source","session-media","mix-media") else
                    _MAX_SESSION_JSON if kind=="session-json" else _MAX_REPLY)
                failure_phase="response_body"
                reply=upstream.read(read_limit+1)
                code=upstream.status
                # Diagnostic is an allowlisted category only: no email, tokens,
                # request paths, filenames, track names or raw response in logs.
                if upstream_path == "/montara/session" and upstream_method == "POST" and code == 400:
                    try:
                        rejected=(json.loads(reply).get("error") or {}).get("message")
                    except (ValueError,TypeError,AttributeError):
                        rejected=None
                    categories={
                        "Invalid video session mode.":"video_mode",
                        "Add between 1 and 128 audio tracks.":"track_count",
                        "Invalid audio track.":"track_type",
                        "Choose audio from your own session.":"unavailable_or_outside_owner_root",
                        "Use a different name for each audio track.":"duplicate_track",
                    }
                    # Unclassified failures are not printed or echoed.
                    import logging
                    logging.getLogger("montara.main").warning(
                        "MAIN_SESSION_400_CATEGORY %s",categories.get(rejected,"other"))
                content_type=upstream.getheader("Content-Type","application/json")
                content_range=upstream.getheader("Content-Range")
                accept_ranges=upstream.getheader("Accept-Ranges")
                mix_media_revision=upstream.getheader("X-Montara-Mix-Media")
                g._montara_stage_worker_done=time.monotonic()
            if media_worker is not None and kind=='upload-init' and 200<=code<300:
                registration=json.loads(reply)
                if (registration.get('registered') is True and
                        registration.get('media_available') is False):
                    uid=registration.get('id')
                    if not isinstance(uid,str) or not re.fullmatch('[a-f0-9]{32}',uid):
                        raise ValueError('Invalid completed upload identity')
                    # A cold record is not an orphan. First restore ONLY its
                    # verified Owner catalogue entry. A cloud error must stop
                    # here, not trigger a duplicate allocation.
                    failure_phase='upload_recovery'
                    media_worker(token,csrf,workspace.workspace_id,int(generation),'hydrate',['Uploads/'+uid])
                    registration=private_json('GET','/montara/uploads/'+uid)
                    if registration.get('id')!=uid or registration.get('registered') is not True:
                        raise ValueError('Upload recovery identity changed')
                    if registration.get('media_available') is False:
                        # No usable bytes after exact recovery. Allocate a new
                        # upload with the SAME browser-held proxy metadata.
                        # No deletion, repointing or mutation of the old ID.
                        code,registration=private_json('POST','/montara/uploads',
                            {**value,'recover_unavailable':uid},with_status=True)
                    elif registration.get('media_available') is not True:
                        raise ValueError('Unknown upload recovery state')
                    reply=json.dumps(registration,separators=(',',':')).encode()
            if (upstream_method=='GET' and not query and
                    upstream_path=='/api/v1/wizard/status' and code==200):
                current=json.loads(reply)
                if current.get('status')=='idle' and not current.get('project_path'):
                    # A cold worker still needs the broker-verified saved project.
                    # Recover it once, not before every warm status/document read.
                    if not recovered_active and media_worker is not None:
                        recovered=media_worker(token,csrf,workspace.workspace_id,int(generation),'hydrate',['@active'])
                        if isinstance(recovered,dict):recovered_active=recovered.get('active_project')
                    if recovered_active:
                        private_json('POST','/api/v1/wizard/projects/open',{'path':recovered_active})
                        reply=json.dumps(private_json('GET',target)).encode()
        except (OSError,ValueError,TimeoutError,RuntimeError,HTTPException) as exc:
            import logging
            logging.getLogger("montara.private_gateway").warning(
                "PRIVATE_EDITOR_FAILURE phase=%s category=%s",failure_phase,type(exc).__name__)
            return jsonify(error="Private original editor unavailable"),503
        if (media_worker is not None and code==200 and upstream_method=='POST' and upstream_path=='/montara/mix'):
            try:
                document=json.loads(reply)
                if document.get('analysis_cache_hit') is True and document.get('status')=='ready':
                    from urllib.parse import quote
                    job_id=document['id'];tracks=document['plan']['tracks']
                    if not re.fullmatch('[a-f0-9]{12}',job_id) or not 1<=len(tracks)<=128:
                        raise ValueError('Invalid Mixer plan')
                    reads=['@read:/montara/mix/'+job_id+'/track/'+quote(track['file'],safe='') for track in tracks]
                    # Recover the current requested preview as one bounded batch,
                    # not fourteen redundant catalogue scans/serial R2 requests.
                    for start in range(0,len(reads),32):
                        media_worker(token,csrf,workspace.workspace_id,int(generation),'hydrate',reads[start:start+32])
            except Exception:return jsonify(error='Private Mixer previews unavailable; retry.'),503
        if (media_worker is not None and 200<=code<300 and upstream_path=='/api/v1/wizard/result'
                and (not request.headers.get('Range') or request.headers['Range'].startswith('bytes=0-'))):
            try:
                # Downloading one finished MP4 must not checkpoint every old
                # preview/cache in the project. That synchronous scan queued
                # other requests behind thousands of unrelated R2 HEADs.
                current=private_json('GET','/api/v1/wizard/status')
                output=(current.get('result') or {}).get('path')
                project=current.get('project_path')
                if not isinstance(output,str) or not isinstance(project,str):
                    raise ValueError('Missing private result identity')
                relative=Path(output).relative_to(Path(project))
                if (not relative.parts or any(p in ('.','..') for p in relative.parts)
                        or Path(output).suffix.lower()!='.mp4'):
                    raise ValueError('Invalid private result identity')
                if private_media_root is not None:
                    Path(project).relative_to(Path(private_media_root(workspace.owner_id)))
                media_worker(token,csrf,workspace.workspace_id,int(generation),'archive',[output])
            except Exception:return jsonify(error='Private cloud render could not be saved; retry.'),503
        if media_worker is not None and project_delete and 200<=code<300:
            try:
                document=json.loads(reply)
                if upstream_path=='/api/v1/wizard/projects/delete':
                    if document.get('deleted')!=value.get('path'):raise ValueError('Wrong deleted project')
                    retired=value['path']
                    # Only local exports actually moved by the original handler
                    # need archiving. Cold receipts remain protected on retirement.
                    kept=document.get('kept_exports',[])
                    if not isinstance(kept,list):raise ValueError('Invalid kept exports')
                    # Engine preserves every export-sidecar (including recipe
                    # JSON) in the local Exports shelf. The R2 media operation
                    # accepts only audiovisual files, not sidecar metadata.
                    # Validate all paths first; never pass an arbitrary path
                    # to the broker or retire a project after a bad reply.
                    from urano.r2_private_s3 import PrivateR2S3Storage
                    archive=[]
                    for item in kept:
                        if not isinstance(item,str):raise ValueError('Invalid kept export')
                        path=Path(item)
                        if not path.is_absolute() or '..' in path.parts:
                            raise ValueError('Invalid kept export path')
                        if private_media_root is not None:
                            relative=path.relative_to(Path(private_media_root(workspace.owner_id))/'Exports')
                            if len(relative.parts)!=2:raise ValueError('Invalid export shelf path')
                        if path.suffix.lower() in PrivateR2S3Storage._MEDIA_SUFFIXES:
                            archive.append(item)
                    for start in range(0,len(archive),32):
                        media_worker(token,csrf,workspace.workspace_id,int(generation),'archive',archive[start:start+32])
                else:
                    identifier=upstream_path.split('/')[-2]
                    if document.get('deleted')!=identifier:raise ValueError('Wrong deleted audio project')
                    retired='AudioProjects/'+identifier+'.json'
                media_worker(token,csrf,workspace.workspace_id,int(generation),'retire-project',[retired])
            except Exception:
                return jsonify(error='Project was retired locally; private cloud retirement could not be confirmed.'),503
        # public(Session) strips result paths and only exposes existing
        # preview inputs. A terminal status poll creates no audiovisual
        # output; rearchiving those inputs adds R2 work to every done poll.
        # Actual uploads/outputs and broker closure retain their barriers.
        if media_worker is not None and not project_delete and not save_mix_metadata and not session_status_metadata and not session_controls_metadata and not session_plan_metadata and not mixer_analysis_metadata and 200<=code<300 and kind in ('upload-finish','upload-direct','audio-import','json','session-json','product-write') and content_type.startswith('application/json'):
            saved=[]
            def completed_media(value):
                if isinstance(value,str) and value.startswith('/var/lib/') and re.search(r'\.(?:mp4|mov|webm|wav|mp3|flac|ogg|opus|wv|m4a|aif|aiff)$',value,re.I):saved.append(value)
                elif isinstance(value,dict):
                    for item in value.values():completed_media(item)
                elif isinstance(value,list):
                    for item in value:completed_media(item)
            try:
                document=json.loads(reply)
                if upstream_path=='/montara/mix/projects' and upstream_method=='POST':
                    # The existing save reply is intentionally metadata-only.
                    # Archive the saved, server-validated source references,
                    # not the untrusted POST body or only the small reply.
                    saved_id=document.get('id') if isinstance(document,dict)else None
                    if not isinstance(saved_id,str)or not re.fullmatch(r'[a-f0-9]{32}',saved_id):
                        raise ValueError('Saved audio project identity unavailable')
                    saved_project=private_json('GET','/montara/mix/projects/'+saved_id)
                    completed_media({'sources':saved_project.get('sources'),
                                     'master_path':saved_project.get('master_path')})
                if (kind in ('upload-finish','upload-direct') or upstream_method in ('POST','PATCH') or
                        isinstance(document,dict) and document.get('status')in ('done','completed')):
                    # draft returns {project_id, project: snapshot}; the
                    # snapshot contains historical/derived references, not
                    # files produced by this request. Preserve the response,
                    # but do not submit that metadata envelope as new media.
                    # Any separate result/output still requires real archival.
                    media_document = ({key:value for key,value in document.items() if key != 'project'}
                                      if upstream_path == '/api/v1/wizard/draft' and isinstance(document,dict)
                                      else document)
                    completed_media(media_document)
                    # Stills are verified by the ordinary Engine importer. Only
                    # archive typed upload results, not arbitrary image paths
                    # in metadata, and retain the existing Owner-root proof.
                    if kind in ('upload-finish','upload-direct') and isinstance(document,dict):
                        for item in document.get('photos') or []:
                            if not isinstance(item,dict) or item.get('media_kind')!='photo':continue
                            path=item.get('path')
                            if isinstance(path,str) and path.startswith('/var/lib/') and re.search(r'\.(?:jpg|jpeg|png|webp)$',path,re.I):
                                saved.append(path)
                for start in range(0,len(saved),32):
                    media_worker(token,csrf,workspace.workspace_id,int(generation),'archive',list(dict.fromkeys(saved[start:start+32])))
            except Exception:
                return jsonify(error='Private cloud result could not be saved; retry. No local fallback.'),503
        # The private photo job publishes only its own completed files. A
        # ready status is not returned until the Owner's R2 archive confirms it.
        if photo_pack and media_worker is not None and 200<=code<300 and content_type.startswith('application/json'):
            try:
                photo_doc=json.loads(reply)
                if isinstance(photo_doc,dict) and photo_doc.get('private_photo') and photo_doc.get('id')==photo_pack[1] and photo_doc.get('status')=='ready' and not any(r.get('render',{}).get('status') in ('queued','running') for r in photo_doc.get('reels',[])):
                    paths=['PushPacks/'+photo_pack[1]+'/pack.json',
                           'PushPacks/'+photo_pack[1]+'/photo-story.mp4',
                           'PushPacks/'+photo_pack[1]+'/preview.mp4']
                    paths.extend('PushPacks/'+photo_pack[1]+'/reel-'+r['id']+'.mp4'
                                 for r in photo_doc.get('reels',[]) if r.get('render',{}).get('status')=='ready' and r.get('id')=='1')
                    # Archive original upload files as well, on the owner's scope.
                    paths.append('PushPacks/'+photo_pack[1]+'/inputs')
                    result=media_worker(token,csrf,workspace.workspace_id,int(generation),'archive',paths)
                    if not isinstance(result,dict) or result.get('ok') is not True:
                        raise ValueError('Private archive not confirmed')
            except Exception:
                return jsonify(error='Private photo reel storage could not be confirmed; retry.'),503
        empty_chunk_response=(
            kind=="upload-chunk" and 200<=code<300 and not reply)
        empty_delete_response=(
            request.method=="DELETE" and 200<=code<300 and not reply)
        media_type=content_type.split(";",1)[0].lower().strip()
        binary_media=(
            kind in ("render-media","review-media","shot-preview","audio-media","shot-frame","native-master",
                     "native-source","session-media","mix-media") and 200<=code<300 and
            media_type in (("audio/webm","audio/ogg","audio/mpeg",
                            "application/zip","audio/wav","audio/x-wav",
                            "audio/wave") if kind in ("session-media","mix-media") else
                           ("image/jpeg",) if kind=="shot-frame" else
                           ("video/mp4","application/octet-stream") if kind in ("native-source","render-media","shot-preview") else
                           ("audio/mpeg","audio/mp4","audio/wav","audio/x-wav",
                            "audio/wave","audio/aiff","audio/x-aiff",
                            "audio/flac","audio/ogg","audio/opus",
                            "application/octet-stream") if kind=="native-master" else
                           ("image/jpeg","image/png","image/webp",
                           "video/mp4","application/octet-stream") if kind=="review-media"
                           else ("audio/wav","audio/x-wav","audio/wave","audio/mpeg",
                                 "audio/mp4","audio/aiff","audio/x-aiff","audio/flac",
                                 "audio/ogg","audio/opus","application/octet-stream")))
        limit=(_MAX_PREVIEW if kind in ("render-media","review-media","shot-preview","audio-media",
                "shot-frame","native-master","native-source","session-media",
                "mix-media") else
               _MAX_SESSION_JSON if kind=="session-json" else _MAX_REPLY)
        if kind in ("session-media","mix-media") and len(reply)>limit:
            return jsonify(error="Session preview or download exceeds private media limit"),413
        if (len(reply)>limit or not 100<=code<=599 or
                (not content_type.lower().startswith("application/json")
                 and not empty_chunk_response and not empty_delete_response
                 and not binary_media) or
                any(c in content_type for c in "\r\n")):
            return jsonify(error="Unexpected native worker response"),503
        # H4 offers a smaller, still worker-valid proxy chunk to avoid
        # long single-request uploads across Cloudflare/Tunnel. The original
        # Chema worker accepts any chunk <= its advertised maximum. Keep the
        # authoritative received offset, identity and completion unchanged.
        # This applies equally to initial, resumed and limit responses.
        if 200<=code<300 and media_type=="application/json" and (
            kind in ("upload-init","upload-limits") or
            (request.method=="GET" and
             re.fullmatch(r"/montara/uploads/[a-f0-9]{32}",path))):
            try:
                payload=json.loads(reply)
                if not isinstance(payload,dict):
                    raise ValueError("Not an upload JSON object")
                field=("chunk_bytes" if kind=="upload-limits"
                       else "chunk_size")
                advertised=payload.get(field)
                if type(advertised) is not int or not 0<advertised<=16*1024**2:
                    raise ValueError("Unexpected chunk negotiation")
                payload[field]=min(advertised,4*1024**2)
                reply=json.dumps(payload,separators=(",",":")).encode()
            except (ValueError,TypeError):
                return jsonify(error="Invalid native upload negotiation"),503
        if kind=="caption-read-status" and 200<=code<300 and media_type=="application/json":
            try:
                result=json.loads(reply)
                if not isinstance(result,dict):raise ValueError("Invalid read status")
                result["available_models"]=sorted(set(os.environ.get("MONTARA_JM_WHISPER_MODELS","small").split(",")) & {"small","medium"})
                reply=json.dumps(result,separators=(",",":")).encode()
            except (ValueError,TypeError):
                return jsonify(error="Invalid Whisper status"),503
        response=Response(reply,status=code,content_type=content_type)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Montara-Engine-Generation"]=generation
        # This flag is set ONLY after receiving a validated Engine HTTP
        # response. All locally generated errors remain owner-gateway.
        if code in (409,503):
            response.headers["X-Montara-Stage-Origin"]="engine"
        if binary_media and code==206 and content_range and re.fullmatch(
                r"bytes [0-9]+-[0-9]+/[0-9]+",content_range):
            response.headers["Content-Range"]=content_range
        if (binary_media and code in (200,206) and
                re.fullmatch(r'/montara/session/[a-f0-9]{12}/mix-preview/result/[1-9][0-9]{0,3}',upstream_path)
                and re.fullmatch(r'[a-f0-9]{64}',mix_media_revision or '')):
            response.headers['X-Montara-Mix-Media']=mix_media_revision
        if binary_media and accept_ranges=="bytes":
            response.headers["Accept-Ranges"]="bytes"
        return response

    return bp
