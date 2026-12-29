"""Local pilot quality selection. Never upscale a lower-resolution master."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path

def short_edge(source):
    raw=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(source)],timeout=20)
    stream=json.loads(raw)['streams'][0]
    return min(int(stream['width']),int(stream['height']))

def quality_file(source,edge,cache):
    source=Path(source);actual=short_edge(source)
    if actual<edge:raise ValueError('This result has not been rendered at that resolution.')
    if actual==edge:return source
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(f'{source}:{source.stat().st_mtime_ns}:{source.stat().st_size}:{edge}'.encode()).hexdigest()
    target=cache/(key+'.mp4')
    if target.is_file() and short_edge(target)==edge:return target
    fd,name=tempfile.mkstemp(suffix='.mp4',dir=cache);os.close(fd);temp=Path(name)
    try:
        vf=f"scale=w='if(gte(iw,ih),-2,{edge})':h='if(gte(iw,ih),{edge},-2)'"
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(source),'-map','0:v:0','-map','0:a:0?','-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(temp)],check=True,timeout=300)
        if short_edge(temp)!=edge:raise ValueError('Download did not meet its selected resolution.')
        temp.replace(target);return target
    finally:temp.unlink(missing_ok=True)
