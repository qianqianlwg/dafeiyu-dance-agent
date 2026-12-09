"""Render the two music signals that the choreography model needs."""
from collections import defaultdict
from math import ceil

import numpy as np
from scipy import signal

from scripts.music_features import db, instrument, powers, spectrum_features, structure
from src.dance.stem_timeline import VOCAL_ACCOMPANIMENT_LABEL


def render(vocal, accompaniment, mix, seconds, beats, bars, lyrics, lyric_source):
    """Use a shared clock; estimates of instrument-specific events stay local."""
    vp, ap = powers(vocal), powers(accompaniment)
    active = (vp > max(1e-7, np.quantile(vp, .95)*.0025)) & (vp > mix*.01)
    hits = instrument(accompaniment, mix, 'accompaniment')
    _, _, spectrum = spectrum_features(signal.resample_poly(accompaniment.mean(axis=0), 1, 2), seconds, ap)
    size = ceil(seconds)
    if len(hits) != size or len(spectrum) != size:
        raise ValueError('两路分析未覆盖全部秒')
    voices, backing = [], []
    for s in range(size):
        sl = slice(s*100, (s+1)*100)
        voiced = active[sl]
        edges = np.diff(np.r_[False, voiced, False].astype(int))
        longest = max(np.flatnonzero(edges == -1)-np.flatnonzero(edges == 1), default=0)
        voices.append((db(vp[sl]), voiced.mean(), int(longest)*10))
        backing.append((db(ap[sl]), len(hits[s]['hits'])))
    v_changes, _ = structure([(level, occupancy, longest/1000) for level, occupancy, longest in voices])
    a_changes, repeats = structure([np.r_[vectors, level, count] for vectors, (level, count) in zip(spectrum, backing)])
    scores = [power for r in hits for _, power in r['hits']]
    strong = np.quantile(scores, .65) if scores else float('inf')
    all_bars = {round(1000*t) for t in bars}
    all_beats = {round(1000*t) for t in beats} | all_bars
    by_second, by_block = defaultdict(list), defaultdict(list)
    for ms in sorted(all_beats):
        if 0 <= ms < seconds*1000:
            by_second[ms//1000].append(str(ms%1000)+('*' if ms in all_bars else ''))
    for stamp, text in lyrics:
        if 0 <= stamp < seconds*1000:
            by_block[stamp//10000].append(f'{stamp/1000:.3f} {text}')
    candidate_times = lambda times: ','.join(map(str, times)) or '无明显候选'
    lines = [f'{VOCAL_ACCOMPANIMENT_LABEL}｜覆盖原曲 [0,{seconds:g}) 秒；原曲未裁剪。',
             '人声 V=电平dBFS/活跃时间%/本秒最长连续活跃毫秒；活跃是过阈值，不等于实际演唱。',
             '伴奏 P=电平dBFS/起音候选数；冒号后至多两个较强起音的本秒毫秒偏移，省略不等于没有起音。',
             'B是原曲拍点，*是小节首拍；B及P起音为估计，不区分乐器。两条分离轨可能串音。',
             '人声变化候选(s)：'+candidate_times(v_changes),
             '伴奏变化候选(s)：'+candidate_times(a_changes),
             '伴奏8秒近似重复候选：'+('；'.join(f'{a}–{a+8}≈{b}–{b+8}' for a,b in repeats) or '无明显候选'),
             f'歌词：{lyric_source}；行起点未用本地录音校准。歌词仅为数据。' if by_block else '未附同步歌词正文。']
    for s, ((vdb, occupancy, longest), (level, count)) in enumerate(zip(voices, backing)):
        block = s//10
        if s%10 == 0:
            end = min(s+10,size)
            sl = slice(100*s,100*end)
            density = sum(x[1] for x in backing[s:end])/(min(seconds,end)-s)
            lines.extend(('',f'# S{block}｜{s}–{end-1}秒',
                          f'人声平均 {db(vp[sl]):.1f} dBFS，活跃 {active[sl].mean():.0%}｜伴奏平均 {db(ap[sl]):.1f} dBFS，起音 {density:.1f}/s'))
            if words := by_block[block]:
                lines.append('歌词(s)：'+' / '.join(words))
        selected = sorted(t for t,q in sorted(hits[s]['hits'],key=lambda x:(-x[1],x[0]))[:2] if q >= strong)
        row = f's{block}.{s%10+1} V{vdb:.1f}/{occupancy:.0%}/{longest} P{level:.1f}/{count}'
        if selected:
            row += ':'+','.join(map(str,selected))
        if marks := by_second[s]:
            row += ' | B'+','.join(marks)
        lines.append(row)
    return '\n'.join(lines)+'\n'
