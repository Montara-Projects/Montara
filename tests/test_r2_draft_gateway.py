"""Exact draft response regression: a saved project snapshot is not a new output.

Real SessionStore/registry/gateway; controlled Engine reply and broker callback.
Public Brave acceptance on the existing project is a separate mandatory check.
"""
import json
from flask import Flask
from urano.session_auth import SessionStore,SESSION_COOKIE
from urano.project_catalog import ProjectCatalog
from urano.native_owner_workspace_registry import NativeOwnerWorkspaceRegistry
from urano.native_owner_web_gateway import native_owner_gateway_blueprint


def gateway(tmp_path,document,reject_archive=False,*,media_result=None,replies=None,requests=None):
    sessions=SessionStore(tmp_path/'sessions.sqlite3');session=sessions.issue('owner-a')
    registry=NativeOwnerWorkspaceRegistry(ProjectCatalog(tmp_path/'projects.sqlite3'));registry.reserve_new('owner-a')
    raw=json.dumps(document).encode();calls=[]
    class Reply:
        status=200
        def read(self,_limit):return raw
        def getheader(self,name,default=None):return 'application/json' if name=='Content-Type' else default
    class Connection:
        sock=None
        def request(self,*args,**kwargs):
            if requests is not None:requests.append((args,kwargs))
        def getresponse(self):
            if replies is None:return Reply()
            reply=Reply();reply.read=lambda limit:json.dumps(replies.pop(0)).encode();return reply
        def close(self):pass
    def media(*args):
        calls.append((args[-2],args[-1]))
        if args[-2]=='archive' and reject_archive:raise RuntimeError('Registered media required')
        return media_result or {'ok':True}
    app=Flask(__name__);app.register_blueprint(native_owner_gateway_blueprint(sessions,registry,
        https_origin='https://montara.test',connect_worker=lambda *args:Connection(),media_worker=media))
    client=app.test_client();client.set_cookie(SESSION_COOKIE,session.token,domain='montara.test')
    headers={'Origin':'https://montara.test','X-Urano-CSRF':session.csrf,'X-Montara-Engine-Generation':'1'}
    return client,headers,calls


def post_draft(client,headers):
    return client.post('/urano/v1/native/rpc/api/v1/wizard/draft',base_url='https://montara.test',
                       headers=headers,json={'name':'Existing edit','project_id':'/var/lib/private/owner-a/Projects/saved.zuckervid','videos':[]})


def test_draft_saved_normalization_reference_is_not_an_archive_output(tmp_path):
    missing='/var/lib/private/owner-a/Cache/proxies/ad41dc6cbbf89ce16d214611.mp4'
    document={'project_id':'/var/lib/private/owner-a/Projects/saved.zuckervid',
              'project':{'inputs':{'videos':[{'normalized':{'path':missing}}]},'settings':{'captions':['Keep me']}}}
    client,headers,calls=gateway(tmp_path,document,reject_archive=True)
    reply=post_draft(client,headers)
    assert reply.status_code==200
    assert reply.json==document  # Keep every historical field for the editor.
    assert not any(action=='archive'for action,_ in calls)
    assert any(action=='hydrate'for action,_ in calls)


def test_real_new_output_is_still_archived_even_in_a_draft_response(tmp_path):
    output='/var/lib/private/owner-a/Projects/saved.zuckervid/exports/new.mp4'
    client,headers,calls=gateway(tmp_path,{'project':{'inputs':{}},'result':{'path':output}})
    assert post_draft(client,headers).status_code==200
    assert ('archive',[output]) in calls


def test_missing_new_output_without_receipt_still_fails_closed(tmp_path):
    output='/var/lib/private/owner-a/Projects/saved.zuckervid/exports/new.mp4'
    client,headers,calls=gateway(tmp_path,{'project':{},'result':{'path':output}},reject_archive=True)
    assert post_draft(client,headers).status_code==503
    assert ('archive',[output])in calls


def test_save_mix_metadata_response_never_rearchives_existing_previews(tmp_path):
    preview='/var/lib/private/owner-a/Sessions/cccccccccccc/preview/1/tracks/source.wav'
    doc={'id':'c'*12,'preview_tracks':[preview],'saved_song_mixes':{'1':{'faders':{'source.wav':-3}}}}
    client,headers,calls=gateway(tmp_path,doc,reject_archive=True)
    reply=client.post('/urano/v1/native/rpc/montara/session/cccccccccccc/save-mix',
                      base_url='https://montara.test',headers=headers,
                      json={'song':1,'window':[0,2],'mix':{'faders':{'source.wav':-3}}})
    assert reply.status_code==200 and reply.json==doc
    assert calls==[]


def test_mixer_status_preflight_does_not_hydrate_tracks(tmp_path):
    doc={'id':'c'*12,'status':'ready','reference':None,'plan':{'tracks':[]}}
    client,headers,calls=gateway(tmp_path,doc,reject_archive=True)
    url='/urano/v1/native/rpc/montara/mix/'+('c'*12)
    reply=client.get(url,base_url='https://montara.test',headers=headers)
    assert reply.status_code==200 and reply.json==doc
    assert calls==[]
    client.delete_cookie(SESSION_COOKIE,domain='montara.test')
    assert client.get(url,base_url='https://montara.test',headers=headers).status_code==401


def test_mixer_track_requests_scoped_hydration_from_host_broker(tmp_path):
    client,headers,calls=gateway(tmp_path,{'status':'ready'})
    reply=client.get('/urano/v1/native/rpc/montara/mix/'+('c'*12)+'/track/source.wav',
                     base_url='https://montara.test',headers=headers)
    assert reply.status_code==200
    assert calls==[('hydrate',['@read:/montara/mix/'+('c'*12)+'/track/source.wav'])]


def test_finished_session_poll_never_rearchives_preview_inputs(tmp_path):
    doc={'id':'c'*12,'status':'done','results':[{'id':2}],
         'preview_tracks':['/var/lib/private/owner-a/Sessions/cccccccccccc/preview/source.wav']}
    client,headers,calls=gateway(tmp_path,doc,reject_archive=True)
    reply=client.get('/urano/v1/native/rpc/montara/session/'+('c'*12),
                     base_url='https://montara.test',headers=headers)
    assert reply.status_code==200 and reply.json==doc
    assert calls==[]


def test_music_job_recovers_only_its_registered_root_not_active_video(tmp_path):
    client,headers,calls=gateway(tmp_path,{'status':'ready'})
    reply=client.get('/urano/v1/native/rpc/montara/mix/'+('c'*12)+'/fx/reverb/source.wav',
                     base_url='https://montara.test',headers=headers)
    assert reply.status_code==200
    assert calls==[('hydrate',['Mixer/'+('c'*12)])]


def test_song_control_and_native_plan_do_not_hydrate_or_archive_audio(tmp_path):
    document={'preview_tracks':['/var/lib/private/owner-a/Sessions/cccccccccccc/preview/source.wav']}
    client,headers,calls=gateway(tmp_path,document,reject_archive=True)
    prefix='/urano/v1/native/rpc/montara/session/'+('c'*12)
    assert client.post(prefix+'/songs',base_url='https://montara.test',headers=headers,
                       json={'songs':[{'id':1,'start':0,'end':2}]}).status_code==200
    assert client.get(prefix+'/local-plan?song=1&start=0&end=2',base_url='https://montara.test',headers=headers).status_code==200
    assert calls==[]
    assert client.post(prefix+'/songs',base_url='https://montara.test',headers={**headers,'X-Urano-CSRF':'invalid'},json={}).status_code==403
    client.delete_cookie(SESSION_COOKIE,domain='montara.test')
    assert client.get(prefix+'/local-plan?song=1&start=0&end=2',base_url='https://montara.test',headers=headers).status_code==401
    assert calls==[]


def test_session_cached_resources_delegate_without_whole_session_recovery(tmp_path):
    client,headers,calls=gateway(tmp_path,{'status':'ready'})
    for suffix in ['/montara/session/'+('c'*12)+'/waveform','/montara/session/'+('c'*12)+'/result/2','/montara/logo']:
        assert client.get('/urano/v1/native/rpc'+suffix,base_url='https://montara.test',headers=headers).status_code==200
    assert calls==[('hydrate',['@read:'+v]) for v in ['/montara/session/'+('c'*12)+'/waveform','/montara/session/'+('c'*12)+'/result/2','/montara/logo']]


def test_cached_automatic_plan_does_not_rearchive_all_preview_sources(tmp_path):
    source='/var/lib/private/owner-a/Sessions/cccccccccccc/preview/2/tracks/Bass.wav'
    doc={'id':'d'*12,'status':'ready','plan':{'tracks':[{'path':source,'file':'Bass.wav'}]},'analysis_cache_hit':True}
    c,h,calls=gateway(tmp_path,doc,reject_archive=True)
    reply=c.post('/urano/v1/native/rpc/montara/mix',base_url='https://montara.test',headers=h,json={'tracks':[source]})
    assert reply.status_code==200 and reply.json==doc
    assert calls==[('hydrate',[source]),('hydrate',['@read:/montara/mix/'+('d'*12)+'/track/Bass.wav'])]


def test_latest_recovery_reads_metadata_without_active_video_or_archive(tmp_path):
    c,h,calls=gateway(tmp_path,{'status':'done','id':'c'*12,'preview_tracks':['/var/lib/private/owner-a/Sessions/cccccccccccc/preview/1/tracks/Bass.wav']},reject_archive=True)
    for path in ['/montara/recovery/latest','/montara/session/latest','/montara/push/packs/latest']:
        assert c.get('/urano/v1/native/rpc'+path,base_url='https://montara.test',headers=h).status_code==200
    assert calls==[]


def test_lazy_stage_resumes_after_broker_hydration_using_existing_engine_open(tmp_path):
    project='/var/lib/private/owner-a/Projects/selected.zuckervid'
    requests=[]
    c,h,calls=gateway(tmp_path,{},media_result={'ok':True,'active_project':project},
        replies=[{'status':'idle'},{'status':'done','project_path':project},{'status':'done','project_path':project}],requests=requests)
    reply=c.get('/urano/v1/native/rpc/api/v1/wizard/status',base_url='https://montara.test',headers=h)
    assert reply.status_code==200 and reply.json['project_path']==project
    assert calls==[('hydrate',['@active'])]
    assert [r[0]for r in requests]==[('GET','/api/v1/wizard/status'),('POST','/api/v1/wizard/projects/open'),('GET','/api/v1/wizard/status')]
    assert json.loads(requests[1][1]['body'])=={'path':project}


def test_late_stage_poll_cannot_change_active_project(tmp_path):
    project='/var/lib/private/owner-a/Projects/previous.zuckervid';requests=[]
    c,h,calls=gateway(tmp_path,{'status':'idle'},media_result={'ok':True,'active_project':project},requests=requests)
    reply=c.get('/urano/v1/native/rpc/api/v1/wizard/status?project_id='+project,base_url='https://montara.test',headers=h)
    assert reply.status_code==200
    assert calls==[('hydrate',[project])]
    assert len(requests)==1 and requests[0][0][0]=='GET'


def test_explicit_project_open_does_not_recover_old_active_video(tmp_path):
    project='/var/lib/private/owner-a/Projects/selected.zuckervid'
    c,h,calls=gateway(tmp_path,{'project_path':project})
    assert c.post('/urano/v1/native/rpc/api/v1/wizard/projects/open',base_url='https://montara.test',headers=h,json={'path':project}).status_code==200
    assert calls==[('hydrate',[project])]


def test_music_upload_setup_does_not_recover_active_video(tmp_path):
    c,h,calls=gateway(tmp_path,{'chunk_bytes':4*1024**2})
    assert c.get('/urano/v1/native/rpc/montara/uploads',base_url='https://montara.test',headers=h).status_code==200
    assert calls==[('hydrate',[])]

def test_stage_thumbnail_hydrates_only_exact_cache_file(tmp_path):
    client,headers,calls=gateway(tmp_path,{'ok':True})
    target='/api/v1/wizard/review/thumbnail/assets-v2/shot-0001-5da7a78e8dbd5b07894e.jpg'
    response=client.get('/urano/v1/native/rpc'+target,base_url='https://montara.test',headers=headers)
    assert response.status_code==200
    assert calls==[('hydrate',['@read:'+target])]


def test_stage_review_status_does_not_rehydrate_entire_project(tmp_path):
    client,headers,calls=gateway(tmp_path,{'items':[]})
    result=client.get('/urano/v1/native/rpc/api/v1/wizard/review?render=0',base_url='https://montara.test',headers=headers)
    assert result.status_code==200
    assert calls==[]


def test_ready_stage_preview_does_not_rehydrate_project(tmp_path):
    from urano.native_owner_stage_http import native_stage_route
    target='/api/v1/wizard/review/preview/2'
    assert native_stage_route('GET',target,'v=abcdef12&ready=1')
    assert not native_stage_route('GET',target,'ready=1')
    assert not native_stage_route('GET',target,'v=abcdef12&ready=1&full=1')
    client,headers,calls=gateway(tmp_path,{'ok':True})
    client.get('/urano/v1/native/rpc'+target+'?v=abcdef12&ready=1',base_url='https://montara.test',headers=headers)
    assert not calls

def test_edit_details_use_exact_active_shot_recovery(tmp_path):
    c,h,calls=gateway(tmp_path,{'choices':[]})
    uri='/api/v1/edit/shot?index=3'
    assert c.get('/urano/v1/native/rpc'+uri,base_url='https://montara.test',headers=h).status_code==200
    assert calls==[('hydrate',['@read:'+uri])]
