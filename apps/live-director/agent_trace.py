"""Durable, local-only director traces. Not a source of model context."""
from contextlib import closing, contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
import zlib


_capture = ContextVar("live_llm_capture", default=None)


@contextmanager
def capture_call(store, tid, ordinal):
    key = _capture.set((store, tid, ordinal))
    try:
        yield
    finally:
        _capture.reset(key)


def capture_payload(side, value):
    target = _capture.get()
    if target is not None:
        store, tid, ordinal = target
        try:
            store.save_payload(tid, ordinal, side, value)
        except (sqlite3.Error, OSError, ValueError, TypeError):
            # Diagnostics must not prevent a live request or replace its result.
            pass


class TraceStore:
    def __init__(self, data: Path, secret=None):
        self.path = data / 'agent-traces.sqlite3'
        self.secret = secret if isinstance(secret, str) else ''
        data.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS dispatch (
                    seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, started REAL NOT NULL,
                    source TEXT NOT NULL, label TEXT NOT NULL, ended REAL, status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS step (
                    seq INTEGER PRIMARY KEY, dispatch_id TEXT NOT NULL, at REAL NOT NULL,
                    kind TEXT NOT NULL, data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS step_dispatch ON step(dispatch_id, seq);
            ''')
            if 'session_id' not in {r['name'] for r in db.execute('PRAGMA table_info(dispatch)')}:
                db.execute('ALTER TABLE dispatch ADD COLUMN session_id TEXT')
            db.executescript("""
                CREATE TABLE IF NOT EXISTS chat_session (
                    seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, started REAL NOT NULL,
                    reason TEXT NOT NULL, ended REAL
                );
                CREATE INDEX IF NOT EXISTS dispatch_session ON dispatch(session_id, seq);
                CREATE TABLE IF NOT EXISTS chat_blob (hash TEXT PRIMARY KEY, body BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS llm_capture (
                    dispatch_id TEXT NOT NULL, ordinal INTEGER NOT NULL, side TEXT NOT NULL,
                    snapshot TEXT NOT NULL, PRIMARY KEY(dispatch_id,ordinal,side)
                );
            """)
            db.execute("UPDATE dispatch SET status='interrupted', ended=? WHERE status='running'", (time.time(),))

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def clean(self, value):
        if isinstance(value, str):
            return value.replace(self.secret, '[REDACTED]') if self.secret else value
        if isinstance(value, list):
            return [self.clean(v) for v in value]
        if isinstance(value, dict):
            if value.get('type') in ('redacted_thinking', 'encrypted_content'):
                return {'type': value['type'], 'omitted': True}
            private = {'signature', 'authorization', 'x-api-key', 'api_key', 'cookie', 'set-cookie', 'encrypted_content'}
            return {self.clean(k): '[REDACTED]' if str(k).lower() in private else self.clean(v)
                    for k, v in value.items()}
        return value

    def start(self, source, label, session_id=None):
        tid = uuid4().hex
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO dispatch (id,started,source,label,status,session_id) VALUES (?,?,?,?,'running',?)",
                       (tid, time.time(), source, self.clean(label), session_id))
        return tid

    def add(self, tid, kind, /, **data):
        encoded = json.dumps(self.clean(data), ensure_ascii=True)
        with closing(self.connect()) as db, db:
            db.execute('INSERT INTO step (dispatch_id,at,kind,data) VALUES (?,?,?,?)',
                       (tid, time.time(), kind, encoded))

    def finish(self, tid, status):
        with closing(self.connect()) as db, db:
            db.execute('UPDATE dispatch SET status=?,ended=? WHERE id=?', (status, time.time(), tid))

    def list(self, before):
        with closing(self.connect()) as db:
            rows = db.execute('SELECT * FROM dispatch WHERE (? IS NULL OR seq<?) ORDER BY seq DESC LIMIT 26',
                              (before, before)).fetchall()
        return dict(items=[dict(r) for r in rows[:25]], next=rows[24]['seq'] if len(rows) > 25 else None)

    def detail(self, tid):
        with closing(self.connect()) as db:
            row = db.execute('SELECT * FROM dispatch WHERE id=?', (tid,)).fetchone()
            if row is None:
                return None
            steps = db.execute('SELECT seq,at,kind,data FROM step WHERE dispatch_id=? ORDER BY seq', (tid,)).fetchall()
        return dict(dispatch=dict(row), steps=[{**r, 'data': json.loads(r['data'])} for r in steps])


    def new_session(self, reason):
        sid, now = uuid4().hex, time.time()
        with closing(self.connect()) as db, db:
            db.execute('UPDATE chat_session SET ended=? WHERE ended IS NULL', (now,))
            db.execute('INSERT INTO chat_session (id,started,reason) VALUES (?,?,?)', (sid, now, reason))
        return sid

    def sessions(self, before):
        with closing(self.connect()) as db:
            rows = db.execute('SELECT * FROM chat_session WHERE (? IS NULL OR seq<?) ORDER BY seq DESC LIMIT 31',
                              (before, before)).fetchall()
            active = db.execute('SELECT id FROM chat_session WHERE ended IS NULL ORDER BY seq DESC LIMIT 1').fetchone()
            legacy = db.execute('SELECT 1 FROM dispatch WHERE session_id IS NULL LIMIT 1').fetchone()
        return dict(items=[dict(r) for r in rows[:30]], next=rows[29]['seq'] if len(rows) > 30 else None,
                    active=active['id'] if active else None, legacy=legacy is not None)

    def transcript(self, sid, before):
        with closing(self.connect()) as db, db:
            if sid is not None and not db.execute('SELECT 1 FROM chat_session WHERE id=?', (sid,)).fetchone():
                return None
            rows = db.execute('SELECT * FROM dispatch WHERE session_id IS ? AND (? IS NULL OR seq<?) '
                              'ORDER BY seq DESC LIMIT 16', (sid, before, before)).fetchall()
            selected = rows[:15]
            if not selected:
                return dict(items=[], next=None)
            marks = ','.join('?' * len(selected))
            ids = tuple(r['id'] for r in selected)
            steps = {tid: [] for tid in ids}
            for row in db.execute(f'SELECT seq,dispatch_id,at,kind,data FROM step WHERE dispatch_id IN ({marks}) ORDER BY seq', ids):
                steps[row['dispatch_id']].append(dict(seq=row['seq'], at=row['at'], kind=row['kind'], data=json.loads(row['data'])))
        return dict(items=[dict(dispatch=dict(r), steps=steps[r['id']]) for r in reversed(selected)],
                    next=rows[14]['seq'] if len(rows) > 15 else None)

    def save_payload(self, tid, ordinal, side, value):
        # Keep exact message ordering without storing the same chat history for every request.
        value = self.clean(value)
        blobs = {}

        def ref(item):
            data = json.dumps(item, ensure_ascii=True, separators=(',', ':')).encode('ascii')
            key = sha256(data).hexdigest()
            blobs.setdefault(key, data)
            return key

        messages = None
        if side == 'input' and 'messages' in value:
            messages = [ref(m) for m in value.pop('messages')]
        manifest = dict(value=ref(value), messages=messages)
        with closing(self.connect()) as db, db:
            for key, body in blobs.items():
                if db.execute('SELECT 1 FROM chat_blob WHERE hash=?', (key,)).fetchone() is None:
                    db.execute('INSERT OR IGNORE INTO chat_blob (hash,body) VALUES (?,?)', (key, zlib.compress(body)))
            db.execute('INSERT OR REPLACE INTO llm_capture VALUES (?,?,?,?)',
                       (tid, ordinal, side, json.dumps(manifest)))

    def call_snapshot(self, tid, ordinal):
        with closing(self.connect()) as db:
            rows = db.execute('SELECT side,snapshot FROM llm_capture WHERE dispatch_id=? AND ordinal=?', (tid, ordinal)).fetchall()
            if not rows:
                return None
            cache = {}

            def read(key):
                if key not in cache:
                    body = db.execute('SELECT body FROM chat_blob WHERE hash=?', (key,)).fetchone()['body']
                    cache[key] = json.loads(zlib.decompress(body))
                return cache[key]

            result = {}
            for row in rows:
                m = json.loads(row['snapshot'])
                v = read(m['value'])
                if m['messages'] is not None:
                    v = {**v, 'messages':[read(key) for key in m['messages']]}
                result[row['side']] = v
        return result
