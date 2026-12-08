from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from barrage import Outbox
from browser_barrage import SendUnavailable
from director import Director, BARRAGE_INSTRUCTION, spec
from integrations import atomic_json
from listen_douyin import BarrageAuthorization, HostProbe, HostSessionError, submit_one
from test_live import event, message, ModelFixture


class BarrageTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.box=Outbox(self.root/'outbox.sqlite3',clock=lambda:100)

    def test_exact_echo_and_host_handwritten_commands(self):
        sent=self.box.submit('100','190','没有999号')
        self.assertEqual(self.box.submit('100','190','不同文字')['status'],'duplicate_reply')
        job=self.box.claim('100','200')
        self.assertEqual(job['text'],'没有999号')
        self.box.finish(job['id'],'unconfirmed','300')
        observe=lambda uid,text,msg:self.box.observe(room='100',account=uid,text=text,event_id=msg,at=103)
        self.assertFalse(observe('201','没有999号','300'))
        self.assertFalse(observe('200','换模001','301'))
        self.assertFalse(observe('200','没有999号','302'))
        self.assertTrue(observe('200','没有999号','300'))
        self.assertTrue(observe('200','没有999号','300'))
        self.assertEqual(self.box.statuses([sent['barrage_id']])[sent['barrage_id']],'visible')

    def test_no_guest_fallback_and_owner_verified(self):
        saved=SimpleNamespace(cookie={'sessionid':'fake'})
        server=SimpleNamespace(DouyinAuth=SimpleNamespace(from_cookie=Mock(return_value=saved)),DouyinAPI=Mock())
        target=self.root/'login'
        probe=HostProbe(server,target)
        with self.assertRaisesRegex(HostSessionError,'login_required'):
            probe('11')
        server.DouyinAPI.get_live_info.assert_not_called()
        target.touch()
        server.DouyinAPI.get_my_uid.return_value=200
        server.DouyinAPI.get_live_info.return_value=({'room_status':'2','room_id':'100','anchor_id':'201'}, {})
        with patch('listen_douyin.load',return_value={'account':'200','cookie':'sessionid=fake'}):
            info, auth=probe('11')
            self.assertEqual(info['host_session'],'wrong_account')
            self.assertIsNone(auth)
            server.DouyinAPI.get_live_info.return_value=({'room_status':'2','room_id':'100','anchor_id':'200'}, {})
            info,auth=probe('11'); info2,auth2=probe('11')
        self.assertIs(auth,auth2)
        self.assertEqual(info['host_session'],'host_verified')
        server.DouyinAPI.get_my_uid.assert_called_once_with(saved)
        target.unlink()
        with self.assertRaisesRegex(HostSessionError,'login_required'):
            probe('11')

    def test_native_send_without_matching_authorization_is_not_attempted(self):
        for auth in (object(), SimpleNamespace(ticket='test',ts_sign='test',private_key='test',
                                                ticket_matches_session=lambda:False)):
            with self.subTest(auth_type=type(auth).__name__):
                item=self.box.submit('100',str(int(self.box.clock())+90),'排上了')['barrage_id']
                active=SimpleNamespace(room='100',info={'host_account':'200'},auth=auth,
                                       connected=threading.Event(),cancelled=threading.Event())
                active.connected.set()
                send=Mock()
                submit_one(self.box,send,active,{'room':'100','status':'live','auth':'host_verified'},'11')
                send.assert_not_called()
                self.assertEqual(self.box.statuses([item])[item],'native_auth_required')
                self.assertFalse(self.box.observe(room='100',account='200',text='排上了',event_id='300',at=self.box.clock()+1))
                now=self.box.clock()
                self.box.clock=lambda:now+5

    def test_separate_sender_is_loaded_without_changing_the_receive_session(self):
        send_vault=self.root/'sender'
        capture_auth=object()
        sender=SimpleNamespace(cookie={'sessionid':'test'},ticket='test',ts_sign='test',private_key='test',
                               ticket_matches_session=lambda:True)
        auth_type=SimpleNamespace(from_cookie=Mock(return_value=sender))
        authorization=BarrageAuthorization(auth_type,send_vault)
        saved={'account':'200','cookie':'sessionid=test','ticket':'test','ts_sign':'test','private_key':'test'}
        self.assertIsNone(authorization('200'))
        send_vault.write_bytes(b'placeholder')
        with patch('listen_douyin.load', return_value=saved) as load:
            self.assertIs(authorization('200'),sender)
            self.assertIs(authorization('200'),sender)
            load.assert_called_once_with(send_vault)
            self.assertIsNone(authorization('201'))
            auth_type.from_cookie.assert_called_once()
        send=Mock(return_value={'status_code':0,'data':{'msg_id_str':'300'}})
        active=SimpleNamespace(room='100',info={'host_account':'200'},auth=capture_auth,
                               connected=threading.Event(),cancelled=threading.Event())
        active.connected.set()
        item=self.box.submit('100','190','可以跳')['barrage_id']
        state={'room':'100','status':'live','auth':'host_verified'}
        with patch('listen_douyin.load',return_value=saved):
            submit_one(self.box,send,active,state,'11',send_auth=authorization,allow_live=lambda _:True)
        send.assert_called_once_with(sender,'100','可以跳',web_rid='11')
        self.assertIs(active.auth,capture_auth)
        self.assertTrue(active.connected.is_set())
        self.assertEqual(self.box.statuses([item])[item],'unconfirmed')
        self.assertTrue(self.box.observe(room='100',account='200',text='可以跳',event_id='300',at=101))
        self.assertEqual(self.box.statuses([item])[item],'visible')
        send_vault.unlink()
        self.assertIsNone(authorization('200'))

    def test_native_sender_respects_live_gate(self):
        sender=SimpleNamespace(ticket='test',ts_sign='test',private_key='test',ticket_matches_session=lambda:True)
        active=SimpleNamespace(room='100',info={'host_account':'200'},auth=object(),
                               connected=threading.Event(),cancelled=threading.Event())
        active.connected.set()
        item=self.box.submit('100','190','可以跳')['barrage_id']
        send=Mock()
        submit_one(self.box,send,active,{'room':'100','status':'live','auth':'host_verified'},'11',
                   send_auth=lambda _:sender,allow_live=lambda _:False)
        send.assert_not_called()
        self.assertEqual(self.box.statuses([item])[item],'cancelled')

    def test_ambiguous_send_is_never_retried(self):
        item=self.box.submit('100','190','排上了')['barrage_id']
        auth=SimpleNamespace(ticket='test',ts_sign='test',private_key='test',ticket_matches_session=lambda:True)
        active=SimpleNamespace(room='100',info={'host_account':'200'},auth=auth,connected=threading.Event(),cancelled=threading.Event())
        active.connected.set();send=Mock(side_effect=TimeoutError)
        submit_one(self.box,send,active,{'room':'111','status':'live','auth':'host_verified'},'11')
        send.assert_not_called()
        state={'room':'100','status':'live','auth':'host_verified'}
        submit_one(self.box,send,active,state,'11');submit_one(self.box,send,active,state,'11')
        send.assert_called_once_with(active.auth,'100','排上了',web_rid='11')
        self.assertEqual(self.box.statuses([item])[item],'unconfirmed')

    def test_web_sender_is_single_attempt_and_keeps_spider_echo_as_proof(self):
        item=self.box.submit('100','190','没有999号')['barrage_id']
        active=SimpleNamespace(room='100',info={'host_account':'200'},auth=object(),connected=threading.Event(),cancelled=threading.Event())
        active.connected.set(); browser=Mock(); native=Mock()
        def click(auth,room,text,*,web_rid,allowed):
            self.assertTrue(allowed())
            self.assertEqual((room,text,web_rid),('100','没有999号','11'))
            return {}
        browser.send.side_effect=click
        for _ in range(2):
            submit_one(self.box,native,active,{'room':'100','status':'live','auth':'host_verified'},'11',browser=browser,allow_live=lambda _:True)
        browser.send.assert_called_once(); native.assert_not_called()
        self.assertEqual(self.box.statuses([item])[item],'unconfirmed')
        self.assertFalse(self.box.observe(room='100',account='201',text='没有999号',event_id='300',at=101))
        self.assertTrue(self.box.observe(room='100',account='200',text='没有999号',event_id='301',at=101))
        self.assertEqual(self.box.statuses([item])[item],'visible')

    def test_web_unavailable_does_not_send_by_other_methods(self):
        item=self.box.submit('100','190','没有999号')['barrage_id']
        active=SimpleNamespace(room='100',info={'host_account':'200'},auth=object(),connected=threading.Event(),cancelled=threading.Event())
        active.connected.set(); browser=Mock(); native=Mock()
        browser.send.side_effect=SendUnavailable('room')
        submit_one(self.box,native,active,{'room':'100','status':'live','auth':'host_verified'},'11',browser=browser)
        native.assert_not_called(); browser.close.assert_called_once()
        self.assertEqual(self.box.statuses([item])[item],'send_unavailable')

    def test_pending_cancel_and_ttl(self):
        item=self.box.submit('100','190','排上了')['barrage_id']
        self.box.cancel_pending()
        self.assertEqual(self.box.statuses([item])[item],'cancelled')
        other=self.box.submit('100','191','排上了')['barrage_id']
        self.box.clock=lambda:132
        self.assertIsNone(self.box.claim('100','200'))
        self.assertEqual(self.box.statuses([other])[other],'expired')

    def test_prompt_and_simulated_parallel_tools_before_submission(self):
        self.assertIn('submit_barrage',BARRAGE_INSTRUCTION)
        self.assertIn('不重复口播',BARRAGE_INSTRUCTION)
        swap=message('request_avatar',{'avatar_no':'999'})
        submit=message('submit_barrage',{'text':'没有999号。'},2)
        model=ModelFixture([swap,submit],[{**submit,'id':'tool_3'}],[{'type':'text','text':'已处理。'}])
        d=Director(self.root/'director',gateway=model,speech=lambda *_:None)
        self.addCleanup(d.pool.shutdown, wait=True)
        d.enqueue_speech=Mock()
        d.turn([event()],[],[spec('request_avatar'),spec('submit_barrage')],0,0,d.versions.copy())
        statuses=[v['data'].get('status') for v in d.trace.detail(d.trace.list(None)['items'][0]['id'])['steps'] if v['kind']=='tool_result']
        self.assertEqual(statuses,['unknown_avatar','await_tool_result','local_only'])
        row=next(r for r in d.state()['logs'] if r['kind']=='barrage')
        self.assertEqual((row['info'],row['delivery'],row['reason']),('没有999号','local_only','simulation'))
        d.enqueue_speech.assert_not_called()
        self.assertIsNone(d.barrage.claim('100','200'))

    def test_matching_live_room_and_status_updates(self):
        model=ModelFixture([message('submit_barrage',{'text':'没有999号'})],[{'type':'text','text':'已处理'}])
        d=Director(self.root/'director',gateway=model,speech=lambda *_:None)
        self.addCleanup(d.pool.shutdown, wait=True)
        logs=d.data/'douyin'
        d.source_path=logs/'live.11.100.json'
        atomic_json(logs/'status.11.json',dict(short='11',room='100',status='live',connection='connected',auth='host_verified',checked_at=time.time()))
        d.turn([{**event(),'room':'100','source':'spider'}],[],[spec('submit_barrage')],0,0,d.versions.copy())
        row=next(r for r in d.state()['logs'] if r['kind']=='barrage')
        self.assertEqual(row['delivery'],'queued')
        job=d.barrage.claim('100','200'); self.assertEqual(job['id'],row['barrage_id'])
        d.barrage.finish(job['id'],'rejected')
        self.assertEqual(next(r for r in d.state()['logs'] if r['kind']=='barrage')['delivery'],'rejected')
