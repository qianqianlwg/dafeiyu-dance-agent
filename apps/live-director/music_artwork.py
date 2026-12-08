"""Get art for a known local dance take without touching playback or selecting new audio."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
from threading import BoundedSemaphore
import time
from urllib.parse import urlencode, urlsplit, urlunsplit

from integrations import DANCE, MUSIC_URL, TRACK, Failure, SongCards, http, local_file, normalized

LIMIT = 4_000_000
SLOTS = BoundedSemaphore(2)
CDN = {
    'y.gtimg.cn': re.compile(r'/music/photo_new/[^/]+\.(?:jpg|jpeg|png|webp)', re.I),
    'imge.kugou.com': re.compile(r'/stdmusic/\d+/\d+/\d+\.(?:jpg|jpeg|png|webp)', re.I),
    'p1.music.126.net': re.compile(r'/[\w=.-]+/\d+\.(?:jpg|jpeg|png|webp)', re.I),
    'p2.music.126.net': re.compile(r'/[\w=.-]+/\d+\.(?:jpg|jpeg|png|webp)', re.I),
}


def image_type(data):
    if not 0 < len(data) <= LIMIT:
        return None
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


def ffmpeg(path, *args):
    exe = DANCE/'assets/ffmpeg.exe'
    if not exe.is_file():
        return b''
    try:
        p = subprocess.run([str(exe), '-nostdin', '-loglevel', 'error', '-protocol_whitelist', 'file,pipe',
                             '-i', str(path), *args, 'pipe:1'], capture_output=True, timeout=5,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return p.stdout if p.returncode == 0 else b''
    except (OSError, subprocess.SubprocessError):
        return b''


def song_source(take_id):
    try:
        snap = json.loads(local_file(DANCE/'assets/runs', f'{take_id}/snapshot.json').read_text('utf-8'))
        tid, content_hash = snap.get('trackId'), snap.get('sourceHash')
        if not isinstance(tid, str) or not TRACK.fullmatch(tid) or not isinstance(content_hash, str):
            return None
        root = (DANCE/'assets/music').resolve()
        for p in root.rglob('*'):
            if hashlib.sha256(p.relative_to(root).as_posix().encode()).hexdigest()[:12] != tid:
                continue
            if not p.resolve().is_relative_to(root) or not p.is_file():
                return None
            with p.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() == content_hash:
                    return p.resolve()
    except (OSError, ValueError, Failure):
        pass
    return None


def cover_url(raw):
    try:
        u = urlsplit(raw)
        if (u.scheme in ('http','https') and u.netloc in CDN and CDN[u.netloc].fullmatch(u.path)
                and not u.query and not u.fragment):
            return urlunsplit(('https',u.netloc,u.path,'',''))
    except ValueError:
        pass
    return None


def match_cover(rows, title, artist, album):
    title_key, artist_key, album_key = map(normalized,(title,artist,album))
    if not title_key or not artist_key:
        return None
    # An album-exact bilingual listing can omit the parenthetical translation.
    short_title = normalized(re.sub(r'\s*\([A-Za-z][A-Za-z0-9 .&!\'-]*\)\s*$', '', title))
    scored = []
    for row in rows:
        url = cover_url(row.get('cover',''))
        if not url or normalized(row.get('artist','')) != artist_key:
            continue
        name, candidate_album = normalized(row.get('name','')), normalized(row.get('album',''))
        if album_key and candidate_album and album_key != candidate_album:
            continue
        album_match = bool(album_key and album_key == candidate_album)
        if name == title_key or (name == short_title and album_match):
            scored.append((int(name==title_key)*2+int(album_match), url))
    if not scored:
        return None
    high = max(s for s, _ in scored)
    urls = {url for score,url in scored if score == high}
    return urls.pop() if len(urls) == 1 else None


def find_cover(take_id):
    audio = local_file(DANCE/'assets/runs', f'{take_id}/audio.m4a')
    source = song_source(take_id)
    for path in filter(None,(source,audio)):
        if path == source:
            for ext in ('.jpg','.jpeg','.png','.webp'):
                p = path.with_suffix(ext)
                if p.is_file() and p.resolve().is_relative_to((DANCE/'assets/music').resolve()) and p.stat().st_size <= LIMIT:
                    data = p.read_bytes()
                    if mime := image_type(data):
                        return data,mime
        data = ffmpeg(path,'-map','0:v:disp:attached_pic','-frames:v','1','-vf','scale=384:384:force_original_aspect_ratio=decrease',
                      '-c:v','mjpeg','-f','image2pipe')
        if mime := image_type(data):
            return data,mime
    meta = dict(line.split('=',1) for line in ffmpeg(source or audio,'-f','ffmetadata').decode('utf-8','replace').splitlines() if '=' in line)
    title, artist, album = [meta.get(key,'').strip()[:120] for key in ('title','artist','album')]
    if not title or not artist:
        return None
    english = re.search(r'\(([A-Za-z][A-Za-z0-9 .&!\'-]*)\)\s*$',title)
    for provider in ('kugou', 'qq'):
        params = urlencode(dict(q=f'{artist} {english[1] if english else title}',type='song',sources=provider))
        try:
            raw, kind = http(MUSIC_URL+'/music/search?'+params, timeout=5, limit=2_000_000)
            if kind != 'text/html':
                continue
            parser = SongCards()
            parser.feed(raw.decode('utf-8','replace'))
            if url := match_cover(parser.rows,title,artist,album):
                data, _ = http(url,timeout=5,limit=LIMIT)
                if mime := image_type(data):
                    return data,mime
        except Failure:
            continue
    return None


@lru_cache(maxsize=32)
def _cached(take_id, _interval):
    with SLOTS:
        try:
            return find_cover(take_id)
        except (Failure, OSError, ValueError):
            return None


def artwork(take_id):
    return _cached(take_id, int(time.monotonic()//900))
