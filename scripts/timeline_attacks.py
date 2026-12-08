"""Detect and retain every thresholded onset candidate for a B timeline."""
import subprocess
from math import ceil


def detect_attacks(song, ffmpeg, seconds):
    import numpy as np
    from scipy import signal

    sr = 22050
    raw = subprocess.check_output([ffmpeg, '-nostdin', '-v', 'error', '-xerror', '-i', str(song),
                                   '-map', '0:a:0', '-ar', str(sr), '-ac', '1',
                                   '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1'], timeout=120)
    audio = np.frombuffer(raw, '<f4')
    if abs(len(audio)/sr - seconds) > .05:
        raise ValueError('起音分析与已有全曲时间轴的时长不符')
    hz, time, z = signal.stft(audio, fs=sr, nperseg=1024, noverlap=804)
    spectrum = np.abs(z)
    return spectral_attacks(hz, time, spectrum, seconds)


def spectral_attacks(hz, time, spectrum, seconds):
    import numpy as np
    from scipy import signal

    bands = ((35,160), (160,500), (500,2200), (2200,9000))
    flux = np.array([np.maximum(0, np.diff(np.log1p(spectrum[(hz >= low) & (hz < high)] * 150),
                             axis=1, prepend=0)).mean(0) for low,high in bands])
    flux[:,0] = 0
    flux /= np.maximum(.00001, np.quantile(flux, .9, axis=1))[:,None]
    combined = flux.mean(0)
    peaks = signal.find_peaks(combined, distance=10, height=max(1, np.percentile(combined,82)))[0]
    peaks = peaks[time[peaks] < seconds]
    # Deciles among this song's detected candidates. Tied scores share a grade.
    ranked = np.sort(combined[peaks])
    buckets = [[] for _ in range(ceil(seconds))]
    for i in peaks:
        ms = min(ceil(seconds*1000)-1, round(float(time[i])*1000))
        percentile = np.searchsorted(ranked, combined[i], side='right') / len(ranked)
        buckets[ms//1000].append(dict(ms=ms, band='LMUH'[int(np.argmax(flux[:,i]))],
                                    grade=min(9, int(np.ceil(percentile*9))), score=float(combined[i])))
    return buckets
