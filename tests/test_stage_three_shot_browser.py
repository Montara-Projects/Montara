"""Real browser media readiness, group ordering and foreground admission."""
import json,os,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]

def test_stage_groups_wait_for_browser_video_and_photo_and_yield_to_edit(tmp_path):
    video=tmp_path/'preview.mp4';photo=tmp_path/'frame.jpg'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=15:d=1','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(video)],check=True)
    subprocess.run(['ffmpeg','-v','error','-i',str(video),'-frames:v','1','-threads','1',str(photo)],check=True)
    source=(ROOT/'web/montara.js').read_text()
    functions=source[source.index('let musicShotOpening=false;'):source.index('// An edited Stage picture')]
    start=source.index('const swapping = new Set();')
    stop=source.index('function pollFrames()',start)
    hover=source[start:stop]
    rows=[{'index':i,'thumbnail':f'/photo/{i}.jpg','thumbnail_status':'ready','preview':f'/api/v1/wizard/review/preview/{i}?v=abcdef12','preview_ready':True,'camera_type':'moving','duration_sec':2} for i in range(7)]
    bootstrap="""
    const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
    const work={generation:1,cancelled:false};
    const state={projectId:'test',platform:'youtube',waitingFrames:true,framesPending:true};
    const frameThumbObserver=null;
    const api=async()=>({items:structuredClone(rows),platform:'youtube'});
    const viewpointName=()=>'',openMusicShot=()=>{},swap=()=>{};
    const show=id=>{document.querySelector('#frames').hidden=id!=='frames'};
    const rows=ROWS;
    """.replace('ROWS',json.dumps(rows))
    html='<html><head><style>#frameGrid .frame[hidden]{display:none!important}</style></head><body><section id="frames" hidden><span id="framesHint"></span><div id="frameGrid"></div></section></body></html>'
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True,args=['--disable-background-networking'])
        p=b.new_page(viewport={'width':1440,'height':900})
        errors=[];requested=[]
        p.on('pageerror',lambda error:errors.append(str(error)))
        p.route('https://editor.test/',lambda route:route.fulfill(body=html,content_type='text/html'))
        p.route('**/photo/*.jpg',lambda route:route.fulfill(path=photo,content_type='image/jpeg'))
        def media(route):
            requested.append(int(route.request.url.split('/preview/')[1].split('?')[0]))
            route.fulfill(path=video,content_type='video/mp4')
        p.route('**/api/v1/wizard/review/preview/*',media)
        p.goto('https://editor.test/')
        p.add_script_tag(content=bootstrap+hover+functions)
        p.evaluate('updateFrames(true)')
        assert p.locator('.frame:visible').count()==3
        assert requested==[0,1,2]
        assert p.locator('.frame:visible video').evaluate_all('vs=>vs.every(v=>v.readyState>=2)')
        assert p.locator('.frame:visible img').evaluate_all('vs=>vs.every(v=>v.complete&&v.naturalWidth)')
        p.evaluate('musicShotOpening=true;updateFrames(false)')
        assert p.locator('.frame:visible').count()==3 and requested==[0,1,2]
        p.evaluate('musicShotOpening=false;updateFrames(false)')
        assert p.locator('.frame:visible').count()==6 and requested==list(range(6))
        p.evaluate('updateFrames(false)')
        assert p.locator('.frame:visible').count()==7 and requested==list(range(7))
        assert not p.evaluate('state.framesPending')
        p.locator('.frame').first.locator('.thumb').hover()
        p.wait_for_function("document.querySelector('.frame video').currentTime>0.05")
        assert requested==list(range(7))
        assert not errors,errors
        b.close()
