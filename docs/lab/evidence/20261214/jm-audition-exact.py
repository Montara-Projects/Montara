import tempfile,sys,os,subprocess,time,json,hashlib
from pathlib import Path
import numpy as np,soundfile as sf
sys.path.insert(0,str(Path.cwd()))
from mixer_adapter.session import save,read,render_signature,audition_folder
from contextlib import nullcontext
with tempfile.TemporaryDirectory(prefix='jm-audition-real-') as d:
 root=Path(d);work=root/'Sessions'/('a'*12);work.mkdir(parents=True);sources=root/'sources';sources.mkdir()
 sr=44100;seconds=24;t=np.arange(sr*seconds)/sr
 names=['Kick','Snare','HiHat','Bass','Keys','Guitar','Voice','Voice2','Trumpet','Sax','Room','Overhead','Synth','Guitar2','Percussion']
 rng=np.random.default_rng(20261214);tracks=[]
 for i,n in enumerate(names):
  pulse=.6+.4*np.sin(2*np.pi*(1+i%3)*t)
  a=(.08*np.sin(2*np.pi*(100+23*i)*t)*pulse+.008*rng.normal(size=len(t))).astype('float32')
  path=sources/(n+'.wav');sf.write(path,a,sr,subtype='FLOAT')
  tracks.append(dict(file=path.name,path=str(path),offset=0.,duration=float(seconds),samplerate=sr,channels=1))
 song=dict(id=1,name='Synthetic song',start=0.,end=float(seconds),selected=True)
 mix=dict(faders={n+'.wav':0. for n in names},base_gains={n+'.wav':0. for n in names},mutes={},pans={},effects={n+'.wav':{'reverb':0.,'delay':0.}for n in names},eq={})
 doc=dict(id=work.name,status='done',duration=float(seconds),tracks=tracks,songs=[song],settings={'per_song':{'1':mix}})
 save(work/'session.json',doc)
 runner="""import sys,os
from pathlib import Path
from contextlib import nullcontext
import mixer_adapter.single_song as ss
ss.MIXER=Path(os.environ.get('MONTARA_QA_MIXER',str(Path.cwd()/'mixer')))
import mixer_adapter.audition_cache as c
if sys.argv[2]=='uncached':
 c.audition_source_window=lambda *a:None
 c.audition_dsp_cache=lambda *a:nullcontext()
from mixer_adapter.session import render_song
render_song(Path(sys.argv[1]),1,audition=True)
"""
 def run(label,mode):
  start=time.monotonic()
  log=root/(label+'.log')
  with log.open('w') as out:
   proc=subprocess.run([sys.executable,'-c',runner,str(work),mode],stdout=out,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONPATH':os.environ.get('PYTHONPATH',str(Path.cwd()))},timeout=180)
  if proc.returncode:
   print(log.read_text()[-5000:],flush=True);raise RuntimeError(label)
  signature=render_signature(read(work),song);p=audition_folder(work,1,signature)/'preview-mix.mp3'
  pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-f','f32le','-'])
  print(label,'seconds',round(time.monotonic()-start,2),'PCM',hashlib.sha256(pcm).hexdigest(),'bytes',len(pcm),flush=True)
  for line in log.read_text().splitlines():
   if 'AUDITION_DSP_CACHE' in line or 'RENDER ANALYSIS CACHE' in line or 'RENDER TIMING' in line:print(line,flush=True)
  return pcm
 baseline=run('baseline','uncached')
 cold=run('cold','cached')
 assert baseline==cold,'cold output differs'
 mix['eq']={'Voice.wav':{'eq_mid_gain_db':3.}}
 save(work/'session.json',doc)
 edited=run('incremental','cached')
 expected=run('changed_full','uncached')
 assert edited==expected,'incremental output differs'
 assert edited!=baseline,'EQ had no effect'
 print('PASS exact full-song decoded PCM after one EQ change',flush=True)
