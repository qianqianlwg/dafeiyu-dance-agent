import json
from pathlib import Path
import tempfile
from threading import Event, Thread
import time
import unittest
from unittest.mock import Mock

from director import Director
from douyin import STATUS_TTL, read_room_status
from integrations import atomic_json, json_http
from listen_douyin import RoomWatcher, director_attach
from live import Server


class SocketFixture:
    def __init__(self, room):
        self.room = room
        self.cancelled, self.connected = Event(), Event()
        self.connected.set()

    def alive(self):
        return not self.cancelled.is_set()

    def stop(self):
        self.cancelled.set()
        self.connected.clear()


def room(room_id='101', status=2):
    return {'room_id': room_id, 'room_status': status}, object()


def comment(path, room_id, msg='42'):
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(dict(common=dict(method='WebcastChatMessage', room_id=room_id,
                                                 msg_id=msg, create_time=time.time()),
                                     user=dict(nickname='test'), content='hello')) + '\n')


class TestDouyinWatcher(unittest.TestCase):
    def test_new_broadcast_uses_new_log_without_resetting_show_or_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            log_dir = data / 'douyin'
            log_dir.mkdir()
            d = Director(data, gateway=Mock(configured=True), resources=Mock())
            d.messages.append({'role': 'user', 'content': 'retained'})
            d.add_program(dict(kind='hold', title='keep this cue'))
            def connect(short, room_id, info, auth, path):
                comment(path, room_id)  # event can arrive before the first log read
                return SocketFixture(room_id)

            with Server(('127.0.0.1', 0), d) as s:
                thread = Thread(target=s.serve_forever, daemon=True)
                thread.start()
                def state():
                    return json_http(s.origin + '/api/state', timeout=2)
                def received(expected):
                    for _ in range(30):
                        snapshot = state()
                        rows = [row for row in snapshot['logs'] if row['kind'] == 'comment']
                        if len(rows) == expected:
                            return snapshot
                        time.sleep(.05)
                    self.fail(f'expected {expected} comments')

                probe = Mock(side_effect=[room(), room(status=4), room('202'), room('202')])
                attach = Mock(side_effect=director_attach(s.server_port))
                connect_spy = Mock(side_effect=connect)
                watch = RoomWatcher('100', log_dir, probe, attach, connect_spy)
                try:
                    self.assertEqual(watch.step()['connection'], 'connected')
                    self.assertIn('comment', received(1)['live'])
                    first = watch.active
                    self.assertEqual(watch.step()['status'], 'offline')
                    self.assertTrue(first.cancelled.is_set())
                    self.assertFalse(state()['live'])

                    self.assertEqual(watch.step()['room'], '202')
                    snapshot = received(2)
                    self.assertEqual(snapshot['douyin']['room'], '202')
                    self.assertTrue(snapshot['douyin']['matches_source'])
                    self.assertIn('comment', snapshot['live'])
                    self.assertEqual(snapshot['pending'], 1)  # the old pending comment was retired
                    self.assertEqual(snapshot['show']['rows'][0]['title'], 'keep this cue')
                    self.assertEqual(snapshot['messages'], 1)

                    watch.active.stop()
                    watch.step()
                    self.assertEqual(connect_spy.call_count, 3)
                    self.assertEqual(attach.call_count, 2)
                    # Let the actual tail read a duplicate from the reconnected socket.
                    path = log_dir / 'live.100.202.json'
                    comment(path, '202', '43')
                    received(3)  # same session / same msg ID was ignored, the new one was accepted
                finally:
                    watch.close()
                    if getattr(d, 'source_stop', None):
                        d.source_stop.set()
                    s.shutdown()
                    thread.join()
                    d.pool.shutdown()

    def test_query_failure_not_misreported_as_offline_or_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            probe = Mock(side_effect=[room(), TimeoutError()])
            watch = RoomWatcher('100', path, probe, Mock(), lambda _, r, *args: SocketFixture(r))
            watch.step()
            self.assertEqual(watch.step()['status'], 'unknown')
            self.assertTrue(watch.active.alive())
            current = read_room_status(path / 'live.100.101.json')
            self.assertEqual((current['status'], current['connection']), ('unknown', 'connected'))

    def test_status_expires_and_wrong_session_cannot_claim_connection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            atomic_json(path / 'status.100.json', dict(short='100', room='202', checked_at=200.,
                                                        status='live', connection='connected'))
            result = read_room_status(path / 'live.100.101.json', now=201.)
            self.assertEqual((result['status'], result['connection']), ('live', 'connecting'))
            self.assertFalse(result['matches_source'])
            self.assertEqual(read_room_status(path / 'live.100.202.json', now=201.)['connection'], 'connected')
            expired = read_room_status(path / 'live.100.202.json', now=201. + STATUS_TTL)
            self.assertEqual((expired['status'], expired['connection']), ('unknown', 'unknown'))

    def test_local_attach_retries_before_opening_socket(self):
        with tempfile.TemporaryDirectory() as tmp:
            attach = Mock(side_effect=[ConnectionRefusedError(), None])
            connect = Mock(return_value=SocketFixture('101'))
            watch = RoomWatcher('100', Path(tmp), Mock(return_value=room()), attach, connect)
            self.assertEqual(watch.step()['connection'], 'connecting')
            connect.assert_not_called()
            self.assertEqual(watch.step()['connection'], 'connected')
            self.assertEqual(attach.call_count, 2)
            connect.assert_called_once()
