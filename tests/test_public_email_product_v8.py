from unittest.mock import Mock
from uuid import UUID
import threading

import pytest

from montara_core.api.authenticated import (
    create_authenticated_server,
)
from montara_core.application.identity import AuthenticationService
from montara_core.bootstrap.config import Config
from montara_core.bootstrap.core import build_core
from montara_core.adapters.sqlite_email_credentials import (
    SQLiteEmailCredentials,
)
from montara_core.adapters.sqlite_auth_limits import SQLiteAuthLimits
from montara_core.application.public_auth import PublicEmailAuth
from montara_core.api.public_auth import PublicAuthBoundary

from urano.modular_core_preview import build_local_preview
from urano.commercial_owner_ledger import OwnerLedger

from test_modular_core_preview import (
    FixtureProvider,
    WEB,
    ORIGIN,
    get,
    post,
    sign_in,
)

PASSWORD = "Montara-integration-2027!"


@pytest.fixture
def system(tmp_path):
    config = Config(sqlite_path=tmp_path / "core.db")
    core = build_core(config)
    provider = FixtureProvider()

    auth = AuthenticationService(core.identity, provider)

    credentials = SQLiteEmailCredentials(tmp_path / "auth.sqlite")
    limits = SQLiteAuthLimits(tmp_path / "auth.sqlite")
    mailer = Mock()

    service = PublicEmailAuth(
        auth, credentials, limits, mailer
    )

    server = create_authenticated_server(
        0, ORIGIN, core, auth,
        public_auth=PublicAuthBoundary(service),
    )

    thread = threading.Thread(
        target=server.serve_forever, daemon=True
    )
    thread.start()

    plans = OwnerLedger(tmp_path / "commercial.db")

    try:
        app = build_local_preview(
            WEB,
            ORIGIN,
            auth=auth,
            core_server=server,
            plan_resolver=plans.optional_plan,
            email_auth=True,
        )

        yield (
            app, core, provider, plans,
            config, auth, server, mailer,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def email_account(system, email):
    client = system[0].test_client()
    mailer = system[7]

    response = post(
        client, "/auth/register", {"email": email}
    )
    assert response.status_code == 202, response.data

    token = mailer.send_verification.call_args.args[1]

    response = post(
        client,
        "/auth/verify-email",
        {"token": token, "password": PASSWORD},
    )
    assert response.status_code == 200, response.data

    response = post(
        client,
        "/auth/email-login",
        {"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.data

    me = get(client, "/api/me")
    assert me.status_code == 200

    info = me.get_json()
    UUID(info["account_id"])

    return client, info


def test_public_forms_and_google_available(system):
    client = system[0].test_client()

    page = get(client, "/urano/v1/public/")

    assert page.status_code == 200
    assert b'id="email-login-form"' in page.data
    assert b'id="email-register-form"' in page.data
    assert b'href="/auth/login"' in page.data

    for asset in ("auth.js", "auth.css"):
        assert get(
            client, "/urano/v1/public/assets/" + asset
        ).status_code == 200

    assert get(client, "/verify-email").status_code == 200
    assert get(client, "/reset-password").status_code == 200


def test_email_owner_persistent(system):
    client, info = email_account(
        system, "owner@example.com"
    )

    assert get(client, "/api/me").get_json()[
        "account_id"
    ] == info["account_id"]

    second = system[0].test_client()

    result = post(
        second,
        "/auth/email-login",
        {
            "email": "owner@example.com",
            "password": PASSWORD,
        },
    )

    assert result.status_code == 200

    assert get(second, "/api/me").get_json()[
        "account_id"
    ] == info["account_id"]


def test_google_and_email_project_isolation(system):
    email_client, email_info = email_account(
        system, "owner@example.com"
    )

    google_client, google_info = sign_in(
        system, "owner@example.com", "starter"
    )

    assert email_info["account_id"] != google_info["account_id"]

    saved = post(
        email_client,
        "/api/projects",
        {
            "name": "Private email project",
            "session_context": email_info["session_context"],
        },
    )

    assert saved.status_code == 201, saved.data

    project = saved.get_json()

    assert project["owner_id"] == email_info["account_id"]

    assert get(
        google_client, "/api/projects"
    ).get_json() == []

    assert get(
        google_client, "/api/projects/" + project["id"]
    ).status_code == 404


def test_commercial_owner_isolation(system):
    email_client, email_info = email_account(
        system, "paid@example.com"
    )

    google_client, google_info = sign_in(
        system, "google-owner", "starter"
    )

    plans = system[3]
    plans.assign(email_info["account_id"], "pro")

    path = "/urano/v1/native/commercial-ui/account"

    email_plan = get(email_client, path).get_json()
    google_plan = get(google_client, path).get_json()

    assert email_plan["plan"]["id"] == "pro"
    assert google_plan["plan"]["id"] == "starter"


def test_email_owner_injection_rejected(system):
    client, info = email_account(
        system, "owner@example.com"
    )

    _, other = sign_in(system, "other-owner", "plus")

    result = post(
        client,
        "/api/projects",
        {
            "name": "Forbidden",
            "owner_id": other["account_id"],
            "session_context": info["session_context"],
        },
    )

    assert result.status_code == 400
    assert get(client, "/api/projects").get_json() == []
