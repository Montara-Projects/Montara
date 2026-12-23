"""Real Brave rendering of the compact editor with synthetic, local-only media."""
import json,os,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]

def test_one_viewport_one_transport_and_explicit_saved_view(tmp_path):
    video=tmp_path/'preview.mp4';frame=tmp_path/'frame.jpg'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=25:d=2','-f','lavfi','-i','sine=f=440:d=2','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-threads','1','-shortest',str(video)],check=True)
    subprocess.run(['ffmpeg','-v','error','-i',str(video),'-frames:v','1','-threads','1',str(frame)],check=True)
    source=(ROOT/'web/cut-editor.js').read_text()
    editor=source[source.index('const musicShotWarm='):source.index("document.addEventListener('montara:show-scene'")]
    flat=(ROOT/'web/flat-camera.js').read_text()
    css=(ROOT/'web/montara.css').read_text()
    doc={'choices':[{'label':'Moving camera','kind':'moving','source_path':'camera-a','spherical':False,'framing':{'zoom':2,'x':.5,'y':.5}},
                    {'label':'Fixed camera','kind':'fixed','source_path':'camera-b','spherical':False,'framing':{'zoom':1,'x':.5,'y':.5}}],
         'pose':{},'framing':{'zoom':2,'x':.5,'y':.5},'platform':'youtube','movement':False,
         'draft_preview':True,'stabilization_supported':True,'project_id':'synthetic','revision':'a'*20,'saved_views':[]}
    bootstrap="""
      const $=s=>document.querySelector(s);
      const state={projectId:'synthetic'},work={generation:1};let musicShotOpening=false;
      const musicTimeline={fps:30,shots:[{index:0,start:0,end:2}]};
      const api=async()=>structuredClone(TEST_DOC);
      function makeCutTrack(){const d=document.createElement('div');d.innerHTML='<strong>Video cuts</strong><div class="cut-scroll"><div class="cut-bed"></div></div>';return d;}
      const musicOriginalQuality=()=>Promise.resolve(null);
      const toast=()=>{};
      const refreshMusicReview=async()=>{};
    """.replace('TEST_DOC',json.dumps(doc))
    html='<html><head><style>'+css+'</style></head><body><div id="frameGrid"><figure data-index="0"><div class="thumb" data-preview="/api/v1/wizard/review/preview/0"></div></figure></div><p id="musicCutStatus"></p></body></html>'
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True,args=['--disable-background-networking'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[];requests=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('https://editor.test/',lambda route:route.fulfill(body=html,content_type='text/html'))
        page.route('**/api/v1/edit/shot/frame?*',lambda route:route.fulfill(path=frame,content_type='image/jpeg'))
        def serve_video(route):
            requests.append(route.request.post_data_json);route.fulfill(path=video,content_type='video/mp4')
        page.route('**/api/v1/edit/shot/preview',serve_video)
        page.goto('https://editor.test/')
        page.add_script_tag(content=bootstrap+flat+'\n'+editor)
        page.evaluate('openMusicShot(0)')
        dialog=page.locator('dialog.music-shot-editor')
        dialog.wait_for()
        assert not requests, 'Opening editor must not render a hidden preview'
        assert dialog.locator('.flat-pan').is_hidden()
        assert dialog.locator('[name=fov]').is_hidden()
        assert dialog.locator('.shot-toggle').count()==3
        stabilization=dialog.locator('.shot-toggle').filter(has_text='Stabilization')
        stabilization.click();assert dialog.locator('[name=stabilization]').is_checked()
        assert stabilization.locator('span').evaluate("(e)=>getComputedStyle(e).backgroundColor")=='rgb(23, 106, 69)'
        save=dialog.locator('.shot-toggle').filter(has_text='Save View')
        save.click();assert dialog.locator('[name=markMusician]').is_checked()
        assert dialog.locator('[name=rememberMusician]').is_visible()
        movement=dialog.locator('.shot-toggle').filter(has_text='Camera Movement')
        movement.click();assert dialog.locator('[name=movement]').is_checked()
        assert movement.locator('span').evaluate("(e)=>getComputedStyle(e).backgroundColor")=='rgb(23, 106, 69)'
        play=dialog.get_by_role('button',name='Play preview')
        player=dialog.locator('.flat-frame video')
        assert player.count()==1 and player.is_hidden()
        assert not player.evaluate('v=>v.controls')
        play.click()
        player.wait_for(state='visible',timeout=10000)
        page.wait_for_function("document.querySelector('.music-inline-video').currentTime>0.15")
        assert len(requests)==1 and requests[0]['movement'] is True and requests[0]['stabilization'] is True
        dialog.locator('.flat-frame').click(position={'x':20,'y':20})
        assert player.is_hidden() and player.evaluate('v=>v.paused')
        dialog.locator('[name=camera]').select_option('1')
        assert play.is_enabled() and stabilization.is_hidden()
        play.click();player.wait_for(state='visible',timeout=10000)
        assert len(requests)==2 and requests[1]['choice']==1 and requests[1].get('stabilization',False) is False
        dialog.locator('[name=camera]').select_option('0')
        assert play.is_enabled()
        dialog.get_by_role('button',name='Cancel').click()
        dialog.wait_for(state='detached')
        assert not errors,errors
        browser.close()


def test_cancel_during_metadata_load_does_not_block_opening_another_shot():
    source=(ROOT/'web/cut-editor.js').read_text()
    editor=source[source.index('const musicShotWarm='):source.index("document.addEventListener('montara:show-scene'")]
    bootstrap="""
      const state={projectId:'synthetic'},work={generation:1};let musicShotOpening=false;
      const musicTimeline=null;let calls=0;
      const $=s=>document.querySelector(s),toast=()=>{};
      const api=()=>{calls++;return new Promise(()=>{});};
    """
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True)
        page=browser.new_page();page.set_content('<div id="frameGrid"></div><p id="musicCutStatus"></p>')
        page.add_script_tag(content=bootstrap+editor)
        page.evaluate('void openMusicShot(0)')
        page.get_by_role('button',name='Cancel').click()
        page.evaluate('void openMusicShot(1)')
        assert page.locator('dialog[open]').count()==1
        assert page.evaluate('calls')==2
        browser.close()
