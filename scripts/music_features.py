"""CPU analyses on the original recording clock. Levels use power across channels."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from math import ceil

import numpy as np
from scipy import signal

from scripts.timeline_attacks import spectral_attacks

SR = 44100


def powers(stereo):
    # Mean stereo power in 10 ms frames (no phase cancellation or tail padding bias).
    energy = np.einsum('ij,ij->j', stereo, stereo) / len(stereo)
    starts = np.arange(0, len(energy), SR//100)
    return np.add.reduceat(energy, starts) / np.diff(np.r_[starts, len(energy)])


@lru_cache(maxsize=1)
def beat_sessions(models):
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads, opts.inter_op_num_threads = 4, 1
    def session(name):
        return ort.InferenceSession(str(models/(name+'.onnx')), opts, providers=['CPUExecutionProvider'])
    return session('logmel'), session('beat_this_final0')


def beat_this(mono, models):
    frontend, model = beat_sessions(models)
    parts = []
    frames = ceil(len(mono)/441)
    for start in range(0, frames, 1200):
        left, right = max(0, start-240), min(frames, start+1440)
        mel = frontend.run(None, {'audio': mono[None, left*441:right*441]})[0]
        scores = np.vstack(model.run(None, {'mel': mel[None]}))
        parts.append(scores[:, start-left:min(start+1200,frames)-left])
    return [signal.find_peaks(q, height=0, distance=11)[0]/50 for q in np.concatenate(parts, axis=1)]


def mix_features(audio, models, mix):
    mono = signal.resample_poly(audio.mean(axis=0), 1, 2)
    dur = audio.shape[1]/SR
    with ThreadPoolExecutor(1, thread_name_prefix='song-beat') as pool:
        beat_job = pool.submit(beat_this, mono, models)
        rows, attacks, features = spectrum_features(mono, dur, mix)
        beats, bars = beat_job.result()
    for row in rows:
        s = row['second']
        end = min(s+1,dur)
        row.update(beats=beats[(beats>=s)&(beats<end)], bars=bars[(bars>=s)&(bars<end)])
    return rows, attacks, features


def spectrum_features(mono, dur, mix):
    hz, time, z = signal.stft(mono, fs=SR//2, nperseg=1024, noverlap=804)
    spec = np.abs(z)
    del z
    bands = [(35,160),(160,500),(500,2200),(2200,9000)]
    energy = np.square(spec)
    total = energy.sum(axis=0)
    def band(low, high):
        return energy[(hz>=low)&(hz<high)].sum(axis=0)
    four = np.vstack([band(*b) for b in bands])
    treble = band(3500,9000)
    pitch = np.rint(69+12*np.log2(np.maximum(hz,1)/440)).astype(int)%12
    chroma = np.vstack([np.sum(spec[(pitch==k)&(hz>=80)&(hz<=3000)]**1.4, axis=0) for k in range(12)])
    attacks = spectral_attacks(hz, time, spec, dur)
    rows, features = [], []
    for s in range(ceil(dur)):
        left, right = np.searchsorted(time, [s,min(s+1,dur)])
        # Very short partial final second can lie between STFT frame centers.
        sl = slice(min(left,len(time)-1), max(right,min(left,len(time)-1)+1))
        e = max(1e-12,total[sl].sum())
        harmonic = chroma[:,sl].sum(axis=1)
        features.append(np.r_[np.log10(four[:,sl].mean(axis=1)+1e-10),
                              harmonic/max(1e-8,np.linalg.norm(harmonic))])
        rows.append(dict(second=s, mix_dbfs=round(db(mix[s*100:(s+1)*100]),1),
                         bass_share=four[0,sl].sum()/e, treble_share=treble[sl].sum()/e,
                         strong_attacks=[], lyric_starts=[]))
    return rows, attacks, features


def structure(features):
    x = np.asarray(features)
    lo, hi = np.quantile(x,[.1,.9],axis=0)
    x = np.clip((x-lo)/(hi-lo+.0001),0,1)
    nov = np.zeros(len(x))
    for i in range(4,len(x)-4):
        nov[i] = np.linalg.norm(x[i-4:i].mean(0)-x[i:i+4].mean(0))
    peaks = signal.find_peaks(nov, distance=7, prominence=.18)[0]
    changes = [int(i) for i in peaks if nov[i]>np.quantile(nov,.64)]
    candidates = []
    if len(x)>=25:
        windows = np.lib.stride_tricks.sliding_window_view(x,8,axis=0)
        for i in range(len(windows)-17):
            scores = np.abs(windows[i+17:]-windows[i]).mean(axis=(1,2))
            candidates.extend((scores[k],i,i+17+int(k)) for k in np.flatnonzero(scores<=.23))
    matches = []
    for _,i,j in sorted(candidates):
        if all(abs(i-a)>=8 and abs(j-b)>=8 for a,b in matches):
            matches.append((i,j))
            if len(matches)==6:
                break
    return changes, matches


def db(energy):
    return 10*np.log10(max(1e-9, np.mean(energy)))


def instrument(stereo, mix, kind):
    levels = powers(stereo)
    # Require both an absolute floor and track-relative evidence; separation can bleed.
    floor = max(1e-7, np.quantile(levels,.95)*.0025)
    active = (levels>floor)&(levels>mix*.001)
    # Onsets from the separated signal itself. Use both channels to avoid phase cancellation.
    flux = None
    for channel in stereo:
        reduced = signal.resample_poly(channel,1,2)
        window = 2048 if kind=='bass' else 1024
        hz,t,z = signal.stft(reduced,fs=22050,nperseg=window,noverlap=window-220)
        band = (hz>=30)&(hz<=(1500 if kind=='bass' else 10000))
        spec = np.log1p(500*np.abs(z[band]))
        local = np.maximum(0,np.diff(spec,axis=1,prepend=spec[:,:1])).mean(axis=0)
        flux = local if flux is None else flux+local
    peaks = signal.find_peaks(flux, height=max(.001,np.quantile(flux,.70)),
                              prominence=max(.001,np.quantile(flux,.85)*.35),
                              distance=8 if kind=='bass' else 6)[0]
    rows = [dict(db=round(db(levels[s:s+100])), active=round(100*active[s:s+100].mean()), hits=[])
            for s in range(0,len(levels),100)]
    stop = ceil(stereo.shape[-1]*1000/SR)
    for p in peaks:
        ms = round(1000*t[p])
        i = ms//10
        if ms>=stop or i>=len(levels) or not active[i:i+5].any():
            continue
        # A sudden release can create broadband flux too. Reject a bass "onset"
        # if its following 80 ms are quieter than the preceding window.
        release = (kind=='bass' and i>0 and
                   levels[i:i+8].mean() < .55*levels[max(0,i-6):i].mean())
        if not release:
            rows[ms//1000]['hits'].append((ms%1000,float(flux[p])))
    return rows
