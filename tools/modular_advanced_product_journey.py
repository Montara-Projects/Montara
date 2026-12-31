"""Run edits against a completed, isolated real media QA journey, not live projects."""
import argparse,json,hashlib
from pathlib import Path
from montara_core.adapters.sqlite_product import SQLiteProductStore
from urano.modular_product_worker import commercial_policy,storage_policy,render_claim,probe

def main():
    ap=argparse.ArgumentParser();ap.add_argument("root",type=Path);ap.add_argument("--modes",nargs="+",choices=["push","mixer"],default=["push","mixer"]);ap.add_argument("--run",default="initial");args=ap.parse_args()
    root=args.root.resolve()
    store=SQLiteProductStore(root/"core.sqlite",source_root=root/"sources",artifact_root=root/"artifacts",policy=commercial_policy,storage_policy=storage_policy)
    owner=store.resolve_identity("https://fixture.local","authorized-local-qa")
    initial=json.loads((root/"report.json").read_text())
    results=[]
    for mode in args.modes:
        prior=next(x for x in initial if x["mode"]==mode and x["state"]=="succeeded")
        _,project,job,*_=Path(prior["artifact"]).parts
        if mode=="push":
            review=store.product_review(owner,job)
            recipe=review["recipe"]
            edit={"review":{"job":job,"sha256":review["sha256"]},"shots":[{"index":0,"swap":True},{"index":1,"framing":{"zoom":1.15,"x":.5,"y":.5},"movement":False}],"captions":{"style":"clean_bottom","cues":[{"start_ms":2000,"end_ms":4000,"lines":["Montara QA"]}]}}
        else:
            sources=store.list_product_sources(owner,project)
            ids=[x["id"] for x in sources]
            recipe=dict(visuals=[],audio=ids,duration_ms=10000,start_ms=0,aspect="16:9",quality=1080)
            edit={"mix":[{"source":ids[0],"fader_db":-6,"mute":False},{"source":ids[1],"fader_db":0,"mute":True}]}
        try:
            submitted=store.submit_product(owner,project,"advanced-"+args.run+"-"+mode,mode,{**recipe,"edit":edit})
            claim=store.claim_product();assert claim and claim.attempt.job_id==submitted.id
            print("EDIT",mode,flush=True)
            done=render_claim(store,claim,root/"workers")
            path=store.product_artifact(owner,done.id)
            sha=hashlib.sha256(path.read_bytes()).hexdigest();assert sha!=prior["sha256"]
            result=dict(mode=mode,state=str(done.state),duration_ms=probe(path)[2],artifact=str(path.relative_to(root)),sha256=sha)
        except Exception as e:
            result=dict(mode=mode,state="failed",error=str(e))
        results.append(result);print(json.dumps(result),flush=True)
        (root/("advanced-report-"+args.run+".json")).write_text(json.dumps(results,indent=2))
    if any(x["state"]!="succeeded" for x in results):raise SystemExit(1)
if __name__=="__main__":main()
