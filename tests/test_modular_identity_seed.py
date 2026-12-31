"""Fixture-only offline migration; existing owner IDs remain stable."""
import sqlite3
from uuid import uuid4

import pytest
from montara_core.bootstrap.config import Config
from montara_core.bootstrap.core import build_core
from urano.modular_identity_seed import GOOGLE_ISSUER, seed_google_owners


def fixture(tmp_path):
    legacy=tmp_path/"legacy"; legacy.mkdir()
    fresh=tmp_path/"fresh"; fresh.mkdir()
    src=legacy/"owners.sqlite"
    dst=fresh/"core.sqlite"
    a,b=str(uuid4()),str(uuid4())
    with sqlite3.connect(src) as db:
        db.execute("CREATE TABLE urano_google_owners(google_sub TEXT PRIMARY KEY,owner_id TEXT NOT NULL UNIQUE)")
        db.executemany("INSERT INTO urano_google_owners VALUES (?,?)",[("subject-a",a),("subject-b",b)])
    core=build_core(Config(sqlite_path=dst))
    return src,dst,core,a,b


def test_preserves_uuid_and_is_idempotent(tmp_path):
    src,dst,core,a,b=fixture(tmp_path)
    before=src.read_bytes()
    assert seed_google_owners(src,dst)==2
    assert seed_google_owners(src,dst)==2
    assert core.identity.resolve_identity(GOOGLE_ISSUER,"subject-a")==a
    assert core.identity.resolve_identity(GOOGLE_ISSUER,"subject-b")==b
    assert core.identity.resolve_identity("https://different.test","subject-a") not in (a,b)
    assert src.read_bytes()==before


def test_refuses_conflicting_target_without_change(tmp_path):
    src,dst,core,a,b=fixture(tmp_path)
    existing=core.identity.resolve_identity(GOOGLE_ISSUER,"subject-a")
    assert existing!=a
    before=dst.read_bytes()
    with pytest.raises(ValueError,match="not empty"):
        seed_google_owners(src,dst)
    assert dst.read_bytes()==before
    assert core.identity.resolve_identity(GOOGLE_ISSUER,"subject-a")==existing


def test_refuses_target_with_projects(tmp_path):
    src,dst,core,a,b=fixture(tmp_path)
    seed_google_owners(src,dst)
    core.projects.create_project(a,"Existing")
    with pytest.raises(ValueError,match="projects"):
        seed_google_owners(src,dst)
