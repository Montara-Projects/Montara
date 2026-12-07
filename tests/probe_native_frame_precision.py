"""Decoded-frame diagnostic; a nonzero exit reports a real renderer mismatch.

Reuses FER frame_contract.py from Montara-Core 4b2afce (read-only oracle).
No project import, Stage render, installed Companion or runtime is changed.
"""
import argparse,ast,hashlib,json,subprocess,time,sys
from pathlib import Path
from typing import Any
from fractions import Fraction
parser=argparse.ArgumentParser()
parser.add_argument('--engine',type=Path,required=True)
parser.add_argument('--oracle',type=Path,required=True,help='Directory containing the reviewed FER frame_contract.py')
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--renderer',default='5e8e4f3c4061684b605db5621edc8147ae877d16')
args=parser.parse_args()
sys.path.insert(0,str(args.oracle.resolve(strict=True)))
from frame_contract import exact_seek_arguments,source_window
root=args.output.resolve();root.mkdir(mode=0o700,parents=True,exist_ok=False)
eng=args.engine.resolve(strict=True);rev=args.renderer
source=subprocess.check_output(['git','show',rev+':core/stages/export.py'],cwd=eng)
node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='_segment_video_command_base')
ns={'Path':Path,'Any':Any};exec(compile(ast.Module(body=[node],type_ignores=[]),'pinned_command','exec'),ns)
import shutil
ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
assert ffmpeg and ffprobe,'FFmpeg and ffprobe are required'
def call(cmd,**kw):return subprocess.check_output(cmd,timeout=60,**kw)
video=root/'cfr30-source.mp4'
raw=b''.join(bytes([20+n])*64*64+bytes([128])*(64*64//2) for n in range(96))
if not video.exists():
 subprocess.run([ffmpeg,'-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','yuv420p','-s','64x64','-r','30','-i','pipe:0','-c:v','libx264','-qp','0','-pix_fmt','yuv420p',str(video)],input=raw,check=True,timeout=60)
out=['-map','0:v:0','-an','-pix_fmt','yuv420p','-f','rawvideo','pipe:1']
dec=call([ffmpeg,'-v','error','-i',str(video),*out]);size=64*64*3//2
frames=[dec[i:i+size] for i in range(0,len(dec),size)];assert len(frames)==96 and len(set(frames))==96
metadata=json.loads(call([ffprobe,'-v','error','-select_streams','v:0','-show_streams','-show_frames','-show_entries','stream=time_base,r_frame_rate,avg_frame_rate,start_time:frame=best_effort_timestamp','-of','json',str(video)]))
st=metadata['streams'][0];pts=[int(f['best_effort_timestamp']) for f in metadata['frames']];tb=Fraction(st['time_base'])
assert st['r_frame_rate']==st['avg_frame_rate']=='30/1' and Fraction(st['start_time'])==0
results=[]
for start,count in ((0,1),(60,7),(61,7),(62,7),(62,1),(63,7),(95,1)):
 expected=b''.join(frames[start:start+count])
 oracle=call([ffmpeg,'-v','error','-i',str(video),'-vf',source_window(start,start+count),*out]);assert oracle==expected
 cmd=ns[node.name](ffmpeg,str(video),{'clip_start_sec':start/30,'playback_speed':1},count/30)
 i=cmd.index('-progress');del cmd[i:i+2]
 legacy=call([*cmd,*out]);actual=[frames.index(legacy[i:i+size]) if legacy[i:i+size] in frames else -1 for i in range(0,len(legacy),size)]
 seek,duration=exact_seek_arguments(pts,tb,start,count)
 corrected=list(cmd);corrected[corrected.index('-ss')+1]=seek;corrected[corrected.index('-t')+1]=duration
 selected=call([*corrected,'-frames:v',str(count),*out]);assert selected==expected
 results.append(dict(start=start,count=count,expected=list(range(start,start+count)),actual=actual,legacy_exact=legacy==expected,donor_exact=True,seek=seek,duration=duration))
report=dict(renderer=rev,export_blob_sha256=hashlib.sha256(source).hexdigest(),ffmpeg=call([ffmpeg,'-version']).decode().splitlines()[0],fixture_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),cases=results,scope='CFR30 PTS0 speed1 decoded source only',production_modified=False,real_projects_rendered=0)
(root/'mac-frame-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
sys.exit(0 if all(row['legacy_exact'] for row in results) else 1)
