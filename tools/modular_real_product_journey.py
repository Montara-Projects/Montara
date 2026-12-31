"""Local real-media product journey through ONE Core queue and existing JM HTTP workers."""
import argparse,json,hashlib,time
from pathlib import Path
import subprocess
from uuid import uuid4
from montara_core.adapters.sqlite_product import SQLiteProductStore
from montara_core.domain.projects import Project
from urano.modular_product_worker import commercial_policy,storage_policy,import_local_source,render_claim,probe

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--inputs",type=Path,required=True)
    parser.add_argument("--video",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--modes",nargs="+",choices=["push","stage","mixer"],default=["push","stage","mixer"])
    args=parser.parse_args();root=args.output.resolve();root.mkdir(mode=0o700,parents=True)
    src=root/"sources";src.mkdir();out=root/"artifacts";out.mkdir()
    store=SQLiteProductStore(root/"core.sqlite",source_root=src,artifact_root=out,policy=commercial_policy,storage_policy=storage_policy)
    owner=store.resolve_identity("https://fixture.local","authorized-local-qa")
    store.set_product_entitlement(owner,"pro","local-qa")
    reports=[]
    for mode in args.modes:
        p=str(uuid4());store.add_project(Project(p,owner,"Real "+mode))
        def imported(path):return import_local_source(store,src,owner,p,path)
        if mode=="push":
            visuals=[imported(args.inputs/"photo-1.jpg"),imported(args.video),imported(args.inputs/"photo-2.jpg")]
            audio=[imported(args.inputs/"long-music.m4a")];duration=20000;start=2000;aspect="9:16"
        elif mode=="stage":
            # Exact audio from previously user-supplied video; no synthetic source.
            track=root/"stage-original.m4a"
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(args.video),"-vn","-map","0:a:0","-c:a","aac",str(track)],check=True)
            visuals=[imported(args.video)];audio=[imported(track)];duration=20000;start=0;aspect="16:9"
        else:
            visuals=[];audio=[imported(args.inputs/"original.m4a"),imported(args.inputs/"extracted.m4a")]
            duration=10000;start=0;aspect="16:9"
        recipe=dict(visuals=visuals,audio=audio,duration_ms=duration,start_ms=start,aspect=aspect,quality=1080)
        job=store.submit_product(owner,p,mode,mode,recipe)
        claim=store.claim_product();assert claim and claim.attempt.job_id==job.id
        print("CLAIM",mode,claim.attempt.job_id,flush=True)
        began=time.monotonic()
        try:
            done=render_claim(store,claim,root/"workers")
            path=store.product_artifact(owner,done.id)
            kind,_,ms,video,audio=probe(path)
            result=dict(mode=mode,state=str(done.state),input_kinds=[x["kind"] for x in claim.document["sources"]],
                  duration_ms=ms,video=bool(video),audio=bool(audio),dimensions=[video[0]["width"],video[0]["height"]] if video else [],
                  sha256=hashlib.sha256(path.read_bytes()).hexdigest(),artifact=str(path.relative_to(root)),seconds=round(time.monotonic()-began,2))
            reports.append(result);print(json.dumps(result),flush=True)
        except Exception as e:
            reports.append(dict(mode=mode,state=str(store.get(owner,job.id).state),error=str(e)))
            print("FAIL",mode,str(e),flush=True)
        finally:(root/"report.json").write_text(json.dumps(reports,indent=2))
    if any(x["state"]!="succeeded" for x in reports):raise SystemExit(1)
if __name__=="__main__":main()
