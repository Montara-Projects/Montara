"""Explicit, private real-song gate; requires authorized audio and cached model.
Usage: python tests/e2e_jm_whisper_real.py --audio ... --model ... --output ...
No private audio or recognized lyrics are committed or printed by this gate.
"""
from pathlib import Path
import argparse,json,os,subprocess,threading,time,hashlib
import test_native_owner_h3_authenticated_gateway as fixture
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server

class RealSongGate(fixture.NativeOwnerH3AuthenticatedGatewayTests):
    __test__=False
    def create_worker(self,owner,workspace):
        from core.project import create_project
        from server.api import create_app
        home=self.root/'worker-data'/workspace;runtime=self.root/'worker-run'/workspace
        home.mkdir(parents=True,mode=0o700);runtime.mkdir(parents=True,mode=0o700)
        os.environ['ZUCKER_DATA_ROOT']=str(home)
        cache=home/'Cache/WhisperModels';cache.mkdir(parents=True);(cache/'small').symlink_to(self.model)
        project=create_project('Whisper QA',str(home/'Projects/whisper.zuckervid'));project.exports_dir.mkdir(parents=True,exist_ok=True)
        base=project.exports_dir/'real-song.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=0x123060:size=320x568:rate=30:duration=20','-i',str(self.audio),'-c:v','libx264','-threads','2','-preset','ultrafast','-c:a','aac','-shortest',str(base)],check=True)
        manifest=project.artifacts_dir/'export_manifest.json';manifest.write_text(json.dumps({'exports':[{'path':str(base),'platform':'reel'}]}));project.data['settings']['wizard']={'platform':'reel'};project.data['stages']['export'].update(status='done',outputs={'export_manifest':str(manifest)});project.save()
        # A prior caption must survive even if recognition is empty or rejected.
        (project.folder/'cue_track.json').write_text(json.dumps({'cues':[{'lines':['KEEP EXISTING CAPTION'],'start':0,'end':2}]}))
        worker=create_app(str(project.folder),dev=True);worker.wsgi_app=NativeOwnerWorkspaceGate(worker.wsgi_app,data_root=home)
        server,_=create_private_jm_wsgi_server(worker,runtime);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.workers[workspace]=(home,runtime,server,thread);self.addCleanup(self.stop_worker,workspace)

def run(audio,model,output):
    os.environ['ZUCKER_WHISPER_BACKEND']='faster-whisper';os.environ['HF_HUB_OFFLINE']='1';os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
    output.mkdir(mode=0o700);h=RealSongGate(methodName='runTest');h.model=model;h.audio=audio;h.setUp()
    try:
        a=h.user(h.a);assert h.ensure(a).status_code==200;scope={**a,'X-Montara-Engine-Generation':'1'}
        route='api/v1/captions/auto-read';statusroute=route+'/status'
        ready=h.rpc('GET',statusroute,scope);assert ready.status_code==200 and ready.json['available_models']==['small']
        assert h.rpc('POST',route,{'Origin':fixture.ORIGIN},json={'model':'small'}).status_code==403
        assert h.rpc('POST',route,scope,json={'model':'small','path':'/another-owner/song.wav'}).status_code==400
        assert h.rpc('POST',route,scope,json={'model':'large-v3'}).status_code==409
        assert h.rpc('POST',route,scope,json={'model':'medium'}).status_code==409
        assert h.rpc('GET',statusroute,{**scope,'X-Montara-Engine-Generation':'99'}).status_code==503
        workspace=h.registry.get('owner-a').workspace_id;root=h.workers[workspace][0]
        cue_path=root/'Projects/whisper.zuckervid/cue_track.json';before=cue_path.read_bytes()
        start=time.monotonic();resp=h.rpc('POST',route,scope,json={'model':'small'});assert resp.status_code==202,resp.data
        for _ in range(600):
            job=h.rpc('GET',statusroute,scope).json
            if job['status']in('done','failed'):break
            time.sleep(.25)
        assert job['status']=='done',job.get('error')
        cues=job['result']['cues'];words=job['result']['text'].split()
        assert len(words)>=6 and len(cues)>=2,(len(words),len(cues))
        assert all(0<=c['start']<c['end']<=20.25 for c in cues)
        assert all(0<=w['start_sec']<=w['end_sec']<=20.25 for c in cues for w in c['words'])
        assert cue_path.read_bytes()==before
        (output/'recognition-private.json').write_text(json.dumps(job,indent=2))
        b=h.user(h.b);assert h.ensure(b).status_code==200;bscope={**b,'X-Montara-Engine-Generation':'1'}
        assert h.rpc('GET',statusroute,bscope).json['status']=='idle'
        assert h.rpc('POST',route,{**bscope,'X-Urano-CSRF':h.a.csrf},json={'model':'small'}).status_code==403
        report={'passed':True,'real_recording':True,'synthetic_voice':False,'duration':20,'model':job['result']['model'],'backend':job['result']['backend'],'cue_count':len(cues),'word_count':len(words),'word_timestamps_valid':True,'cue_intervals':[(c['start'],c['end'])for c in cues],'existing_captions_unchanged':True,'other_owner_isolated':True,'unknown_models_rejected_without_download':True,'elapsed':round(time.monotonic()-start,2),'audio_sha256':hashlib.sha256(audio.read_bytes()).hexdigest()}
        (output/'summary.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
    finally:h.doCleanups()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--audio',type=Path,required=True);p.add_argument('--model',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.audio.resolve(strict=True),a.model.resolve(strict=True),a.output)
