"""Local product bridge to the unchanged JM HTTP worker, not a public gateway."""
from contextlib import contextmanager
import json
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError
from uuid import uuid4

from montara_core.domain.jobs import TransitionError
from montara_core.adapters.sqlite_product import ProductStoragePending
from urano.commercial_catalog import PLANS, within_production_quota, within_cloud_upload
from urano.commercial_pilot_queue import POLICY

ROOT=Path(__file__).resolve().parents[1]


def commercial_policy(plan,kind,recipe,counts):
    if plan not in PLANS:raise TransitionError("plan unavailable")
    p=PLANS[plan];duration=recipe["duration_ms"]/1000
    if kind=="mixer":
        if "mixer_full" not in p.features:raise TransitionError("full Mixer requires a paid plan")
    else:
        if recipe["quality"]>p.max_output_short_edge:
            raise TransitionError("resolution exceeds plan")
        if kind=="push" and (not 20<=duration<=p.max_reel_seconds or plan=="free" and duration!=30):
            raise TransitionError("reel duration exceeds plan")
        if kind=="stage" and duration>p.max_stage_seconds:
            raise TransitionError("stage duration exceeds plan")
        if not within_production_quota(plan,kind,push_used=counts.get("push",0),stage_used=counts.get("stage",0)):
            raise TransitionError("production allowance reached")
    edit=recipe.get("edit",{})
    required=set()
    for shot in edit.get("shots",[]):
        if "swap" in shot:required.add("swap")
        if "framing" in shot:required.add("manual_zoom")
        if "movement" in shot:required.add("camera_motion_edit")
    if "captions" in edit:required.add("captions")
    if not required<=p.features:raise TransitionError("editor feature exceeds plan")
    return POLICY[plan]


def storage_policy(plan,size,project_bytes,account_bytes):
    return within_cloud_upload(plan,file_bytes=size,project_bytes=project_bytes,account_bytes=account_bytes)


def probe(path, *, workspace=None):
    from urano.worker_media_execution import run_media

    result = run_media(
        ["ffprobe", "-v", "error",
         "-show_format", "-show_streams",
         "-of", "json", str(path)],
        workspace=workspace,
        timeout=30,
        capture=True,
    )

    data = json.loads(result.stdout)
    streams=data.get("streams",[])
    videos=[s for s in streams if s.get("codec_type")=="video" and not s.get("disposition",{}).get("attached_pic")]
    audio=[s for s in streams if s.get("codec_type")=="audio"]
    formats=set(data.get("format",{}).get("format_name","").split(","))
    still=bool(videos and not audio and formats & {"image2","jpeg_pipe","png_pipe","webp_pipe"})
    if still:
        kind="photo";duration=0
    else:
        kind="video" if videos else "audio" if audio else None
        duration=float(data.get("format",{}).get("duration",0))
        if not kind or not math.isfinite(duration) or duration<=0:raise ValueError("unsupported or invalid timed media")
    # Select a canonical extension from the probed container, not the name.
    if still:
        codec=videos[0].get("codec_name")
        suffix={"mjpeg":"jpg","png":"png","webp":"webp"}.get(codec)
    elif formats & {"mov","mp4","m4a","3gp","3g2","mj2"}:suffix="mp4" if videos else "m4a"
    elif "wav" in formats:suffix="wav"
    elif "mp3" in formats:suffix="mp3"
    elif "flac" in formats:suffix="flac"
    elif "ogg" in formats:suffix="ogg"
    elif formats & {"matroska","webm"}:suffix="webm"
    elif "aac" in formats:suffix="aac"
    else:suffix=None
    if not suffix:raise ValueError("unsupported media container")
    return kind,suffix,round(duration*1000),videos,audio


def import_local_source(store,source_root,owner,project,original):
    """Explicit local file input only. Copy, probe bytes, register under Core."""
    from urano.worker_ingress_probe import inspect_media
    source_root=Path(source_root).resolve(strict=True)
    # Verify project and identity before copying bytes.
    if store.find_project(owner,project) is None:raise ValueError("project not available")
    original=Path(original).resolve(strict=True)
    if not original.is_file() or original.stat().st_size>64*1024*1024:
        raise ValueError("lab input exceeds bounded local copy")
    store.check_product_upload(owner,project,original.stat().st_size)
    kind,suffix,duration,*_=inspect_media(original)
    source=str(uuid4());folder=source_root/project/source
    folder.mkdir(mode=0o700,parents=True)
    name="source."+suffix;target=folder/name
    shutil.copyfile(original,target)
    try:
        # Probe the actual new copy too; source remains unchanged.
        if inspect_media(target)[:3]!=(kind,suffix,duration):raise ValueError("source changed during copy")
        return store.register_product_source(owner,project,source,name,kind,duration)
    except ProductStoragePending:
        raise
    except BaseException:
        if any(x["role"]=="source" and x["locator"]==f"{project}/{source}/{name}" for x in store.pending_remote_objects()):
            raise ProductStoragePending("source requires reconciliation")
        shutil.rmtree(folder)
        raise


class Worker:
    def __init__(self,base,*,socket_path=None):
        self.base=base
        self.socket_path=socket_path
        self.opener=build_opener(ProxyHandler({}))
    def request(self,path,method="GET",body=None,raw=None,headers=None,timeout=60):
        h=dict(headers or {})
        if body is not None:
            raw=json.dumps(body).encode();h["Content-Type"]="application/json"
        if self.socket_path is not None:
            return self._unix_request(path,method,raw,h,timeout)
        try:
            with self.opener.open(Request(self.base+path,data=raw,headers=h,method=method),timeout=timeout) as response:
                result=response.read(128*1024*1024+1)
                if len(result)>128*1024*1024:raise RuntimeError("bounded worker response exceeded")
                return result
        except HTTPError as e:
            raise RuntimeError(f"worker {method} {path}: {e.code} {e.read(1500).decode(errors='replace')}") from None
    def _unix_request(self,path,method,raw,headers,timeout):
        from urano.worker_unix_http import UnixHTTPConnection
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("invalid worker request path")
        conn=UnixHTTPConnection(self.socket_path,timeout=timeout)
        try:
            conn.request(method,path,body=raw,headers=headers)
            with conn.getresponse() as response:
                if not 200 <= response.status < 300:
                    detail=response.read(1500).decode(errors="replace")
                    raise RuntimeError(
                        f"worker {method} {path}: {response.status} {detail}"
                    )
                result=response.read(128*1024*1024+1)
                if len(result)>128*1024*1024:
                    raise RuntimeError("bounded worker response exceeded")
                return result
        finally:
            conn.close()

    def json(self,path,method="GET",body=None,**kwargs):
        return json.loads(self.request(path,method,body,**kwargs))
    def wait(self,path,ready,limit=300):
        until=time.monotonic()+limit
        while time.monotonic()<until:
            result=self.json(path)
            status=result.get("status")
            if status in ready:return result
            if status in ("failed","cancelled","error"):raise RuntimeError(f"worker failed at {path}: {result.get('error') or result.get('message') or result}")
            time.sleep(.25)
        raise TimeoutError(f"worker timeout at {path}: {result}")
    def upload(self,path,name):
        # The already-authorized Core file is streamed to the isolated engine,
        # never materialized as an unbounded Python bytes object.
        with path.open("rb") as stream:
            doc=self.json("/api/v1/wizard/upload","POST",raw=stream,headers={
                "Content-Type":"application/octet-stream","X-Zucker-Filename":name,
                "Content-Length":str(path.stat().st_size)},timeout=300)
        records = [
            r
            for k in ("photos", "videos", "master", "songs")
            for r in doc.get(k, [])
            if isinstance(r, dict)
            and isinstance(r.get("path"), str)
            and Path(r["path"]).name == name
        ]

        if len(records) != 1:
            raise RuntimeError("worker media registration failed")

        return records[0]["path"]


class WorkerScopeUnverified(RuntimeError):
    pass


@contextmanager
def isolated_worker(work):
    work.mkdir(mode=0o700,parents=True,exist_ok=True)
    home=work/"home";home.mkdir();data=work/"data";data.mkdir(exist_ok=True)
    log=work/"worker.log"
    allowed_env = {
        key: value
        for key, value in os.environ.items()
        if key in {
            "PATH", "LANG", "LC_ALL", "LC_CTYPE",
            "SYSTEMROOT", "WINDIR",
        }
    }
    env=dict(allowed_env,HOME=str(home),ZUCKER_DATA_ROOT=str(data),
        NUMBA_CACHE_DIR=str(work/"numba"),MPLCONFIGDIR=str(work/"mpl"),
        PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2")
    for name in list(env):
        if name.startswith(("MONTARA_CORE_","STRIPE_","AWS_","CLOUDFLARE_")) or name=="MONTARA_SESSION_TOKEN":env.pop(name,None)
    production = os.environ.get("MONTARA_MAIN_PRODUCTION") == "1"
    if ROOT.resolve() == Path("/opt/montara-main/runtime/product").resolve():
        production = True
    socket_path = work / "engine.sock"
    if production:
        import platform
        if platform.system() != "Linux":
            raise RuntimeError("MAIN requires Linux sandbox")
        launcher = Path("/opt/montara-main/runtime/production/scripts/launch_sandbox_worker.py")
        if not launcher.is_file():
            raise RuntimeError("Mandatory sandbox launcher missing")
        if socket_path.exists() or socket_path.is_symlink():
            raise RuntimeError("Unexpected worker socket")
        command = [sys.executable, str(launcher), str(work.resolve())]
    else:
        command = [sys.executable, str(ROOT/"app.py"), "--host", "127.0.0.1", "--port", "0", "--data", str(data), "--no-samples"]
    with log.open("wb") as fd:
        proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=fd, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            for _ in range(480 if production else 160):
                if proc.poll() is not None:
                    raise RuntimeError("isolated worker failed to start")
                if production:
                    if socket_path.is_socket():
                        peer = Worker("http://localhost", socket_path=socket_path)
                        peer.request("/")
                        break
                else:
                    match = re.search(r"Running on http://127\.0\.0\.1:(\d+)", log.read_text(errors="replace"))
                    if match:
                        peer = Worker("http://127.0.0.1:" + match[1])
                        peer.request("/")
                        break
                time.sleep(.25)
            else:
                raise RuntimeError("isolated worker startup timeout")
            yield peer
        finally:
            # Always stop the entire isolated worker group before releasing Core.
            try:
                try:os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=10)
                # Parent exit is not proof that the entire worker group exited.
                # Kill surviving group members, then require group disappearance.
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                for _ in range(50):
                    try:os.killpg(proc.pid,0)
                    except ProcessLookupError:break
                    time.sleep(.1)
                else:raise WorkerScopeUnverified("worker group not proved stopped")
            except (OSError,subprocess.TimeoutExpired) as exc:
                raise WorkerScopeUnverified("worker group not proved stopped") from exc


def exact_push_duration(path, target_ms, work):
    """Remove a mux-only excess frame without recutting the selected music.
    Whole-second recipes fit the Engine's 30fps grid. Verify both stream clocks.
    """
    from urano.worker_media_execution import run_media

    if target_ms%1000:return
    _,_,duration,video,audio=probe(path, workspace=work)
    def clock(stream):
        return round(float(stream["duration"])*1000)
    if not video or not audio:raise RuntimeError("missing loop streams")
    if all(clock(x)==target_ms for x in (video[0],audio[0])) and duration==target_ms:return
    if not all(target_ms<=clock(x)<=target_ms+70 for x in (video[0],audio[0])):
        raise RuntimeError("unexpected loop stream duration")
    target=f"{target_ms/1000:.3f}"
    out=work/"exact-loop.mp4"
    run_media(["ffmpeg","-v","error","-nostdin","-y","-i",str(path),"-t",target,
        "-map","0:v:0","-map","0:a:0","-c:v","copy","-af",f"atrim=duration={target},asetpts=PTS-STARTPTS",
        "-c:a","aac","-b:a","256k","-movflags","+faststart",str(out)],workspace=work,timeout=120)
    _,_,duration,video,audio=probe(out, workspace=work)
    if duration!=target_ms or not all(clock(x)==target_ms for x in (video[0],audio[0])):
        # Caption burn can change the encoded frame reorder; stream copy then
        # retains one frame past the cut. Trim decoded video only, preserving
        # the same exact audio phrase, without moving the loop boundaries.
        run_media(["ffmpeg","-v","error","-nostdin","-y","-i",str(path),"-map","0:v:0","-map","0:a:0",
            "-vf",f"trim=duration={target},setpts=PTS-STARTPTS","-c:v","libx264","-preset","veryfast","-crf","18",
            "-af",f"atrim=duration={target},asetpts=PTS-STARTPTS","-c:a","aac","-b:a","256k",
            "-movflags","+faststart",str(out)],workspace=work,timeout=180)
        _,_,duration,video,audio=probe(out, workspace=work)
        if duration!=target_ms or not all(clock(x)==target_ms for x in (video[0],audio[0])):
            raise RuntimeError("loop stream duration not exact")
    os.replace(out,path)


def snapshot_review(work,project_id,paths,sources,*,editor_worker=None):
    from urano.independent_editor import load_editor_plan
    if editor_worker is None:
        project=Path(project_id).resolve(strict=True)
        if not project.is_relative_to((work/"data").resolve()):
            raise RuntimeError("review outside worker")
        normalize=lambda p:str(Path(p).resolve())
    else:
        from pathlib import PurePosixPath
        project=PurePosixPath(project_id)
        if not project.is_absolute() or ".." in project.parts:
            raise RuntimeError("Invalid remote project")
        def normalize(p):
            path=PurePosixPath(p)
            if not path.is_absolute() or ".." in path.parts:
                raise RuntimeError("Invalid remote source")
            return str(path)
    if len(paths)!=len(sources):
        raise RuntimeError("Source count mismatch")
    mapping={normalize(p):src["id"] for p,src in zip(paths,sources)}
    plan=load_editor_plan(work,project,worker=editor_worker)
    shots=[]
    for i,seg in enumerate(plan["segments"]):
        source=mapping.get(normalize(seg.get("source_path") or seg["clip_path"]))
        if not source:raise RuntimeError("review source mismatch")
        shots.append(dict(index=i,source=source,clip_ms=round(seg["clip_start_sec"]*1000),
            start_ms=round(seg["master_start_sec"]*1000),duration_ms=round(seg["duration_sec"]*1000)))
    return {"shots":shots}


def apply_shots(worker,work,project_id,paths,sources,base,edits,*,editor_worker=None):
    current=snapshot_review(work,project_id,paths,sources,editor_worker=editor_worker)
    if current!=base:raise RuntimeError("regenerated edit differs from selected review")
    for change in edits:
        i=change["index"]
        if change.get("swap"):
            result=worker.json("/api/v1/wizard/review/replace","POST",{"rejected":[i]})
            if i not in result.get("replaced",[]):raise RuntimeError("no replacement for selected frame")
            updated=snapshot_review(work,project_id,paths,sources,editor_worker=editor_worker)
            if len(updated["shots"])!=len(current["shots"]) or any(a!=b for j,(a,b) in enumerate(zip(current["shots"],updated["shots"])) if j!=i):
                raise RuntimeError("swap changed another frame")
            if updated["shots"][i]==current["shots"][i]:raise RuntimeError("swap did not change frame")
            if any(updated["shots"][i][k]!=current["shots"][i][k] for k in ("start_ms","duration_ms")):
                raise RuntimeError("swap changed timeline")
            current=updated
        if "framing" in change or "movement" in change:
            shot=worker.json(f"/api/v1/edit/shot?index={i}")
            body=dict(project_id=shot["project_id"],revision=shot["revision"],index=i,choice=0,
                movement=change.get("movement",shot["movement"]),edit_component="framing" if "framing" in change else "movement")
            if "framing" in change:
                if shot["choices"][0]["spherical"]:raise RuntimeError("spherical framing requires its native editor")
                body["flat_framing"]=change["framing"]
            worker.json("/api/v1/edit/shot","PATCH",body)
            after=worker.json(f"/api/v1/edit/shot?index={i}")
            if "framing" in change and any(abs(after["framing"][k]-v)>.001 for k,v in change["framing"].items()):
                raise RuntimeError("framing receipt mismatch")
            if "movement" in change and after["movement"]!=change["movement"]:
                raise RuntimeError("movement receipt mismatch")
            if snapshot_review(work,project_id,paths,sources,editor_worker=editor_worker)!=current:raise RuntimeError("framing changed timeline")
            (work/f"edit-shot-{i}.json").write_text(json.dumps({k:after[k] for k in ("framing","movement")}))
    return current


class ReviewPrepared(Exception):
    def __init__(self,review):
        self.review=review

def native_snapshot_digest(work):
    """Hash the private native project, including its exact plan and inputs."""
    base=work/"data";files=[];size=0
    for path in sorted(base.rglob("*")):
        if path.is_symlink():raise RuntimeError("native workspace symlink")
        if path.is_dir():continue
        if not path.is_file():raise RuntimeError("invalid native workspace entry")
        size+=path.stat().st_size
        if size>2*1024**3 or len(files)>=20000:raise RuntimeError("native workspace bound exceeded")
        with path.open("rb") as f:hash_value=hashlib.file_digest(f,"sha256").hexdigest()
        files.append([str(path.relative_to(base)),path.stat().st_size,hash_value])
    manifest=(work/"native-review.json").read_bytes()
    return hashlib.sha256(json.dumps(files,separators=(",",":")).encode()+manifest).hexdigest()

def clone_native_review(work,original,receipt):
    if original.resolve()!=original or native_snapshot_digest(original)!=receipt:
        raise RuntimeError("approved native project unavailable or changed")
    manifest=json.loads((original/"native-review.json").read_text())
    work.mkdir(mode=0o700,parents=True)
    shutil.copytree(original/"data",work/"data",copy_function=shutil.copy2)
    # The project belongs to the old isolated attempt. Rebase its private
    # absolute references to the new attempt; never rewrite the approved copy.
    old=manifest.get("data_origin",str(original/"data"))
    if not isinstance(old,str) or not Path(old).is_absolute() or Path(old).name!="data" or Path(old).parent.name!=original.name:
        raise RuntimeError("invalid prepared data origin")
    new=str(work/"data")
    for path in (work/"data").rglob("*.json"):
        text=path.read_text()
        if old in text:
            stamp=path.stat()
            path.write_text(text.replace(old,new))
            os.utime(path,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
    project=work/"data"/manifest["project"]
    paths=[str(work/"data"/x) for x in manifest["paths"]]
    if not project.resolve().is_relative_to(work/"data") or any(not Path(x).resolve().is_relative_to(work/"data") for x in paths):
        raise RuntimeError("invalid review handoff")
    return str(project),paths

def render_claim(store,claim,work_root):
    from urano.worker_media_execution import (
        run_media, production_required
    )
    from urano.worker_media_transfer import stage_source, deliver_output
    recipe=claim.document["request"];sources=claim.document["sources"]
    work=Path(work_root).resolve()/claim.attempt.id
    final_review=None
    edit=recipe.get("edit",{})
    try:
        from urano.worker_dispatch import independent_enabled
        native=claim.document.get("native_snapshot")
        reopened=None
        if native and not independent_enabled(claim):
            # Only Core resolves the owner-bound review and its successful attempt.
            reopened=clone_native_review(work,Path(work_root).resolve()/native["attempt"],native["sha256"])
            for src,path in zip(sources,reopened[1],strict=True):
                store.locate_source(claim,src)
                with Path(path).open("rb") as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=src["sha256"]:raise RuntimeError("prepared source changed")
        from urano.worker_dispatch import dispatch_worker, independent_enabled
        direct_mixer=claim.kind=="mixer" and independent_enabled(claim)
        with dispatch_worker(store, claim, work) as worker:
            editor_worker = (
                worker if claim.kind in ("stage", "push")
                and independent_enabled(claim) else None
            )
            if native and editor_worker is not None:
                restored = worker.json(
                    "/internal/worker/restored-native"
                )
                if len(restored["paths"]) != len(sources):
                    raise RuntimeError("Restored source mismatch")

                expected = []

                for src in sources:
                    store.locate_source(claim, src)
                    expected.append(src["sha256"])

                if restored.get("hashes") != expected:
                    raise RuntimeError("Restored source integrity failure")

                reopened = (
                    restored["project"],
                    restored["paths"]
                )

            if direct_mixer:
                from urano.independent_mixer_tracks import prepared_tracks
                paths=prepared_tracks(worker,claim)
            else:
                paths=[]
            pending_sources=[] if direct_mixer or reopened else sources
            for i,src in enumerate(pending_sources):
                path=store.locate_source(claim,src)
                name=f"input-{i+1}"+path.suffix
                if claim.kind=="mixer":
                    # Explicit selected window, PCM transport for existing Mixer.
                    if production_required():
                        path = stage_source(
                            path, work, name, src["sha256"]
                        )
                    pcm=work/f"track-{i+1}.wav"
                    run_media(["ffmpeg","-v","error","-nostdin","-y","-ss",str(recipe["start_ms"]/1000),"-i",str(path),
                        "-t",str(recipe["duration_ms"]/1000),"-map","0:a:0","-ar","48000","-c:a","pcm_s16le",str(pcm)],workspace=work,timeout=120)
                    path=pcm;name=pcm.name
                paths.append(worker.upload(path,name))
            if claim.kind=="mixer":
                mix=worker.json("/montara/mix","POST",{"tracks":paths})
                key=mix["id"]
                ready=worker.wait("/montara/mix/"+key,{"ready"})
                if len(ready["plan"]["tracks"])!=len(paths):raise RuntimeError("Mixer omitted an input")
                names={Path(path).name:src["id"] for path,src in zip(paths,sources)}
                if set(names)!={t["file"] for t in ready["plan"]["tracks"]}:raise RuntimeError("Mixer track identity mismatch")
                by_id={v:k for k,v in names.items()}
                faders={by_id[t["source"]]:t["fader_db"] for t in edit.get("mix",[])}
                mutes={by_id[t["source"]]:t["mute"] for t in edit.get("mix",[])}
                worker.json("/montara/mix/"+key+"/render","POST",{"faders":faders,"mutes":mutes})
                (work/"mixer-edit.json").write_text(json.dumps({"faders":faders,"mutes":mutes}))
                worker.wait("/montara/mix/"+key,{"done"})
                raw=worker.request("/montara/mix/"+key+"/result")
            else:
                if reopened:paths=reopened[1]
                n=len(recipe["visuals"]);visuals=paths[:n];audio=paths[n:]
                platform="reel" if claim.kind=="push" else "youtube"
                body={"name":"Core "+claim.kind,"platform":platform,"master":audio[0],"songs":"","videos":visuals,"audio_paths":audio}
                if reopened:
                    draft={"project_id":reopened[0]}
                    worker.json("/api/v1/wizard/projects/open","POST",{"path":reopened[0]})
                    worker.json("/montara/branding","POST",{"mode":"montara" if claim.plan=="free" else "none"})
                    status={"status":"waiting_review"}
                else:
                    draft=worker.json("/api/v1/wizard/draft","POST",body)
                    body["project_id"]=draft["project_id"]
                    worker.json("/montara/branding","POST",{"mode":"montara" if claim.plan=="free" else "none"})
                    # Preserve selected phrase. The existing Engine implements the locked loop.
                    begin=recipe["start_ms"]/1000;duration=recipe["duration_ms"]/1000
                    body.update(reel_duration_sec=duration,reel_aspect=recipe["aspect"],trim_start_sec=begin,trim_end_sec=begin+duration)
                    if claim.kind=="push":body["locked_loop"]=True
                    worker.json("/api/v1/wizard/start","POST",body)
                    status=worker.wait("/api/v1/wizard/status",{"waiting_review","done","completed"},limit=480)
                if status["status"]=="waiting_review":
                    # Read existing real editor plan before requesting export.
                    review=worker.json("/api/v1/wizard/review?render=0")
                    (work/"review.json").write_text(json.dumps(review,indent=2))
                    final_review=snapshot_review(work,draft["project_id"],visuals,sources[:n],editor_worker=editor_worker)
                    if recipe.get("prepare"):
                        thumbs=[]
                        for item in review["items"][:128]:
                            index=item["index"];url=item.get("thumbnail")
                            if not isinstance(url,str) or not re.fullmatch(r"/api/v1/wizard/review/thumbnail/[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+\.jpg",url):continue
                            try:data=worker.request(url)
                            except RuntimeError:continue
                            if not data.startswith(b"\xff\xd8") or not 0<len(data)<=256*1024:continue
                            target=store.preparation_thumbnail_path(claim,index)
                            target.write_bytes(data)
                            thumbs.append(dict(index=index,sha256=hashlib.sha256(data).hexdigest()))
                        final_review["thumbnails"]=thumbs
                        data=work/"data"
                        if editor_worker is not None:
                            from pathlib import PurePosixPath
                            data=PurePosixPath(
                                "/opt/montara-main/worker-state/jobs"
                            )/claim.attempt.id/"data"
                        (work/"native-review.json").write_text(json.dumps(dict(project=str(Path(draft["project_id"]).relative_to(data)),paths=[str(Path(x).relative_to(data)) for x in paths],data_origin=str(data))))
                        raise ReviewPrepared(final_review)
                    if "review" in edit:
                        final_review=apply_shots(worker,work,draft["project_id"],visuals,sources[:n],claim.document["review_base"],edit.get("shots",[]),editor_worker=editor_worker)
                    worker.json("/api/v1/wizard/review/render","POST",{})
                    worker.wait("/api/v1/wizard/status",{"done","completed"},limit=480)
                if (recipe.get("prepare") or "review" in edit) and final_review is None:raise RuntimeError("native review not available")
                if "captions" in edit:
                    c=edit["captions"]
                    worker.json("/api/v1/captions/burn","POST",{"style":c["style"],"cues":[{"lines":v["lines"],"start":v["start_ms"]/1000,"end":v["end_ms"]/1000} for v in c["cues"]]})
                    raw=worker.request("/api/v1/captions/result")
                else:raw=worker.request("/api/v1/wizard/result")
            final_output = store.output_path(claim)
            output = work / (
                "validated.mp3"
                if claim.kind == "mixer"
                else "validated.mp4"
            )
            temporary=work/("render.mp3" if claim.kind=="mixer" else "render.mp4")
            temporary.write_bytes(raw)
            kind,_,duration,video,audio=probe(temporary, workspace=work)
            if claim.kind=="mixer":
                if kind!="audio" or not audio:raise RuntimeError("Mixer output is not audio")
                shutil.copyfile(temporary,output)
            else:
                if kind!="video" or not video or not audio:raise RuntimeError("video export lacks video/audio")
                w,h=video[0]["width"],video[0]["height"]
                if (recipe["aspect"]=="9:16")!=(h>w):raise RuntimeError("unexpected aspect")
                if min(w,h)<recipe["quality"]:raise RuntimeError("native render below requested resolution")
                if min(w,h)>recipe["quality"]:
                    q=recipe["quality"];scale=f"scale={q}:-2" if w<h else f"scale=-2:{q}"
                    run_media(["ffmpeg","-v","error","-nostdin","-y","-i",str(temporary),"-vf",scale,
                        "-c:v","libx264","-preset","veryfast","-c:a","copy",str(output)],workspace=work,timeout=240)
                else:shutil.copyfile(temporary,output)
            if claim.kind=="push":exact_push_duration(output,recipe["duration_ms"],work)
        # Settlement only after all worker subprocesses have stopped.
        if output.is_symlink() or not output.is_file():
            raise RuntimeError("Invalid worker output")

        if not output.resolve().is_relative_to(work.resolve()):
            raise RuntimeError("Output outside worker")

        _,_,duration,_,_=probe(output, workspace=work)
        run_media(["ffmpeg","-v","error","-xerror","-nostdin","-i",str(output),"-f","null","-"],workspace=work,timeout=180)
        deliver_output(output, final_output, work)
        return store.finish_product(claim,duration_ms=duration,review=final_review)
    except ReviewPrepared as completed:
        # Context manager stopped the native worker before settling the review.
        try:
            if independent_enabled(claim):
                from native_snapshot_controller import transfer_snapshot
                transfer_snapshot(claim.attempt.id)

            completed.review["native_snapshot"]=native_snapshot_digest(work)
            return store.finish_preparation(claim,completed.review)
        except BaseException:
            store.fail_product(claim)
            raise
    except (WorkerScopeUnverified,ProductStoragePending):
        # Keep the Core lease active; no second render until reconciled.
        raise
    except BaseException:
        if any(x["role"]=="artifact" and x["locator"].startswith(f"{claim.project}/{claim.attempt.job_id}/{claim.attempt.id}/") for x in store.pending_remote_objects()):
            raise ProductStoragePending("artifact requires reconciliation")
        store.fail_product(claim)
        raise
