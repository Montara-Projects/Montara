"""Reviewed first Stage media routes for the ORIGINAL Chema browser.

Other Music, Push, Show, native export and preview URLs stay denied until
their separate contract is verified. Never forward a browser-supplied path,
owner, worker generation or arbitrary query through a generic proxy.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlencode

_SETTINGS = frozenset({
    "fillers", "video-light", "camera-types", "camera-subjects", "camera-musicians",
    "camera-roles", "spherical-landmarks", "stage-performers",
})
_UUID = re.compile(r"[a-f0-9]{32}\Z")
_PREVIEW = re.compile(r"/api/v1/wizard/review/preview/[0-9]{1,5}\Z")
_THUMB = re.compile(
    r"/api/v1/wizard/review/thumbnail/(?:assets-v2|[a-f0-9]{16,128})/"
    r"[A-Za-z0-9_.-]{1,180}\Z")
_MAX_QUERY = 2048
# Exact reviewed Owner Uploads path; the Worker independently verifies
# that this source belongs to the currently open project.
_SPHERICAL_UPLOAD = re.compile(
    r"/var/lib/private/(?:montara-h4-jmlab-owners-v1/montara-h4-jmlab-owner-[a-f0-9]{40}|montara-[a-z0-9-]{1,80})/Uploads/[a-f0-9]{32}/"
    r"[^/\\\x00-\x1f\x7f]{1,255}\.(?:mp4|mov|m4v|mkv|webm|avi|insv)\Z",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NativeStageTarget:
    upstream: str
    kind: str  # "json", "upload-init", "upload-chunk", "upload-direct"


def native_stage_route(method: str, path: str, query: str = "") -> NativeStageTarget | None:
    if (not isinstance(method,str) or not isinstance(path,str)
            or not isinstance(query,str) or len(query)>_MAX_QUERY):
        return None
    if path in ("/api/v1/wizard/compose-base", "/api/v1/wizard/result"):
        if method != "GET":
            return None
        try:
            params = parse_qs(query, keep_blank_values=True,
                              strict_parsing=True, max_num_fields=2)
        except ValueError:
            return None
        allowed = {"t", "download_name"} if path.endswith("/result") else {"t"}
        if set(params) - allowed or any(len(v) != 1 for v in params.values()):
            return None
        if "t" in params and not re.fullmatch(r"[0-9]{1,16}", params["t"][0]):
            return None
        if "download_name" in params and not re.fullmatch(
                r"[^/\\\x00-\x1f\x7f]{1,100}\.mp4", params["download_name"][0]):
            return None
        return NativeStageTarget(path + ("?" + urlencode(
            {k: v[0] for k, v in params.items()}) if params else ""), "render-media")
    if path=="/api/v1/wizard/spherical-source-frame":
        if method!="GET" or not query:
            return None
        try:
            params=parse_qs(query,strict_parsing=True,max_num_fields=1)
        except ValueError:
            return None
        if (set(params)!={"source"} or len(params["source"])!=1 or
                not _SPHERICAL_UPLOAD.fullmatch(params["source"][0])):
            return None
        return NativeStageTarget(
            path+"?"+urlencode({"source":params["source"][0]}),"review-media")
    if path=="/api/v1/wizard/spherical-preview":
        if method!="GET" or not query:
            return None
        try:
            params=parse_qs(query,strict_parsing=True,max_num_fields=9)
        except ValueError:
            return None
        allowed={"source","shot","yaw","pitch","fov","roll",
                 "projection_preset","projection_control","time_sec"}
        if (not 2<=len(params)<=9 or set(params)-allowed or "source" not in params or
                any(len(vals)!=1 for vals in params.values()) or
                not _SPHERICAL_UPLOAD.fullmatch(params["source"][0])):
            return None
        for key in ("yaw","pitch","fov","roll","time_sec"):
            if key in params and not re.fullmatch(r"-?[0-9]{1,6}(?:\.[0-9]{1,6})?",params[key][0]):
                return None
        for key in ("shot","projection_preset","projection_control"):
            if key in params and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}",params[key][0]):
                return None
        return NativeStageTarget(path+"?"+urlencode({key:vals[0] for key,vals in params.items()}),"review-media")
    if path.startswith("/api/v1/settings/"):
        key=path.removeprefix("/api/v1/settings/")
        if key in _SETTINGS and method=="POST" and not query:
            return NativeStageTarget(path,"json")
        return None
    if path=="/api/v1/captions/auto-read":
        return NativeStageTarget(path,"caption-read") if method=="POST" and not query else None
    if path=="/api/v1/captions/auto-read/status":
        return NativeStageTarget(path,"caption-read-status") if method=="GET" and not query else None
    if path=="/api/v1/wizard/editor-state":
        return NativeStageTarget(path,"editor-state") if method in ("GET","POST") and not query else None
    if path=="/api/v1/wizard/compose":
        return NativeStageTarget(path,"captions-compose") if method in ("GET","POST") and not query else None
    # Owner worker selects its current project; these JSON reads accept no
    # caller-selected source, project, owner, or background-render action.
    if path in {
        "/montara/show/editor", "/api/v1/show/narrator",
        "/api/v1/show/podcast/plan", "/api/v1/show/story/plan",
        "/api/v1/show/decisions", "/api/v1/show/podcast/program-preview",
        "/api/v1/show/story/program-preview",
    }:
        return NativeStageTarget(path,"json") if method=="GET" and not query else None
    static={
        ("GET","/api/v1/artifacts/sync"):"json",
        ("POST","/api/v1/stages/sync/anchor"):"json",
        ("POST","/api/v1/stages/sync/compare"):"json",
        ("GET","/montara/branding"):"json",
        ("POST","/montara/logo"):"logo-upload",
        ("POST","/montara/branding"):"branding",
        ("POST","/api/v1/wizard/review/replace"):"json",
        ("POST","/api/v1/wizard/review/render"):"json",
        ("POST","/api/v1/wizard/upload"):"upload-direct",
        ("GET","/montara/uploads"):"upload-limits",
        ("POST","/montara/uploads"):"upload-init",
    }
    kind=static.get((method,path))
    if kind is not None:
        return NativeStageTarget(path,kind) if not query else None
    if method=='GET' and path=='/montara/logo':
        if not query or re.fullmatch(r't=[0-9]{1,16}',query):
            return NativeStageTarget(path+('?' + query if query else ''),'review-media')
        return None
    if method=="GET" and path=="/api/v1/wizard/review":
        if not query:
            return NativeStageTarget(path,"json")
        try:
            values=parse_qs(query,keep_blank_values=True,strict_parsing=True,
                            max_num_fields=2)
        except ValueError:
            return None
        if (not set(values) <= {"render","shot"}
                or any(len(v)!=1 for v in values.values())
                or any(k not in values for k in ("render",))
                or values.get("render",["0"])[0] not in ("0","1")
                or ("shot" in values and
                    (not re.fullmatch(r"[0-9]{1,5}",values["shot"][0])))):
            return None
        return NativeStageTarget(path+"?"+urlencode(
            {k:values[k][0] for k in ("render","shot") if k in values}),"json")
    # Only music timeline boundary edits; Engine checks revision and bounds.
    if method=="PATCH" and path=="/api/v1/edit/timeline" and not query:
        return NativeStageTarget(path,"timeline-patch")
    # Exact Stage timeline read for native Chema editor; no arbitrary
    # workspace selection or write-method forwarding.
    if method=="GET" and path=="/api/v1/edit/timeline":
        try:
            args=parse_qs(query,strict_parsing=True,max_num_fields=1)
        except ValueError:
            return None
        if (set(args)=={"kind"} and len(args["kind"])==1
                and args["kind"][0] in ("music","show","podcast","story")):
            return NativeStageTarget(path+"?kind="+args["kind"][0],"json")
        return None
    # Original Chema local-quality export contract. URLs may carry only an
    # owner-scoped saved project path and the signed edit revision.
    if method in ("GET","HEAD") and (path in (
            "/api/v1/edit/native-recipe",
            "/api/v1/edit/native-master") or re.fullmatch(
                r"/api/v1/edit/native-source/[0-9]{1,3}",path)):
        if method=="HEAD" and "/native-source/" not in path:
            return None
        try:
            values=parse_qs(query,strict_parsing=True,max_num_fields=2)
        except ValueError:
            return None
        if (any(len(v)!=1 for v in values.values()) or
                set(values)!=({"project_id"} if path.endswith("native-recipe")
                              else {"project_id","revision"}) or
                not values["project_id"][0].startswith("/") or
                len(values["project_id"][0])>1800 or
                ("revision" in values and not re.fullmatch(
                     r"[a-f0-9]{20}",values["revision"][0]))):
            return None
        return NativeStageTarget(path+"?"+urlencode(
            {k:values[k][0] for k in ("project_id","revision")
             if k in values}),
            "native-recipe" if path.endswith("native-recipe") else
            "native-master" if path.endswith("native-master") else
            "native-source")
    # Original Chema Stage shot editor: bounded index, generation-checked
    # edit revision and explicit camera choice. No arbitrary project query.
    if path=="/api/v1/edit/shot/preview" and method=="POST" and not query:
        return NativeStageTarget(path,"shot-preview")
    if path=="/api/v1/edit/shot":
        if method=="PATCH" and not query:
            return NativeStageTarget(path,"shot-patch")
        if method=="GET":
            try:
                args=parse_qs(query,strict_parsing=True,max_num_fields=1)
            except ValueError:
                return None
            if set(args)=={"index"} and len(args["index"])==1 and re.fullmatch(
                    r"[0-9]{1,4}",args["index"][0]):
                return NativeStageTarget(path+"?"+urlencode(
                    {"index":args["index"][0]}),"json")
        return None
    if method=="GET" and path=="/api/v1/edit/shot/frame":
        try:
            args=parse_qs(query,strict_parsing=True,max_num_fields=3)
        except ValueError:
            return None
        if (set(args)=={"index","choice","revision"} and
                all(len(v)==1 for v in args.values()) and
                re.fullmatch(r"[0-9]{1,4}",args["index"][0]) and
                re.fullmatch(r"[0-9]{1,4}",args["choice"][0]) and
                int(args["choice"][0])<=4095 and
                re.fullmatch(r"[a-f0-9]{20}",args["revision"][0])):
            return NativeStageTarget(path+"?"+urlencode(
                {k:args[k][0] for k in ("index","choice","revision")}),
                "shot-frame")
        return None
    if method=="GET" and path=="/montara/audio":
        if not query or len(query)>_MAX_QUERY:
            return None
        try:
            params=parse_qs(query,keep_blank_values=False,strict_parsing=True,
                            max_num_fields=1)
        except ValueError:
            return None
        if (set(params)!={"path"} or len(params["path"])!=1 or
                not params["path"][0].startswith("/") or
                len(params["path"][0])>1800 or
                any(c in params["path"][0] for c in (chr(0), chr(13), chr(10)))):
            return None
        return NativeStageTarget(path+"?"+urlencode({"path":params["path"][0]}),
                                 "audio-media")
    if method=="GET" and (_PREVIEW.fullmatch(path) or _THUMB.fullmatch(path)):
        if query:
            try:
                params=parse_qs(query,keep_blank_values=True,strict_parsing=True,max_num_fields=2)
            except ValueError:
                return None
            allowed={"v","full","ready"} if _PREVIEW.fullmatch(path) else {"v"}
            if (not params or set(params)-allowed or any(len(v)!=1 for v in params.values()) or
                    ("v" in params and not re.fullmatch(r"[A-Za-z0-9_.-]{0,80}",params["v"][0])) or
                    ("full" in params and params["full"]!=["1"]) or
                    ("ready" in params and (params["ready"]!=["1"] or set(params)!={"v","ready"} or not re.fullmatch(r"[a-f0-9]{8}",params["v"][0])))):
                return None
            return NativeStageTarget(path+"?"+urlencode({k:v[0] for k,v in params.items()}),"review-media")
        return NativeStageTarget(path,"review-media")
    prefix="/montara/uploads/"
    if path.startswith(prefix):
        tail=path[len(prefix):]
        sections=tail.split("/")
        uid=sections[0] if sections else ""
        if not _UUID.fullmatch(uid):
            return None
        if len(sections)==1 and method=="PUT" and not query:
            return NativeStageTarget(path,"upload-chunk")
        if len(sections)==1 and method in ("GET","DELETE") and not query:
            return NativeStageTarget(path,"json")
        if len(sections)==2 and sections[1]=="finish" and method=="POST" and not query:
            return NativeStageTarget(path,"upload-finish")
    return None
