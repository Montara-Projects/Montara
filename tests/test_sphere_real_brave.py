"""Brave decodes a frame from a real 360 fixture and exercises the selector retry."""
import os,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def test_real_360_frame_selector_retry_in_brave(tmp_path):
    source=ROOT/'tests/fixtures/real/cam-360.mp4'
    frame=tmp_path/'sphere.jpg'
    subprocess.run(['ffmpeg','-v','error','-y','-ss','0.5','-i',str(source),'-frames:v','1',str(frame)],check=True)
    assert frame.stat().st_size>1000
    js=(ROOT/'web/montara.js').read_text()
    start=js.index('  const frame = new Image();',js.index('function setupSphere(file, root)'))
    end=js.index('\n  function wrap(v)',start)
    snippet=js[start:end]
    html='<div id="root"><div class="pano"><div class="pano-img"></div><span class="loading">Loading</span></div></div>'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True)
        page=browser.new_page()
        page.route('http://sphere.test/',lambda route:route.fulfill(body=html,content_type='text/html'))
        attempts=[]
        def frame_route(route):
            attempts.append(1)
            if len(attempts)==1:route.fulfill(status=503,body='not ready')
            else:route.fulfill(path=frame,content_type='image/jpeg')
        page.route('**/api/v1/wizard/spherical-source-frame?*',frame_route)
        page.goto('http://sphere.test/')
        bootstrap='''const root=document.querySelector('#root'),pano=root.querySelector('.pano'),panoImg=root.querySelector('.pano-img');
        const file={path:'/var/lib/private/montara-test/Uploads/0123456789abcdef0123456789abcdef/sphere.mp4'};
        let placed=0,previewed=0;const place=()=>placed++,preview=()=>previewed++;'''
        page.add_script_tag(content=bootstrap+snippet)
        retry=page.get_by_role('button',name='Retry 360 frame')
        retry.wait_for(state='visible')
        assert 'Could not load' in page.locator('.loading').inner_text()
        retry.click()
        page.wait_for_function('document.querySelector(".pano-img").style.backgroundImage.includes("blob:")')
        page.wait_for_function('document.querySelector(".loading").hidden')
        assert page.evaluate('placed')>=1
        assert page.evaluate('previewed')>=1
        assert len(attempts)==2
        browser.close()
