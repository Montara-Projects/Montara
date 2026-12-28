"""ONLY loopback local test accounts; do not deploy this launcher."""
from pathlib import Path
import argparse,json,sys,threading,time,subprocess
from functools import wraps

EDITOR=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(EDITOR))
import app as montara
from flask import request,jsonify,send_from_directory,Response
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
    store=application.extensions["montara_push_packs"]
    if plan=="free":
        # Enforce trial quality for pilot Push on the server before the MP4
        # is marked ready. No changes to Engine or original media.
        original_render=store.render_one
        def trial_render(doc,reel):
            original_render(doc,reel)
            target=store.folder(doc["id"])/f"reel-{reel['id']}.mp4"
            temp=target.with_suffix(".trial.mp4")
            font="/System/Library/Fonts/Supplemental/Arial.ttf"
            try:
                subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(target),
                    "-vf",f"scale=400:-2,drawtext=fontfile={font}:text=MONTARA FREE:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.5:x=12:y=h-th-12",
                    "-c:v","libx264","-preset","veryfast","-c:a","copy",str(temp)],check=True,timeout=300)
                temp.replace(target)
            except Exception:
                temp.unlink(missing_ok=True);target.unlink(missing_ok=True);raise
        store.render_one=trial_render
    @application.before_request
    def local_only():
        if request.host != f"127.0.0.1:{port}" or (request.method not in ("GET","HEAD","OPTIONS") and request.headers.get("Origin",origin)!=origin):
            return jsonify(error={"message":"Local pilot only"}),403
        if plan=="free" and request.path.startswith("/montara/push/packs/") and request.method=="PATCH":
            body=request.get_json(silent=True) or {}
            if any(k in body for k in ("framing","caption_style","captions","captions_on","cuts")) and not (set(body)<= {"captions_on","revision"} and body.get("captions_on") is False):
                return jsonify(error={"message":"This editing feature requires Create or higher."}),403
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
        if name not in ("pilot.js","pilot.css"):return "",404
        return send_from_directory(str(Path(__file__).resolve().parent),name)
    def home():
        html=(EDITOR/"web/index.html").read_text()
        html=html.replace("</head>",'<link rel="stylesheet" href="/montara/pilot/assets/pilot.css"></head>',1)
        html=html.replace("</body>",'<script src="/montara/pilot/assets/pilot.js"></script></body>',1)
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
            if plan=="free":return error("Free normal-editor export is not certified in this pilot. Use the trial Push pack path.",403)
            try:job=q.submit(owner,plan,kind,mode)
            except ValueError as exc:return error(str(exc),400)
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
