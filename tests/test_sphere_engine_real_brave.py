"""Real Engine spherical-source-frame endpoint, actual Brave panorama decode."""
import os,subprocess,sys,threading
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
ENGINE=ROOT.parent/'engine-a10'
sys.path.insert(0,str(ENGINE))
from core.project import create_project,file_record
from server.api import create_app

def test_real_engine_endpoint_in_brave(tmp_path,monkeypatch):
    monkeypatch.setenv('ZUCKER_DATA_ROOT',str(tmp_path/'data'))
    source=ROOT/'tests/fixtures/real/cam-360.mp4'
    project=create_project('Sphere browser',str(tmp_path/'Sphere.zuckervid'))
    project.data['inputs']['videos']=[file_record(str(source))]
    project.save()
    app=create_app(project_path=str(project.folder))
    server=make_server('127.0.0.1',0,app)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    js=(ROOT/'web/montara.js').read_text()
    start=js.index('  const frame = new Image();',js.index('function setupSphere(file, root)'))
    end=js.index('\n  function wrap(v)',start)
    snippet=js[start:end]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True)
            page=browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/api/v1/wizard/status')
            page.evaluate('document.body.innerHTML=`<div id="root"><div class="pano"><div class="pano-img"></div><span class="loading">Loading</span></div></div>`')
            bootstrap='''const root=document.querySelector('#root'),pano=root.querySelector('.pano'),panoImg=root.querySelector('.pano-img');
            const file={path:'''+repr(str(source))+'''};let placed=0,previewed=0;const place=()=>placed++,preview=()=>previewed++;'''
            page.add_script_tag(content=bootstrap+snippet)
            page.wait_for_function('document.querySelector(".pano-img").style.backgroundImage.includes("blob:")',timeout=60000)
            assert page.evaluate('document.querySelector(".loading").hidden')
            assert page.evaluate('placed')>0 and page.evaluate('previewed')>0
            assert not page.get_by_role('button',name='Retry 360 frame').is_visible()
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
