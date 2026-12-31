from uuid import uuid4

import pytest
from montara_core.api.authenticated import SESSION
from montara_core.application.identity import AuthError
from montara_core.domain.projects import ProjectNotFound
from urano.commercial_owner_ledger import OwnerLedger, QuotaError
from urano.modular_core_quota import CoreUploadAdmission
from test_modular_core_preview import system, sign_in, post


def project(client, info):
    response=post(client,"/api/projects",dict(name="Upload project",session_context=info["session_context"]))
    assert response.status_code==201
    return response.get_json()["id"]


def test_existing_jm_ledger_uses_core_identity_and_project(system,tmp_path):
    a,info=sign_in(system,"alice","free")
    b,other=sign_in(system,"bob","pro")
    pa=project(a,info)
    pb=project(b,other)
    ledger=OwnerLedger(tmp_path/"quota.db")
    ledger.assign(info["account_id"],"free")
    ledger.reconcile(info["account_id"],0,{pa:0})
    admission=CoreUploadAdmission(system[5],system[1].projects,ledger)
    token=a.get_cookie(SESSION,domain="montara.test").value
    context=info["session_context"]
    upload=str(uuid4())
    assert admission.reserve(token,context,pa,upload,20_000_000)==upload
    assert admission.reserve(token,context,pa,upload,20_000_000)==upload
    with pytest.raises(QuotaError):
        admission.reserve(token,context,pa,str(uuid4()),251_000_000)
    with pytest.raises(ProjectNotFound):
        admission.reserve(token,context,pb,str(uuid4()),1)
    with pytest.raises(AuthError):
        admission.reserve(token,other["session_context"],pa,str(uuid4()),1)
    with pytest.raises(AuthError):
        admission.reserve("legacy-owner-cookie",context,pa,str(uuid4()),1)


def test_quota_inventory_and_plan_limits_not_browser_flags(system,tmp_path):
    a,info=sign_in(system,"alice","free")
    pa=project(a,info)
    owner=info["account_id"]
    token=a.get_cookie(SESSION,domain="montara.test").value
    context=info["session_context"]
    ledger=OwnerLedger(tmp_path/"quota.db")
    admission=CoreUploadAdmission(system[5],system[1].projects,ledger)
    with pytest.raises(QuotaError):
        admission.reserve(token,context,pa,str(uuid4()),1)
    ledger.assign(owner,"free")
    ledger.reconcile(owner,1_990_000_000,{pa:900_000_000})
    with pytest.raises(QuotaError):
        admission.reserve(token,context,pa,str(uuid4()),11_000_000)
    upload=str(uuid4())
    assert admission.reserve(token,context,pa,upload,9_000_000)==upload
    with pytest.raises(QuotaError):
        admission.reserve(token,context,pa,str(uuid4()),2_000_000)
