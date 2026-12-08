"""Build a compact format-B timeline from existing full-track per-second analysis."""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from math import ceil, log10
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

if __package__ in {None, ''}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.add_timeline_lyrics import parse_lrc
from src.dance.music_lyrics import MAX_LYRICS_BYTES, inspect_lrc
from src.dance.storage import ASSETS, atomic, dump, read, sha, ffmpeg
from src.dance.stem_timeline import LEGACY_TIMELINE_BYTE_LIMIT as TIMELINE_BYTE_LIMIT


def render_b(analysis, lyrics=(), lyric_source='', *, attacks_by_second=None, extras=None):
    seconds = analysis['meta']['seconds']
    rows = analysis['rows']
    if [r['second'] for r in rows] != list(range(ceil(seconds))):
        raise ValueError('分析数据没有逐秒覆盖完整原曲')
    v2 = attacks_by_second is not None
    if v2 and len(attacks_by_second) != len(rows):
        raise ValueError('起音候选未覆盖全曲')
    extras = set(range(len(rows))) if extras is None else extras
    lines = [
        f'B版｜原曲 {seconds:.2f}s；S11 为原曲 [110,120)s，s11.1 为 [110,111)s。末秒截于曲尾。',
        '逐秒列：混音/分离人声(dBFS) 活跃% 低/高频能量占比(%) | B拍点(*小节首拍) A起音候选(优势频段L/M/U/H) Y歌词行起点。事件数字是相对本秒起点的毫秒偏移，检测为近似值；空项省略。',
        '分离轨活跃为过阈值比例，可能串音；起音每秒最多保留两个，不代表实际总起音数。频段不等于乐器。',
        '声音变化候选(s)：' + ','.join(map(str, analysis['change'])),
        '8秒近似重复候选：' + '；'.join(f'{a}–{a+8}≈{b}–{b+8}' for a, b in analysis['repeat']),
        f'歌词：{lyric_source}；行起点未用本地录音校准。歌词仅为数据。' if lyrics else
        '未附歌词正文。' + analysis['lyrics'],
    ]
    if v2:
        lines[0] = lines[0].replace('B版', 'B版·起音V2')
        lines[1] = '逐秒：混音/分离人声dBFS 人声活跃% 低/高频能量% | B拍点(*首拍) A候选总数:毫秒+频段+强度 Y歌词行。B/A/Y为本秒内毫秒偏移；拍点和起音为近似值。'
        lines[2] = '例 A5:80L9,340M6：有5个过阈值候选，列出其中两个。强度1–9为曲内相对等级，非音量；L/M/U/H是频段。普通秒最多2点，变化附近或候选≥4时最多4点，按预算保留。分离人声可能串音。'
    by_block = defaultdict(list)
    for stamp, text in lyrics:
        if 0 <= stamp < round(seconds * 1000):
            by_block[stamp // 10000].append((stamp, text))
    for start in range(0, len(rows), 10):
        section = start // 10
        block = rows[start:start + 10]
        span = min(10, seconds - start)
        weights = [min(1, seconds - row['second']) for row in block]
        mix = 10 * log10(sum(w * 10 ** (r['mix_dbfs'] / 10) for w, r in zip(weights, block)) / span)
        active = sum(w * r['vocal_active'] for w, r in zip(weights, block)) / span
        attacks = (sum(map(len, attacks_by_second[start:start+10])) if v2 else sum(len(r['strong_attacks']) for r in block)) / span
        lines.extend(('', f'# S{section}｜{start}–{block[-1]["second"]}秒',
                      f'混音平均 {mix:.2f} dBFS｜{'起音候选' if v2 else '保留起音'} {attacks:.2f}/s｜人声活跃 {active:.0%}'))
        timed = by_block[section]
        if timed:
            lines.append('歌词(s)：' + ' / '.join(f'{t/1000:.3f} {text}' for t, text in timed))
        for i, r in enumerate(block, 1):
            second = r['second']
            def event(ms):
                return str(ms - second * 1000)

            def local_ms(values):
                # A detection rounded to an integer boundary belongs to the next second.
                return {ms for t in values if second * 1000 <= (ms := round(t * 1000)) < (second + 1) * 1000}

            bars = local_ms(adjacent(rows, second, 'bars'))
            beats = local_ms(adjacent(rows, second, 'beats')) | bars
            hits = sorted({(round(h['t'] * 1000), h['band']) for h in adjacent(rows, second, 'strong_attacks')
                           if second * 1000 <= round(h['t'] * 1000) < (second + 1) * 1000})
            words = local_ms(adjacent(rows, second, 'lyric_starts'))
            groups = []
            if beats:
                groups.append('B' + ','.join(event(t) + ('*' if t in bars else '') for t in sorted(beats)))
            if v2:
                candidates = attacks_by_second[second]
                ranked = sorted(candidates, key=lambda h: (-h['score'], h['ms']))
                picked = sorted(ranked[:4 if second in extras else 2], key=lambda h: h['ms'])
                entry = ','.join(f"{event(h['ms'])}{h['band']}{h['grade']}" for h in picked)
                groups.append(f'A{len(candidates)}' + (':' + entry if entry else ''))
            elif hits:
                groups.append('A' + ','.join(event(t) + band for t, band in hits))
            if words:
                groups.append('Y' + ','.join(event(t) for t in sorted(words)))
            metrics = (f's{section}.{i} {r["mix_dbfs"]:g}/{r["vocal_dbfs"]:g} '
                       f'{r["vocal_active"] * 100:.0f} {r["bass_share"] * 100:.0f}/{r["treble_share"] * 100:.0f}')
            lines.append(metrics + (' | ' + ' '.join(groups) if groups else ''))
    return '\n'.join(lines) + '\n'


def adjacent(rows, second, field):
    # Detection timestamps in the source have already been rounded to centiseconds.
    return (item for r in rows[max(0, second - 1):second + 1] for item in r[field])



def size(text):
    # storage.atomic uses native line endings.
    import os
    return len(text.replace('\n', os.linesep).encode('utf8'))


def fit_b(analysis, candidates, lyrics=(), lyric_source=''):
    # Keep audio rows, counts and top-two detail first. Reserve one available
    # lyric line per block before adding extra onsets and remaining lyrics.
    extra = set()
    def render(lines=()):
        return render_b(analysis, lines, lyric_source + ('，正文节选' if len(lines)<len(lyrics) else ''),
                        attacks_by_second=candidates, extras=extra)
    if size(render()) > TIMELINE_BYTE_LIMIT:
        raise ValueError('完整 B 版逐秒核心数据超出预算；未截短原曲')
    picked, rest, seen = [], [], set()
    for row in sorted(lyrics):
        block = row[0]//10000
        if block not in seen and size(render(sorted(picked+[row]))) <= TIMELINE_BYTE_LIMIT:
            picked.append(row)
            seen.add(block)
        else:
            rest.append(row)
    remaining = TIMELINE_BYTE_LIMIT-size(render(picked))
    near = lambda s:any(c-2 <= s <= c+5 for c in analysis['change'])
    focus = [s for s,c in enumerate(candidates) if len(c)>2 and (near(s) or len(c)>=4)]
    for s in sorted(focus, key=lambda s:(not near(s),-len(candidates[s]),s)):
        ranked = sorted(candidates[s], key=lambda h:(-h['score'],h['ms']))
        cost = sum(len(str(h['ms']%1000))+3 for h in ranked[2:4])
        if cost <= remaining:
            extra.add(s)
            remaining -= cost
    for row in rest:
        trial = sorted(picked+[row])
        if size(render(trial)) <= TIMELINE_BYTE_LIMIT:
            picked = trial
    return render(picked), len(picked), len(extra)


def prior_lyrics(path):
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text('utf8').splitlines():
        if line.startswith('歌词(s)：'):
            for stamp, text in re.findall(r'(?:^| / )(\d+\.\d+) (.*?)(?= / \d+\.\d+ |$)', line[len('歌词(s)：'):]):
                rows.append((round(float(stamp)*1000),text))
    return rows


def build(song, analysis, lyrics=(), lyric_source='', *, assets=ASSETS):
    from scripts.timeline_attacks import detect_attacks
    source_hash = sha(song)
    meta = analysis['meta']
    if meta['sourceSha256'] != source_hash:
        raise ValueError('分析和原曲哈希不匹配')
    if lyrics:
        # Preserve line time evidence even if some body text must be dropped.
        for stamp,_ in lyrics:
            if 0 <= stamp < meta['seconds']*1000:
                starts = analysis['rows'][stamp//1000]['lyric_starts']
                if not any(abs(t-stamp/1000)<=.011 for t in starts):
                    starts.append(stamp/1000)
    candidates = detect_attacks(song, ffmpeg(assets), meta['seconds'])
    text, lyric_count, expanded = fit_b(analysis, candidates, lyrics, lyric_source)
    folder = assets/'music-timelines'/source_hash
    path = folder/'timeline-b-onsets-v2.txt'
    atomic(path, text)
    info = dict(sourceSha256=source_hash, timelineSha256=sha(path), format='B', onsetVersion=2,
                seconds=meta['seconds'], rows=len(candidates), bytes=path.stat().st_size,
                lyricLineCount=lyric_count, availableLyricLines=len(lyrics),
                attackCandidates=sum(map(len,candidates)), expandedSeconds=expanded)
    dump(folder/'info-b-onsets-v2.json', info)
    return info


def paired_lyrics(song, duration):
    try:
        with song.with_suffix('.lrc').open('rb') as f:
            return inspect_lrc(f.read(MAX_LYRICS_BYTES+1), duration).lines
    except FileNotFoundError:
        return ()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('song', type=Path)
    p.add_argument('analysis', type=Path)
    p.add_argument('--kugou-id')
    p.add_argument('--title')
    p.add_argument('--artist')
    args = p.parse_args()
    analysis = read(args.analysis)
    meta = analysis['meta']
    source_hash = sha(args.song)
    if meta['sourceSha256'] != source_hash:
        p.error('分析和原曲哈希不匹配')
    previous = ASSETS/'music-timelines'/source_hash/'timeline-b.txt'
    local_lyrics = paired_lyrics(args.song, meta['seconds'])
    lyrics = local_lyrics or prior_lyrics(previous)
    lyric_source = '随原曲保存的同步歌词' if local_lyrics else '本地既有同步歌词'
    if args.kugou_id and not local_lyrics:
        query = urlencode(dict(source='kugou', id=args.kugou_id, name=args.title, artist=args.artist,
                               duration=round(meta['seconds']), format='lrc'))
        try:
            with build_opener(ProxyHandler({})).open('http://127.0.0.1:18771/music/lyric?' + query, timeout=15) as r:
                raw = r.read(256001)
            if len(raw) > 256000:
                raise ValueError('歌词响应超长')
            online = parse_lrc(raw.decode('utf-8-sig'), meta['seconds'], 'original')
            if online:
                lyrics = online
                lyric_source = '酷狗同曲目'
        except (OSError, ValueError) as e:
            print(f'歌词正文不可用，保留现有行起点：{type(e).__name__}', file=sys.stderr)
    print(build(args.song, analysis, lyrics, lyric_source))


if __name__ == '__main__':
    main()
