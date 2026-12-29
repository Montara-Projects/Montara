"""Estimated 4/4 musical phrase markers from detected real beats."""
import subprocess
import numpy as np

def phrase_marks(beats, strengths, duration):
    beats=np.asarray(beats,dtype=float); strengths=np.asarray(strengths,dtype=float)
    if len(beats)<33 or len(strengths)!=len(beats) or not np.isfinite(beats).all() or not np.isfinite(strengths).all():return []
    period=float(np.median(np.diff(beats)))
    if not .22<=period<=1.5:return []
    phase=max(range(4),key=lambda p:float(np.mean(strengths[p::4])))
    groups=[]
    for i in range(phase,len(beats)-32,32):
        a,b=float(beats[i]),float(beats[i+32])
        if not 0<=a<b<=duration:continue
        intervals=np.diff(beats[i:i+33])
        if np.median(np.abs(intervals-period))/period>.20:continue
        groups.append(dict(start=round(a,3),end=round(b,3),bars=8))
    return groups

def analyze(path):
    import librosa
    sr=22050;hop=512
    raw=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(path),'-map','0:a:0','-t','1200','-ac','1','-ar',str(sr),'-f','f32le','-'],timeout=120)
    y=np.frombuffer(raw,dtype=np.float32);duration=len(y)/sr
    if duration<3 or not np.isfinite(y).all() or np.max(np.abs(y),initial=0)<.001:return dict(groups=[],duration=duration)
    onset=librosa.onset.onset_strength(y=y,sr=sr,hop_length=hop)
    tempo,frames=librosa.beat.beat_track(onset_envelope=onset,sr=sr,hop_length=hop,trim=False)
    beats=librosa.frames_to_time(frames,sr=sr,hop_length=hop)
    if not len(frames):return dict(groups=[],duration=duration)
    groups=phrase_marks(beats,onset[np.minimum(frames,len(onset)-1)],duration)
    return dict(groups=groups,duration=duration,tempo=float(np.asarray(tempo).reshape(-1)[0]),meter="estimated 4/4")
