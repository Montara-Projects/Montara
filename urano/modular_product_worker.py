"""Local product bridge to the unchanged JM HTTP worker, not a public gateway."""
from contextlib import contextmanager
import json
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
    return POLICY[plan]


def storage_policy(plan,size,project_bytes,account_bytes):
    return within_cloud_upload(plan,file_bytes=size,project_bytes=project_bytes,account_bytes=account_bytes)


def probe(path):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_format","-show_streams","-of","json",str(path)],timeout=30))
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
    source_root=Path(source_root).resolve(strict=True)
    # Verify project and identity before copying bytes.
    if store.find_project(owner,project) is None:raise ValueError("project not available")
    original=Path(original).resolve(strict=True)
    if not original.is_file() or original.stat().st_size>64*1024*1024:
        raise ValueError("lab input exceeds bounded local copy")
    store.check_product_upload(owner,project,original.stat().st_size)
    kind,suffix,duration,*_=probe(original)
    source=str(uuid4());folder=source_root/project/source
    folder.mkdir(mode=0o700,parents=True)
    name="source."+suffix;target=folder/name
    shutil.copyfile(original,target)
    try:
        # Probe the actual new copy too; source remains unchanged.
        if probe(target)[:3]!=(kind,suffix,duration):raise ValueError("source changed during copy")
        return store.register_product_source(owner,project,source,name,kind,duration)
    except BaseException:
        shutil.rmtree(folder)
        raise


class Worker:
    def __init__(self,base):
        self.base=base
        self.opener=build_opener(ProxyHandler({}))
    def request(self,path,method="GET",body=None,raw=None,headers=None):
        h=dict(headers or {})
        if body is not None:
            raw=json.dumps(body).encode();h["Content-Type"]="application/json"
        try:
            with self.opener.open(Request(self.base+path,data=raw,headers=h,method=method),timeout=60) as response:
                result=response.read(128*1024*1024+1)
                if len(result)>128*1024*1024:raise RuntimeError("bounded worker response exceeded")
                return result
        except HTTPError as e:
            raise RuntimeError(f"worker {method} {path}: {e.code} {e.read(1500).decode(errors='replace')}") from None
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
        doc=self.json("/api/v1/wizard/upload","POST",raw=path.read_bytes(),headers={
            "Content-Type":"application/octet-stream","X-Zucker-Filename":name})
        records=[r for k in ("photos","videos","master","songs") for r in doc.get(k,[]) if isinstance(r,dict) and r.get("path")]
        if len(records)!=1:raise RuntimeError("worker media registration failed")
        return records[0]["path"]


class WorkerScopeUnverified(RuntimeError):
    pass


@contextmanager
def isolated_worker(work):
    work.mkdir(mode=0o700,parents=True)
    home=work/"home";home.mkdir();data=work/"data";data.mkdir()
    log=work/"worker.log"
    env=dict(os.environ,HOME=str(home),ZUCKER_DATA_ROOT=str(data),
        NUMBA_CACHE_DIR=str(work/"numba"),MPLCONFIGDIR=str(work/"mpl"),
        PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="2",OPENBLAS_NUM_THREADS="2")
    env.pop("MONTARA_SESSION_TOKEN",None)
    with log.open("wb") as fd:
        proc=subprocess.Popen([sys.executable,str(ROOT/"app.py"),"--host","127.0.0.1","--port","0","--data",str(data),"--no-samples"],
            cwd=ROOT,env=env,stdout=fd,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for _ in range(160):
                if proc.poll() is not None:raise RuntimeError("isolated worker failed to start")
                match=re.search(r"Running on http://127\.0\.0\.1:(\d+)",log.read_text(errors="replace"))
                if match:
                    peer=Worker("http://127.0.0.1:"+match[1])
                    peer.request("/")
                    break
                time.sleep(.25)
            else:raise RuntimeError("isolated worker startup timeout")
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
    if target_ms%1000:return
    _,_,duration,video,audio=probe(path)
    def clock(stream):
        return round(float(stream["duration"])*1000)
    if not video or not audio:raise RuntimeError("missing loop streams")
    if all(clock(x)==target_ms for x in (video[0],audio[0])) and duration==target_ms:return
    if not all(target_ms<=clock(x)<=target_ms+70 for x in (video[0],audio[0])):
        raise RuntimeError("unexpected loop stream duration")
    target=f"{target_ms/1000:.3f}"
    out=work/"exact-loop.mp4"
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(path),"-t",target,
        "-map","0:v:0","-map","0:a:0","-c:v","copy","-af",f"atrim=duration={target},asetpts=PTS-STARTPTS",
        "-c:a","aac","-b:a","256k","-movflags","+faststart",str(out)],check=True,timeout=120)
    _,_,duration,video,audio=probe(out)
    if duration!=target_ms or not all(clock(x)==target_ms for x in (video[0],audio[0])):
        raise RuntimeError("loop stream duration not exact")
    os.replace(out,path)


def render_claim(store,claim,work_root):
    recipe=claim.document["request"];sources=claim.document["sources"]
    work=Path(work_root).resolve()/claim.attempt.id
    try:
        with isolated_worker(work) as worker:
            paths=[]
            for i,src in enumerate(sources):
                path=store.locate_source(claim,src)
                name=f"input-{i+1}"+path.suffix
                if claim.kind=="mixer":
                    # Explicit selected window, PCM transport for existing Mixer.
                    pcm=work/f"track-{i+1}.wav"
                    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-ss",str(recipe["start_ms"]/1000),"-i",str(path),
                        "-t",str(recipe["duration_ms"]/1000),"-map","0:a:0","-ar","48000","-c:a","pcm_s16le",str(pcm)],check=True,timeout=120)
                    path=pcm;name=pcm.name
                paths.append(worker.upload(path,name))
            if claim.kind=="mixer":
                mix=worker.json("/montara/mix","POST",{"tracks":paths})
                key=mix["id"]
                ready=worker.wait("/montara/mix/"+key,{"ready"})
                if len(ready["plan"]["tracks"])!=len(paths):raise RuntimeError("Mixer omitted an input")
                worker.json("/montara/mix/"+key+"/render","POST",{"faders":{},"mutes":{}})
                worker.wait("/montara/mix/"+key,{"done"})
                raw=worker.request("/montara/mix/"+key+"/result")
            else:
                n=len(recipe["visuals"]);visuals=paths[:n];audio=paths[n:]
                platform="reel" if claim.kind=="push" else "youtube"
                body={"name":"Core "+claim.kind,"platform":platform,"master":audio[0],"songs":"","videos":visuals,"audio_paths":audio}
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
                    worker.json("/api/v1/wizard/review/render","POST",{})
                    worker.wait("/api/v1/wizard/status",{"done","completed"},limit=480)
                raw=worker.request("/api/v1/wizard/result")
            output=store.output_path(claim)
            temporary=work/("render.mp3" if claim.kind=="mixer" else "render.mp4")
            temporary.write_bytes(raw)
            kind,_,duration,video,audio=probe(temporary)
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
                    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(temporary),"-vf",scale,
                        "-c:v","libx264","-preset","veryfast","-c:a","copy",str(output)],check=True,timeout=240)
                else:shutil.copyfile(temporary,output)
            if claim.kind=="push":exact_push_duration(output,recipe["duration_ms"],work)
            _,_,duration,_,_=probe(output)
            subprocess.run(["ffmpeg","-v","error","-xerror","-nostdin","-i",str(output),"-f","null","-"],check=True,timeout=180)
        # Settlement only after all worker subprocesses have stopped.
        return store.finish_product(claim,duration_ms=duration)
    except WorkerScopeUnverified:
        # Keep the Core lease active; no second render until reconciled.
        raise
    except BaseException:
        store.fail_product(claim)
        raise
