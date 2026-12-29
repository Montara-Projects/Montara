"""Free trial output: constrain the published MP4, never edit original inputs."""
import json, subprocess, tempfile
from pathlib import Path

def limit_output(target, watermark=None, max_edge=400):
    target=Path(target)
    if not target.is_file() or target.suffix.lower()!='.mp4':
        raise ValueError('No trial video to publish')
    fd,name=tempfile.mkstemp(prefix='.trial-',suffix='.mp4',dir=target.parent)
    import os
    os.close(fd)
    temp=Path(name)
    try:
        scale=f"scale=w='if(gte(iw,ih),-2,min(iw,{max_edge}))':h='if(gte(iw,ih),min(ih,{max_edge}),-2)'"
        cmd=['ffmpeg','-v','error','-nostdin','-y','-i',str(target)]
        if watermark:
            graph=f"[0:v]{scale}[v];[1:v]format=rgba,scale=-2:26,colorchannelmixer=aa=.55[wm];[v][wm]overlay=W-w-10:H-h-10:format=auto,format=yuv420p[out]"
            cmd+=['-i',str(watermark),'-filter_complex_threads','1','-filter_complex',graph,'-map','[out]']
        else:
            cmd+=['-vf',scale,'-map','0:v:0']
        subprocess.run(cmd+['-map','0:a:0?','-c:v','libx264','-preset','veryfast','-crf','25','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(temp)],check=True,timeout=300)
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(temp)]))['streams']
        video=next(s for s in streams if s['codec_type']=='video')
        if min(video['width'],video['height'])>max_edge or not any(s['codec_type']=='audio' for s in streams):
            raise ValueError('Free video failed the quality check')
        temp.replace(target)
        return video['width'],video['height']
    finally:
        temp.unlink(missing_ok=True)
