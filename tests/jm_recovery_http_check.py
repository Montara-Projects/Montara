import tempfile,os,json
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='jm-real-recovery-',dir=os.environ.get('MONTARA_QA_TMP')) as d:
 os.environ['HOME']=d;os.environ['ZUCKER_DATA_ROOT']=d+'/data';os.environ['ZUCKER_DEV']='1'
 from core.project import create_project,atomic_write_json
 from server.api import create_app
 p=create_project('Recovery acceptance',d+'/data/Projects/Recovery.zuckervid')
 p.data['settings']['wizard']={'platform':'reel'}
 p.data['settings']['edit']['audio_gain_db']=-3
 p.save()
 plan={'platform':'reel','segments':[{'clip_path':'camera-2.mp4','duration_sec':3.75,'master_start_sec':1.5,'flat_framing':{'zoom':1.7,'x':.25,'y':.8},'speed':.5,'motion':{'type':'ken_burns','target_x':.7,'target_y':.2}}]}
 atomic_write_json(p.artifacts_dir/'edit_plan.json',plan)
 applied=p.folder/'cue_track.json';atomic_write_json(applied,{'cues':[{'lines':['Applied captions unchanged'],'start':1,'end':3}]})
 original={str(f):f.read_bytes() for f in (p.folder/'project.json',p.artifacts_dir/'edit_plan.json',applied)}
 c=create_app(str(p.folder),dev=True).test_client()
 state={'step':'captions','captions':{'list':[{'text':'Draft not yet applied','start':.7,'end':2.6,'x':35,'y':67,'size':61,'font':'Georgia','effect':'fade','color':'#FF4F2E'}],'style':'clean_bottom','timed':True,'title':'Encore'}}
 r=c.get('/api/v1/wizard/editor-state');assert r.status_code==200,r.data
 saved=c.post('/api/v1/wizard/editor-state',json={'project_id':str(p.folder),'revision':r.json['revision'],'state':state});assert saved.status_code==200,saved.data
 # Fresh app has no previous in-memory editor state.
 c=create_app(None,dev=True).test_client()
 r=c.post('/api/v1/wizard/projects/open',json={'path':str(p.folder)});assert r.status_code==200,r.data
 r=c.get('/api/v1/wizard/editor-state');assert r.status_code==200 and r.json['state']==state,r.data
 assert all(Path(f).read_bytes()==b for f,b in original.items()),'Existing edits changed'
 print('REAL_ENGINE_HTTP_REOPEN_PASS: caption text/times/style/title and phase restored; project, cuts/camera/duration/framing/motion/speed/audio settings and applied captions byte-identical; no render.')
