"""Offline identity migration experiment for a NEW isolated Core database.

Do not run against production. This preserves an existing verified Google
subject -> owner UUID mapping, not project data or passwords. Source read-only.
No emails are used for identity. No deployment entrypoint.
"""
from pathlib import Path
import sqlite3

from montara_core.domain.projects import validate_id

GOOGLE_ISSUER = "https://accounts.google.com"


def seed_google_owners(legacy_db, fresh_core_db):
    src, dst = Path(legacy_db).resolve(strict=True), Path(fresh_core_db).resolve(strict=True)
    if src == dst or src.parent == dst.parent:
        raise ValueError("legacy and isolated Core database must be separate")
    with sqlite3.connect(src.as_uri()+"?mode=ro", uri=True) as source:
        rows = source.execute(
            "SELECT google_sub,owner_id FROM urano_google_owners ORDER BY google_sub"
        ).fetchall()
    if not rows:
        raise ValueError("no existing identities to migrate")
    subjects, owners = set(), set()
    for subject, owner in rows:
        if (not isinstance(subject, str) or not 1 <= len(subject) <= 255
                or any(ord(ch) < 33 or ord(ch) > 126 for ch in subject)):
            raise ValueError("invalid legacy subject")
        validate_id(owner)
        if subject in subjects or owner in owners:
            raise ValueError("ambiguous legacy identity")
        subjects.add(subject)
        owners.add(owner)
    expected = {(GOOGLE_ISSUER, subject, owner) for subject, owner in rows}
    # Existing, initialized Core candidate only. Fail on any unexpected account,
    # identity, project or task, without altering the legacy or existing Core.
    with sqlite3.connect(dst.as_uri()+"?mode=rw", uri=True, isolation_level=None) as target:
        target.execute("PRAGMA foreign_keys=ON")
        target.execute("BEGIN IMMEDIATE")
        try:
            if target.execute("PRAGMA user_version").fetchone() != (5,):
                raise ValueError("unverified Core schema")
            identities = set(target.execute("SELECT issuer,subject,account_id FROM oidc_identities"))
            accounts = {r[0] for r in target.execute("SELECT id FROM accounts")}
            if target.execute("SELECT 1 FROM projects LIMIT 1").fetchone():
                raise ValueError("target has projects")
            if target.execute("SELECT 1 FROM jobs LIMIT 1").fetchone():
                raise ValueError("target has jobs")
            if identities == expected and accounts == owners:
                target.commit()
                return len(rows)
            if identities or accounts:
                raise ValueError("target is not empty or is a different identity migration")
            target.executemany("INSERT INTO accounts(id) VALUES (?)", [(o,) for o in sorted(owners)])
            target.executemany("INSERT INTO oidc_identities(issuer,subject,account_id) VALUES (?,?,?)",
                               sorted(expected))
            if target.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("Core foreign key violation")
            target.commit()
        except BaseException:
            target.rollback()
            raise
    return len(rows)
