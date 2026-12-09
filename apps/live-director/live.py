"""Loopback UI and allowlisted media, intentionally not a generic upstream proxy."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from dance_flow import list_runs, run_detail
from dance_overview import OVERVIEW
from director import Director, TOOL_INFO
from feiyu_session import FeiyuSession
from music_artwork import artwork
from music_lyrics import lyrics
from douyin import CHECK_FILE, SPIDER_LOG, read_check, read_room_status, tail, tail_start
from local_paths import DATA
from avatars import AVATARS, DECK_SCRIPTS, GAME_AVATARS, GAME_SUFFIXES, PACKED_AVATARS, REHEARSAL_TAKE, TRIAL_VRMS
from integrations import DANCE, FISH_VRM, ROOT, TAKE, Failure, atomic_json, local_file, tts_provider

UI = {'/': 'index.html', '/output': 'audience.html', '/ui.css': 'ui.css', '/console.js': 'console.js',
      '/llm-chat.js': 'llm-chat.js', '/llm-chat.css': 'llm-chat.css',
      '/dance-overview.js': 'dance-overview.js', '/dance-overview.css': 'dance-overview.css',
      '/activity.js': 'activity.js', '/activity.css': 'activity.css', '/rundown.css': 'rundown.css', '/output.js': 'output.js', '/fish.bundle.js': 'fish.bundle.js',
      '/audience': 'audience.html', '/live-stage.bundle.js': 'live-stage.bundle.js',
      '/mmd-spring-worker.bundle.js': 'mmd-spring-worker.bundle.js', '/audience.css': 'audience.css',
      '/audience.js': 'audience.js', '/reef-stage.webp': 'reef-stage.webp',
      '/reef-lagoon.webp': 'reef-lagoon.webp', '/reef-amber.webp': 'reef-amber.webp',
      '/reef-light-mint.webp': 'reef-light-mint.webp',
      '/reef-light-cloud.webp': 'reef-light-cloud.webp',
      '/reef-real-soda.webp': 'reef-real-soda.webp', '/reef-real-mint.webp': 'reef-real-mint.webp',
      '/avatars': 'avatars.html', '/avatars.css': 'avatars.css', '/avatars.js': 'avatars.js', '/cast.js': 'cast.js'}
UID = re.compile(r'[a-f0-9]{32}')


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, director):
        super().__init__(address, Handler)
        self.director = director
        self.token = secrets.token_urlsafe(32)
        self.origin = f'http://127.0.0.1:{self.server_port}'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def safe_host(self):
        return self.client_address[0] == '127.0.0.1' and self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def request_stage(self, action, data):
        d = self.server.director
        cid = data.get('client')
        if not isinstance(cid, str) or not UID.fullmatch(cid) or action not in ('heartbeat', 'finish', 'preloaded', 'detach', 'claim'):
            raise Failure('invalid_input', '输出请求无效')
        return d.output_event(cid, action, data)

    def control(self, data):
        d = self.server.director
        action, value = data.get('action'), data.get('value')
        with d.lock:
            if action == 'prepare_output_transfer':
                return d.prepare_output_transfer()
            if action == 'stop':
                d.stop()
            elif action == 'resume':
                d.hold = False
                d.log('system', '舞台已恢复')
            elif action == 'mute' and type(value) is bool:
                d.mute = value
            elif action == 'automation' and type(value) is bool:
                if d.automation != value:
                    d.automation = value
                    if not value:
                        d.pending.clear()
                        d.barrage.cancel_pending()
                        d.epoch += 1
                d.log('system', '自动调度已开启' if value else '自动调度已暂停')
            elif action == 'tool' and isinstance(data.get('name'), str) and data['name'] in d.flags and type(value) is bool:
                key = data['name']
                if d.flags[key] != value:
                    d.flags[key] = value
                    d.versions[key] += 1
                    if key == 'avatar' and not value:
                        d.swap = None
                    if key == 'barrage' and not value:
                        d.barrage.cancel_pending()
            elif action == 'reset':
                sid = d.reset_context()
                d.log('system', '导演上下文已重置', '节目队列不变')
                return {'status':'ok', 'session':sid}
            elif action == 'remove' and isinstance(value, str):
                for row in list(d.queue):
                    if row['id'] == value:
                        d.queue.remove(row)
                        d.discard(row)
                        break
            elif action == 'say' and isinstance(value, str) and 1 <= len(value.strip()) <= 180:
                if d.hold:
                    raise Failure('paused', '请先恢复舞台')
                if not d.enqueue_speech(value.strip(), d.epoch):
                    raise Failure('busy', '口播任务过多')
            else:
                raise Failure('invalid_input', '控制参数无效')
        return {'status': 'ok'}

    def show(self, data):
        d = self.server.director
        action, value = data.get('action'), data.get('value')
        if action == 'dance':
            with d.lock:
                epoch = d.epoch
            reply = d.manual_tool('queue_dance', {'take_id': value}, epoch, manual_plan=True)
            if reply.get('status') in ('queued','already_queued') and isinstance(data.get('request'), str):
                with d.lock:
                    for item in d.requests:
                        if item['id'] == data['request'] and any(t['take_id'] == value for t in item['takes']):
                            item['queued'] = value
            return reply
        if action in ('speech', 'hold'):
            if not isinstance(value,str) or not 1 <= len(value.strip()) <= (180 if action == 'speech' else 60):
                raise Failure('invalid_input','请填写节目内容')
            voice = uuid4().hex if action == 'speech' else None
            if voice:
                f = d.data/'speech'/f'{voice}.wav'
                try:
                    d.speech(value.strip(),f)
                except Exception:
                    f.unlink(missing_ok=True)
                    raise Failure('tts_failed','口播合成失败，未添加节目') from None
            try:
                with d.lock:
                    row = d.add_program(dict(kind=action, title=value.strip(), voice_id=voice, source='manual'))
            except Exception:
                if voice:
                    f.unlink(missing_ok=True)
                raise
            return {'status':'ok','id':row['id']}
        d.edit_show(action, value)
        return {'status':'ok'}

    def source(self, data):
        raw, room = data.get('path'),data.get('room')
        path = Path(raw) if isinstance(raw,str) and 0 < len(raw) < 1000 else None
        match = SPIDER_LOG.fullmatch(path.name) if path else None
        if not match or not path.is_absolute() or str(path).startswith('\\\\'):
            raise Failure('invalid_input','请填本机 Spider 生成的 live.短号.房间号.json 完整路径')
        if room != match[2]:
            raise Failure('invalid_input','结构化房间号须与文件名第二组数字相同')
        connect_source(self.server.director,str(path),room)
        return {'status':'ok'}

    def do_POST(self):
        if not self.safe_host() or self.headers.get('Origin') != self.server.origin or not hmac.compare_digest(
                self.headers.get('X-Live-Key', '').encode('utf-8'), self.server.token.encode()):
            self.js({'status': 'forbidden'}, 403)
            return
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 15_000:
                self.js({'status': 'invalid_size'}, 400)
                return
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError
            p = urlsplit(self.path).path
            d = self.server.director
            if p.startswith('/api/output/'):
                result = self.request_stage(p.rsplit('/', 1)[-1], data)
            elif p == '/api/control':
                result = self.control(data)
            elif p == '/api/show':
                result = self.show(data)
            elif p == '/api/audience-layout':
                result = d.save_audience_layout(data)
            elif p == '/api/source':
                result = self.source(data)
            elif p == '/api/douyin/check':
                with d.lock:
                    directory = d.data/'douyin'
                    now = time.time()
                    request = read_check(directory, now)
                    status = read_room_status(getattr(d, 'source_path', None), now, directory=directory)
                    # Join an in-flight check, but never reuse a completed result.
                    if not request or status.get('check_id') == request['id']:
                        request = {'id':uuid4().hex,'at':now}
                        atomic_json(directory/CHECK_FILE,request)
                result = {'status':'requested','check_id':request['id']}
            elif p == '/api/event':
                kind, nick, text = data.get('kind'), data.get('nick'), data.get('text', '')
                if kind not in ('entry', 'comment') or not isinstance(nick, str) or not 1 <= len(nick.strip()) <= 40 or (
                    not isinstance(text, str) or len(text) > 500 or (kind == 'comment' and not text.strip())):
                    raise Failure('invalid_input', '请填写有效昵称和弹幕')
                eid = data.get('id')
                if not isinstance(eid, str) or not UID.fullmatch(eid):
                    eid = uuid4().hex
                result = dict(status=d.ingest(dict(kind=kind, nick=nick.strip(), text=text.strip() if kind == 'comment' else '',
                                                   id=eid, room='local-test', at=time.time(), source='mock')))
            elif p == '/api/tool':
                name = data.get('name')
                if not isinstance(name, str) or name not in TOOL_INFO:
                    raise Failure('invalid_input', '未知工具')
                with d.lock:
                    epoch, versions = d.epoch, d.versions.copy()
                result = d.manual_tool(name, data.get('input'), epoch, versions=versions)
            else:
                self.js({'status': 'not_found'}, 404)
                return
            self.js(result)
        except Failure as e:
            self.js({'status': e.code, 'message': str(e)}, 400)
        except (ValueError, UnicodeError, TypeError):
            self.js({'status': 'invalid_input'}, 400)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
        except Exception as e:
            self.js({'status': 'server_error', 'message': type(e).__name__}, 500)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.safe_host():
            self.js({'status': 'forbidden'}, 403)
            return
        p = urlsplit(self.path).path
        d = self.server.director
        try:
            if p == '/favicon.ico':
                self.respond(204, 'image/x-icon', 0)
            elif p == '/api/session':
                self.js({'token': self.server.token,
                         # Keep this compatibility response under the listener's 4 KiB auth limit.
                         'avatars': {k: v for k, v in AVATARS.items() if v.get('live') and v['renderer'] != 'mmd'},
                         'rehearsal_take': REHEARSAL_TAKE})
            elif p == '/api/avatars':
                self.js({'avatars': AVATARS, 'rehearsal_take': REHEARSAL_TAKE})
            elif p == '/api/state':
                with d.lock:
                    state, source = d.state(), getattr(d, 'source_path', None)
                state['douyin_check_supported'] = True
                info = state['douyin'] = read_room_status(source, directory=d.data/'douyin')
                if info['status'] == 'offline' or (info['status'] == 'live' and not info['matches_source']):
                    state['live'] = {}  # not verification for the active Douyin broadcast
                self.js(state)
            elif p == '/api/stage':
                self.js(d.stage())
            elif p == '/api/jobs':
                self.js({'jobs': d.resources.job_states()})
            elif p.startswith(('/api/agent-sessions', '/api/agent-traces', '/api/dance-flow')):
                if not hmac.compare_digest(self.headers.get('X-Live-Key', '').encode('utf-8'), self.server.token.encode()):
                    self.js({'status': 'forbidden'}, 403)
                    return
                q = parse_qs(urlsplit(self.path).query)
                if p == '/api/agent-sessions' or p.startswith('/api/agent-sessions/'):
                    before = q.get('before', [''])[0]
                    if before and not re.fullmatch(r'[1-9]\d{0,17}', before):
                        raise Failure('invalid_input', '会话游标无效')
                    cursor = int(before) if before else None
                    if p == '/api/agent-sessions':
                        result = d.trace.sessions(cursor)
                    elif match := re.fullmatch(r'/api/agent-sessions/calls/([a-f0-9]{32})/([0-6])', p):
                        result = d.trace.call_snapshot(match[1], int(match[2]))
                    elif match := re.fullmatch(r'/api/agent-sessions/(legacy|[a-f0-9]{32})', p):
                        result = d.trace.transcript(None if match[1] == 'legacy' else match[1], cursor)
                    else:
                        result = None
                    self.js(result if result is not None else {'status':'not_found'}, 200 if result is not None else 404)
                elif p == '/api/agent-traces':
                    before = q.get('before', [''])[0]
                    if before and not re.fullmatch(r'[1-9]\d{0,17}', before):
                        raise Failure('invalid_input', '日志游标无效')
                    self.js(d.trace.list(int(before) if before else None))
                elif p.startswith('/api/agent-traces/'):
                    tid = p.removeprefix('/api/agent-traces/')
                    result = d.trace.detail(tid) if UID.fullmatch(tid) else None
                    self.js(result if result else {'status':'not_found'}, 200 if result else 404)
                elif p == '/api/dance-flow':
                    offset = q.get('offset', ['0'])[0]
                    if not re.fullmatch(r'[0-9]{1,6}', offset):
                        raise Failure('invalid_input', '调度页码无效')
                    self.js(list_runs(int(offset)))
                elif p == '/api/dance-flow/overview':
                    self.js(OVERVIEW.get())
                elif p.startswith('/api/dance-flow/'):
                    self.js(run_detail(p.removeprefix('/api/dance-flow/')))
                else:
                    self.js({'status':'not_found'}, 404)
            elif p == '/dance-reference-billing.js':
                self.file(local_file(DANCE/'web'/'dance', 'request-billing.js'))
            elif re.fullmatch(r'/live-stage-[A-Z0-9]{8}\.js', p):
                self.file(local_file(ROOT/'web', p[1:]), cached=True)
            elif p in UI:
                self.file(local_file(ROOT/'web', UI[p]))
            elif p == '/avatars/bluefish-vrm.vrm':
                if not FISH_VRM.is_file():
                    raise Failure('not_found', '本机原版 VRM 不存在')
                self.file(FISH_VRM, cached=True)
            elif p.startswith('/avatars/') and p[9:] in TRIAL_VRMS:
                self.file(local_file(DANCE/'assets/characters/local-vrm', TRIAL_VRMS[p[9:]]))
            elif p.startswith('/cast-render/') and p[13:] in DECK_SCRIPTS:
                self.file(local_file(DANCE/'web/dance', p[13:]), cached=True)
            elif p == '/cast-render/avatar.js':
                self.file(local_file(DANCE/'assets/characters', 'avatar.js'), cached=True)
            elif p.startswith('/avatars/') and p[9:] in PACKED_AVATARS:
                self.file(local_file(DANCE/'assets/characters/avatars', p[9:]), cached=True)
            elif p.startswith('/dance/game-models/'):
                try:
                    role, *parts = unquote(p[19:], errors='strict').split('/')
                except UnicodeError:
                    raise Failure('not_found', '无效的角色资源') from None
                if (role not in GAME_AVATARS or not parts or any(x in ('', '.', '..') or ':' in x or '\\' in x or '\x00' in x for x in parts)
                    or Path(parts[-1]).suffix.lower() not in GAME_SUFFIXES):
                    raise Failure('not_found', '无效的角色资源')
                self.file(local_file(DANCE/'assets/characters/games'/role, '/'.join(parts)), cached=True)
            elif (match := re.fullmatch(r'/media/dance/([^/]+)/(replay\.js|audio\.m4a)', p)) and TAKE.fullmatch(match[1]):
                self.file(local_file(DANCE/'assets/runs', f'{match[1]}/{match[2]}'), cached=True)
            elif (match := re.fullmatch(r'/media/dance/([^/]+)/lyrics', p)) and TAKE.fullmatch(match[1]):
                self.js(lyrics(match[1]))
            elif (match := re.fullmatch(r'/media/dance/([^/]+)/cover', p)) and TAKE.fullmatch(match[1]):
                picture = artwork(match[1])
                if not picture:
                    self.respond(204, 'image/jpeg', 0)
                else:
                    body, mime = picture
                    self.respond(200, mime, len(body), cached=True)
                    if self.command != 'HEAD':
                        self.wfile.write(body)
            elif (match := re.fullmatch(r'/media/voice/([a-f0-9]{32})\.wav', p)):
                self.file(local_file(d.data/'speech', match[1] + '.wav'))
            else:
                self.js({'status': 'not_found'}, 404)
        except Failure as e:
            if p.startswith(('/api/agent-sessions', '/api/agent-traces', '/api/dance-flow')):
                self.js({'status':e.code,'message':str(e)}, 400 if e.code == 'invalid_input' else 404 if e.code == 'http_404' else 502)
            else:
                self.js({'status': e.code}, 404)
        except (BrokenPipeError, OSError):
            pass

    def respond(self, status, mime, length, *, cached=False, headers=None):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(length))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Cache-Control', 'private,max-age=3600' if cached else 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; connect-src 'self' blob:; style-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'self'; object-src 'none'; base-uri 'none'")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def js(self, obj, status=200):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.respond(status, 'application/json; charset=utf-8', len(raw))
        if self.command != 'HEAD':
            try:
                self.wfile.write(raw)
            except OSError:
                pass

    def file(self, path, cached=False):
        with path.open('rb') as f:
            size = os.fstat(f.fileno()).st_size
            first, last, code = 0, size - 1, 200
            h = {'Accept-Ranges': 'bytes'}
            if self.headers.get('Range') and path.suffix in ('.m4a', '.wav'):
                m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers['Range'])
                if m and (m[1] or m[2]):
                    first = int(m[1]) if m[1] else max(0, size - int(m[2]))
                    last = min(last, int(m[2])) if m[1] and m[2] else last
                    if not 0 <= first <= last < size:
                        self.respond(416, 'text/plain', 0, headers={'Content-Range': f'bytes */{size}'})
                        return
                    code = 206
                    h['Content-Range'] = f'bytes {first}-{last}/{size}'
            mime = {'.js': 'text/javascript; charset=utf-8', '.html': 'text/html; charset=utf-8',
                    '.m4a': 'audio/mp4', '.wav': 'audio/wav', '.vrm': 'model/gltf-binary', '.webp': 'image/webp'}.get(path.suffix, mimetypes.guess_type(path)[0] or 'application/octet-stream')
            remaining = last - first + 1
            self.respond(code, mime, remaining, cached=cached, headers=h)
            if self.command != 'HEAD':
                f.seek(first)
                while remaining and (chunk := f.read(min(remaining, 256 * 1024))):
                    self.wfile.write(chunk)
                    remaining -= len(chunk)


def connect_source(d, path, room, persist=True):
    path = Path(path)
    with d.lock:
        if getattr(d, 'source_path', None) == path and getattr(d, 'source_room', None) == room:
            return  # reconnects to the same session must not reset evidence or skip events
        start = tail_start(path)
        if persist:
            atomic_json(d.data/'source.json', dict(path=str(path),room=room))
        if getattr(d, 'source_stop', None):
            d.source_stop.set()
        stop = d.source_stop = threading.Event()
        d.source_path, d.source_room = path, room
        d.last_live.clear()
        d.barrage.cancel_pending()
        keep = [item for item in d.pending if item[1]['source'] != 'spider' or item[1]['room'] == room]
        d.pending.clear()
        d.pending.extend(keep)
        d.listener('等待 Spider 日志文件')
    def accept(event):
        with d.lock:
            if d.source_stop is stop and event['room'] == room and time.time()-45 < event['at'] <= time.time()+10:
                d.ingest(event)
    def status(text):
        with d.lock:
            if d.source_stop is stop:
                d.listener(text)
    threading.Thread(target=tail,args=(path,accept,stop,status),kwargs={'start': start},daemon=True).start()


def apply_handoff(d):
    """Restore idle controls only; never replay pending speech, jobs, or an output lease."""
    path = d.data/'startup-handoff.json'
    if not path.is_file():
        return None
    state = json.loads(path.read_text('utf-8'))
    for key in ('mute','automation','hold','auto_next'):
        if type(state.get(key)) is bool:
            setattr(d,key,state[key])
    if AVATARS.get(state.get('avatar'),{}).get('live'):
        d.avatar = state['avatar']
    for key,value in state.get('tools',{}).items():
        if key in d.flags and type(value) is bool:
            d.flags[key]=value
    return path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--port', type=int, default=int(os.getenv('LIVE_PORT', '18792')))
    p.add_argument('--spider-log', default=os.getenv('LIVE_SPIDER_LOG'))
    p.add_argument('--room', default=os.getenv('LIVE_ROOM_ID'))
    args = p.parse_args()
    if args.spider_log and not (args.room and re.fullmatch(r'[0-9]{1,30}', args.room)):
        p.error('配置 Spider 日志时须指定 --room 的结构化 room_id')
    os.environ.setdefault('HF_HUB_OFFLINE', '1')
    feiyu = FeiyuSession(DATA)
    d = Director(DATA, feiyu=feiyu)
    handoff = apply_handoff(d)
    with Server(('127.0.0.1', args.port), d) as server:
        if handoff:
            handoff.replace(handoff.with_name('startup-handoff.applied.json'))
        d.start()
        if tts_provider() == 'feiyu':
            feiyu.start()
        if args.spider_log:
            connect_source(d,args.spider_log,args.room,persist=False)
        elif (d.data/'source.json').is_file():
            try:
                config=json.loads((d.data/'source.json').read_text('utf-8'))
                connect_source(d,config['path'],config['room'],persist=False)
            except (KeyError,ValueError,OSError,TypeError):
                d.listener('日志配置无效，请重新接入')
        print('控制台:', server.origin, '观众输出:', server.origin + '/audience', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            d.stop_event.set()
            if getattr(d, 'source_stop', None):
                d.source_stop.set()
            with d.wait:
                d.wait.notify_all()
            feiyu.close()
            d.pool.shutdown(wait=False, cancel_futures=True)


if __name__ == '__main__':
    main()
