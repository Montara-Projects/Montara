from pathlib import Path
from unittest.mock import Mock
import threading

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from montara_core.api.authenticated import create_authenticated_server
from montara_core.application.identity import AuthenticationService
from montara_core.bootstrap.config import Config
from montara_core.bootstrap.core import build_core
from montara_core.adapters.sqlite_email_credentials import SQLiteEmailCredentials
from montara_core.adapters.sqlite_auth_limits import SQLiteAuthLimits
from montara_core.application.public_auth import PublicEmailAuth
from montara_core.api.public_auth import PublicAuthBoundary

from urano.modular_core_preview import build_local_preview
from urano.commercial_owner_ledger import OwnerLedger
from test_modular_core_preview import FixtureProvider, WEB


def test_browser_email_registration_and_recovery(tmp_path):
    web = make_server(
        "127.0.0.1", 0,
        lambda e, s: [],
        ssl_context="adhoc",
    )

    origin = f"https://127.0.0.1:{web.server_port}"

    config = Config(sqlite_path=tmp_path / "core.db")
    core = build_core(config)

    auth = AuthenticationService(
        core.identity, FixtureProvider()
    )

    credentials = SQLiteEmailCredentials(tmp_path / "auth.sqlite")
    limits = SQLiteAuthLimits(tmp_path / "auth.sqlite")
    mailer = Mock()

    service = PublicEmailAuth(
        auth, credentials, limits, mailer
    )

    server = create_authenticated_server(
        0, origin, core, auth,
        public_auth=PublicAuthBoundary(service),
    )

    ledger = OwnerLedger(tmp_path / "commercial.db")

    web.app = build_local_preview(
        WEB, origin,
        auth=auth,
        core_server=server,
        plan_resolver=ledger.optional_plan,
        email_auth=True,
    )

    threads = [
        threading.Thread(
            target=s.serve_forever, daemon=True
        )
        for s in (web, server)
    ]

    for thread in threads:
        thread.start()

    email = "browser-v8@example.com"
    password = "Montara-browser-2027!"
    new_password = "Montara-recovered-2027!"

    try:
        with sync_playwright() as pw:
            brave = Path(
                "/Applications/Brave Browser.app/"
                "Contents/MacOS/Brave Browser"
            )

            options = (
                {"executable_path": str(brave)}
                if brave.is_file() else {}
            )

            browser = pw.chromium.launch(
                headless=True, **options
            )

            context = browser.new_context(
                ignore_https_errors=True
            )

            page = context.new_page()
            page.goto(origin)

            page.locator("#guestLogin").click()

            expect(
                page.locator("#email-login-form")
            ).to_be_visible()

            page.locator(
                '[data-auth-view="register"]'
            ).click()

            register = page.locator("#email-register-form")

            register.locator('[name="email"]').fill(email)
            register.locator('[type="submit"]').click()

            expect(
                page.locator("#email-auth-status")
            ).to_contain_text("check your email")

            token = mailer.send_verification.call_args.args[1]

            page.goto(
                origin + "/verify-email#token=" + token
            )

            verify = page.locator("#email-verify-form")

            expect(verify).to_be_visible()

            verify.locator('[name="password"]').fill(password)
            verify.locator('[type="submit"]').click()

            expect(
                page.locator("#email-auth-status")
            ).to_contain_text("Account activated")

            assert token not in page.url

            login = page.locator("#email-login-form")

            login.locator('[name="email"]').fill(email)
            login.locator('[name="password"]').fill(password)
            login.locator('[type="submit"]').click()

            expect(
                page.locator("#coreProjectPanel")
            ).to_be_visible()

            page.locator("#coreProjectName").fill(
                "V8 email browser project"
            )

            page.locator("#coreCreate").click()

            expect(
                page.locator("#coreProjectList")
            ).to_contain_text("V8 email browser project")

            page.reload()

            expect(
                page.locator("#coreProjectList")
            ).to_contain_text("V8 email browser project")

            page.locator("#guestLogin").click()

            expect(
                page.locator("#coreProjectPanel")
            ).to_be_hidden()

            page.locator("#guestLogin").click()

            page.locator(
                '[data-auth-view="request-reset"]'
            ).click()

            recovery = page.locator(
                "#email-request-reset-form"
            )

            recovery.locator('[name="email"]').fill(email)
            recovery.locator('[type="submit"]').click()

            expect(
                page.locator("#email-auth-status")
            ).to_contain_text("check your email")

            token = mailer.send_password_reset.call_args.args[1]

            page.goto(
                origin + "/reset-password#token=" + token
            )

            reset = page.locator("#email-reset-form")

            expect(reset).to_be_visible()

            reset.locator('[name="password"]').fill(
                new_password
            )

            reset.locator('[type="submit"]').click()

            expect(
                page.locator("#email-auth-status")
            ).to_contain_text("Password updated")

            login = page.locator("#email-login-form")

            login.locator('[name="email"]').fill(email)
            login.locator('[name="password"]').fill(new_password)
            login.locator('[type="submit"]').click()

            expect(
                page.locator("#coreProjectPanel")
            ).to_be_visible()

            expect(
                page.locator("#coreProjectList")
            ).to_contain_text("V8 email browser project")

            page.screenshot(
                path=str(tmp_path / "v8-email-browser.png"),
                full_page=True,
            )

            context.close()
            browser.close()

    finally:
        for s in (web, server):
            s.shutdown()
            s.server_close()

        for thread in threads:
            thread.join(5)
