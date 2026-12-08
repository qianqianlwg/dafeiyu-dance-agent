"""Shared local outbox: director submits, the logged-in Spider alone sends."""
from contextlib import closing
import re
import sqlite3
import time
from uuid import uuid4

TEXT_LIMIT = 45
TTL = 30
ECHO_TTL = 12
COOLDOWN = 4
LIVE_ID = re.compile(r'[1-9][0-9]{0,29}')


class Outbox:
    def __init__(self, path, *, clock=time.time):
        self.path, self.clock = path, clock
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript('''PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS outgoing (
                id TEXT PRIMARY KEY, room TEXT NOT NULL, event_id TEXT NOT NULL, text TEXT NOT NULL,
                queued REAL NOT NULL, started REAL, status TEXT NOT NULL, account TEXT, msg_id TEXT,
                echo_id TEXT, UNIQUE(room,event_id));
            CREATE INDEX IF NOT EXISTS outgoing_next ON outgoing(status,queued);
            ''')

    def connect(self):
        db = sqlite3.connect(self.path, timeout=2)
        db.row_factory = sqlite3.Row
        return db

    def submit(self, room, event_id, text):
        if not isinstance(room,str) or not isinstance(event_id,str) or not LIVE_ID.fullmatch(room) or not LIVE_ID.fullmatch(event_id):
            return {'status':'invalid_event'}
        if not isinstance(text,str) or not 1 <= len(text) <= TEXT_LIMIT or any(ord(c)<32 or ord(c)==127 for c in text):
            return {'status':'invalid_text'}
        now, jid = self.clock(), uuid4().hex
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM outgoing WHERE room=? AND event_id=?',(room,event_id)).fetchone():
                return {'status':'duplicate_reply'}
            # Identical replies already queued or recently sent to this room don't flood chat.
            if db.execute("SELECT 1 FROM outgoing WHERE room=? AND text=? AND queued>=? AND status IN ('queued','sending','unconfirmed','visible')",
                          (room,text,now-TTL)).fetchone():
                return {'status':'duplicate_reply'}
            if db.execute("SELECT count(*) FROM outgoing WHERE status='queued' AND queued>=?",(now-TTL,)).fetchone()[0] >= 6:
                return {'status':'barrage_queue_full'}
            db.execute("INSERT INTO outgoing(id,room,event_id,text,queued,status) VALUES(?,?,?,?,?,'queued')",(jid,room,event_id,text,now))
        return {'status':'barrage_queued','barrage_id':jid}

    def claim(self, room, account):
        now = self.clock()
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("UPDATE outgoing SET status='expired' WHERE status='queued' AND queued<?",(now-TTL,))
            if db.execute('SELECT 1 FROM outgoing WHERE started>? LIMIT 1',(now-COOLDOWN,)).fetchone():
                return None
            row = db.execute("SELECT * FROM outgoing WHERE room=? AND status='queued' ORDER BY queued LIMIT 1",(room,)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE outgoing SET started=?,account=?,status='sending' WHERE id=?",(now,account,row['id']))
            return dict(row)

    def can_send(self, jid):
        with closing(self.connect()) as db:
            row=db.execute("SELECT queued FROM outgoing WHERE id=? AND status='sending'",(jid,)).fetchone()
            return row is not None and self.clock()-row['queued']<=TTL

    def finish(self, jid, status, msg_id=None):
        msg_id = str(msg_id or '')
        if not LIVE_ID.fullmatch(msg_id):
            msg_id = None
        with closing(self.connect()) as db, db:
            db.execute("""UPDATE outgoing SET msg_id=?,status=CASE
                       WHEN echo_id IS NOT NULL AND ? NOT IN ('rejected','send_unavailable','native_auth_required','cancelled') AND (? IS NULL OR echo_id=?) THEN 'visible' ELSE ? END
                       WHERE id=? AND status IN ('sending','visible')""",(msg_id,status,msg_id,msg_id,status,jid))

    def observe(self, *, room, account, text, event_id, at):
        """Correlate the owner's own echo; never suppress the owner's other comments."""
        if not account:
            return False
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM outgoing WHERE room=? AND account=? AND echo_id=?',(room,account,event_id)).fetchone():
                return True
            row = db.execute('''SELECT id FROM outgoing WHERE room=? AND account=? AND status IN ('sending','unconfirmed')
                     AND echo_id IS NULL AND (msg_id=? OR (msg_id IS NULL AND text=? AND started BETWEEN ? AND ?))
                     ORDER BY msg_id IS NULL, started DESC LIMIT 1''',(room,account,event_id,text,at-ECHO_TTL,at+2)).fetchone()
            if row is None:
                return False
            db.execute("UPDATE outgoing SET echo_id=?,status='visible' WHERE id=?",(event_id,row['id']))
            return True

    def cancel_pending(self):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE outgoing SET status='cancelled' WHERE status='queued'")

    def recover(self):
        # An interrupted write may already have reached the platform; do not replay.
        with closing(self.connect()) as db, db:
            db.execute("UPDATE outgoing SET status='unconfirmed' WHERE status='sending'")

    def statuses(self, ids):
        if not ids:
            return {}
        with closing(self.connect()) as db:
            rows=db.execute(f"SELECT id,status,queued,started FROM outgoing WHERE id IN ({','.join('?' for _ in ids)})",tuple(ids)).fetchall()
        now=self.clock()
        return {r['id']:('expired' if r['status']=='queued' and now-r['queued']>TTL else
                          'unconfirmed' if r['status']=='sending' and now-(r['started'] or now)>20 else r['status']) for r in rows}
