"""Verify and normalize timed lyrics before importing a specific music recording."""
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from threading import BoundedSemaphore
from urllib.parse import urlencode

MAX_LYRICS_BYTES = 400_000
FIELDS = ('source', 'id', 'name', 'artist', 'album', 'duration', 'extra')
STAMP = re.compile(r'\[(\d{1,3}):([0-5]?\d)(?:[.:](\d{1,3}))?\]')
INLINE = re.compile(r'\[\d+(?:[.,:]\d+)+\]|<\d+(?:[.,:]\d+)+>')
TAG = re.compile(r'^\[[a-z][a-z0-9_]*\s*:[^\]]*\]', re.I)
CREDIT = re.compile(r'^(词曲|作[词詞曲]|[词詞曲]|[编編]曲|制作[人助]?|监制|出品|发行|录音|混音|母带|和声|吉他|歌词制作|lyricist|composer|arranger)\s*[:：]', re.I)
MISSING = re.compile(r'^(?:(?:该|此|本)?(?:歌曲)?(?:暂无|无|沒有|没有|暫無|無)(?:可用的?)?(?:歌词|歌詞|填词)|(?:纯音乐|純音樂)(?:\s*[/、，,。:：]\s*(?:无歌词|無歌詞|请欣赏|请您欣赏))?|(?:该|此|本)歌曲为没有填词的纯音乐|no lyrics(?: available)?|instrumental)[。！!.\s]*$', re.I)
SLOTS = BoundedSemaphore(8)


@dataclass(frozen=True)
class LyricResult:
    status: str
    detail: str
    lines: tuple = ()

    def public(self):
        return {'lyric_status': self.status, 'has_lyrics': True if self.status in ('available', 'unsynced') else
                False if self.status == 'missing' else None, 'lyric_detail': self.detail}

    def lrc(self):
        return ''.join(f'[{t//60000:02}:{t//1000%60:02}.{t%1000:03}] {text}\n' for t, text in self.lines)


UNKNOWN = LyricResult('unknown', '暂未确认歌词（来源查询失败或超时）')
NO_LYRICS = LyricResult('missing', '该来源未返回歌词正文')
UNTIMED = LyricResult('unsynced', '该来源有歌词文本，但没有可用的逐行时间戳')


def inspect_lrc(raw, duration=None):
    if len(raw) > MAX_LYRICS_BYTES:
        return UNKNOWN
    try:
        text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeError:
        try:
            text = raw.decode('gb18030')
        except UnicodeError:
            return UNKNOWN
    if text.lstrip().startswith(('<', '{', '[{')) or '\x00' in text:
        return UNKNOWN
    # The music helper returns this exact fallback for both empty lyrics and provider errors.
    if text.strip() == '[00:00.00] 纯音乐 / 无歌词':
        return LyricResult('unknown', '来源未返回歌词，无法区分无歌词和平台查询失败')
    if re.match(r'^(?:error\b|upstream\b|access denied\b|forbidden\b|http [45]\d\d\b|(?:获取|查询|请求)失败|系统(?:错误|繁忙))', text.strip(), re.I):
        return UNKNOWN
    offset = re.search(r'^\[offset:\s*([+-]?\d{1,6})\s*\]', text, re.M | re.I)
    shift = int(offset[1]) if offset else 0
    timed, credits, untimed = defaultdict(list), set(), []
    invalid_timing = False
    for line in text.splitlines():
        value = line.strip()
        stamps = []
        while match := STAMP.match(value):
            stamps.append(60_000*int(match[1])+1000*int(match[2])+int((match[3] or '').ljust(3,'0'))-shift)
            value = value[match.end():].lstrip()
        if not stamps and TAG.match(value):
            continue
        value = ' '.join(INLINE.sub('', value).split())
        if CREDIT.match(value) or (stamps and min(stamps) <= 0 and ' - ' in value):
            credits.update(stamps)
            continue
        if not value or MISSING.fullmatch(value):
            continue
        if not stamps:
            untimed.append(value)
            continue
        for stamp in stamps:
            if duration is not None and stamp > duration*1000+1000:
                invalid_timing = True
                continue
            if stamp >= 0:
                timed[stamp].append(value)
    # Providers list the original before translations and romanization at the same time.
    lines = tuple((stamp, values[0]) for stamp, values in sorted(timed.items()) if stamp not in credits)
    if lines and not invalid_timing:
        return LyricResult('available', '已确认有带时间的歌词', lines)
    if invalid_timing:
        return LyricResult('unknown', '歌词时间超出音源时长，未确认对应版本')
    if untimed:
        return UNTIMED
    return NO_LYRICS


def track_fields(row):
    return {k: str(row[k]) for k in FIELDS if row.get(k)}


def probe(row, read_response):
    """read_response(query) returns bytes from the existing same-source lyric route."""
    q = track_fields(row)
    if not q.get('id') or not q.get('source') or not SLOTS.acquire(timeout=.1):
        return UNKNOWN
    try:
        try:
            duration = float(q.get('duration','0'))
        except ValueError:
            duration = 0
        return inspect_lrc(read_response(urlencode({**q, 'format':'lrc'})), duration if 0 < duration <= 3600 else None)
    finally:
        SLOTS.release()


def label_rows(rows, checker, timeout=10):
    if not rows:
        return []
    pool = ThreadPoolExecutor(max_workers=min(8,len(rows)))
    tasks = [pool.submit(checker, row) for row in rows]
    try:
        done, _ = wait(tasks,timeout=timeout)
        return [(f.result() if f in done else UNKNOWN).public() for f in tasks]
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
