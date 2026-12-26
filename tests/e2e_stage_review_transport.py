"""Isolated real-media Stage transport regression, using the installed browser.

Requires private shot-0.mp4, shot-1.mp4, master.m4a and timeline.json fixtures.
No Google cookies, Companion, server projects, imports, sync or render mutations.
The quarantined control is enabled ONLY in this ephemeral acceptance page.
"""
import argparse, hashlib, json, mimetypes, threading, time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

HTML='''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/montara.css"></head><body><main style="max-width:960px;margin:20px auto"><div id="musicCuts"></div><div id="frameGrid"><figure data-index="0"><div class="thumb" data-preview="/api/v1/wizard/review/preview/0?v=real"></div></figure><figure data-index="1"><div class="thumb" data-preview="/api/v1/wizard/review/preview/1?v=real"></div></figure></div></main><script>
window.MONTARA_STAGE_CONTINUOUS_REVIEW=true;window.state={platform:'youtube',files:[{kind:'master'}]};window.__events=[];window.__frames=[];window.__urls={};
const originalFetch=window.fetch.bind(window),metadata=new WeakMap(),createObject=URL.createObjectURL.bind(URL);
window.fetch=async(...args)=>{const response=await originalFetch(...args),blob=response.blob.bind(response);response.blob=async()=>{const result=await blob();metadata.set(result,String(args[0]));return result;};return response;};
URL.createObjectURL=blob=>{const url=createObject(blob);window.__urls[url]=metadata.get(blob)||'unknown';return url;};
function mediaState(){const video=document.querySelector('.stage-edit-review video:not([hidden])'),audio=window.__audio;return {at:performance.now(),source:video?window.__urls[video.currentSrc]||'':null,videoTime:video?.currentTime,audioTime:audio?.currentTime,ready:video?.readyState,paused:video?.paused,audioReady:audio?.readyState,audioPaused:audio?.paused,audioSeeking:audio?.seeking,height:video?.getBoundingClientRect().height,status:document.querySelector('.stage-edit-review p')?.textContent};}
const NativeAudio=window.Audio;window.Audio=function(...args){const audio=new NativeAudio(...args);window.__audio=audio;for(const event of ['loadstart','loadedmetadata','seeking','seeked','play','playing','pause','waiting','ended','error'])audio.addEventListener(event,()=>window.__events.push({...mediaState(),event,tag:'AUDIO',error:audio.error?.message}));return audio;};
for(const name of ['loadstart','emptied','loadedmetadata','loadeddata','seeking','seeked','play','playing','pause','waiting','ended','error'])document.addEventListener(name,event=>{if(event.target.tagName==='VIDEO'||event.target.tagName==='AUDIO')window.__events.push({...mediaState(),event:name,tag:event.target.tagName,error:event.target.error?.message});},true);
setInterval(()=>window.__frames.push(mediaState()),50);
</script><!-- OWNER_BRIDGE --><script src="/cut-editor.js"></script><script>
(async()=>{const doc=await(await fetch('/timeline.json')).json(),blob=await(await fetch('/master.m4a')).blob();window.audioUrl=()=>OWNER_AUDIO;mountStageReview(document.querySelector('#musicCuts'),doc);window.__ready=true;})().catch(error=>{document.body.textContent=error.stack;});
</script></body></html>'''

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--media-dir',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--browser',default='/Applications/Brave Browser.app/Contents/MacOS/Brave Browser');parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1]/'web/cut-editor.js');parser.add_argument('--owner-bridge',action='store_true');parser.add_argument('--audio-delay',type=float,default=0);parser.add_argument('--video-delay',type=float,default=0);args=parser.parse_args()
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    media=args.media_dir.resolve();repo=Path(__file__).resolve().parents[1]
    first_start=json.loads((media/'timeline.json').read_text())['shots'][0]['start']
    files={'/owner-bridge.js':repo/'urano/native_owner_browser_bridge.js','/cut-editor.js':args.source.resolve(),'/montara.css':repo/'web/montara.css','/timeline.json':media/'timeline.json','/master.m4a':media/'master.m4a','/api/v1/wizard/review/preview/0':media/'shot-0.mp4','/api/v1/wizard/review/preview/1':media/'shot-1.mp4'}
    if (media/'sha256.json').exists():
        for name,expected in json.loads((media/'sha256.json').read_text()).items():assert hashlib.sha256((media/name).read_bytes()).hexdigest()==expected,name
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            path=urlsplit(self.path).path
            if path.startswith('/urano/v1/native/rpc/'):
                path=path[len('/urano/v1/native/rpc'):]
            if path=='/montara/audio':time.sleep(args.audio_delay);path='/master.m4a'
            if path.startswith('/api/v1/wizard/review/preview/'):time.sleep(args.video_delay)
            if path=='/':
                html=HTML.replace('<!-- OWNER_BRIDGE -->','<script src="/owner-bridge.js"></script>'if args.owner_bridge else '').replace('OWNER_AUDIO',"'/montara/audio?path=/isolated/master.m4a'"if args.owner_bridge else 'URL.createObjectURL(blob)')
                raw=html.encode();kind='text/html'
            elif path=='/urano/v1/session/account':self.send_error(401);return
            elif path in files:raw=files[path].read_bytes();kind=mimetypes.guess_type(str(files[path]))[0]or'application/octet-stream'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            payload={'csrf':'a'*64}if self.path=='/urano/v1/session/refresh'else {'state':'ready','generation':1}
            assert self.path in ('/urano/v1/session/refresh','/urano/v1/native/ensure')
            raw=json.dumps(payload).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    errors=[];frames=[];events=[]
    try:
        with sync_playwright()as p:
            browser=p.chromium.launch(executable_path=args.browser,headless=True)
            context=browser.new_context(viewport={'width':1100,'height':800});page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            try:
                page.goto('http://127.0.0.1:'+str(server.server_port)+'/');page.wait_for_function('window.__ready===true',timeout=10000)
                page.get_by_role('button',name='Play edit',exact=True).click()
                for i in range(28):
                    page.wait_for_timeout(1000)
                    state=page.evaluate('({frames:window.__frames,events:window.__events,button:document.querySelector(".stage-edit-review button").textContent})');frames=state['frames'];events=state['events']
                    if i in (1,8,10,12,15,20):page.screenshot(path=str(args.output/('frame-'+str(i)+'.png')))
                    loads=[e for e in events if e['tag']=='VIDEO'and e['event']=='loadstart']
                    if len(loads)>6:break
                    if i>18 and state['button']=='Play edit':break
                (args.output/'trace.json').write_text(json.dumps(dict(frames=frames,events=events,errors=errors),indent=2))
                second=[f for f in frames if '/preview/1' in (f.get('source')or'')and f.get('ready',0)>=2 and not f.get('paused')]
                loads=[e for e in events if e['tag']=='VIDEO'and e['event']=='loadstart']
                playing=[f for f in frames if f.get('source')and f.get('ready',0)>=2 and not f.get('paused')]
                premature=[f for f in playing if f.get('audioReady',0)<1]
                backwards=[(a['videoTime'],b['videoTime'])for a,b in zip(playing,playing[1:])if a['source']==b['source']and b['videoTime']<a['videoTime']-.15]
                summary=dict(browser='installed Brave headless, isolated profile',owner_bridge=args.owner_bridge,audio_delay=args.audio_delay,video_delay=args.video_delay,source_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),second_shot_samples=len(second),second_shot_max_time=max((f['videoTime']for f in second),default=0),video_loads=len(loads),video_samples_before_master_ready=len(premature),backward_jumps=backwards,errors=errors)
                (args.output/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True)
                assert not errors,errors
                master_playing=[f for f in frames if f.get('paused')is False and f.get('ready',0)>=2]
                assert master_playing and max(f.get('audioTime',0)for f in master_playing)>first_start+3,'Master never reached the saved absolute song clock'
                assert not premature,'Video advanced before the private master was ready'
                assert len(loads)<=4,'Repeated media loads / flicker loop'
                assert second and summary['second_shot_max_time']>=3,'Second real shot did not play continuously'
                assert not backwards,'Playback repeatedly sought backwards'
            finally:context.close();browser.close()
    finally:server.shutdown();server.server_close()

if __name__=='__main__':main()
