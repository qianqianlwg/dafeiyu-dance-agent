"""Resolve line-timed lyrics for a verified source, projected onto its local dance clip."""
from functools import lru_cache
import json
import math
import re
from threading import BoundedSemaphore
import time
from urllib.parse import urlencode

from integrations import DANCE, MUSIC_URL, Failure, SongCards, http, local_file, normalized
from music_artwork import ffmpeg, song_source

SLOTS = BoundedSemaphore(2)
STAMP = re.compile(r'\[(\d{1,3}):([0-5]\d)(?:[.:](\d{1,3}))?\]')
OFFSET = re.compile(r'^\[offset:\s*([+-]?\d{1,6})\s*\]$', re.I | re.M)
ENGLISH_ALIAS = re.compile(r'\s*[（(]([A-Za-z][A-Za-z0-9 .&!\'-]*)[）)]\s*$')
AMBIENT_HOLD = 10.0
MAX_BYTES = 400_000


def decode(raw):
    for codec in ('utf-8-sig', 'utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'gb18030'):
        try:
            return raw.decode(codec)
        except UnicodeError:
            continue
    return ''


def parse_lrc(raw):
    offset = OFFSET.search(raw.replace('\r',''))
    shift = int(offset[1])/1000 if offset else 0
    timed = {}
    for line in raw.splitlines():
        end, events = 0, []
        while stamp := STAMP.match(line,end):
            sec = 60*int(stamp[1]) + int(stamp[2]) + (float('0.'+stamp[3]) if stamp[3] else 0)
            events.append(max(0,sec+shift))
            end = stamp.end()
        if not events:
            continue
        value = ''.join(c for c in line[end:].strip() if c >= ' ' and c != '\x7f')[:160]
        for at in events:
            # Providers may repeat a timestamp. Keep the first nonempty entry, not a translation overlay.
            if at not in timed or not timed[at]:
                timed[at] = value
    return sorted(timed.items())


def clip_lines(lines, start, duration):
    entries = []
    for i,(at,value) in enumerate(lines):
        next_at = lines[i+1][0] if i+1<len(lines) else at+AMBIENT_HOLD
        left, right = max(start,at), min(start+duration,next_at,at+AMBIENT_HOLD)
        if value and right-left > .015:
            entries.append(dict(start=round(left-start,3),end=round(right-start,3),text=value))
    return entries


def song_rows(rows,title,artist,album,duration):
    title_key,artist_key,album_key = map(normalized,(title,artist,album))
    if not title_key or not artist_key:
        return []
    alias = ENGLISH_ALIAS.search(title)
    short = normalized(title[:alias.start()]) if alias else title_key
    english = normalized(alias[1]) if alias else ''
    found = {}
    for row in rows:
        name, other_album = normalized(row.get('name','')),normalized(row.get('album',''))
        if not row.get('id') or normalized(row.get('artist',''))!=artist_key:
            continue
        try:
            diff = abs(float(row.get('duration',''))-duration)
        except ValueError:
            continue
        if not math.isfinite(diff) or diff>max(3.0,duration*.012):
            continue
        album_match = bool(album_key and other_album==album_key)
        if album_key and other_album and not album_match:
            continue
        if name==title_key or (name==short and album_match) or (english and name.endswith(english) and album_match):
            score=(int(album_match), int(name==title_key), -diff)
            found[row['id']] = score, row
    ordered = sorted(found.values(),key=lambda pair:pair[0],reverse=True)
    if len(ordered)>1 and ordered[0][0]==ordered[1][0]:
        return []
    return [item[1] for item in ordered]


def source_lyrics(source, full_seconds):
    sidecar = source.with_suffix('.lrc')
    if sidecar.is_file() and sidecar.resolve().is_relative_to((DANCE/'assets/music').resolve()):
        with sidecar.open('rb') as f:
            blob = f.read(MAX_BYTES+1)
        if len(blob)<=MAX_BYTES and (parsed := parse_lrc(decode(blob))):
            return parsed,'local_lrc'
    # FFmetadata escapes line breaks in multi-line values; preserve them for timestamp parsing.
    raw = ffmpeg(source,'-f','ffmetadata').decode('utf-8','replace')
    fields = {}
    for line in re.split(r'(?<!\\)\n',raw):
        key,sep,val = line.partition('=')
        if sep:
            fields[key.lower()] = val.strip().replace('\\\n','\n')
    for key,value in fields.items():
        if ('lyric' in key or key=='uslt') and (parsed := parse_lrc(value)):
            return parsed,'embedded_lrc'
    title,artist,album = [fields.get(key,'')[:120].strip() for key in ('title','artist','album')]
    if not title or not artist:
        return [],None
    alias = ENGLISH_ALIAS.search(title)
    for provider in ('kugou','qq'):
        try:
            params = urlencode(dict(q=f'{artist} {alias[1] if alias else title}',type='song',sources=provider))
            html,mime = http(MUSIC_URL+'/music/search?'+params,timeout=5,limit=2_000_000)
            if mime!='text/html':
                continue
            parser = SongCards()
            parser.feed(html.decode('utf-8','replace'))
            matches = song_rows([row for row in parser.rows if row.get('source')==provider],title,artist,album,full_seconds)
            if not matches:
                continue
            row = matches[0]
            params = {key:row[key] for key in ('id','source','name','artist','album','duration','extra') if row.get(key)}
            lrc,mime = http(MUSIC_URL+'/music/lyric?'+urlencode({**params,'format':'line'}),timeout=6,limit=MAX_BYTES)
            if mime=='text/plain' and (parsed := parse_lrc(decode(lrc))):
                return parsed,provider
        except (Failure, ValueError):
            continue
    return [],None


def calculate(take_id):
    record = json.loads(local_file(DANCE/'assets/runs',f'{take_id}/record.json').read_text('utf-8'))
    if record.get('status')!='ready':
        return {'status':'unavailable','lines':[]}
    start,duration,full = (record.get(k) for k in ('start','duration','sourceSeconds'))
    if not all(type(n) in (float,int) and math.isfinite(n) for n in (start,duration,full)) or not (0<=start<full and 0<duration and start+duration<=full+.1):
        return {'status':'unavailable','lines':[]}
    source = song_source(take_id)
    if source is None:
        return {'status':'unavailable','lines':[]}
    lines,provider = source_lyrics(source,full)
    entries = clip_lines(lines,start,duration)
    return {'status':'ok' if entries else 'unavailable','lines':entries,'source':provider,'clipStart':start,'clipDuration':duration}


@lru_cache(maxsize=32)
def _cached(take_id, _interval):
    with SLOTS:
        try:
            return calculate(take_id)
        except (Failure,OSError,ValueError):
            return {'status':'unavailable','lines':[]}


def lyrics(take_id):
    return _cached(take_id,int(time.monotonic()//900))
