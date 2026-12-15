import cv2,numpy as np,subprocess,time,json
# Four seconds of synthetic texture, deliberate smooth pan plus camera shake.
w,h,fps,n=640,360,30,120
rng=np.random.default_rng(20261215)
base=cv2.GaussianBlur(rng.integers(0,256,(h,w,3),dtype=np.uint8),(3,3),.7)
for _ in range(150):
 x,y=rng.integers(20,w-20),rng.integers(20,h-20)
 cv2.circle(base,(int(x),int(y)),int(rng.integers(3,13)),tuple(map(int,rng.integers(0,256,3))),-1)
t=np.arange(n)
pan=.12*t
jitter=5*np.sin(2*np.pi*t/5)+2*np.sin(2*np.pi*t/3)
vertical=4*np.cos(2*np.pi*t/6)
frames=np.stack([cv2.warpAffine(base,np.float32([[1,0,pan[i]+jitter[i]],[0,1,vertical[i]]]),(w,h),borderMode=cv2.BORDER_REFLECT) for i in range(n)])
def motion(images):
 gray=cv2.cvtColor(base,cv2.COLOR_BGR2GRAY).astype(np.float32)[32:-32,32:-32]
 win=cv2.createHanningWindow((gray.shape[1],gray.shape[0]),cv2.CV_32F)
 return np.array([cv2.phaseCorrelate(gray,cv2.cvtColor(f,cv2.COLOR_BGR2GRAY).astype(np.float32)[32:-32,32:-32],win)[0] for f in images])
def high_frequency_rms(m):
 return float(np.sqrt(np.mean(np.diff(m[10:],n=2,axis=0)**2)))
def speed(m):
 return float(np.polyfit(t[10:],m[10:,0],1)[0])
filter='deshake=rx=16:ry=16:edge=mirror:blocksize=8:contrast=40:search=less'
cmd=['ffmpeg','-v','error','-nostdin','-threads','1','-filter_threads','1','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-vf',filter,'-threads','1','-f','rawvideo','-pix_fmt','bgr24','pipe:1']
start=time.monotonic()
raw=subprocess.run(cmd,input=frames.tobytes(),capture_output=True,check=True).stdout
elapsed=time.monotonic()-start
out=np.frombuffer(raw,dtype=np.uint8).reshape(-1,h,w,3)
assert len(out)==n
a,b=motion(frames),motion(out)
before,after=high_frequency_rms(a),high_frequency_rms(b)
record={'synthetic_only':True,'filter':filter,'frames_in':n,'frames_out':len(out),'fps':fps,'duration_sec':n/fps,'elapsed_sec':round(elapsed,3),'jitter_rms_px_before':round(before,4),'jitter_rms_px_after':round(after,4),'jitter_reduction_percent':round(100*(1-after/before),2),'pan_px_per_frame_before':round(speed(a),4),'pan_px_per_frame_after':round(speed(b),4)}
print(json.dumps(record,indent=2))
# Only proceed toward integration if measurable stabilization preserves the pan.
record['prototype_pass']=bool(after < .8*before and abs(speed(b)-speed(a))<.1)
print('PROTOTYPE',record['prototype_pass'])
from pathlib import Path
Path('docs/lab/evidence/20261215/stabilization-probe.json').write_text(json.dumps(record,indent=2)+'\n')
