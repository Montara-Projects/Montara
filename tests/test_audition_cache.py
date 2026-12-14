from pathlib import Path
from types import SimpleNamespace
import numpy as np
from mixer_adapter.audition_cache import audition_dsp_cache

def test_exact_channel_state_cache(tmp_path):
    calls=[]
    def dsp(x,sr,role,gain,state,key,eq,speech):
        calls.append(key)
        prev=state.get(key+':env',np.array([0],dtype=np.float32))
        y=(np.cumsum(x,dtype=np.float32)+prev[0]+gain).astype(np.float32)
        state[key+':env']=y[-1:].copy()
        return y
    p=SimpleNamespace(__file__=__file__,process_track_streaming=dsp,role_eq_bands=lambda *a:[],
                      stem_instrument=lambda name:{},ROLE_COMPRESSOR_PROFILES={})
    chunks=[np.array([1,2,3],dtype=np.float32),np.array([4,5,6],dtype=np.float32)]
    def run(gain):
        state={};results=[]
        with audition_dsp_cache(p,tmp_path):
            for x in chunks:
                for name,g in [('voice.wav:0',gain),('keys.wav:0',1)]:
                    results.append(p.process_track_streaming(x,44100,'vocal',g,state,name,None,False))
        return results,state
    a,sa=run(1);assert len(calls)==4
    b,sb=run(1);assert len(calls)==4
    for x,y in zip(a,b):np.testing.assert_array_equal(x,y)
    for k in sa:np.testing.assert_array_equal(sa[k],sb[k])
    c,sc=run(2);assert calls[4:]==['voice.wav:0','voice.wav:0']
    np.testing.assert_array_equal(c[1],a[1]);np.testing.assert_array_equal(c[3],a[3])
    assert p.process_track_streaming is dsp

def test_source_window_reuses_only_same_window_and_source(tmp_path):
    from mixer_adapter.audition_cache import audition_source_window
    work=tmp_path/'Sessions'/('a'*12)
    work.mkdir(parents=True);src=tmp_path/'original.wav';src.write_bytes(b'original')
    data={'tracks':[{'file':'voice.wav','path':str(src),'samplerate':8000,'channels':1,'duration':8.,'offset':0.}]}
    song={'id':1,'start':0.,'end':4.}
    calls=[]
    def extract(folder):
        calls.append(folder);(folder/'voice.wav').write_bytes(b'PCM')
    a=audition_source_window(work,data,song,extract)
    assert a and len(calls)==1
    data['settings']={'per_song':{'1':{'faders':{'voice.wav':2}}}}
    assert audition_source_window(work,data,song,extract)==a and len(calls)==1
    b=audition_source_window(work,data,dict(song,end=5.),extract)
    assert b and b!=a and not a.exists() and len(calls)==2
    src.write_bytes(b'new source')
    c=audition_source_window(work,data,dict(song,end=5.),extract)
    assert c and c!=b and not b.exists() and len(calls)==3
