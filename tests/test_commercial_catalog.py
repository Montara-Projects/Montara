import pytest
from urano.commercial_catalog import (
    GB, MB, PAID, PLANS, allows_feature, within_production_quota, within_cloud_upload
)


def test_catalogue_and_visibility():
    assert list(PAID) == ["starter", "plus", "pro"]
    assert [x[1] for x in PAID.values()] == [1499, 2999, 4990]
    assert [PLANS[k].storage_bytes for k in PLANS] == [2*GB, 50*GB, 130*GB, 200*GB, 50*GB]
    assert PLANS["free"].public()["watermark"]
    with pytest.raises(ValueError):
        PLANS["developer"].public()


@pytest.mark.parametrize("plan,push,stage", [("starter",4,1), ("plus",10,4), ("pro",None,30), ("developer",None,30)])
def test_paid_production_counts(plan, push, stage):
    assert within_production_quota(plan,"stage",push_used=0,stage_used=stage-1)
    assert not within_production_quota(plan,"stage",push_used=0,stage_used=stage)
    if push is not None:
        assert within_production_quota(plan,"push",push_used=push-1,stage_used=stage)
        assert not within_production_quota(plan,"push",push_used=push,stage_used=0)
    else:
        assert within_production_quota(plan,"push",push_used=1_000,stage_used=stage)
        assert not PLANS["pro"].public()["remote_budget_certified"]


def test_free_exclusive_trial():
    assert within_production_quota("free","stage",push_used=0,stage_used=0)
    assert within_production_quota("free","push",push_used=1,stage_used=0)
    assert not within_production_quota("free","push",push_used=2,stage_used=0)
    assert not within_production_quota("free","stage",push_used=1,stage_used=0)
    assert not within_production_quota("free","push",push_used=0,stage_used=1)
    assert not within_production_quota("unknown","push",push_used=0,stage_used=0)
    assert not within_production_quota("free","push",push_used=-1,stage_used=0)


def test_feature_access_is_explicit():
    for plan in ("starter","plus","pro","developer"):
        assert allows_feature(plan,"mixer_full")
    assert not allows_feature("free","mixer_full")
    assert not allows_feature("free","swap")
    assert not allows_feature("starter","camera_360")
    assert allows_feature("plus","camera_360")
    assert allows_feature("developer","experimental")
    assert not allows_feature("unknown","push")
    assert not allows_feature("pro","experimental")


def test_cloud_limits_and_account_cap():
    assert within_cloud_upload("free",file_bytes=250*MB,project_bytes=0,account_bytes=0)
    assert not within_cloud_upload("free",file_bytes=250*MB+1,project_bytes=0,account_bytes=0)
    assert not within_cloud_upload("starter",file_bytes=GB,project_bytes=4*GB+1,account_bytes=4*GB+1)
    assert not within_cloud_upload("developer",file_bytes=GB,project_bytes=49*GB+1,account_bytes=49*GB+1)
    assert not within_cloud_upload("plus",file_bytes=-1,project_bytes=0,account_bytes=0)
    assert not within_cloud_upload("starter",file_bytes=1,project_bytes=GB,account_bytes=0)
