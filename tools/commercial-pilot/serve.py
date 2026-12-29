"""ONLY loopback local test accounts; do not deploy this launcher."""
from pathlib import Path
import argparse,json,sys,threading,time,subprocess
from trial_media import limit_output
from functools import wraps

EDITOR=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(EDITOR))
import app as montara
from flask import request,jsonify,send_from_directory,send_file,Response
from urano.commercial_catalog import PLANS,PAID
from urano.commercial_pilot_queue import PilotQueue,POLICY

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path,required=True);p.add_argument("--account",required=True)
    args=p.parse_args()
    conf=json.loads(args.config.read_text()); row=conf["accounts"][args.account]
    plan=row["plan"]; owner=args.account; port=row["port"]; origin=f"http://127.0.0.1:{port}"
    root=args.config.parent;data=root/"data"/owner
    data.mkdir(parents=True,exist_ok=True)
    q=PilotQueue(root/"queue.sqlite3")
    application=montara.create_montara_app(data,samples=False)
    application.config["TESTING"]=False
    from urano.commercial_storage import register_local_upload_policy
    register_local_upload_policy(application,data,plan)
    store=application.extensions["montara_push_packs"]
    upgrade="This option is included in a paid plan."
    if plan=="free":
        montara._apply_branding("montara",data)
        # Per-process hook, only this isolated Free launcher. The stage
        # publishes a reduced, watermarked file before marking it complete.
        from core.stages import export as export_module
        # Retain frame-exact verification, allowing slow local disk/CPU metadata reads.
        export_module.FRAME_COUNT_METADATA_TIMEOUT_SEC=max(30,export_module.FRAME_COUNT_METADATA_TIMEOUT_SEC)
        old_run=export_module.ExportStage.run
        def trial_stage(self,project,progress):
            outputs=old_run(self,project,progress)
            manifest=Path(outputs["export_manifest"])
            doc=json.loads(manifest.read_text())
            for item in doc["exports"]:
                target=Path(item["path"]).resolve()
                if not target.is_relative_to(data.resolve()):raise ValueError("Trial output escaped the pilot workspace")
                progress(99,"Preparing your free download")
                try:
                    limit_output(target)
                except Exception:
                    target.unlink(missing_ok=True);raise
            return outputs
        export_module.ExportStage.run=trial_stage
        original_render=store.render_one
        def trial_render(doc,reel):
            original_render(doc,reel)
            target=store.folder(doc["id"])/f"reel-{reel['id']}.mp4"
            try:limit_output(target,montara.BRAND/"montara-watermark.png")
            except Exception:target.unlink(missing_ok=True);raise
        store.render_one=trial_render
        swap_lock=threading.Lock()
        swap_file=data/"trial-swaps.json"
        original_swap=application.view_functions["api_wizard_review_replace"]
        def trial_swap():
            with swap_lock:
                with application.test_client() as c:
                    project=c.get("/api/v1/wizard/status",base_url=origin).get_json() or {}
                key=project.get("project_path") or (project.get("result") or {}).get("project_path")
                if not key:return error("Open a project first.",409)
                used=json.loads(swap_file.read_text()) if swap_file.exists() else []
                if key in used:return error("One free Swap used. "+upgrade,403)
                response=application.make_response(original_swap())
                if response.status_code<400 and (response.get_json() or {}).get("replaced"):
                    temp=swap_file.with_suffix(".tmp");temp.write_text(json.dumps(used+[key]));temp.replace(swap_file)
                return response
        application.view_functions["api_wizard_review_replace"]=trial_swap
    @application.before_request
    def local_only():
        if request.host != f"127.0.0.1:{port}" or (request.method not in ("GET","HEAD","OPTIONS") and request.headers.get("Origin",origin)!=origin):
            return jsonify(error={"message":"Local pilot only"}),403
        if plan=="free":
            path=request.path; method=request.method
            def denied(message=upgrade):return jsonify(error={"message":message}),403
            if path=="/api/v1/edit/native-recipe" or path=="/api/v1/edit/native-master":
                return denied("Free videos render online. Companion and HD are included in paid plans.")
            if method in ("POST","PATCH","PUT"):
                body=request.get_json(silent=True) or {}
                if path=="/montara/branding" and body.get("mode")!="montara":return denied()
                if path in ("/api/v1/wizard/logo","/api/v1/wizard/reel-overlay","/api/v1/wizard/reel-video-overlay","/api/v1/wizard/compose","/api/v1/edit/shot","/api/v1/edit/timeline") or path.startswith("/api/v1/captions/"):
                    return denied()
                if path=="/api/v1/wizard/start":
                    if body.get("locked_loop") is True:
                        try: length=float(body["trim_end_sec"])-float(body["trim_start_sec"])
                        except (KeyError,TypeError,ValueError):return denied("Choose a valid musical phrase.")
                        if not 1<=length<=30:return denied("Free includes musical phrases of up to 30 seconds. "+upgrade)
                    if body.get("platform") not in ("reel","youtube"):return denied()
                    if body.get("platform")=="reel" and (body.get("reel_duration_sec",30)!=30 or body.get("reel_aspect","9:16") not in ("9:16","16:9")):return denied("Free includes a 30-second reel in Vertical or Horizontal. "+upgrade)
                if path=="/montara/push/packs" and (body.get("length",30)!=30 or body.get("format","9:16") not in ("9:16","16:9")):return denied()
                if path.startswith("/montara/push/packs/") and "format" in body and body["format"] not in ("9:16","16:9"):return denied()
                if path=="/montara/push/photo-stories":return denied("Use the regular Push editor for your trial.")
                if path=="/montara/push/photo-stories/upload":return denied("Use the regular Push editor for your trial.")
        if plan=="free" and request.path.startswith("/montara/push/packs/") and request.method=="PATCH":
            body=request.get_json(silent=True) or {}
            if any(k in body for k in ("framing","caption_style","captions","captions_on","cuts")) and not (set(body)<= {"captions_on","revision"} and body.get("captions_on") is False):
                return jsonify(error={"message":"This editing feature requires Starter or higher."}),403
        if plan=="free" and request.path.startswith("/montara/push/packs/") and request.path.endswith(("/align","/lyrics")) and request.method=="POST":
            return jsonify(error={"message":"Automatic captions require Create or higher."}),403

    @application.get("/montara/pilot/account", endpoint="pilot_account")
    def account():
        p=PLANS[plan]
        return jsonify(name=row["name"],plan=p.public(),priority=POLICY[plan][1],
            accounts=[dict(name=x["name"],url=f"http://127.0.0.1:{x['port']}/",plan=PLANS[x["plan"]].name) for x in conf["accounts"].values()],
            plans=[PLANS[k].public() for k in ("free",*PAID)],queue=q.snapshot(owner),
            local=True,paid=False)
    @application.get("/montara/pilot/queue", endpoint="pilot_queue")
    def queue():
        return jsonify(q.snapshot(owner))
    @application.post("/montara/pilot/cancel", endpoint="pilot_cancel")
    def cancel():
        return jsonify(cancelled=q.cancel(owner))
    @application.get("/montara/pilot/assets/<name>", endpoint="pilot_assets")
    def assets(name):
        if name not in ("pilot.js","pilot.css","trial.js","plans.js","loop.js","plan-cards.js","downloads.js"):return "",404
        return send_from_directory(str(Path(__file__).resolve().parent),name)
    from download_media import short_edge, quality_file
    download_lock=threading.Lock()
    def download_source():
        pack,reel=request.args.get("pack"),request.args.get("reel")
        if pack or reel:
            doc=store.load(pack)
            item=next((r for r in doc["reels"] if r["id"]==reel and r["render"]["status"]=="ready"),None)
            if not item:raise ValueError("This reel is not ready.")
            path=store.folder(pack)/f"reel-{reel}.mp4"
        else:
            with application.test_client() as c:
                state=c.get("/api/v1/wizard/status",base_url=origin).get_json() or {}
            path=Path((state.get("result") or {}).get("path") or "")
        path=path.resolve()
        if not path.is_relative_to(data.resolve()) or path.suffix.lower()!=".mp4" or not path.is_file():
            raise ValueError("No server video is available to download.")
        return path
    @application.get("/montara/pilot/download-options")
    def download_options():
        try:
            edge=short_edge(download_source())
            return jsonify(source_edge=edge,allowed=[e for e in (400,1080,2160) if e<=PLANS[plan].max_output_short_edge and e<=edge])
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
            return error("No server video is available to download.",404)
    @application.get("/montara/pilot/download/<int:edge>")
    def quality_download(edge):
        if edge not in (400,1080,2160) or edge>PLANS[plan].max_output_short_edge:
            return error("This download quality is not included in your plan.",403)
        try:
            source=download_source()
            with download_lock: target=quality_file(source,edge,data/"Cache"/"downloads")
            return send_file(target,as_attachment=True,download_name=f"{source.stem}-{edge}p.mp4",conditional=True)
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
            return error(str(exc),409)
    loop_analysis_lock=threading.Lock()
    loop_cache={}
    @application.post("/montara/pilot/loop-marks")
    def loop_marks():
        body=request.get_json(silent=True) or {}
        try:
            source=Path(body.get("path","")).resolve()
            if not source.is_relative_to(data.resolve()) or not source.is_file() or source.suffix.lower() not in {".wav",".mp3",".m4a",".aac",".aif",".aiff",".flac",".ogg",".opus",".mp4",".mov",".webm",".mkv",".wv"}:
                return error("Choose an uploaded audio track.",400)
            stat=source.stat();key=(str(source),stat.st_size,stat.st_mtime_ns)
            if key in loop_cache:return jsonify(loop_cache[key])
            if not loop_analysis_lock.acquire(blocking=False):return error("Music analysis is already running.",409)
            try:
                from loop_marks import analyze
                result=analyze(source)
                if len(loop_cache)>=16:loop_cache.clear()
                loop_cache[key]=result
                return jsonify(result)
            finally:loop_analysis_lock.release()
        except Exception as exc:
            application.logger.warning("Loop analysis unavailable: %s",type(exc).__name__)
            return error("Could not detect musical phrases. Select your range manually.",422)
    @application.get("/montara/pilot/plans")
    def pilot_plans():return send_from_directory(str(Path(__file__).resolve().parent),"plans.html")
    def home():
        html=(EDITOR/"web/index.html").read_text()
        html=html.replace("</head>",'<link rel="stylesheet" href="/montara/pilot/assets/pilot.css"></head>',1)
        html=html.replace("</body>",'<script>window.MONTARA_PILOT_PLAN='+json.dumps(PLANS[plan].public())+';</script><script src="/montara/pilot/assets/plan-cards.js"></script><script src="/montara/pilot/assets/pilot.js"></script><script src="/montara/pilot/assets/loop.js"></script><script src="/montara/pilot/assets/trial.js"></script><script src="/montara/pilot/assets/downloads.js"></script></body>',1)
        if plan=="free":
            html=html.replace('<script src="montara.js"></script>','<script>window.MONTARA_PILOT_FREE=true;montaraCompanion.detect=async()=>null;</script><script src="montara.js"></script>',1)
        return Response(html,mimetype="text/html")
    application.view_functions["index"]=home

    def error(message,code=409):return jsonify(error={"message":message}),code
    def wait_for(job):
        deadline=time.monotonic()+600
        while time.monotonic()<deadline:
            if q.claim(job):return True
            if q.state(job)!="queued":return False
            time.sleep(.25)
        q.cancel(owner);return False
    def wrap_push(original):
        @wraps(original)
        def gated(pack_id):
            try:
                doc=store.load(pack_id); ids=(request.get_json(silent=True) or {}).get("ids")
                if not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)) or not set(ids)<={r["id"] for r in doc["reels"]}:
                    return error("Select valid reels",400)
                selected=[r for r in doc["reels"] if r["id"] in ids]
                pending=[r for r in selected if r["render"]["status"]!="ready"]
                if not pending:return original(pack_id)
                if any(float(r["end"])-float(r["start"])>PLANS[plan].max_reel_seconds+.05 for r in pending):
                    return error("Reel exceeds your plan duration",400)
                if plan=="free":
                    if doc.get("format") not in ("9:16","16:9"):return error(upgrade,403)
                    store.change(pack_id,lambda d:[r.update(captions_on=False) for r in d["reels"] if r["id"] in ids])
                job=q.submit(owner,plan,"push",pack_id,len(pending))
            except (ValueError,TypeError,KeyError) as exc:return error(str(exc),400)
            if not wait_for(job):return error("Export request cancelled or timed out.")
            try:
                result=application.make_response(original(pack_id))
                if result.status_code>=400:q.finish(job,0);return result
            except Exception:q.finish(job,0);raise
            def monitor():
                # Only count selected newly rendered reel IDs. Ready files are
                # not charged twice. On unknown state fail closed (slot remains).
                pending_ids={r["id"] for r in pending}
                while True:
                    try:
                        statuses=[r["render"]["status"] for r in store.load(pack_id)["reels"] if r["id"] in pending_ids]
                        if len(statuses)==len(pending_ids) and not any(s in ("queued","running") for s in statuses):
                            q.finish(job,sum(s=="ready" for s in statuses));return
                    except Exception:pass
                    time.sleep(.5)
            threading.Thread(target=monitor,daemon=True).start()
            return result
        return gated
    application.view_functions["export_push_pack"]=wrap_push(application.view_functions["export_push_pack"])

    # The normal mixed Push and Stage paths share the wizard render route.
    # Read the server's own project settings, never a client-supplied plan/mode.
    def project_mode():
        with application.test_client() as c:
            r=c.get("/api/v1/project",base_url=origin)
            if r.status_code!=200:return None
            return ((r.get_json() or {}).get("settings",{}).get("wizard",{}) or {}).get("platform")
    def wrap_stage(original):
        @wraps(original)
        def gated():
            mode=project_mode()
            if mode not in ("reel","youtube"):return error("Open a Push or Stage project before exporting.")
            kind="push" if mode=="reel" else "stage"
            # Free wizard output adaptation is not certified; the standalone
            # Push pack path is deliberately the only free render enabled.
            if plan=="free":
                with application.test_client() as c:
                    project=c.get("/api/v1/project",base_url=origin).get_json() or {}
                wizard=project.get("settings",{}).get("wizard",{})
                if mode=="reel" and (wizard.get("reel_duration_sec",30)!=30 or wizard.get("reel_aspect","9:16") not in ("9:16","16:9")):
                    return error("Free includes a 30-second reel in Vertical or Horizontal. "+upgrade,403)
                montara._apply_branding("montara",data)
            try:job=q.submit(owner,plan,kind,mode)
            except ValueError as exc:return error(str(exc)+(" "+upgrade if plan=="free" else ""),400)
            if not wait_for(job):return error("Export request cancelled or timed out.")
            if project_mode()!=mode:
                q.finish(job,0);return error("Project changed while waiting.")
            try:
                result=application.make_response(original())
                if result.status_code>=400:q.finish(job,0);return result
            except Exception:q.finish(job,0);raise
            payload=result.get_json() or {}
            expected=payload.get("project_path")
            def monitor():
                with application.test_client() as c:
                    while True:
                        try:
                            res=c.get("/api/v1/wizard/status",base_url=origin)
                            state=res.get_json() or {}
                            status=state.get("status")
                            if expected and state.get("project_path")!=expected:
                                time.sleep(.5);continue
                            if status in ("done","failed","cancelled"):
                                q.finish(job,int(status=="done"));return
                        except Exception:pass
                        time.sleep(.5)
            threading.Thread(target=monitor,daemon=True).start()
            return result
        return gated
    application.view_functions["api_wizard_review_render"]=wrap_stage(application.view_functions["api_wizard_review_render"])
    from werkzeug.serving import make_server
    print("PILOT_READY",origin,flush=True)
    make_server("127.0.0.1",port,application,threaded=True).serve_forever()
if __name__=="__main__":main()
