import copy
import pytest
from urano.native_owner_captions import valid_caption_composition
from urano.native_owner_stage_http import native_stage_route

def payload():
    return dict(cues=[dict(lines=['Captions QA'],start=.3,end=2.5,words=[],style_override=dict(horizontal=50,vertical=65,size=96,color='#FFFFFF',font='Arial',animation_in='none',animation_out='none',fun_effect='none'))],style='hard_shadow',lang='und',texts=[],images=[],videos=[],letterbox={'enabled':False},header={'title_enabled':False,'title':'','logo_source':'none'})

def test_exact_compose_contract():
    assert valid_caption_composition(payload())
    for method in ('GET','POST'):
        assert native_stage_route(method,'/api/v1/wizard/compose').kind=='captions-compose'
    for method in ('PATCH','DELETE','PUT','HEAD'):
        assert native_stage_route(method,'/api/v1/wizard/compose') is None
    assert native_stage_route('POST','/api/v1/wizard/compose','source=/etc/passwd') is None

@pytest.mark.parametrize('case',range(13))
def test_caption_composition_rejects_paths_and_malformed_values(case):
    body=payload()
    if case==0:body['images']=[{'path':'/etc/passwd'}]
    if case==1:body['videos']=[{'path':'/other-owner/video.mp4'}]
    if case==2:body['header']['logo_source']='custom'
    if case==3:body['project_id']='/other-owner/project'
    if case==4:body['cues'][0]['start']=float('nan')
    if case==5:body['cues'][0]['end']=-1
    if case==6:body['cues'][0]['style_override']['font']='/etc/passwd'
    if case==7:body['style']=[]
    if case==8:body['cues'][0]['style_override']['font']=[]
    if case==9:body['cues'][0]['style_override']['fun_effect']=[]
    if case==10:body['header']['title']='x'*501
    if case==11:body['cues'][0]['words']=[{'text':'late','start':4,'end':5}]
    if case==12:body['cues'][0]['style_override']['horizontal']=float('inf')
    assert not valid_caption_composition(body)
