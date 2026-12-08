"""Read just two event types from an independently operated Spider JSON log."""
import json
import os
from pathlib import Path
import re
import time


ROOM_ID = re.compile(r'[1-9][0-9]{0,29}')
SPIDER_LOG = re.compile(r'live\.([1-9][0-9]{0,29})\.([1-9][0-9]{0,29})\.json', re.I)
STATUS_TTL = 45
CHECK_FILE = 'check-request.json'
CHECK_ID = re.compile(r'[0-9a-f]{32}')
CHECK_TTL = 30


def read_check(directory, now=None):
    now = time.time() if now is None else now
    try:
        with (directory/CHECK_FILE).open('rb') as stream:
            row = json.loads(stream.read(1024))
        code, at = row['id'], row['at']
        if isinstance(code,str) and CHECK_ID.fullmatch(code) and type(at) in (float,int) and 0 <= now-at <= CHECK_TTL:
            return {'id':code,'at':at}
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        pass
    return None


def read_room_status(source, now=None, *, directory=None):
    """Use the public-room probe, not file existence or prior chat, for status."""
    unknown = dict(status='unknown', connection='unknown', auth='unknown')
    match = SPIDER_LOG.fullmatch(source.name) if source else None
    now = time.time() if now is None else now
    try:
        if match and (directory is None or source.parent.resolve() == directory.resolve()):
            status_file = source.with_name(f'status.{match[1]}.json')
        elif directory is not None:
            files = list(directory.glob('status.*.json'))
            if len(files) != 1:
                return unknown
            status_file = files[0]
        else:
            return unknown
        with status_file.open('rb') as stream:
            info = json.loads(stream.read(4096))
        if not isinstance(info, dict) or info.get('short') != status_file.name.split('.')[1]:
            return unknown
        checked = info.get('checked_at')
        if type(checked) not in (float, int) or not -5 <= now - checked <= STATUS_TTL:
            return unknown
        status, room, connection = info.get('status'), info.get('room'), info.get('connection')
        if status not in ('live', 'offline', 'unknown') or connection not in ('connected', 'connecting', 'waiting'):
            return unknown
        if status == 'live' and (not isinstance(room, str) or not ROOM_ID.fullmatch(room)):
            return unknown
        matches_source = bool(match and room == match[2] and match[1] == info['short'] and source.parent == status_file.parent)
        if not matches_source:
            connection = ('connecting' if status == 'live' and info.get('auth') != 'wrong_account' else
                          'waiting' if status in ('live','offline') else 'unknown')
        check_id=info.get('check_id')
        return dict(status=status, room=room if isinstance(room, str) else None, connection=connection,
                    check_id=check_id if isinstance(check_id,str) and CHECK_ID.fullmatch(check_id) else None,
                    probe=info.get('probe') if info.get('probe') in ('room_failed','identity_failed','vault_missing','vault_invalid','wrong_host') else None,
                    matches_source=matches_source, checked_at=checked,
                    auth=info.get('auth') if info.get('auth') in ('host_verified','login_required','session_invalid','unverified','wrong_account','probe_error') else 'unknown')
    except (OSError, ValueError, TypeError, OverflowError):
        return unknown


def parse_spider(line):
    try:
        raw = json.loads(line)
        common = raw['common']
        method = common['method']
        if method in ('WebcastChatMessage', 'ChatMessage'):
            kind, text = 'comment', raw['content']
        elif method in ('WebcastMemberMessage', 'MemberMessage') and str(raw.get('action')) == '1':
            kind, text = 'entry', ''
        else:
            return None
        def identifier(value):
            if type(value) not in (int, str):
                raise ValueError
            value = str(value)
            if not value.isascii() or not value.isdecimal() or not 0 < len(value) <= 30 or int(value) == 0:
                raise ValueError
            return value
        ts = float(common.get('create_time') or time.time())
        if ts > 1e11:
            ts /= 1000
        nick = raw['user']['nickname']
        if not isinstance(nick, str) or not isinstance(text, str) or not 0 < ts < 1e11:
            return None
        return dict(kind=kind, text=text[:500], nick=nick[:40], room=identifier(common['room_id']),
                    id=identifier(common['msg_id']), at=ts, source='spider')
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
        return None


def _file_identity(st):
    return st.st_dev, st.st_ino


def tail_start(path):
    """Snapshot the end of old history before acknowledging the attachment."""
    try:
        st = Path(path).stat()
        return _file_identity(st), st.st_size
    except OSError:
        return None, 0


def tail(path, accept, stop, status, *, start=None):
    """Skip only history that existed at attachment, not new events before the first poll."""
    p = Path(path)
    identity, offset = tail_start(p) if start is None else start
    while not stop.wait(.3):
        try:
            with p.open('rb') as f:
                st = os.fstat(f.fileno())
                fingerprint = _file_identity(st)
                if fingerprint != identity or st.st_size < offset:
                    offset = 0
                identity = fingerprint
                f.seek(offset)
                for _ in range(600):
                    start_of_line = f.tell()
                    line = f.readline(2_000_001)
                    if not line:
                        break
                    if len(line) <= 2_000_000 and not line.endswith(b'\n'):
                        f.seek(start_of_line)
                        break
                    if len(line) <= 2_000_000:
                        event = parse_spider(line)
                        if event:
                            accept(event)
                    else:
                        while line and not line.endswith(b'\n'):
                            line = f.readline(2_000_001)
                offset = f.tell()
            status('读取本机 Spider 日志（不代表已连接抖音）')
        except OSError:
            status('等待 Spider 日志文件')
