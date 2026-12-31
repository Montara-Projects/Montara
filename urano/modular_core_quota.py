"""Internal local integration: Core-owned identity/project + JM quota ledger.

Not an upload endpoint. The physical inventory and settlement remain trusted
server operations; no successful reservation implies an upload or R2 write.
"""
from hmac import compare_digest
from montara_core.application.identity import AuthError


class CoreUploadAdmission:
    def __init__(self, auth, projects, ledger):
        self._auth = auth
        self._projects = projects
        self._ledger = ledger

    def reserve(self, token, session_context, project_id, upload_id, size):
        session = self._auth.session(token)
        if (not isinstance(session_context, str) or not session_context.isascii()
                or not compare_digest(session.context, session_context)):
            raise AuthError("session changed")
        # Core establishes ownership before the existing JM atomic ledger is touched.
        project = self._projects.get_project(session.account, project_id)
        return self._ledger.reserve(session.account, project.id, upload_id, size)
