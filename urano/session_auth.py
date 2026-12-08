"""Opaque, revocable server-side sessions for a future trusted login flow.

IMPORTANT: issue() is server-only. Never expose an unauthenticated endpoint that
allows visitors to select owner_id. The account/login provider is NOT included.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from urano.project_catalog import ProjectCatalog

SESSION_COOKIE = "__Host-montara-urano"
_TOKEN_RE = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class IssuedSession:
    token: str
    csrf: str
    expires_at: int


@dataclass(frozen=True)
class VerifiedSession:
    owner_id: str
    csrf_hash: str
    expires_at: int

    profile: tuple[str, str, str] | None = None

    def matches_csrf(self, candidate: str | None) -> bool:
        if not isinstance(candidate, str) or not _TOKEN_RE.fullmatch(candidate):
            return False
        return hmac.compare_digest(self.csrf_hash, _digest(candidate))


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


class SessionStore:
    """DB-backed opaque sessions. Only SHA256 digests are stored at rest."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        if not self.db_path.parent.is_dir():
            raise ValueError("Session database parent must exist and be private")
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS urano_auth_sessions (
                token_hash TEXT PRIMARY KEY,
                csrf_hash TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            )""")
            db.execute("BEGIN IMMEDIATE")
            if "profile_json" not in {row[1] for row in db.execute("PRAGMA table_info(urano_auth_sessions)")}:
                db.execute("ALTER TABLE urano_auth_sessions ADD COLUMN profile_json TEXT")
            db.execute("""CREATE INDEX IF NOT EXISTS urano_auth_expiry
                       ON urano_auth_sessions(expires_at)""")

    def language(self, owner_id: str, value: str | None = None) -> str:
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS urano_owner_language
                       (owner_id TEXT PRIMARY KEY, language TEXT NOT NULL)""")
            if value is not None:
                db.execute("""INSERT INTO urano_owner_language VALUES (?, ?)
                           ON CONFLICT(owner_id) DO UPDATE SET language=excluded.language""",
                           (owner_id, value))
            row = db.execute("SELECT language FROM urano_owner_language WHERE owner_id=?",
                             (owner_id,)).fetchone()
        return row[0] if row else "en"

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.db_path), timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    def issue(self, verified_owner_id: str, *, ttl_seconds: int = 3 * 86400,
              now: int | None = None,
              profile: tuple[str, str, str] | None = None) -> IssuedSession:
        """Called ONLY after real login validates a user; not a public route."""
        owner_id = ProjectCatalog._principal(verified_owner_id)
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3 * 86400:
            raise ValueError("Session TTL must be 1..259200 seconds")
        timestamp = int(time.time()) if now is None else now
        token, csrf = secrets.token_hex(32), secrets.token_hex(32)
        expires_at = timestamp + ttl_seconds
        with self._connect() as db:
            db.execute("""INSERT INTO urano_auth_sessions
                       (token_hash,csrf_hash,owner_id,expires_at,profile_json) VALUES(?,?,?,?,?)""",
                       (_digest(token), _digest(csrf), owner_id, expires_at,
                        json.dumps(profile) if profile else None))
        return IssuedSession(token, csrf, expires_at)

    def verify(self, token: str | None, *, now: int | None = None) -> VerifiedSession | None:
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            return None
        timestamp = int(time.time()) if now is None else now
        with self._connect() as db:
            row = db.execute("""SELECT owner_id,csrf_hash,expires_at,profile_json FROM urano_auth_sessions
                                WHERE token_hash=? AND expires_at>?""",
                             (_digest(token), timestamp)).fetchone()
        if row is None:
            return None
        profile = tuple(json.loads(row["profile_json"])) if row["profile_json"] else None
        return VerifiedSession(row["owner_id"], row["csrf_hash"], row["expires_at"], profile)

    def rotate_csrf(self, token: str | None, *, now: int | None = None) -> str | None:
        """Refresh CSRF after a page reload without extending session lifetime."""
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            return None
        timestamp = int(time.time()) if now is None else now
        csrf = secrets.token_hex(32)
        with self._connect() as db:
            result = db.execute("""UPDATE urano_auth_sessions SET csrf_hash=?
                    WHERE token_hash=? AND expires_at>?""",
                    (_digest(csrf), _digest(token), timestamp))
        return csrf if result.rowcount == 1 else None

    def refresh_native_csrf(self, token: str | None, *, now: int | None = None) -> str | None:
        """Stable synchronizer token for tabs sharing a native Owner session.

        Derive from the secret HttpOnly session token using a separate HMAC
        domain. Only its digest is persisted; refresh never extends expiry.
        A legacy random CSRF is replaced on the first native refresh. A new
        login has a new secret and cannot share another session's CSRF.
        Other applications retain their explicit rotation contract.
        """
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            return None
        timestamp = int(time.time()) if now is None else now
        csrf = hmac.new(bytes.fromhex(token), b"montara/native-owner/csrf/v1",
                        hashlib.sha256).hexdigest()
        with self._connect() as db:
            result = db.execute("""UPDATE urano_auth_sessions SET csrf_hash=?
                    WHERE token_hash=? AND expires_at>?""",
                    (_digest(csrf), _digest(token), timestamp))
        return csrf if result.rowcount == 1 else None

    def revoke(self, token: str | None) -> None:
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            return
        with self._connect() as db:
            db.execute("DELETE FROM urano_auth_sessions WHERE token_hash=?", (_digest(token),))


def set_session_cookie(response, session: IssuedSession) -> None:
    """Secure-only cookie; domain omitted to satisfy __Host- constraints."""
    response.set_cookie(SESSION_COOKIE, session.token, secure=True, httponly=True,
                        samesite="Lax", path="/", max_age=max(0, session.expires_at - int(time.time())))
