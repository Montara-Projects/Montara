"""Focused Linux E2E: real Owner/CSRF/socket -> Engine compose -> MP4 download.
No Whisper, Mixer, full-session analysis, installed Companion or user media.
"""
import hashlib,json,os,shutil,subprocess,threading,time
from pathlib import Path
import test_native_owner_h3_authenticated_gateway as gateway_fixture
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server
from test_native_owner_captions import payload

class _RealEngineHarness(gateway_fixture.NativeOwnerH3AuthenticatedGatewayTests):
    __test__=False
    def create_worker(self,owner,workspace):
        from core.project import create_project
        from server.api import create_app
        home=self.root/'worker-data'/workspace;runtime=self.root/'worker-run'/workspace
        home.mkdir(parents=True,mode=0o700);runtime.mkdir(parents=True,mode=0o700)
        os.environ['ZUCKER_DATA_ROOT']=str(home)
        project=create_project('Captions QA',str(home/'Projects'/'captions.zuckervid'))
        project.data['settings']['wizard']={'platform':'reel_horizontal'}
        project.exports_dir.mkdir(parents=True,exist_ok=True)
        base=project.exports_dir/'base.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=0x123060:size=1080x1920:rate=30:duration=3','-f','lavfi','-i','sine=frequency=880:duration=3','-c:v','libx264','-threads','2','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(base)],check=True)
        manifest=project.artifacts_dir/'export_manifest.json'
        manifest.write_text(json.dumps({'exports':[{'path':str(base),'platform':'reel_horizontal'}]}))
        project.data['stages']['export'].update(status='done',outputs={'export_manifest':str(manifest)})
        project.save()
        worker=create_app(str(project.folder),dev=True)
        worker.wsgi_app=NativeOwnerWorkspaceGate(worker.wsgi_app,data_root=home)
        server,_=create_private_jm_wsgi_server(worker,runtime)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.workers[workspace]=(home,runtime,server,thread)
        self.addCleanup(self.stop_worker,workspace)

def test_real_captions_are_burned_in_owner_download(tmp_path,monkeypatch):
    monkeypatch.setenv('HOME',str(tmp_path/'home'));monkeypatch.setenv('ZUCKER_DATA_ROOT',str(tmp_path/'data'))
    h=_RealEngineHarness(methodName='runTest');h.setUp()
    try:
        a=h.user(h.a);assert h.ensure(a).status_code==200
        scope={**a,'X-Montara-Engine-Generation':'1'}
        body=payload();body['cues'][0]['lines']=['MONTARA CAPTIONS'];body['cues'][0]['end']=1.4
        body['cues'].append(dict(lines=['QA EXPORT'],start=1.6,end=2.7,words=[],style_override=dict(horizontal=50,vertical=65,size=96,color='#FF4F2E',font='Arial',animation_in='none',animation_out='none',fun_effect='none')))
        route='api/v1/wizard/compose'
        assert h.rpc('POST',route,{'Origin':'https://montara.test'},json=body).status_code==403
        assert h.rpc('POST',route,{**scope,'X-Urano-CSRF':'0'*64},json=body).status_code==403
        bad={**body,'images':[{'path':'/another-owner/private.mp4'}]}
        assert h.rpc('POST',route,scope,json=bad).status_code==400
        assert h.rpc('POST',route,{**scope,'X-Montara-Engine-Generation':'99'},json=body).status_code==503
        reply=h.rpc('POST',route,scope,json=body);assert reply.status_code==202,reply.data
        for _ in range(120):
            status=h.rpc('GET','api/v1/wizard/status',scope).json
            if status.get('status') in ('done','completed','failed'):break
            time.sleep(.5)
        assert status.get('status') in ('done','completed'),status
        saved=h.rpc('GET',route,scope);assert saved.status_code==200
        assert saved.json['cue_track']['cues']==body['cues']
        result=h.rpc('GET','api/v1/wizard/result',scope,query_string={'download_name':'Captions QA.mp4'})
        assert result.status_code==200,result.data[:200]
        evidence=Path(os.environ.get('MONTARA_CAPTIONS_EVIDENCE',str(tmp_path/'evidence')))
        evidence.mkdir(mode=0o700,parents=True,exist_ok=True)
        output=evidence/'Captions-QA-downloaded.mp4';assert not output.exists();output.write_bytes(result.data)
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)]))
        assert {'video','audio'}=={s['codec_type']for s in probe['streams']}
        assert abs(float(probe['format']['duration'])-3)<.15
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(output),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
        import numpy as np
        from PIL import Image
        counts=[]
        for t in (.1,.8,2.1):
            raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(output),'-frames:v','1','-vf','scale=540:960','-pix_fmt','rgb24','-f','rawvideo','-'])
            frame=np.frombuffer(raw,dtype=np.uint8).reshape(960,540,3)
            Image.fromarray(frame).save(evidence/f'frame-{t}.png')
            white=int(np.all(frame[480:800]>190,axis=2).sum())
            orange=int(((frame[480:800,:,0]>180)&(frame[480:800,:,1]<150)&(frame[480:800,:,2]<120)).sum())
            counts.append({'second':t,'white_pixels':white,'orange_pixels':orange})
        assert counts[0]['white_pixels']==0 and counts[0]['orange_pixels']==0,counts
        assert counts[1]['white_pixels']>150 and counts[2]['orange_pixels']>150,counts
        b=h.user(h.b);assert h.ensure(b).status_code==200
        bscope={**b,'X-Montara-Engine-Generation':'1'}
        assert h.rpc('GET',route,bscope).json['cue_track']['cues']==[]
        assert h.rpc('POST',route,{**bscope,'X-Urano-CSRF':h.a.csrf},json=body).status_code==403
        assert h.rpc('GET','api/v1/wizard/result',bscope).data!=result.data
        report={'passed':True,'transport':'Owner session + CSRF + generation + verified Unix socket','engine':os.environ.get('MONTARA_ENGINE_SHA'),'download_sha256':hashlib.sha256(result.data).hexdigest(),'bytes':len(result.data),'duration':probe['format']['duration'],'streams':[(s['codec_type'],s['codec_name'])for s in probe['streams']],'caption_pixels':counts,'full_decode':True,'second_owner_isolated':True,'cue_state_preserved':True}
        (evidence/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
    finally:h.doCleanups()
