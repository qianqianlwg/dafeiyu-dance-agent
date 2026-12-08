"""Follow one public Douyin room across broadcasts; the separate Spider handles transport."""
import argparse
import json
from pathlib import Path
import threading
import time

from barrage import Outbox
from browser_barrage import BrowserBarrage, SendUnavailable
from douyin import ROOM_ID, parse_spider, read_check
from douyin_credentials import VAULT, SEND_VAULT, NATIVE_SEND_FIELDS, SECRET_FIELDS, load, supports_native_send
from spider_host import import_spider
from douyin_http_trace import HttpTrace
from integrations import atomic_json, json_http


POLL_SECONDS = 15


def director_attach(port):
    """Use only the existing authenticated loopback source API; never send the key upstream."""
    origin = f'http://127.0.0.1:{port}'
    def attach(path, room):
        key = json_http(origin + '/api/session', timeout=4, limit=4096)['token']
        result = json_http(origin + '/api/source', body=dict(path=str(path), room=room),
                           headers={'Origin': origin, 'X-Live-Key': key}, timeout=4, limit=4096)
        if result.get('status') != 'ok':
            raise RuntimeError('source not attached')
    return attach


class HostSessionError(RuntimeError):
    def __init__(self, state, reason=None):
        self.state, self.reason = state, reason
        super().__init__(state)


class RoomWatcher:
    def __init__(self, short, directory, probe, attach, connect, *, clock=time.time):
        self.short, self.directory, self.clock = short, directory, clock
        self.probe, self.attach, self.connect = probe, attach, connect
        self.active = None
        self.attached = None
        self.check_id = None

    def step(self, check_id=None):
        if check_id:
            self.check_id = check_id
        info, auth, auth_state, reason = {}, None, None, None
        try:
            info, auth = self.probe(self.short)
            auth_state = info.get('host_session') if isinstance(info, dict) else None
            reason = info.get('probe') if isinstance(info,dict) else None
        except HostSessionError as exc:
            auth_state, reason = exc.state, exc.reason
        except Exception as exc:
            print(f'room query: {type(exc).__name__}', flush=True)
        checked_at = self.clock()
        if not isinstance(info, dict):
            info = {}
        room = str(info.get('room_id', ''))
        code = str(info.get('room_status', ''))
        status = ('live' if code == '2' and ROOM_ID.fullmatch(room) else
                  'offline' if code == '4' else 'unknown')
        if status != 'live':
            room = None
        blocked = auth_state in {'login_required','session_invalid','wrong_account','unverified'}
        if self.active:
            changed = status == 'live' and (room != self.active.room or getattr(self.active,'auth',auth) is not auth)
            if blocked or status == 'offline' or changed:
                self.active.stop()
            if not self.active.alive():
                self.active = None
        if status == 'live' and not blocked and self.active is None:
            path = self.directory / f'live.{self.short}.{room}.json'
            try:
                if self.attached != room:
                    self.attach(path, room)  # set the tail offset BEFORE the first event arrives
                    self.attached = room
                    print(f'attached: {room}', flush=True)
                self.active = self.connect(self.short, room, info, auth, path)
            except Exception as exc:
                print(f'listener start: {type(exc).__name__}', flush=True)
        active = self.active
        if status == 'unknown' and active and not active.cancelled.is_set():
            room = active.room  # failed probe does not close a healthy event connection
        connection = ('connected' if active and active.room == room and active.connected.is_set()
                      and not active.cancelled.is_set() else 'connecting' if status == 'live' and not blocked else 'waiting')
        return self.publish(dict(short=self.short, room=room, status=status, connection=connection, checked_at=checked_at,
                                 auth=auth_state, check_id=self.check_id, probe=reason))

    def publish(self,state):
        try:
            atomic_json(self.directory / f'status.{self.short}.json', state)
        except OSError as exc:
            print(f'listener status write: {type(exc).__name__}', flush=True)
        return state

    def sync_connection(self,state):
        if state['status']!='live' or state.get('auth') in {'login_required','session_invalid','wrong_account','unverified'}:
            return state
        active=self.active
        connected=bool(active and active.room==state['room'] and active.connected.is_set() and not active.cancelled.is_set())
        value='connected' if connected else 'connecting'
        if value!=state['connection']:
            return self.publish({**state,'connection':value})
        return state

    def close(self):
        if self.active:
            self.active.stop()


class HostProbe:
    def __init__(self, server, vault=VAULT):
        self.server, self.vault = server, vault
        self.stamp = self.auth = self.account = None
        self.last_auth_check = float('-inf')

    def signature(self):
        try:
            f = self.vault.stat()
            return (f.st_mtime_ns,f.st_size)
        except OSError:
            return None

    def __call__(self, short):
        stamp = self.signature()
        if stamp is None:
            self.stamp = self.auth = self.account = None
            raise HostSessionError('login_required','vault_missing')
        if stamp != self.stamp or self.auth is None:
            try:
                saved=load(self.vault)
                account=str(saved.get('account',''))
                if not ROOM_ID.fullmatch(account) or not isinstance(saved.get('cookie'),str) or not saved['cookie']:
                    raise ValueError
                auth=self.server.DouyinAuth.from_cookie(saved['cookie'],bootstrap_creator=False,
                            **{key:saved.get(key) for key in SECRET_FIELDS})
                if not (getattr(auth,'cookie',None) or {}).get('sessionid'):
                    raise ValueError
            except Exception:
                self.stamp = self.auth = self.account = None
                raise HostSessionError('session_invalid','vault_invalid') from None
            self.stamp,self.auth,self.account = stamp,auth,account
            self.last_auth_check=float('-inf')
        # Check identity independently of the requested room. A successful login
        # shouldn't be displayed as unverified merely because the room lookup failed.
        if time.monotonic()-self.last_auth_check >= 60:
            try:
                identity=str(self.server.DouyinAPI.get_my_uid(self.auth))
            except Exception:
                raise HostSessionError('unverified','identity_failed') from None
            if identity!=self.account:
                raise HostSessionError('session_invalid','identity_failed')
            self.last_auth_check=time.monotonic()
        try:
            room, _ = self.server.DouyinAPI.get_live_info(self.auth,short,timeout=7)
        except Exception:
            room = None
        if not isinstance(room,dict) or str(room.get('room_status')) not in ('2','4'):
            return {'host_session':'host_verified','probe':'room_failed'},self.auth
        if str(room.get('room_status')) == '2':
            anchor=str(room.get('anchor_id',''))
            if not ROOM_ID.fullmatch(anchor):
                return {'host_session':'host_verified','probe':'room_failed'},self.auth
            if anchor != self.account:
                return {'room_status':'2','room_id':room.get('room_id'),'host_session':'wrong_account','probe':'wrong_host'},None
        return {**room,'host_session':'host_verified','host_account':self.account},self.auth


class ProbeSchedule:
    def __init__(self):
        self.next_poll=0
        self.vault_sig=None
        self.request_id=None

    def due(self, now, vault_sig, request, *, reconnect=False):
        if (now>=self.next_poll or vault_sig!=self.vault_sig or
                (request and request['id']!=self.request_id) or reconnect and now>=self.next_poll-POLL_SECONDS+4):
            self.vault_sig=vault_sig
            if request:
                self.request_id=request['id']
            return True
        return False


class BarrageAuthorization:
    """Load a separately authorized sender, never change the capture connection."""
    def __init__(self, auth_type, vault=SEND_VAULT):
        self.auth_type, self.vault = auth_type, vault
        self.key = self.auth = None

    def __call__(self, account):
        try:
            file = self.vault.stat()
            key = (account, file.st_mtime_ns, file.st_size, file.st_ino)
            if key == self.key:
                return self.auth
            self.key, self.auth = key, None
            saved = load(self.vault)
            if (saved.get('account') != account or not saved.get('cookie') or
                    not all(saved.get(field) for field in NATIVE_SEND_FIELDS)):
                return None
            auth = self.auth_type.from_cookie(saved['cookie'],bootstrap_creator=False,
                        **{field:saved.get(field) for field in SECRET_FIELDS})
            if (getattr(auth,'cookie',None) or {}).get('sessionid') and supports_native_send(auth):
                self.auth = auth
            return self.auth
        except Exception:
            self.key = self.auth = None
            return None


def submit_one(outbox, send, active, state, short, *, browser=None, allow_live=None, send_auth=None):
    if (not active or not active.connected.is_set() or active.cancelled.is_set() or
            state.get('status')!='live' or state.get('auth')!='host_verified' or state.get('room')!=active.room):
        return
    account=active.info['host_account']
    job=outbox.claim(active.room,account)
    if not job:
        return
    if active.cancelled.is_set() or not active.connected.is_set():
        outbox.finish(job['id'],'cancelled')
        return
    try:
        native_auth=send_auth(account) if send_auth is not None else None
        if not supports_native_send(native_auth):
            native_auth=active.auth if supports_native_send(active.auth) else None
        if native_auth is None:
            if browser is None:
                outbox.finish(job['id'],'native_auth_required')
                return

            def allowed():
                return (not active.cancelled.is_set() and active.connected.is_set()
                        and outbox.can_send(job['id']) and allow_live is not None
                        and allow_live(active.room))
            response=browser.send(active.auth,active.room,job['text'],web_rid=short,allowed=allowed)
        else:
            if (active.cancelled.is_set() or not active.connected.is_set() or
                    not outbox.can_send(job['id']) or (allow_live is not None and not allow_live(active.room))):
                outbox.finish(job['id'],'cancelled')
                return
            response=send(native_auth, active.room, job['text'], web_rid=short)
    except SendUnavailable as exc:
        outbox.finish(job['id'],'browser_login_required' if str(exc)=='browser_login_required' else 'send_unavailable')
        if browser is not None:
            browser.close()
        return
    except Exception:
        # A timeout or opaque/challenge response may already have reached the platform.
        outbox.finish(job['id'],'unconfirmed')
        return
    code=response.get('status_code') if isinstance(response, dict) else None
    if code not in (0,'0',None):
        outbox.finish(job['id'],'rejected')
        return
    data=response.get('data') if isinstance(response,dict) else None
    msg_id=(data.get('msg_id_str') or data.get('msg_id') or data.get('message_id')) if isinstance(data,dict) and code in (0,'0') else None
    outbox.finish(job['id'],'unconfirmed',msg_id)


def spider_transport(checkout, outbox):
    trace=HttpTrace()
    print('Douyin encrypted HTTP diagnostics: '+str(trace.directory),flush=True)
    server = import_spider(checkout,response_trace=trace)
    probe=HostProbe(server)

    class Receiver(server.DouyinLive):
        def __init__(self, short, room, info, auth, path):
            super().__init__(short, auth)
            self.room, self.info, self.path = room, info, path
            self.cancelled, self.connected = threading.Event(), threading.Event()
            self.thread = threading.Thread(target=self.receive, name=f'douyin-{room}', daemon=True)
            self.thread.start()

        def alive(self):
            return self.thread.is_alive()

        def stop(self):
            if self.cancelled.is_set():
                return
            self.cancelled.set()
            self.connected.clear()
            if ws := getattr(self, 'ws', None):
                ws.keep_running = False
                try:
                    ws.close(timeout=1)
                except OSError:
                    pass

        def receive(self):
            self.started = int(time.time())
            try:
                with self.path.open('a', encoding='utf-8', buffering=1) as self.stream:
                    self.start_ws(self.info)
            except Exception as exc:
                print(f'listener error: {type(exc).__name__}', flush=True)
            finally:
                self.connected.clear()

        def on_open(self, ws):
            if self.cancelled.is_set():
                ws.close(timeout=1)
                return
            super().on_open(ws)
            self.connected.set()
            print('connected', flush=True)

        def on_error(self, ws, error):
            self.connected.clear()
            print(f'disconnected: {type(error).__name__}', flush=True)
            ws.keep_running = False  # reconnect with the same verified host authorization

        def on_close(self, ws, code, message):
            self.connected.clear()
            super().on_close(ws, code, message)

        def _gather_users(self, *_):
            pass

        def log_json(self, data, *_):
            event = parse_spider(data)
            if self.cancelled.is_set() or not event or event['room'] != self.room or event['at'] < self.started:
                return
            is_entry = event['kind'] == 'entry'
            if not is_entry:
                user=json.loads(data).get('user') or {}
                uid=str(user.get('id_str') or user.get('id') or '')
                if uid == self.info['host_account'] and outbox.observe(room=self.room,account=uid,text=event['text'],
                                                                          event_id=event['id'],at=event['at']):
                    return
            row = {'common': {'method': 'WebcastMemberMessage' if is_entry else 'WebcastChatMessage',
                              'msg_id': event['id'], 'room_id': event['room'], 'create_time': event['at']},
                   'user': {'nickname': event['nick']}}
            row.update({'action': 1} if is_entry else {'content': event['text']})
            self.stream.write(json.dumps(row, ensure_ascii=False) + '\n')
            print('received ' + event['kind'], flush=True)

    return probe, Receiver, server.DouyinAPI.sendMsgInRoom, BarrageAuthorization(server.DouyinAuth)


def allow_barrage(port,room):
    try:
        state=json_http(f'http://127.0.0.1:{port}/api/state',timeout=2,limit=1_048_576)
        dy=state.get('douyin') or {}
        return (state.get('automation') is True and not state.get('hold')
                and (state.get('tools') or {}).get('barrage') is True
                and dy.get('room')==room and dy.get('status')=='live'
                and dy.get('auth')=='host_verified' and dy.get('connection')=='connected'
                and dy.get('matches_source') is True)
    except Exception:
        return False


def run(args):
    output = args.log_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    outbox=Outbox(output/'barrage.sqlite3')
    outbox.cancel_pending()
    outbox.recover()
    probe, connect, send, send_auth = spider_transport(args.spider,outbox)
    watch = RoomWatcher(args.short, output, probe, director_attach(args.director_port), connect)
    browser=BrowserBarrage() if args.browser_barrage else None
    try:
        schedule=ProbeSchedule()
        state={}
        while True:
            request=read_check(output)
            if schedule.due(time.monotonic(),probe.signature(),request,
                            reconnect=bool(watch.active and not watch.active.alive())):
                check_id=request['id'] if request else None
                if check_id and check_id!=watch.check_id:
                    probe.last_auth_check=float('-inf')
                state=watch.step(check_id)
                schedule.next_poll=time.monotonic()+POLL_SECONDS
            state=watch.sync_connection(state)
            if browser is not None and browser.room is not None and (state.get('room')!=browser.room[1] or state.get('auth')!='host_verified'):
                browser.close()
            submit_one(outbox,send,watch.active,state,args.short,browser=browser,send_auth=send_auth,
                       allow_live=lambda room:allow_barrage(args.director_port,room))
            time.sleep(.4)
    finally:
        if browser is not None:
            browser.close()
        watch.close()
        try:
            (output / f'status.{args.short}.json').unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spider', type=Path, required=True)
    parser.add_argument('--log-dir', type=Path, required=True)
    parser.add_argument('--short', required=True)
    parser.add_argument('--director-port', type=int, default=18792)
    parser.add_argument('--browser-barrage', action='store_true',
                        help='Explicitly allow the official room chat UI as a fallback')
    args = parser.parse_args()
    if not ROOM_ID.fullmatch(args.short) or not 1 <= args.director_port <= 65535:
        parser.error('invalid public room number or local director port')
    try:
        run(args)
    except KeyboardInterrupt:
        pass
