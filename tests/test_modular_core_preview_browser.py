"""Actual Chromium test of the local JM UI with Core HTTP and fixture IdP."""
from pathlib import Path
import threading
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server
from flask import redirect, request
from montara_core.api.authenticated import create_authenticated_server
from montara_core.application.identity import AuthenticationService
from montara_core.bootstrap.config import Config
from montara_core.bootstrap.core import build_core
from urano.modular_core_preview import build_local_preview
from urano.commercial_owner_ledger import OwnerLedger
from test_modular_core_preview import FixtureProvider, WEB


def test_browser_core_login_create_and_logout(tmp_path):
    # A short-lived loopback TLS server only. No production secrets or provider.
    web=make_server("127.0.0.1",0,lambda e,s:[],ssl_context="adhoc")
    origin=f"https://127.0.0.1:{web.server_port}"
    core=build_core(Config(sqlite_path=tmp_path/"core.db"))
    class BrowserFixtureProvider(FixtureProvider):
        def authorization_url(self,state,nonce,challenge):
            return super().authorization_url(state,nonce,challenge).replace('https://idp.test/authorize',origin+'/_fixture/authorize',1)
    provider=BrowserFixtureProvider()
    auth=AuthenticationService(core.identity,provider)
    server=create_authenticated_server(0,origin,core,auth)
    ledger=OwnerLedger(tmp_path/"commercial.db")
    owner=core.identity.resolve_identity("https://idp.test","browser-owner")
    ledger.assign(owner,"starter")
    web.app=build_local_preview(WEB,origin,auth=auth,core_server=server,
        plan_resolver=ledger.optional_plan)
    @web.app.get("/_fixture/authorize")
    def fixture_authorize():
        state,code=provider.issue(request.url,"browser-owner")
        return redirect(origin+"/auth/callback?"+urlencode(dict(state=state,code=code)),code=303)
    threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (web,server)]
    for t in threads:t.start()
    try:
        with sync_playwright() as pw:
            brave=Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
            opts={"executable_path":str(brave)} if brave.is_file() else {}
            browser=pw.chromium.launch(headless=True,**opts)
            context=browser.new_context(ignore_https_errors=True)
            page=context.new_page()
            page.goto(origin)
            expect(page.locator("#guestLogin")).to_have_text("Log in")
            expect(page.locator("#coreProjectPanel")).to_be_hidden()
            page.locator("#guestLogin").click()
            page.locator(".guest-google").click()
            expect(page.locator("#coreProjectPanel")).to_be_visible()
            expect(page.locator("#corePlan")).to_have_text("Starter")
            page.locator("#coreProjectName").fill("Browser project")
            page.locator("#coreCreate").click()
            expect(page.locator("#coreProjectList")).to_contain_text("Browser project")
            page.screenshot(path=str(tmp_path/"main-modular-browser.png"),full_page=True)
            page.reload()
            expect(page.locator("#coreProjectList")).to_contain_text("Browser project")
            page.locator("#guestLogin").click()
            expect(page.locator("#guestLogin")).to_have_text("Log in")
            expect(page.locator("#coreProjectPanel")).to_be_hidden()
            context.close()
            browser.close()
    finally:
        for s in (web,server):
            s.shutdown();s.server_close()
        for t in threads:t.join(5)
