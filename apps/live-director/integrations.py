"""Local integrations; no edits to upstream code or historical takes."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from html.parser import HTMLParser
import hashlib
import io
import json
from http.client import HTTPException as HTTPReadError
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import wave

from agent_trace import capture_payload
from local_paths import APP as ROOT, PROJECT, PRIVATE, VOICES, local_path

if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))
from src.dance.audio_source import AudioDecodeError, LIBRARY_AUDIO, inspect_audio
from src.dance.storage import ffmpeg
from src.dance.music_lyrics import MAX_LYRICS_BYTES, UNKNOWN, inspect_lrc, probe

DANCE = local_path('LIVE_DANCE_ROOT', PROJECT)
DANCE_URL = 'http://127.0.0.1:' + str(int(os.environ.get('DANCE_PORT','18790')))
MUSIC_URL = 'http://127.0.0.1:' + str(int(os.environ.get('MUSIC_INTERNAL_PORT','18771')))
MODEL = 'deepseek-v4.1-flash-1017'
TAKE = re.compile(r'\d{8}T\d{6}Z-[a-f0-9]{10}')
TRACK = re.compile(r'[0-9a-f]{12}')
TERMINAL = {'ready', 'failed', 'interrupted', 'paused', 'unknown'}
FISH_VRM = local_path('LIVE_FISH_VRM', DANCE/'assets/characters/local-vrm/bluefish-vrm/bluefish-vrm.vrm')


class Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def http(url, *, body=None, headers=None, timeout=20, limit=20_000_000, local=True):
    opts = [NoRedirect()]
    if local:
        opts.append(urllib.request.ProxyHandler({}))
    raw = None if body is None else json.dumps(body, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=raw, headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        with urllib.request.build_opener(*opts).open(req, timeout=timeout) as r:
            data = r.read(limit + 1)
            if len(data) > limit:
                raise Failure('too_large', '上游响应太大')
            return data, r.headers.get_content_type()
    except urllib.error.HTTPError as e:
        raise Failure(f'http_{e.code}', f'上游返回 HTTP {e.code}') from None
    except (TimeoutError, urllib.error.URLError, OSError) as e:
        timed = isinstance(e, TimeoutError) or isinstance(getattr(e, 'reason', None), TimeoutError)
        raise Failure('timeout' if timed else 'offline', '上游超时' if timed else '上游无法连接') from None


def json_http(url, **kwargs):
    raw, _ = http(url, **kwargs)
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError):
        raise Failure('parse_error', '上游未返回有效 JSON') from None


def load_env(path):
    data = {}
    if path.is_file():
        for line in path.read_text('utf-8-sig').splitlines():
            k, sep, v = line.partition('=')
            if sep and re.fullmatch(r'[A-Z_0-9]+', k.strip()):
                data[k.strip()] = v.strip().strip('\"\'')
    return data


class GatewayReply(list):
    def __init__(self, content, usage=None, stop_reason=None):
        super().__init__(content)
        self.usage = usage if isinstance(usage, dict) else {}
        self.stop_reason = stop_reason


class Gateway:
    def __init__(self):
        conf = load_env(DANCE / '.env')
        self.key = os.getenv('MULTI_API_KEY', conf.get('MULTI_API_KEY', ''))
        base = os.getenv('MULTI_BASE_URL', conf.get('MULTI_BASE_URL', '')).rstrip('/')
        provider = urllib.parse.urlsplit(base)
        # The configured Model Studio REST base is not its Anthropic-compatible base.
        if (provider.scheme == 'https' and (provider.netloc in ('dashscope.aliyuncs.com', 'dashscope-intl.aliyuncs.com')
                or re.fullmatch(r'[a-z0-9-]+\.cn-[a-z0-9-]+\.maas\.aliyuncs\.com', provider.netloc))
                and provider.path == '/api/v1' and not provider.query and not provider.fragment):
            base = urllib.parse.urlunsplit((provider.scheme, provider.netloc, '/apps/anthropic', '', ''))
        self.url = base if base.endswith('/messages') else base + ('/messages' if base.endswith('/v1') else '/v1/messages')
        parsed = urllib.parse.urlsplit(self.url)
        self.configured = bool(self.key and parsed.scheme in ('http', 'https') and parsed.hostname
                               and not parsed.username and not parsed.query and not parsed.fragment)

    def summarize(self, messages, system):
        return self.reply(messages, system, max_tokens=4096, thinking={'type': 'disabled'})

    def review(self, messages, system):
        blocks = self.reply(messages, system, max_tokens=24, thinking={'type': 'disabled'}, timeout=8)
        if (blocks.stop_reason == 'end_turn' and len(blocks) == 1 and blocks[0].get('type') == 'text'
                and isinstance(blocks[0].get('text'), str)):
            return blocks[0]['text'].strip()
        return None

    def reply(self, messages, system, tools=None, *, max_tokens=1024, thinking=None, timeout=45):
        if not self.configured:
            raise Failure('not_configured', '尚未配置 MULTI_BASE_URL / MULTI_API_KEY')
        payload = dict(model=MODEL, messages=messages, system=system, max_tokens=max_tokens)
        if tools:
            payload['tools'] = tools
        if thinking is not None:
            payload['thinking'] = thinking
        capture_payload('input', payload)
        try:
            result = json_http(self.url, body=payload, headers={
                'x-api-key': self.key, 'anthropic-version': '2023-06-01'}, local=False, timeout=timeout)
        except Failure as err:
            if err.code in ('http_400', 'http_413'):
                # Context size errors may come in 400 responses; view full details at the gateway.
                raise Failure(err.code, f'导演网关 {err}；如已达到上下文上限，请手动重置') from None
            raise Failure(err.code, f'导演网关：{err}；未切换模型') from None
        if isinstance(result, dict):
            capture_payload('output', {k: result[k] for k in ('id', 'type', 'role', 'model', 'content', 'stop_reason', 'stop_sequence', 'usage') if k in result})
        content = result.get('content') if isinstance(result, dict) else None
        if not isinstance(content, list) or not all(isinstance(x, dict) for x in content):
            raise Failure('parse_error', '导演网关响应不是 Anthropic 消息格式')
        if result.get('stop_reason') in ('model_context_window_exceeded', 'max_tokens'):
            error = Failure('model_limit', '模型输出未完整结束')
            error.usage = result.get('usage')
            raise error
        return GatewayReply(content, result.get('usage'), result.get('stop_reason'))


class SongCards(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.empty, self.error = [], False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get('class') or '').split())
        if tag == 'li' and 'song-card' in classes:
            self.rows.append({k[5:]: v for k, v in attrs if k.startswith('data-') and isinstance(v, str)})
        self.empty |= 'no-results' in classes
        self.error |= bool(classes & {'alert-error', 'search-error', 'alert-danger', 'error-message', 'error-msg'} and tag in ('div', 'p', 'section'))


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        f = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False)
            stream.close()
            os.replace(f, path)
        finally:
            f.unlink(missing_ok=True)


def local_file(root, rel):
    p = (root / rel).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():
        raise Failure('not_found', '本机资源不存在')
    return p


def normalized(text):
    return re.sub(r'[^\w]+', '', text.casefold()).replace('_', '')


MUSIC_SOURCES = ('qq', 'netease', 'kugou')
PREFERRED_MUSIC_SOURCE = 'qq'
MUSIC_RESULT_LIMIT = 12
MUSIC_SEARCH_SOFT_SECONDS = 2
MUSIC_SEARCH_HARD_SECONDS = 10
MUSIC_FETCH_QUALITY = 'standard'
VERSION_MARKERS = (
    ('live', r'\blive\b|现场|演唱会|音樂會|音乐会'),
    ('cover', r'\bcover\b|翻唱|翻版|初音|国语版|国語版|中文版|汉化'),
    ('remix', r'\b(?:dj|remix|sped up|slowed|nightcore)\b|加速|减速|环绕|重混|混音'),
    ('instrumental', r'\b(?:instrumental|karaoke)\b|纯音乐|伴奏|无伴唱|纯享伴奏'),
)


def music_text(value):
    # Compatibility normalization, not a claim that variants are identical recordings.
    return normalized(unicodedata.normalize('NFKC', value or '').translate(str.maketrans('極楽浄土', '极乐净土')))


def music_versions(*values):
    text = ' '.join(unicodedata.normalize('NFKC', v or '') for v in values)
    return [name for name, pattern in VERSION_MARKERS if re.search(pattern, text, re.I)]


def music_order(row, query, artist, version):
    title = music_text(row['name'])
    q = music_text(query)
    performer = music_text(row.get('artist'))
    wanted_artist = music_text(artist)
    artist_match = bool(wanted_artist and wanted_artist in performer)
    query_match = bool(title and (q in title or (len(title) >= 2 and title in q)))
    marks = music_versions(row['name'], row.get('album'), row.get('artist'))
    wanted = music_versions(version or query)
    studio_preference = bool(version and re.search(r'原版|录音室|錄音室|\bstudio\b|\boriginal\b', version, re.I))
    version_match = (bool(wanted and set(wanted) & set(marks)) or bool(version and music_text(version) in title)
                     or (studio_preference and not marks))
    try:
        checkable = 30 <= float(row.get('duration') or 0) <= 3600
    except (TypeError, ValueError):
        checkable = False
    return (query_match, artist_match, version_match if wanted or version else not marks,
            checkable, title == q), marks


def dance_status(row):
    raw = row.get('status')
    if raw in ('queued', 'pending'):
        return 'waiting'
    if raw in ('preparing', 'analyzing', 'extracting', 'solving', 'choreographing', 'composing', 'validating', 'rendering', 'retrying', 'running'):
        return 'running'
    if raw == 'ready':
        return 'ready'
    if raw in ('failed', 'interrupted', 'paused'):
        return raw
    return 'unconfirmed'


class Resources:
    def __init__(self, data):
        self.data = data
        self.lock = threading.RLock()
        self.candidates = {}
        self.jobs_file = data / 'submissions.json'
        self.jobs = json.loads(self.jobs_file.read_text('utf-8')) if self.jobs_file.exists() else {}
        self.fetching = set()

    def session(self):
        return json_http(DANCE_URL + '/api/dance/session')

    def history(self):
        return json_http(DANCE_URL + '/api/history')

    def take(self, take_id):
        if not TAKE.fullmatch(take_id):
            raise Failure('invalid_id', '节目编号无效')
        take = json_http(DANCE_URL + '/api/dance/status/' + take_id)
        if take.get('status') != 'ready':
            raise Failure('not_ready', '节目尚不可回放')
        for name in ('audio.m4a', 'replay.js'):
            local_file(DANCE / 'assets/runs', f'{take_id}/{name}')
        return take

    def snapshot(self, take_id):
        try:
            if TAKE.fullmatch(take_id):
                return json.loads(local_file(DANCE / 'assets/runs', f'{take_id}/snapshot.json').read_text('utf-8'))
        except (ValueError, OSError, Failure):
            pass
        return {}

    def source_hashes(self, ids):
        root = DANCE / 'assets/music'
        out = {}
        if not ids:
            return out
        for file in root.rglob('*'):
            tid = hashlib.sha256(file.relative_to(root).as_posix().encode()).hexdigest()[:12]
            if tid in ids and file.resolve().is_relative_to(root.resolve()) and file.is_file():
                try:
                    with file.open('rb') as stream:
                        out[tid] = hashlib.file_digest(stream, 'sha256').hexdigest()
                except OSError:
                    pass
                if len(out) == len(ids):
                    break
        return out

    def list_dances(self):
        takes, seen = [], set()
        for row in self.history():
            take_id, title = row.get('id'), row.get('title')
            if (row.get('status') != 'ready' or not isinstance(take_id, str) or not TAKE.fullmatch(take_id)
                    or not isinstance(title, str) or not title.strip() or normalized(title) in seen):
                continue
            try:
                for name in ('audio.m4a', 'replay.js'):
                    local_file(DANCE / 'assets/runs', f'{take_id}/{name}')
            except Failure:
                continue
            seen.add(normalized(title))
            takes.append(dict(take_id=take_id, title=title, duration=row.get('playbackDuration') or row.get('duration')))
            if len(takes) == 12:
                break
        return dict(status='ok' if takes else 'not_found', takes=takes)

    def search_dances(self, query):
        q = normalized(query)
        if not q:
            raise Failure('invalid_input', '请输入歌名')
        tracks = [x for x in self.session()['tracks'] if x['id'] == query or q in normalized(x['title'])]
        hashes = self.source_hashes({x['id'] for x in tracks})
        takes = []
        for x in self.history():
            if x['status'] != 'ready':
                continue
            snap = self.snapshot(x['id'])
            track_id = snap.get('trackId')
            associated = bool(hashes.get(track_id) and hashes[track_id] == snap.get('sourceHash'))
            if x['id'] == query or q in normalized(x['title']) or associated:
                try:
                    for name in ('audio.m4a', 'replay.js'):
                        local_file(DANCE / 'assets/runs', f"{x['id']}/{name}")
                except Failure:
                    continue
                takes.append(dict(take_id=x['id'], title=x['title'], track_id=track_id if associated else None,
                                  duration=x.get('playbackDuration') or x.get('duration')))
        return {'status': 'ok' if takes or tracks else 'not_found', 'takes': takes[:20], 'tracks': tracks[:20]}

    def _music_source(self, query, source, artist):
        params = {'q': query, 'type': 'song', 'sources': source}
        if artist:
            params['exact_artist'] = artist
        try:
            content, mime = http(MUSIC_URL + '/music/search?' + urllib.parse.urlencode(params), timeout=MUSIC_SEARCH_HARD_SECONDS)
            if mime != 'text/html':
                raise Failure('parse_error', '音乐助手未返回搜索页面')
            text = content.decode('utf-8', 'replace')
            parser = SongCards()
            parser.feed(text)
            rows = [r for r in parser.rows if r.get('source') == source and r.get('id') and r.get('name')]
            if rows:
                return 'partial' if parser.error else 'ok', rows
            if parser.error:
                return 'upstream_error', []
            if parser.empty and not parser.rows and '未找到符合条件的资源' in text:
                return 'not_found', []
            return 'parse_error', []
        except Failure as exc:
            return exc.code, []
        except HTTPReadError:
            return 'upstream_error', []

    @staticmethod
    def _lyrics(row):
        def response(query):
            data, mime = http(MUSIC_URL + '/music/lyric?' + query, timeout=6, limit=MAX_LYRICS_BYTES)
            if mime not in ('text/plain', 'application/octet-stream'):
                raise Failure('lyric_response', '歌词接口未返回文本')
            return data
        try:
            return probe(row, response)
        except (Failure, HTTPReadError):
            return UNKNOWN

    def search_music(self, query, artist=None, version=None):
        if not normalized(query) or any(re.search(r'://|www\.', v, re.I) for v in (query, artist or '', version or '')):
            raise Failure('invalid_input', '请输入歌名或歌手，不接受链接')
        configured = os.getenv('LIVE_MUSIC_SOURCES', ','.join(MUSIC_SOURCES))
        sources = list(dict.fromkeys(v for v in re.split(r'[,;\s]+', configured.strip()) if v in MUSIC_SOURCES))
        if not sources:
            raise Failure('not_configured', '未配置可用音乐来源')
        start = time.monotonic()
        soft = start + MUSIC_SEARCH_SOFT_SECONDS
        hard = start + MUSIC_SEARCH_HARD_SECONDS
        responses, lyrics, ranked = {}, {}, {}
        # The caller's deadlines also cover lyrics. Waiting for the executor at
        # exit would hand the response time back to a stalled HTTP request.
        pool = ThreadPoolExecutor(max_workers=len(sources) + 8, thread_name_prefix='music-search')
        try:
            searches = {source: pool.submit(self._music_source, query, source, artist) for source in sources}
            while True:
                ready = {source: job.result() for source, job in searches.items()
                         if source not in responses and job.done()}
                if ready:
                    responses.update(ready)
                    entries = [(*music_order(row, query, artist, version), row)
                               for source in sources for row in responses.get(source, (None, []))[1][:60]]
                    entries.sort(key=lambda item: (item[0], item[2]['source'] == PREFERRED_MUSIC_SOURCE), reverse=True)
                    ranked = {}
                    for rank, marks, row in entries:
                        key = hashlib.sha256((row['source'] + ':' + row['id']).encode()).hexdigest()[:16]
                        ranked.setdefault(key, (rank, marks, row))
                        if len(ranked) >= MUSIC_RESULT_LIMIT:
                            break
                    for key in lyrics.keys() - ranked.keys():
                        lyrics.pop(key).cancel()
                    if time.monotonic() < soft:
                        for key, (_, _, row) in ranked.items():
                            if key not in lyrics:
                                lyrics[key] = pool.submit(self._lyrics, row)
                now = time.monotonic()
                deadline = soft if now < soft else hard
                if now >= hard or (ranked and now >= soft):
                    break
                pending = [job for source, job in searches.items() if source not in responses]
                pending.extend(job for job in lyrics.values() if not job.done())
                if not pending:
                    break
                wait(pending, timeout=max(0, deadline - time.monotonic()), return_when=FIRST_COMPLETED)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        states = {source: responses.get(source, ('timeout', []))[0] for source in sources}
        results = []
        with self.lock:
            for key, (rank, marks, row) in ranked.items():
                self.candidates[key] = row
                if len(self.candidates) > 1000:
                    del self.candidates[next(iter(self.candidates))]
                job = lyrics.get(key)
                lyric = job.result() if job is not None and job.done() and not job.cancelled() else UNKNOWN
                candidate = dict(candidate_id=key, title=row['name'], artist=row.get('artist'),
                                 album=row.get('album'), duration=row.get('duration'), source=row['source'],
                                 title_match=rank[0], artist_match=rank[1] if artist else None,
                                 version_match=rank[2] if version or music_versions(query) else None,
                                 duration_checkable=rank[3], version_flags=marks, **lyric.public())
                results.append((rank, candidate))
        if results:
            # For equally suitable versions, put confirmed lyrics first, then the preferred provider.
            results.sort(key=lambda item: (
                item[0], item[1]['lyric_status'] == 'available', item[1]['source'] == PREFERRED_MUSIC_SOURCE), reverse=True)
            return dict(status='ok', candidates=[candidate for _, candidate in results], sources=states,
                        version_note='未标注特殊版本不代表已证实为原版')
        if set(states.values()) == {'not_found'}:
            return dict(status='not_found', candidates=[], sources=states, message='找不到该音乐')
        errors = set(states.values()) - {'not_found'}
        status = next(iter(errors)) if len(errors) == 1 else 'search_unavailable'
        message = '音乐搜索超时，暂未找到可用结果' if status == 'timeout' else '音乐搜索服务异常，暂时无法确认结果'
        return dict(status=status, candidates=[], sources=states, message=message)

    def fetch_music(self, candidate_id, permit, *, review_song=None):
        with self.lock:
            row = self.candidates.get(candidate_id)
            if not row:
                raise Failure('unknown_candidate', '候选已失效，请先搜索音乐')
            if candidate_id in self.fetching:
                raise Failure('in_flight', '同一歌曲正在获取')
            self.fetching.add(candidate_id)
        try:
            result = self._fetch(candidate_id, row, permit, review_song=review_song)
            return dict(result, recording=dict(title=row['name'], artist=row.get('artist'),
                                               version_flags=music_versions(row['name'], row.get('album'), row.get('artist')),
                                               original_verified=False))
        finally:
            with self.lock:
                self.fetching.discard(candidate_id)

    def _fetch(self, key, row, permit, *, review_song=None):
        def review(lyric):
            if review_song is not None:
                review_song(dict(title=row['name'], artist=row.get('artist'), album=row.get('album'),
                                 source=row.get('source'), version=' / '.join(music_versions(row['name'], row.get('album'), row.get('artist')))),
                            lyric, expected)
        try:
            expected = float(row.get('duration') or 0)
        except ValueError:
            expected = 0
        if not 30 <= expected <= 3600:
            raise Failure('duration_unknown', '候选未提供可校验的完整时长；未导入曲库')
        title = ' - '.join(x for x in (row.get('artist'), row['name']) if x)
        title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title)[:110].strip(' .') or 'Track'
        if re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])', title.split('.')[0], re.I):
            title = '_' + title
        root = (DANCE / 'assets/music').resolve()
        if not root.is_dir():
            raise Failure('offline', '18790 的本机曲库不存在')
        target_dir = root / 'live-director' / key
        if target_dir.parent != root / 'live-director' or target_dir.resolve() != target_dir:
            raise Failure('invalid_path', '曲库路径越界')

        def target_for(ext):
            path = target_dir / (title + ext)
            if path.resolve() != path:
                raise Failure('invalid_path', '曲库路径越界')
            return path

        def track_id(path):
            return hashlib.sha256(path.relative_to(root).as_posix().encode()).hexdigest()[:12]

        # Keep old .m4a imports addressable as well as new source formats.
        possible = [target_for(ext) for ext in ('.m4a', *sorted(LIBRARY_AUDIO - {'.m4a'}))]
        existing = [p for p in possible if p.is_file()]
        sidecar = target_for('.lrc')
        with permit():
            pass
        if existing:
            indexed = {t['id'] for t in self.session()['tracks']}
            track = next((track_id(p) for p in existing if track_id(p) in indexed), None)
            if track is None:
                raise Failure('import_conflict', '目标音频已存在，但未被调度台识别；未覆盖原有文件')
            with permit():
                try:
                    with sidecar.open('rb') as f:
                        current = inspect_lrc(f.read(MAX_LYRICS_BYTES+1), expected)
                except FileNotFoundError:
                    current = UNKNOWN
            if current.status == 'available':
                review(current)
                return dict(status='existing', track_id=track, title=title, **current.public())
            lyric = self._lyrics(row)
            if lyric.status != 'available':
                return dict(status='lyrics_required', title=title, **lyric.public(),
                            message=lyric.detail+'；原曲已在曲库，但尚未配齐歌词')
            review(lyric)
            with permit():
                with tempfile.TemporaryDirectory(dir=sidecar.parent) as folder:
                    staged_lrc = Path(folder) / 'verified.lrc'
                    staged_lrc.write_bytes(lyric.lrc().encode())
                    os.replace(staged_lrc, sidecar)
            return dict(status='existing', track_id=track, title=title, **lyric.public())
        lyric = self._lyrics(row)
        if lyric.status != 'available':
            return dict(status='lyrics_required', title=title, **lyric.public(),
                        message=lyric.detail+'；没有导入音频，请先确认如何处理')
        review(lyric)
        with permit():
            pass
        common = {k: row[k] for k in ('id', 'source', 'extra') if row.get(k)}
        audio_params = {**common, 'quality': MUSIC_FETCH_QUALITY}
        inspection_url = MUSIC_URL + '/music/inspect?' + urllib.parse.urlencode({**audio_params, 'duration': row['duration']})
        for attempt in range(2):
            inspected = json_http(inspection_url, timeout=12)
            if not isinstance(inspected, dict) or type(inspected.get('valid')) is not bool:
                raise Failure('parse_error', '音乐助手未返回有效的音源检查结果')
            retryable = inspected.get('retryable') is True or inspected.get('status') == 'retryable'
            if inspected['valid']:
                break
            if not retryable:
                raise Failure('audio_unavailable', '该来源没有可用的音源')
            delay = inspected.get('retry_after_ms')
            if attempt or (type(delay) in (int, float) and delay > 2000):
                raise Failure('audio_source_retryable', '音源平台暂时无法确认，稍后再试')
            time.sleep(max(.15, delay / 1000) if type(delay) in (int, float) and delay >= 0 else .3)
            with permit():
                pass
        if inspected.get('preview_only') is not False:
            raise Failure('preview_only', '音源是试听或无法确认完整性，未导入曲库')
        with permit():
            pass
        params = {**audio_params, 'stream': '1', **{k: row[k] for k in ('name', 'artist', 'album') if row.get(k)}}
        content, mime = http(MUSIC_URL + '/music/download?' + urllib.parse.urlencode(params), timeout=60, limit=100_000_000)
        if not (mime.startswith('audio/') or mime == 'application/octet-stream') or not content:
            raise Failure('invalid_audio', '下载未返回音频文件')
        with tempfile.TemporaryDirectory(dir=root) as folder:
            source = Path(folder) / 'download.bin'
            source.write_bytes(content)
            try:
                ext, actual = inspect_audio(source, ffmpeg(DANCE/'assets'), timeout=95)
            except (OSError, RuntimeError, subprocess.TimeoutExpired):
                raise Failure('decode_error', '无法校验下载音频') from None
            except AudioDecodeError:
                raise Failure('duration_mismatch', '下载音频不完整，未导入曲库') from None
            if actual < 30 or abs(actual - expected) > max(3, expected * .03):
                raise Failure('duration_mismatch', '下载时长与候选不符，未导入曲库')
            if ext not in LIBRARY_AUDIO:
                raise Failure('unsupported_audio', '下载的音频格式未受曲库支持；未导入音频')
            target = target_for(ext)
            track = track_id(target)
            if lyric.lines[-1][0] > (actual+1)*1000:
                raise Failure('lyrics_mismatch', '歌词时间与实际音频时长不符；未导入曲库')
            staged_lrc = Path(folder) / 'verified.lrc.part'
            staged_lrc.write_bytes(lyric.lrc().encode())
            with permit():
                target.parent.mkdir(parents=True, exist_ok=True)
                if any(path.exists() for path in possible):
                    raise Failure('import_conflict', '目标音频已存在，请重新获取以检查现有歌词')
                if sidecar.exists():
                    raise Failure('import_conflict', '目标歌词已存在，未覆盖原有文件')
                os.replace(staged_lrc, sidecar)
                try:
                    os.replace(source, target)
                except OSError:
                    sidecar.unlink(missing_ok=True)
                    raise
        if not any(t['id'] == track for t in self.session()['tracks']):
            raise Failure('import_unverified', '音频已保存，但 18790 未确认曲目；未触发编舞')
        return dict(status='ok', track_id=track, title=title, duration=round(actual, 2), **lyric.public())

    def generate(self, track_id, permit, *, review_track=None):
        if not TRACK.fullmatch(track_id):
            raise Failure('invalid_id', '曲目编号无效')
        with self.lock:
            old = self.jobs.get(track_id)
            if old and old.get('status') == 'submitting':
                return dict(status='in_flight', job_id=None)
            history = self.history()
            for row in history:
                if row['status'] not in TERMINAL and self.snapshot(row['id']).get('trackId') == track_id:
                    return dict(status='in_flight', job_id=row['id'])
            if old and old.get('status') == 'unconfirmed':
                for row in history:
                    if self.snapshot(row['id']).get('trackId') == track_id and row.get('created', '') >= old['started']:
                        self.jobs[track_id] = dict(status='submitted', job_id=row['id'])
                        atomic_json(self.jobs_file, self.jobs)
                        return dict(status=row['status'], job_id=row['id'])
                raise Failure('unconfirmed', '上次提交结果不明，已锁定重试；先核对 18790 记录')
            if old and old.get('job_id'):
                r = json_http(DANCE_URL + '/api/dance/status/' + old['job_id'])
                if r['status'] not in TERMINAL:
                    return dict(status='in_flight', job_id=r['id'])
                if r['status'] in ('unknown', 'paused'):
                    raise Failure('unconfirmed', '上次编舞需要人工核对，未重复提交')
            sess = self.session()
            track = next((t for t in sess['tracks'] if t['id'] == track_id), None)
            if track is None:
                raise Failure('unknown_track', '曲目不在 18790 曲库')
            if review_track is not None:
                review_track(track_id, track)
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc).isoformat(timespec='milliseconds')
            origin = {'Origin': DANCE_URL, 'X-Studio-Key': sess['token']}
            with permit():
                self.jobs[track_id] = dict(status='unconfirmed', started=now)
                atomic_json(self.jobs_file, self.jobs)
                self.jobs[track_id]['status'] = 'submitting'
        try:
            # Do not retry an ambiguous POST. The durable journal is already written.
            response = json_http(DANCE_URL + '/api/dance/compose', body={'track_id': track_id}, headers=origin, timeout=12)
            jid = response.get('id') if isinstance(response, dict) else None
            if not isinstance(jid, str) or not TAKE.fullmatch(jid):
                raise Failure('unconfirmed', '18790 未返回有效任务编号')
        except Failure as exc:
            with self.lock:
                if exc.code in ('http_400', 'http_403', 'http_422'):
                    self.jobs.pop(track_id, None)
                else:
                    self.jobs[track_id]['status'] = 'unconfirmed'
                atomic_json(self.jobs_file, self.jobs)
            raise
        with self.lock:
            self.jobs[track_id] = dict(status='submitted', job_id=jid)
            atomic_json(self.jobs_file, self.jobs)
        return dict(status='submitted', job_id=jid)

    def _job_status(self, job_id):
        if not isinstance(job_id, str) or not TAKE.fullmatch(job_id):
            return dict(job_id=job_id, status='unconfirmed', status_check='invalid_id')
        try:
            row = json_http(DANCE_URL + '/api/dance/status/' + job_id, timeout=3)
            if not isinstance(row, dict) or row.get('id') != job_id or not isinstance(row.get('status'), str):
                raise Failure('parse_error', '18790 状态响应不符')
            state = dance_status(row)
            item = dict(job_id=job_id, status=state, upstream_status=row['status'], title=str(row.get('title') or '')[:180])
            if state == 'ready':
                try:
                    for name in ('audio.m4a', 'replay.js'):
                        local_file(DANCE / 'assets/runs', f'{job_id}/{name}')
                except Failure:
                    item['status'] = 'not_playable'
            if state == 'failed':
                if row.get('failureCode') == 'model_retries_exhausted' and isinstance(row.get('publicMessage'), str):
                    item['message'] = row['publicMessage'][:120]
                if isinstance(row.get('error'), str):
                    item['error'] = row['error'][:240]
            return item
        except Failure as exc:
            return dict(job_id=job_id, status='unconfirmed', status_check=exc.code)

    def recent_job_context(self):
        with self.lock:
            jobs = list(self.jobs.items())[-4:][::-1]
        def query(entry):
            track, job = entry
            jid = job.get('job_id')
            return dict(track_id=track, **(self._job_status(jid) if jid else dict(job_id=None, status='unconfirmed')))
        if not jobs:
            return []
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return list(pool.map(query, jobs))

    def check_dance(self, query):
        if TAKE.fullmatch(query):
            item = self._job_status(query)
            return dict(status='not_found' if item.get('status_check') == 'http_404'
                        else 'unconfirmed' if item['status'] == 'unconfirmed' else 'ok', jobs=[item])
        q = normalized(query)
        if not q:
            raise Failure('invalid_input', '请输入歌名、任务编号或曲目编号')
        rows = json_http(DANCE_URL + '/api/history', timeout=4)
        if not isinstance(rows, list):
            raise Failure('parse_error', '18790 历史格式异常')
        by_track = bool(TRACK.fullmatch(query))
        with self.lock:
            local = self.jobs.get(query, {}) if by_track else {}
        ids = [local['job_id']] if local.get('job_id') else []
        for row in rows:
            if not isinstance(row, dict):
                continue
            jid, title = row.get('id'), row.get('title')
            if not isinstance(jid, str) or not TAKE.fullmatch(jid) or jid in ids:
                continue
            match = self.snapshot(jid).get('trackId') == query if by_track else isinstance(title, str) and q in normalized(title)
            if match:
                ids.append(jid)
                if len(ids) >= 4:
                    break
        if not ids:
            return dict(status='unconfirmed' if local else 'not_found', jobs=[])
        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            items = list(pool.map(self._job_status, ids))
        return dict(status='ok' if any(x['status'] != 'unconfirmed' for x in items) else 'unconfirmed', jobs=items)

    def job_states(self):
        # Keep the existing operator endpoint's upstream status contract.
        with self.lock:
            jobs = list(self.jobs.items())[-20:]
        out = []
        for track, job in reversed(jobs):
            item = dict(track_id=track, **job)
            if job.get('job_id'):
                updated = self._job_status(job['job_id'])
                if updated.get('status_check'):
                    item.update(status='unconfirmed', status_check=updated['status_check'])
                else:
                    item.update(status=updated['upstream_status'], title=updated['title'])
                    if updated.get('message'):
                        item['message'] = updated['message']
            out.append(item)
        return out


_voice = None
_voice_lock = threading.Lock()


TTS_CONFIG = PRIVATE / 'tts.env'


def tts_provider():
    override = os.getenv('LIVE_TTS_PROVIDER')
    if override is None:
        try:
            override = load_env(TTS_CONFIG).get('LIVE_TTS_PROVIDER', 'feiyu')
        except (OSError, UnicodeError):
            return 'piper'
    # Existing installations with 'mimo' migrate offline without using any key.
    return 'piper' if override.strip().lower() == 'piper' else 'feiyu'


def tts_time_left(deadline):
    return float('inf') if deadline is None else deadline - time.time()


def synth_feiyu(text, path, endpoint, deadline):
    url, token = endpoint
    # Leave a small margin for WAV validation and playback admission.
    budget = min(6., tts_time_left(deadline) - .35)
    if budget < .2:
        raise Failure('speech_expired', '口播即将过期')
    wav, kind = http(url, body={'text': text, 'budget_seconds': budget},
                     headers={'Authorization': 'Bearer ' + token}, timeout=budget + .1,
                     limit=6_000_000, local=True)
    try:
        if kind != 'audio/wav':
            raise ValueError('WAV required')
        with wave.open(io.BytesIO(wav), 'rb') as audio:
            frames = audio.getnframes()
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 24000):
                raise ValueError('unexpected WAV format')
            if frames < 2400 or len(audio.readframes(frames)) != 2 * frames:
                raise ValueError('empty or truncated WAV')
    except (ValueError, EOFError, wave.Error):
        raise Failure('invalid_audio', '肥鱼未返回有效 WAV') from None
    if tts_time_left(deadline) <= 0:
        raise Failure('speech_expired', '口播已过期')
    path.write_bytes(wav)


def synth(text, path, *, on_fallback=None, feiyu=None, deadline=None):
    if tts_time_left(deadline) <= 0:
        raise Failure('speech_expired', '口播已过期')
    if tts_provider() == 'feiyu':
        endpoint = feiyu.endpoint() if feiyu else None
        reason = 'feiyu_not_ready'
        if endpoint:
            try:
                synth_feiyu(text, path, endpoint, deadline)
                return 'feiyu'
            except Failure as err:
                reason = err.code
        if tts_time_left(deadline) < .2:
            raise Failure('speech_expired', '口播已过期')
        if on_fallback:
            on_fallback(reason)
    synth_piper(text, path)
    return 'piper'


def synth_piper(text, path):
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    from piper_tts import PiperVoice
    folder = VOICES
    model = folder / 'zh_CN-chaowen-medium.onnx'
    if not model.is_file() or not (folder/'g2pW/g2pw.onnx').is_file():
        raise Failure('tts_not_installed', '缺少 Piper 中文语音模型；见 README')
    global _voice
    with _voice_lock:
        if _voice is None:
            _voice = PiperVoice.load(model, download_dir=folder)
        with wave.open(str(path), 'wb') as out:
            _voice.synthesize_wav(text, out)
        if path.stat().st_size <= 44:
            raise Failure('tts_empty', '语音模型未生成音频')