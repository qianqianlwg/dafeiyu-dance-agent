"""Selected music routes on the dance port. The music process is loopback-only."""
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile
from html.parser import HTMLParser
import os
from http.client import HTTPException as HTTPReadError
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request as UpstreamRequest, build_opener

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from .audio_source import AudioDecodeError, inspect_audio
from .music_lyrics import MAX_LYRICS_BYTES, UNKNOWN, label_rows, probe, track_fields
from .storage import ffmpeg


# Not an arbitrary forwarding proxy: no auth, player commands, path/file or admin routes.
LIMITS = {'search': 3_000_000, 'inspect': 160_000, 'download': 100_000_000,
          'lyric': 1_000_000, 'api/ai/index': 1_000_000}
MIME = {'search': {'text/html'}, 'inspect': {'application/json'},
        'lyric': {'application/json','text/plain','application/octet-stream'},
        'api/ai/index': {'application/json'}}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def upstream(route, pairs):
    port = int(os.environ.get('MUSIC_INTERNAL_PORT', '18771'))
    if not 1 <= port <= 65535:
        raise HTTPException(503, '音乐服务端口配置无效')
    url = f'http://127.0.0.1:{port}/music/{route}?{urlencode(pairs)}'
    try:
        reply = build_opener(ProxyHandler({}), NoRedirect()).open(
            UpstreamRequest(url), timeout={'download': 55, 'lyric': 6}.get(route, 13))
    except HTTPError as exc:
        code = exc.code
        exc.close()
        raise HTTPException(code if code in {400,404,429} else 502, '音乐助手未能完成请求') from None
    except (OSError, URLError):
        raise HTTPException(503, '音乐助手未响应，请检查直播套件启动日志') from None
    kind = reply.headers.get_content_type()
    if (route == 'download' and not (kind.startswith('audio/') or kind == 'application/octet-stream')) or (
            route != 'download' and kind not in MIME[route]):
        reply.close()
        raise HTTPException(502, '音乐助手返回的内容格式不符')
    return reply, kind


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.error = False
        self.empty = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get('class') or '').split()
        if tag in ('div','p','section') and ({'alert-error','search-error','alert-danger','error-message','error-msg'} & set(classes)):
            self.error = True
        if tag == 'li' and 'song-card' in classes and len(self.rows) < 60:
            row = {k: (a.get('data-'+k) or '')[:4096] for k in
                   ('id','source','name','artist','album','duration','extra')}
            if all(row[k] for k in ('id','source','name')):
                self.rows.append(row)


def limited_body(reply, cap):
    with reply:
        try:
            body = reply.read(cap+1)
        except (OSError, HTTPReadError):
            raise HTTPException(502,'读取音乐助手响应失败') from None
    if len(body) > cap:
        raise HTTPException(502,'音乐助手响应超出大小限制')
    return body


def lyrics_for(row):
    def read(query):
        reply, kind = upstream('lyric', parse_qsl(query))
        if kind not in ('text/plain', 'application/octet-stream'):
            reply.close()
            raise HTTPException(502, '歌词接口未返回文本')
        return limited_body(reply, MAX_LYRICS_BYTES)
    try:
        return probe(row, read)
    except HTTPException:
        return UNKNOWN


def read_audio(pairs):
    reply, _ = upstream('download', pairs)
    size = reply.headers.get('Content-Length', '')
    cap = LIMITS['download']
    if size.isdecimal() and int(size) > cap:
        reply.close()
        raise HTTPException(502, '音频超出大小限制')
    if reply.headers.get('Content-Range') or getattr(reply, 'status', 200) != 200:
        reply.close()
        raise HTTPException(502, '音乐助手未返回完整音频')
    body = limited_body(reply, cap)
    if not body or (size.isdecimal() and len(body) != int(size)):
        raise HTTPException(502, '音乐助手返回了不完整的音频')
    return body


def verify_audio(audio, expected):
    # Keep the source bytes in the ZIP; decode once to check full duration and identify its container.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'source.bin'
        path.write_bytes(audio)
        try:
            ext, seconds = inspect_audio(path, ffmpeg(), timeout=65)
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            raise HTTPException(502, '无法校验下载的原曲') from None
        except AudioDecodeError:
            raise HTTPException(502, '下载音频不完整或时长与所选版本不符') from None
    if abs(seconds - expected) > max(2, expected * .03):
        raise HTTPException(502, '下载音频不完整或时长与所选版本不符')
    if not ext:
        raise HTTPException(502, '音乐助手返回了不支持的音频格式')
    return ext[1:], seconds


def package(row):
    if not row.get('source') or not row.get('id'):
        raise HTTPException(400, '请先选择一首歌')
    lyric = lyrics_for(row)
    if lyric.status != 'available':
        return JSONResponse(dict(status='lyrics_required', **lyric.public(),
                                 detail=lyric.detail+'；已停止，未下载音频'), status_code=422)
    try:
        expected = float(row.get('duration', '0'))
    except ValueError:
        expected = 0
    if not 0 < expected <= 3600:
        raise HTTPException(422, '来源未提供可校验的完整时长；未下载音频')
    identity = [(k, row[k]) for k in ('source', 'id', 'extra', 'duration') if k in row]
    reply, _ = upstream('inspect', identity)
    try:
        inspected = json.loads(limited_body(reply, LIMITS['inspect']))
    except (ValueError, UnicodeError):
        raise HTTPException(502, '音乐助手未返回可用的音源检查结果') from None
    if not isinstance(inspected, dict) or inspected.get('valid') is not True or inspected.get('preview_only') is not False:
        raise HTTPException(422, '来源未确认完整音源；未下载音频')
    audio = read_audio([*row.items(), ('stream', '1')])
    ext, actual = verify_audio(audio, expected)
    if lyric.lines[-1][0] > (actual+1)*1000:
        raise HTTPException(422, '歌词时间与实际音频时长不符；未交付音频')
    title = ' - '.join(row[k] for k in ('artist', 'name') if row.get(k))
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title)[:110].strip(' .') or 'Track'
    if re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])', title.split('.')[0], re.I):
        title = '_' + title
    buf = io.BytesIO()
    with ZipFile(buf, 'w', compression=ZIP_STORED) as archive:
        archive.writestr(f'{title}.{ext}', audio)
        archive.writestr(f'{title}.lrc', lyric.lrc())
    return Response(buf.getvalue(), media_type='application/zip', headers={
        'X-Content-Type-Options':'nosniff', 'Cache-Control':'no-store',
        'Content-Disposition':f"attachment; filename=music.zip; filename*=UTF-8''{quote(title + '.zip', safe='')}"})


def relay(route: str, request: Request):
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(403, '仅允许本机台内取歌')
    if len(request.scope['query_string']) > 24_000:
        raise HTTPException(414)
    if route in ('package', 'download'):
        return package(track_fields(request.query_params))
    structured = route == 'results'
    if structured:
        route = 'search'
    if route not in LIMITS:
        raise HTTPException(404)
    pairs = request.query_params.multi_items()
    if route in ('lyric', 'inspect'):
        pairs = list(track_fields(request.query_params).items())
        if route == 'lyric':
            pairs.append(('format', request.query_params.get('format', 'lrc')))
    reply, kind = upstream(route, pairs)
    body = limited_body(reply, LIMITS[route])
    if structured:
        html = body.decode('utf-8', 'replace')
        parser = Cards(); parser.feed(html)
        if not parser.rows and (parser.error or '未找到符合条件的资源' not in html):
            raise HTTPException(502, '音乐助手没有返回可解析的搜索结果')
        labels = label_rows(parser.rows, lyrics_for)
        return JSONResponse({'tracks':[dict(row, **label) for row, label in zip(parser.rows, labels)]},
                            headers={'Cache-Control':'no-store'})
    return Response(body, media_type=kind, headers={'X-Content-Type-Options':'nosniff',
                    'Content-Security-Policy':"sandbox; default-src 'none'", 'Cache-Control':'no-store'})
