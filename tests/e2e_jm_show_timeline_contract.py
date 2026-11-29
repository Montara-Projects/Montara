"""Focal real Engine HTTP contract, no rendering or user projects."""
import json
from types import SimpleNamespace
from flask import Flask
from server.edit_timeline import register_edit_timeline,revision

def test_real_engine_show_boundary_preserves_scope_and_duration(tmp_path):
 folder=tmp_path/'show.zuckervid';artifacts=folder/'artifacts';artifacts.mkdir(parents=True)
 p=SimpleNamespace(folder=folder,artifacts_dir=artifacts)
 plan={'fps':30,'words':[],'shots':[{'start_frame':0,'end_frame':30,'start':0,'end':1},{'start_frame':30,'end_frame':60,'start':1,'end':2}]}
 file=artifacts/'show_plan.json';file.write_text(json.dumps(plan))
 app=Flask(__name__);register_edit_timeline(app,lambda:p,lambda _:None)
 c=app.test_client();body={'kind':'show','project_id':str(folder),'revision':revision(plan),'index':1,'at':1.2}
 bad=c.patch('/api/v1/edit/timeline',json={**body,'project_id':'/other/project'});assert bad.status_code==409
 assert json.loads(file.read_text())==plan
 good=c.patch('/api/v1/edit/timeline',json=body);assert good.status_code==200,good.data
 assert good.json['boundaries'][0]['at']==1.2
 assert good.json['shots'][-1]['end']==2
 assert c.patch('/api/v1/edit/timeline',json=body).status_code==409
