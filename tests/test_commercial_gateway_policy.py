import pytest
from urano.commercial_gateway_policy import check_plan_request,Denied
def check(plan,kind,path='',value=None,length=0,method='POST'):
 return check_plan_request(plan,method,path,kind,value or {},length)
def test_file_limits_and_companion():
 with pytest.raises(Denied) as e:check('free','upload-init',value={'size':250_000_001})
 assert e.value.status==413
 check('free','upload-init',value={'size':250_000_000})
 with pytest.raises(Denied):check('free','upload-init',value={'size':10,'video_preview':True})
 with pytest.raises(Denied):check('free','native-recipe',method='GET')
 check('starter','native-recipe',method='GET')
def test_edit_and_branding():
 with pytest.raises(Denied):check('free','branding',value={'mode':'none'})
 check('free','branding',value={'mode':'montara'})
 with pytest.raises(Denied):check('free','shot-patch',value={'edit_component':'framing'})
 with pytest.raises(Denied):check('starter','shot-patch',value={'edit_component':'movement'})
 check('plus','shot-patch',value={'edit_component':'movement'})
def test_free_reel_format_and_duration():
 for value in ({'format':'mix'},{'length':60}):
  with pytest.raises(Denied):check('free','product-write','/montara/push/packs',value)
 check('free','product-write','/montara/push/packs',{'format':'16:9','length':30})
 with pytest.raises(Denied):check('unknown','upload-init',value={'size':10})

def test_explicit_stage_duration_limits():
    import pytest
    from urano.commercial_gateway_policy import check_plan_request,Denied
    path='/api/v1/wizard/start'
    for plan,duration in [('free',120),('starter',600),('plus',1200),('pro',1800)]:
        body={'platform':'youtube','trim_start_sec':10,'trim_end_sec':10+duration}
        check_plan_request(plan,'POST',path,'json',body,0)
        with pytest.raises(Denied):
            check_plan_request(plan,'POST',path,'json',{**body,'trim_end_sec':11+duration},0)
