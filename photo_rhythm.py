"""Bounded, local beat analysis and musical-loop planning for Photo Reel."""
from __future__ import annotations

import math
import subprocess
import numpy as np

RATE = 22050
HOP = 256
FPS = 30
SEAM = .025
MAX_SCAN = 180.


def analyze_audio(path, ffmpeg, start, available, target):
    """Analyze actual audio only; no invented grid or external analysis."""
    import librosa

    limit = min(float(available), MAX_SCAN)
    if limit < 2:
        return None
    raw = subprocess.run([
        ffmpeg, '-v', 'error', '-nostdin', '-ss', str(start), '-i', str(path),
        '-map', '0:a:0', '-t', str(limit), '-ac', '1', '-ar', str(RATE),
        '-f', 'f32le', '-'
    ], capture_output=True, check=True, timeout=120).stdout
    y = np.frombuffer(raw, dtype='<f4')
    if len(y) < RATE*2 or float(np.max(np.abs(y))) < .0001:
        return None
    onset = librosa.onset.onset_strength(y=y, sr=RATE, hop_length=HOP)
    if not np.isfinite(onset).all() or np.percentile(onset, 95) < .05:
        return None
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=RATE, hop_length=HOP, trim=False)
    beats = librosa.frames_to_time(frames, sr=RATE, hop_length=HOP)
    beats = np.asarray(beats[(beats>=0) & (beats<len(y)/RATE)], dtype=float)
    if len(beats)<4:
        return None
    median = float(np.median(np.diff(beats)))
    if not .22 <= median <= 1.5:
        return None
    tempo = float(np.asarray(tempo).reshape(-1)[0])
    chroma = librosa.feature.chroma_stft(y=y, sr=RATE, hop_length=HOP, n_fft=2048)
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    return dict(beats=beats, tempo=round(tempo, 1) if math.isfinite(tempo) and tempo>0 else None,
                period=median, chroma=chroma, rms=rms, onset=onset, duration=len(y)/RATE)


def _cosine(a,b):
    norm = float(np.linalg.norm(a)*np.linalg.norm(b))
    return float(np.clip(np.dot(a,b)/norm,0,1)) if norm>1e-9 else 0.


def find_music_loop(analysis, target, maximum=90.):
    """Compare same-phase (whole 4-beat groups) boundaries near the target.
    Similar harmony, energy and onset context favor a natural musical wrap.
    Returns None rather than claiming a good loop without supporting audio.
    """
    if not analysis:
        return None
    beats = analysis['beats']
    period = analysis['period']
    chroma, rms, onset = analysis['chroma'], analysis['rms'], analysis['onset']
    n = min(chroma.shape[1], len(rms), len(onset))
    width = max(3, round(period*.60*RATE/HOP))
    low = max(20., target-max(2.5,.15*target))
    high = min(maximum, target+max(2.5,.15*target))
    if high < low:
        return None
    reference = float(np.percentile(rms, 70))
    if reference<.0001:
        return None
    features = []
    for beat in beats:
        i = round(beat*RATE/HOP)
        if i<width or i+width>=n:
            features.append(None)
            continue
        # Compare both sides of the two candidate joins, not just a single note.
        before = slice(i-width,i)
        after = slice(i,i+width)
        a,b=chroma[:,before].mean(axis=1),chroma[:,after].mean(axis=1)
        energy = float(np.mean(rms[i-width:i+width]))
        pulse = float(np.mean(onset[i-width:i+width]))
        features.append((a,b,energy,pulse))
    best = None
    for i,fa in enumerate(features):
        if fa is None or fa[2]<reference*.18:
            continue
        for j in range(i+4,len(beats),4):
            length = float(beats[j]-beats[i])
            if length>high:
                break
            if length<low or beats[j]+SEAM>analysis['duration']:
                continue
            fb=features[j]
            if fb is None or fb[2]<reference*.18:
                continue
            harmonic = (_cosine(fa[0],fb[0])+_cosine(fa[1],fb[1]))*.5
            energy = min(fa[2],fb[2])/max(fa[2],fb[2],1e-9)
            pulse = (min(fa[3],fb[3])+.15)/(max(fa[3],fb[3])+.15)
            similarity = .70*harmonic+.20*energy+.10*pulse
            # A good match is essential; length and long leading offsets are soft preferences.
            score = similarity-.15*abs(length-target)/max(target,1)-.015*float(beats[i])/max(analysis['duration'],1)
            if similarity>=.72 and (best is None or score>best[0]):
                best=(score,i,j,similarity)
    if best is None:
        return None
    _,i,j,sim=best
    return dict(start=float(beats[i]),end=float(beats[j]),beats=int(j-i),similarity=round(float(sim),3))


def cut_plan(duration, seconds, count, beats=(), *, repeat=False, photo_count=1, aligned=True):
    """Choose actual detected beat times around each nominal change.
    Preserve the number/order of photographs when repetition is disabled.
    Quantize to output frames and ensure no zero/overlapping spans.
    """
    if repeat and aligned:
        count=max(1,round(duration/seconds))
        multiple=max(1,round(count/photo_count))*photo_count
        if photo_count<=count and abs(multiple-count)<=max(1,round(count*.15)):
            count=multiple
    count=max(1,int(count))
    step=duration/count if aligned else seconds
    rhythm = sorted(float(b) for b in beats if math.isfinite(float(b)) and 0<float(b)<duration)
    period=float(np.median(np.diff(rhythm))) if len(rhythm)>1 else .5
    gap=min(.5,max(.20,duration/count*.40))
    radius=max(.35,period*.85,step*.22)
    edges=[0.];matched=[]
    for i in range(1,count):
        target=min(i*step,duration-(count-i)*gap)
        lo=edges[-1]+gap
        hi=duration-(count-i)*gap
        options=[b for b in rhythm if lo<=b<=hi and abs(b-target)<=radius] if aligned else []
        selected=min(options,key=lambda b:abs(b-target)) if options else None
        t=selected if selected is not None else max(lo,min(target,hi))
        if aligned:
            t=round(t*FPS)/FPS
        edges.append(t)
        if selected is not None:
            matched.append({'cut':round(t,6),'beat':round(selected,6)})
    edges.append(float(duration))
    return edges,matched


def render_circular_audio(path, destination, ffmpeg, start, duration):
    """Sample-exact circular crossfade, independent of FFmpeg filter version."""
    import tempfile
    import soundfile as sf
    from pathlib import Path

    rate=48000
    total=round(float(duration)*rate)
    fade=round(SEAM*rate)
    if total <= fade:
        raise ValueError("Loop too short for crossfade")
    # Decode with 100 ms read-ahead for packetized AAC timestamp rounding.
    # Only the exact sample interval below is retained.
    with tempfile.TemporaryDirectory(prefix="photo-loop-",dir=Path(destination).parent) as td:
        source=Path(td)/"source.wav"
        subprocess.run([ffmpeg,"-v","error","-nostdin","-y","-ss",str(start),
                        "-i",str(path),"-map","0:a:0","-t",f"{(total+fade)/rate+.10:.9f}",
                        "-ar",str(rate),"-c:a","pcm_s16le",str(source)],
                       check=True,capture_output=True,timeout=120)
        pcm,sr=sf.read(source,dtype="int16",always_2d=True)
        if sr!=rate or len(pcm)<total+fade:
            raise ValueError("Audio master cannot cover the selected loop seam")
        # Start after the head; blend the end into that same head.
        mix=np.linspace(0.,1.,fade,dtype=np.float64)[:,None]
        seam=np.rint(pcm[total:total+fade]*(1.-mix)+pcm[:fade]*mix)
        result=np.concatenate((pcm[fade:total],np.clip(seam,-32768,32767).astype(np.int16)))
        assert len(result)==total
        sf.write(destination,result,rate,subtype="PCM_16",format="WAV")
