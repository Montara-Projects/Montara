"""Free trial output: constrain the published MP4, never edit original inputs."""
import json, subprocess, tempfile
from pathlib import Path

def limit_output(target, watermark, max_edge=400):
    target=Path(target)
    if not target.is_file() or target.suffix.lower()!='.mp4':
        raise ValueError('No trial video to publish')
    fd,name=tempfile.mkstemp(prefix='.trial-',suffix='.mp4',dir=target.parent)
    import os
    os.close(fd)
    temp=Path(name)
    try:
        graph=(f"[0:v]scale=w='if(gte(iw,ih),-2,min(iw,{max_edge}))':h='if(gte(iw,ih),min(ih,{max_edge}),-2)'[v];"
               "[1:v]format=rgba,scale=-2:26[wm];[v][wm]overlay=W-w-10:H-h-10:format=auto,format=yuv420p[out]")
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(target),'-i',str(watermark),
                        '-filter_complex_threads','1','-filter_complex',graph,'-map','[out]','-map','0:a:0?',
                        '-c:v','libx264','-preset','veryfast','-crf','25','-c:a','aac','-b:a','96k','-movflags','+faststart',str(temp)],check=True,timeout=300)
        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(temp)]))['streams']
        video=next(s for s in streams if s['codec_type']=='video')
        if min(video['width'],video['height'])>max_edge or not any(s['codec_type']=='audio' for s in streams):
            raise ValueError('Free video failed the quality check')
        temp.replace(target)
        return video['width'],video['height']
    finally:
        temp.unlink(missing_ok=True)
