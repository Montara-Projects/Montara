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

def test_browser_real_product_render(tmp_path):
    import os,time,hashlib
    import pytest
    from montara_core.adapters.sqlite_product import SQLiteProductStore
    from montara_core.application.projects import ProjectService
    from montara_core.application.jobs import JobService
    from montara_core.bootstrap.core import CoreServices
    from urano.modular_product_worker import commercial_policy,storage_policy,render_claim,probe
    root=os.getenv("MONTARA_REAL_INPUT");video=os.getenv("MONTARA_REAL_VIDEO")
    if not root or not video:pytest.skip("authorized local real media required")
    root=Path(root);video=Path(video)
    mode=os.getenv("MONTARA_BROWSER_MODE","push")
    assert mode in ("push","stage","mixer")
    web=make_server("127.0.0.1",0,lambda e,s:[],ssl_context="adhoc")
    origin=f"https://127.0.0.1:{web.server_port}"
    (tmp_path/"sources").mkdir();(tmp_path/"artifacts").mkdir()
    store=SQLiteProductStore(tmp_path/"core.sqlite",source_root=tmp_path/"sources",artifact_root=tmp_path/"artifacts",
        policy=commercial_policy,storage_policy=storage_policy)
    class BrowserFixtureProvider(FixtureProvider):
        def authorization_url(self,state,nonce,challenge):
            return super().authorization_url(state,nonce,challenge).replace("https://idp.test/authorize",origin+"/_fixture/authorize",1)
    provider=BrowserFixtureProvider();auth=AuthenticationService(store,provider)
    owner=store.resolve_identity("https://idp.test","browser-owner")
    store.set_product_entitlement(owner,"pro","browser-local")
    core=CoreServices(ProjectService(store),JobService(store),None,None,store)
    server=create_authenticated_server(0,origin,core,auth)
    web.app=build_local_preview(WEB,origin,auth=auth,core_server=server,plan_resolver=lambda _:None,product_store=store)
    @web.app.get("/_fixture/authorize")
    def fixture_authorize():
        state,code=provider.issue(request.url,"browser-owner")
        return redirect(origin+"/auth/callback?"+urlencode(dict(state=state,code=code)),code=303)
    threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (web,server)]
    for t in threads:t.start()
    stop=threading.Event();rendered=[];errors=[]
    def worker():
        while not stop.wait(.2):
            claim=store.claim_product()
            if claim:
                try:rendered.append(render_claim(store,claim,tmp_path/"workers"))
                except Exception as exc:errors.append(str(exc))
                if len(rendered)+len(errors)>=(1 if mode=="mixer" else 2):return
    engine=threading.Thread(target=worker,daemon=True);engine.start()
    try:
        with sync_playwright() as pw:
            brave=Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
            browser=pw.chromium.launch(headless=True,**({"executable_path":str(brave)} if brave.is_file() else {}))
            context=browser.new_context(ignore_https_errors=True,accept_downloads=True)
            page=context.new_page()
            page.goto(origin)
            page.locator("#guestLogin").click();page.locator(".guest-google").click()
            expect(page.locator("#corePlan")).to_have_text("Premium")
            page.locator("#coreProjectName").fill("Real mixed media")
            page.locator("#coreCreate").click()
            expect(page.locator("#coreSelectedProject")).to_have_text("Real mixed media")
            if mode=="mixer":
                page.locator('[data-intent="music"]').click();page.locator('[data-audio-task="song"]').click()
                audio=[str(root/"original.m4a"),str(root/"extracted.m4a")];num=2
            else:
                page.locator('[data-intent="video"]').click()
                page.locator('[data-platform="'+("reel" if mode=="push" else "youtube")+'"]').click()
                visuals=[str(root/"photo-1.jpg"),str(video),str(root/"photo-2.jpg")] if mode=="push" else [str(video)]
                with page.expect_file_chooser() as info:page.locator('[data-drop="video"]').click()
                info.value.set_files(visuals)
                expect(page.locator("#coreSourceList li")).to_have_count(len(visuals),timeout=60000)
                audio=[str(root/"long-music.m4a")] if mode=="push" else [os.environ["MONTARA_STAGE_AUDIO"]]
                num=len(visuals)+1
            with page.expect_file_chooser() as info:page.locator('[data-drop="audio"]').click()
            info.value.set_files(audio)
            expect(page.locator("#coreSourceList li")).to_have_count(num,timeout=60000)
            page.locator("#coreDuration").fill("10" if mode=="mixer" else "20")
            page.locator("#coreStart").fill("2" if mode=="push" else "0")
            page.locator("#coreQuality").select_option("1080")
            if mode=="mixer":
                expect(page.locator("#coreMixControls")).to_be_visible()
                page.locator("#coreMixControls summary").click()
                page.locator("#coreFaders input[data-role=fader]").first.fill("-6")
                page.locator("#coreFaders input[data-role=mute]").last.check()
            page.locator("#coreRender").click()
            if mode!="mixer":
                expect(page.locator("#coreFrames")).to_be_visible(timeout=180000)
                expect(page.locator("#coreFrameList .frame").first).to_be_visible()
                assert len(rendered)==1 and not errors
                assert not list((tmp_path/"artifacts").rglob("result.mp4"))
                if mode=="push":
                    expect(page.locator("#coreFrameList img").first).to_be_visible()
                    page.locator("#coreFrameList .swap").first.click()
                    page.locator("#coreFrameList .shot-edit").nth(1).click()
                    second=page.locator("#coreFrameList .frame").nth(1)
                    second.locator("[data-control=framing]").check()
                    second.locator("[data-control=zoom]").fill("1.15")
                    second.locator("[data-control=movement]").select_option("false")
                    if os.getenv("MONTARA_BROWSER_CAPTIONS")=="1":
                        page.locator("#coreCaptionControls summary").click()
                        page.locator("#coreCaptionStyle").select_option("bold_pop")
                        page.locator("#coreCaptionAdd").click()
                        first=page.locator("#coreCaptionCues fieldset").nth(0)
                        first.locator("[data-role=text]").fill("Montara QA one")
                        first.locator("[data-role=start]").fill("1")
                        first.locator("[data-role=end]").fill("3")
                        page.locator("#coreCaptionAdd").click()
                        second_cue=page.locator("#coreCaptionCues fieldset").nth(1)
                        second_cue.locator("[data-role=text]").fill("Montara QA two")
                        second_cue.locator("[data-role=start]").fill("7")
                        second_cue.locator("[data-role=end]").fill("9")
                        page.screenshot(path=str(tmp_path/"caption-editor.png"),full_page=True)

                page.locator("#coreRenderEdits").click()
            expect(page.locator("#coreDownload")).to_be_visible(timeout=180000)
            assert rendered and not errors,errors
            player=page.locator("#coreResultAudio" if mode=="mixer" else "#coreResultVideo")
            expect(player).to_be_visible()
            page.wait_for_function("(id)=>document.querySelector(id).readyState>=1",arg="#coreResultAudio" if mode=="mixer" else "#coreResultVideo",timeout=30000)
            assert abs(player.evaluate("(p)=>p.duration")-(10 if mode=="mixer" else 20))<.3
            if mode=="push" and os.getenv("MONTARA_BROWSER_CAPTIONS")=="1":
                ass=next((tmp_path/"workers").rglob("captions.ass")).read_text()
                assert "Montara QA one" in ass and "Montara QA two" in ass
                player.evaluate("(p)=>{p.currentTime=2}")
                page.wait_for_function("()=>!document.querySelector('#coreResultVideo').seeking")
                page.screenshot(path=str(tmp_path/"caption-final-preview.png"),full_page=True)
                response=context.request.get(origin+player.get_attribute("src"),headers={"Range":"bytes=0-63"})
                assert response.status==206 and len(response.body())==64
            with page.expect_download() as info:page.locator("#coreDownload").click()
            download=info.value;path=tmp_path/("browser-download.mp3" if mode=="mixer" else "browser-download.mp4");download.save_as(path)
            artifact=store.product_artifact(owner,rendered[-1].id)
            assert hashlib.sha256(path.read_bytes()).digest()==hashlib.sha256(artifact.read_bytes()).digest()
            kind,_,ms,v,a=probe(path)
            if mode=="mixer":
                assert kind=="audio" and a and not v and abs(ms-10000)<=250
                import json
                receipt=json.loads(next((tmp_path/"workers").rglob("mixer-edit.json")).read_text())
                assert list(receipt["faders"].values())==[-6,0] or list(receipt["faders"].values())==[-6]
                assert True in receipt["mutes"].values()
            else:assert kind=="video" and a and (v[0]["width"],v[0]["height"])==((1080,1920) if mode=="push" else (1920,1080)) and ms==20000
            if mode=="push":
                expect(page.locator("#coreFrames")).to_be_visible()
                expect(page.locator("#coreFrameList .frame").first).to_be_visible()
            page.screenshot(path=str(tmp_path/"browser-real-result.png"),full_page=True)
            print("REAL_BROWSER_"+mode.upper(),ms,[(x["width"],x["height"]) for x in v],flush=True)
            context.close();browser.close()
    finally:
        stop.set();engine.join(200)
        for s in (web,server):s.shutdown();s.server_close()
        for t in threads:t.join(5)
