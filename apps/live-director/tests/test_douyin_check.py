import tempfile
from pathlib import Path
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from director import Director
from douyin import CHECK_FILE, read_check, read_room_status
from integrations import atomic_json, json_http
from listen_douyin import HostProbe, HostSessionError, ProbeSchedule, RoomWatcher
from live import Server


class DouyinCheckTests(unittest.TestCase):
    def test_manual_request_is_guarded_and_returns_only_its_own_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)
            d=Director(data,gateway=SimpleNamespace(configured=True),speech=lambda *_:None)
            with Server(('127.0.0.1',0),d) as s:
                th=threading.Thread(target=s.serve_forever,daemon=True);th.start()
                try:
                    url=s.origin+'/api/douyin/check'
                    with self.assertRaises(HTTPError) as response:
                        urlopen(Request(url,data=b'{}'),timeout=2)
                    self.assertEqual(response.exception.code,403)
                    headers={'Origin':s.origin,'X-Live-Key':s.token}
                    posted=json_http(url,body={},headers=headers)
                    self.assertEqual(json_http(url,body={},headers=headers),posted)
                    token=posted['check_id']
                    directory=data/'douyin'
                    probe=Mock(side_effect=[HostSessionError('login_required','vault_missing')])
                    watcher=RoomWatcher('11',directory,probe,Mock(),Mock())
                    self.assertEqual(token,read_check(directory)['id'])
                    watcher.step(token)
                    state=json_http(s.origin+'/api/state')
                    self.assertTrue(state['douyin_check_supported'])
                    self.assertEqual(state['douyin']['check_id'],token)
                    self.assertEqual(state['douyin']['probe'],'vault_missing')
                    self.assertEqual(state['douyin']['auth'],'login_required')
                    self.assertEqual(state['douyin']['status'],'unknown')
                    next_check=json_http(url,body={},headers=headers)
                    self.assertNotEqual(next_check['check_id'],token)
                    self.assertEqual(json_http(url,body={},headers=headers),next_check)
                    self.assertEqual(json_http(s.origin+'/api/state')['douyin']['check_id'],token)
                finally:
                    s.shutdown();th.join();d.pool.shutdown(wait=True)

    def test_new_vault_or_check_bypasses_poll_and_old_check_expires(self):
        schedule=ProbeSchedule()
        self.assertTrue(schedule.due(100,None,None)); schedule.next_poll=115
        self.assertFalse(schedule.due(101,None,None))
        self.assertTrue(schedule.due(102,(1,2),None))
        self.assertFalse(schedule.due(103,(1,2),None))
        check={'id':'a'*32,'at':104}
        self.assertTrue(schedule.due(104,(1,2),check))
        self.assertFalse(schedule.due(105,(1,2),check))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);atomic_json(path/CHECK_FILE,check)
            self.assertEqual(read_check(path,now=110),check)
            self.assertIsNone(read_check(path,now=135))

    def test_room_failure_does_not_mark_verified_login_as_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);vault=directory/'session';vault.touch()
            server=SimpleNamespace(DouyinAPI=SimpleNamespace(get_live_info=Mock(side_effect=TimeoutError),get_my_uid=Mock(return_value=200)))
            probe=HostProbe(server,vault)
            probe.stamp=probe.signature();probe.auth=object();probe.account='200'
            watcher=RoomWatcher('11',directory,probe,Mock(),Mock())
            state=watcher.step()
            self.assertEqual((state['status'],state['auth'],state['probe']),('unknown','host_verified','room_failed'))
            self.assertEqual(server.DouyinAPI.get_my_uid.call_count,1)

    def test_socket_connection_publishes_without_new_probe_or_check_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            active=SimpleNamespace(room='100',connected=threading.Event(),cancelled=threading.Event())
            watch=RoomWatcher('11',directory,Mock(),Mock(),Mock())
            watch.active=active
            state=dict(short='11',room='100',status='live',connection='connecting',checked_at=time.time(),auth='host_verified',check_id='b'*32)
            active.connected.set();result=watch.sync_connection(state)
            self.assertEqual(result['connection'],'connected')
            self.assertEqual(result['checked_at'],state['checked_at'])
            self.assertEqual(read_room_status(directory/'live.11.100.json')['check_id'],'b'*32)
            self.assertEqual(read_room_status(directory/'live.11.100.json')['connection'],'connected')
