"""Brave integration: real uploaded photos/audio -> actual Push backend -> form state."""
import os,subprocess,threading
from pathlib import Path
from flask import Flask,Response
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from push_pack import register_push_pack

ROOT=Path(__file__).resolve().parents[1]

def test_photo_story_form_real_brave_upload_and_voice_loop(tmp_path):
    images=[]
    for i,color in enumerate(('red','blue')):
        photo=tmp_path/f'photo{i}.png'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color=c={color}:s=320x240','-frames:v','1','-update','1',str(photo)],check=True)
        images.append(photo)
    audio=tmp_path/'voice.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=24',str(audio)],check=True)
    app=Flask(__name__)
    register_push_pack(app,tmp_path,tmp_path/'fixtures')
    @app.get('/browser-test')
    def browser_test():return Response('<main></main><div id="pushPackOption"></div><input id="reelDuration" value="5">',mimetype='text/html')
    server=make_server('127.0.0.1',0,app)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    script=(ROOT/'web/push-pack.js').read_text()
    ui=script[script.index('const packPhotoForm='):script.index('const nativeVideoDrop=')]
    html='''<main></main><div id="pushPackOption"></div><input id="reelDuration" value="5">'''
    bootstrap='''
    const packUI={busy:false,doc:null};const packOption=document.getElementById('pushPackOption');
    const $=selector=>document.querySelector(selector);
    const reelFormat=()=> '9:16';
    const show=id=>{window.lastShow=id};
    const renderPack=()=>{};const pollPack=()=>{};
    const sessionStorage={setItem:(key,value)=>window.saved=JSON.parse(value)};
    '''
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get('MONTARA_TEST_CHROMIUM'),headless=True,args=['--disable-background-networking'])
            page=browser.new_page()
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{server.server_port}/browser-test')
            # Point the real UI upload at the isolated local backend; no production calls.
            page.add_script_tag(content=bootstrap+ui)
            page.evaluate("packPhotoForm.hidden=false")
            page.locator('[name=photos]').set_input_files([str(p) for p in images])
            page.locator('[name=audio]').set_input_files(str(audio))
            page.locator('[name=voice_loop]').check()
            assert page.locator('#packVoiceRange').is_visible()
            page.locator('[name=conversation_anchor]').fill('2')
            page.locator('[name=voice_end]').fill('4')
            page.locator('[name=duration]').fill('20')
            page.get_by_role('button',name='Create photo reels').click()
            page.wait_for_function('window.saved && window.saved.id',timeout=90000)
            assert page.evaluate('packUI.doc.photo_story.voice_loop') is True
            assert page.evaluate('packUI.doc.photo_story.speed')=='normal'
            assert page.evaluate('window.lastShow')=='pushPack'
            assert not errors,errors
            browser.close()
    finally:
        server.shutdown()
