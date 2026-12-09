import json
from contextlib import nullcontext
from pathlib import Path
import tempfile
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch
from urllib import request, error
from urllib.parse import parse_qs, urlsplit

import director
from director import Director, spec
from douyin import parse_spider, tail, tail_start
from integrations import Failure, Gateway, MODEL, Resources
from live import Server

TAKE = '20261205T164250Z-b2044486b9'
TRACK = 'abcdabcdabcd'


def event(kind='comment'):
    return dict(kind=kind, nick='柚子', text='这首能跳吗？', room='1', id='3', source='mock', at=time.time())


def message(name, args, i=1):
    return dict(type='tool_use', id=f'tool_{i}', name=name, input=args)


class ModelFixture:
    configured = True
    def __init__(self, *blocks):
        self.blocks = iter(blocks)
        self.requests = []

    def reply(self, messages, system, tools):
        self.requests.append((list(messages), list(tools)))
        response = next(self.blocks)
        if isinstance(response, Failure):
            raise response
        return response


    def review(self, messages, system):
        return 'ALLOW'  # This fixture never sends a request to a provider.


class TestDirector(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.resources = unittest.mock.Mock()
        self.gateway = ModelFixture()
        self.song_review = unittest.mock.Mock()
        self.song_review.approved.return_value = True
        self.d = Director(Path(self.temp.name), gateway=self.gateway, resources=self.resources, speech=lambda *_: None,
                          song_review=self.song_review)
        self.d.enqueue_speech = unittest.mock.Mock(return_value=True)

    def test_audience_projection_filters_queue_and_reply(self):
        self.d.add_program(dict(kind='hold', title='等待主播确认'))
        song = self.d.add_program(dict(kind='dance', title='日不落', take_id=TAKE))
        self.d.add_program(dict(kind='speech', title='节目口播，不对外泄露'))
        self.d.log('comment', '不对外传的昵称', '不对外传的弹幕')
        self.d.log('reply', '大肥鱼', '排好啦')
        audience = self.d.stage()['audience']
        self.assertEqual(audience['dances'], [dict(id=song['id'], title='日不落')])
        self.assertEqual(audience['reply']['text'], '排好啦')
        self.assertTrue(audience['dance_open'])
        self.d.flags['dance'] = False
        self.d.logs[-1]['time'] -= 50
        self.assertFalse(self.d.stage()['audience']['dance_open'])
        self.assertIsNone(self.d.stage()['audience']['reply'])

    def tearDown(self):
        self.d.pool.shutdown(wait=True)
        self.temp.cleanup()

    def run_turn(self, gateway, kind='comment'):
        self.d.gateway = gateway
        return self.d.turn([event(kind)], list(self.d.messages), [] if kind=='entry' else [spec(n) for n in director.TOOL_INFO if self.d.allowed(n)], self.d.epoch, self.d.context, self.d.versions.copy())

    def test_dance_tool_round_trip_and_shared_context(self):
        self.resources.search_dances.return_value = {'status':'ok', 'takes':[{'take_id':TAKE}]}
        self.resources.take.return_value = {'title':'Love Options'}
        m = ModelFixture([message('search_dances', {'query':'Love Options'})], [message('queue_dance', {'take_id':TAKE},2)],
                         [{'type':'text','text':'已排好。'}])
        self.run_turn(m)
        req = m.requests[2][0]
        self.assertEqual(req[-1]['content'][0]['tool_use_id'], 'tool_2')
        self.assertEqual(json.loads(req[-1]['content'][0]['content'])['status'], 'queued')
        self.assertEqual(len(self.d.queue),1)
        self.d.enqueue_speech.assert_called_once()
        w = ModelFixture([{'type':'text','text':'欢迎！'}])
        self.run_turn(w, 'entry')
        self.assertEqual(w.requests[0][1], [])
        self.assertEqual(len(self.d.messages), 8)
        self.assertIn('已排好', str(w.requests[0][0]))

    def test_entry_cannot_invoke_tools_even_if_gateway_hallucinates(self):
        m = ModelFixture([message('queue_dance', {'take_id':TAKE})],[{'type':'text','text':'欢迎！'}])
        self.run_turn(m, 'entry')
        self.resources.take.assert_not_called()
        self.assertEqual(json.loads(m.requests[1][0][-1]['content'][0]['content'])['status'],'disabled')

    def test_search_can_fetch_real_candidate_but_not_submit_paid_choreography(self):
        self.d.flags.update(fetch=True,generate=True)
        self.resources.search_music.return_value = dict(status='ok', candidates=[{'candidate_id':'a'}])
        self.resources.fetch_music.return_value = dict(status='ok',track_id=TRACK)
        m = ModelFixture([message('search_music', {'query':'歌'})], [message('fetch_music',{'candidate_id':'a'},2)],
                         [message('generate_dance',{'track_id':TRACK},3),message('queue_dance',{'take_id':TAKE},4)],
                         [{'type':'text','text':'找到啦。'}])
        self.run_turn(m)
        self.resources.fetch_music.assert_called_once()
        self.resources.generate.assert_not_called()
        self.resources.take.assert_not_called()
        self.d.enqueue_speech.assert_called_once()
        self.assertEqual(self.d.enqueue_speech.call_args.args[0], '找到啦')

    def test_search_can_not_fetch_unreturned_candidate(self):
        self.resources.search_music.return_value = dict(status='ok', candidates=[{'candidate_id':'real'}])
        m = ModelFixture([message('search_music', {'query':'歌'})], [message('fetch_music',{'candidate_id':'fake'},2)], [{'type':'text','text':'没取到'}])
        self.run_turn(m)
        self.resources.fetch_music.assert_not_called()

    def test_list_dances_tool_asks_for_no_search_query(self):
        self.resources.list_dances.return_value = dict(status='ok',takes=[{'take_id':TAKE,'title':'Love Options'}])
        m = ModelFixture([message('list_dances', {})], [{'type':'text','text':'Love Options 能跳'}])
        self.run_turn(m)
        self.resources.list_dances.assert_called_once_with()
        self.resources.search_dances.assert_not_called()
        self.assertIn('Love Options',m.requests[1][0][-1]['content'][0]['content'])

    def test_resource_dance_list_is_playable_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as folder:
            r=Resources(Path(folder))
            take2='20261205T164250Z-cccccccccc'
            take3='20261205T164250Z-aaaaaaaaaa'
            rows=[dict(id=take2,status='ready',title='缺文件'),dict(id=TAKE,status='ready',title='Love Options'),
                  dict(id=take3,status='ready',title='love options'),dict(id=take3,status='failed',title='失败的舞')]
            with patch.object(r,'history',return_value=rows), patch('integrations.local_file', side_effect=[
                Failure('not_found','缺文件'), Path(folder), Path(folder)]):
                self.assertEqual([t['take_id'] for t in r.list_dances()['takes']],[TAKE])

    def test_late_tool_revoked_even_if_reenabled(self):
        def delayed(_):
            with self.d.lock:
                self.d.flags['dance'] = False
                self.d.versions['dance'] += 1
                self.d.flags['dance'] = True
                self.d.versions['dance'] += 1
            return {'title':'should not queue'}
        self.resources.take.side_effect = delayed
        r = self.d.call('queue_dance', {'take_id':TAKE}, self.d.epoch, self.d.context, self.d.versions.copy())
        self.assertEqual(r['status'], 'disabled')
        self.assertFalse(self.d.queue)

    def test_stop_keep_queue_reject_late_finish_and_program(self):
        self.resources.take.return_value = {'title':'Love Options'}
        self.d.call('queue_dance', {'take_id':TAKE}, self.d.epoch)
        self.d.output_event('output', 'heartbeat', {})
        self.d.edit_show('go')
        s = self.d.output_event('output', 'heartbeat', {})
        j = s['current']['id']
        self.assertFalse(self.d.output_event('other', 'heartbeat', {})['active'])
        self.d.push({'kind':'dance','title':'下一个'})
        self.d.stop()
        self.assertEqual(self.d.call('queue_dance', {'take_id':TAKE}, 0)['status'], 'cancelled')
        s = self.d.output_event('output', 'finish', {'id':j})
        self.assertIsNone(s['current'])
        self.assertTrue(s['hold'])
        self.assertEqual(len(self.d.queue), 1)
        self.d.hold=False
        self.assertEqual(self.d.output_event('output','heartbeat',{})['current']['title'],'下一个')

    def test_prepared_output_transfer_is_one_time_idle_only_and_reports_render(self):
        self.d.output_event('old','heartbeat',{'rendered_avatar':'001'})
        self.assertEqual(self.d.state()['rendered_avatar'], '001')
        ticket = self.d.prepare_output_transfer()['ticket']
        self.assertEqual(self.d.output_event('new','claim',{'ticket':'wrong'})['reason'], 'invalid_transfer')
        self.assertEqual(self.d.output, 'old')
        self.d.swap = {'id':'s', 'avatar_no':'101'}
        self.assertEqual(self.d.output_event('new','claim',{'ticket':ticket})['reason'], 'avatar_preloading')
        self.d.swap = None
        self.assertTrue(self.d.output_event('new','claim',{'ticket':ticket})['active'])
        self.assertIsNone(self.d.state()['rendered_avatar'])
        self.assertEqual(self.d.output_event('old','claim',{'ticket':ticket})['reason'], 'invalid_transfer')
        self.assertFalse(self.d.output_event('old','heartbeat',{'rendered_avatar':'001'})['active'])
        self.assertIsNone(self.d.state()['rendered_avatar'])
        self.d.output_event('new','heartbeat',{'rendered_avatar':'001'})
        self.assertEqual(self.d.state()['rendered_avatar'], '001')

    def test_idle_output_claim_excludes_old_output_and_refuses_on_air(self):
        self.d.push({'kind':'speech','title':'正在口播'})
        first = self.d.output_event('old','heartbeat',{})
        self.assertTrue(first['active'])
        self.assertFalse(self.d.output_event('new','heartbeat',{})['can_claim'])
        self.assertEqual(self.d.output_event('new','claim',{})['reason'],'program_playing')
        self.assertEqual(self.d.output,'old')
        self.d.output_event('old','finish',{'id':first['current']['id']})
        self.assertTrue(self.d.output_event('new','heartbeat',{})['can_claim'])
        self.assertTrue(self.d.output_event('new','claim',{})['active'])
        self.assertFalse(self.d.output_event('old','heartbeat',{})['active'])
        self.assertFalse(self.d.output_event('old','detach',{})['active'])
        self.assertEqual(self.d.output,'new')

    def test_speech_and_swap_defer_until_dance_boundary(self):
        with patch.dict(director.AVATARS, {'fixture': {'name':'测试白名单项（不实际装载）','live':True}}):
            self.d.push({'kind':'dance','take_id':TAKE,'title':'Love Options'})
            s = self.d.output_event('output','heartbeat',{})
            self.d.push({'kind':'speech','title':'等这首结束'})
            self.assertEqual(self.d.call('request_avatar', {'avatar_no':'fixture'}, self.d.epoch)['status'], 'pending_preload')
            swap = self.d.swap['id']
            ack = self.d.output_event('output','preloaded',{'id':swap,'ok':True})
            self.assertEqual(ack['avatar'],'001')
            self.assertEqual(ack['current']['kind'],'dance')
            done = self.d.output_event('output','finish',{'id':s['current']['id']})
            self.assertEqual(done['avatar'],'fixture')
            self.assertEqual(done['current']['kind'],'speech')

    def test_rundown_persists_fixed_slots_and_requires_cue(self):
        d = self.d
        intro = d.add_program({'kind':'speech','title':'开场','voice_id':'voice'})
        dance = d.add_program({'kind':'dance','title':'舞蹈','take_id':TAKE})
        hold = d.add_program({'kind':'hold','title':'互动'})
        d.edit_show('auto_next', True)
        self.assertIsNone(d.output_event('stage','heartbeat',{})['current'])
        d.edit_show('go')
        self.assertEqual(d.output_event('stage','heartbeat',{})['current']['id'],intro['id'])
        d.edit_show('next',hold['id'])
        self.assertEqual([r['title'] for r in d.program], ['开场','互动','舞蹈'])
        self.assertEqual(d.output_event('stage','finish',{'id':intro['id']})['current']['id'],hold['id'])
        self.assertEqual(d.output_event('stage','heartbeat',{})['current']['id'],hold['id'])
        self.assertEqual(intro['status'],'done')
        d.edit_show('go')
        self.assertEqual(d.output_event('stage','heartbeat',{})['current']['id'],dance['id'])
        self.assertEqual(hold['status'],'done')
        d.edit_show('replay',intro['id'])
        d.stop()
        saved = Director(d.data,gateway=self.gateway,resources=self.resources,song_review=self.song_review)
        try:
            self.assertEqual([r['status'] for r in saved.program],['done','done','stopped','pending'])
            self.assertEqual([r['title'] for r in saved.queue],['开场'])
            self.assertIsNone(saved.output_event('stage','heartbeat',{})['current'])
        finally:
            saved.pool.shutdown()

    def test_same_reconnect_event_deduplicated(self):
        e=event()
        self.assertEqual(self.d.ingest(e),'accepted')
        self.assertEqual(self.d.ingest(e),'duplicate')
        self.assertEqual(len(self.d.pending),1)

    def test_tool_results_survive_followup_gateway_error(self):
        self.resources.take.return_value = {'title':'Love Options'}
        m = ModelFixture([message('queue_dance',{'take_id':TAKE})],Failure('timeout','timed out'))
        with self.assertRaises(Failure):
            self.run_turn(m)
        self.assertEqual(len(self.d.messages),3)
        self.assertEqual(self.d.messages[-1]['content'][0]['type'],'tool_result')

    def test_post_guard_and_context_reset(self):
        self.d.push({'kind':'dance','title':'preserve'})
        self.d.messages.append({'role':'user','content':'test'})
        with Server(('127.0.0.1',0), self.d) as s:
            t = Thread(target=s.serve_forever,daemon=True); t.start()
            try:
                def post(origin):
                    return request.urlopen(request.Request(s.origin+'/api/control', data=b'{"action":"reset"}',
                        headers={'Origin':origin,'X-Live-Key':s.token,'Content-Type':'application/json'}))
                with self.assertRaises(error.HTTPError) as e:
                    post('https://invalid.example')
                self.assertEqual(e.exception.code,403)
                with post(s.origin) as r:
                    self.assertEqual(r.status,200)
                self.assertFalse(self.d.messages)
                self.assertEqual(len(self.d.queue),1)
            finally:
                s.shutdown();t.join()


def spider(kind='ChatMessage', action=None):
    raw=dict(common=dict(method='Webcast'+kind,msg_id='100',room_id='200',create_time=str(int(time.time()))), user=dict(nickname='考拉',id='私密字段'), content='嗨')
    if action is not None:
        raw['action']=action
    return json.dumps(raw, ensure_ascii=False).encode()+b'\n'


class TestSources(unittest.TestCase):
    def test_spider_extract_only_required_fields(self):
        self.assertEqual(set(parse_spider(spider())), {'kind','text','id','room','nick','at','source'})
        self.assertEqual(parse_spider(spider('MemberMessage',1))['kind'],'entry')
        self.assertIsNone(parse_spider(spider('MemberMessage',2)))
        self.assertIsNone(parse_spider(spider('GiftMessage')))
        self.assertIsNone(parse_spider(b'2026-12-06 15:00:00.0'))

    def test_spider_tail_ignores_history_and_reads_append(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'live.test.json'
            p.write_bytes(spider('GiftMessage'))
            stop,ready,received=Event(),Event(),Event()
            events=[]
            def accept(x):
                events.append(x);received.set()
            thread=Thread(target=tail,args=(p,accept,stop,lambda _:ready.set()),daemon=True)
            thread.start()
            try:
                self.assertTrue(ready.wait(2))
                self.assertFalse(events)
                with p.open('ab') as out:
                    out.write(spider('MemberMessage',1))
                self.assertTrue(received.wait(2))
                self.assertEqual(events[0]['kind'],'entry')
            finally:
                stop.set();thread.join(2)

    def test_spider_tail_reads_new_message_before_first_poll(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / 'live.test.json'
            p.write_bytes(spider())
            before = tail_start(p)
            with p.open('ab') as out:
                out.write(spider('MemberMessage', 1))
            stop = Event()
            events = []
            def on_event(x):
                events.append(x['kind'])
                stop.set()
            thread = Thread(target=tail, args=(p, on_event, stop, lambda _: None),
                            kwargs={'start': before}, daemon=True)
            thread.start()
            try:
                self.assertTrue(stop.wait(2))
                self.assertEqual(events, ['entry'])
            finally:
                stop.set()
                thread.join(2)

    def test_music_empty_vs_parse_failure_vs_timeout(self):
        with tempfile.TemporaryDirectory() as root:
            r=Resources(Path(root))
            with patch('integrations.http',return_value=('<div class="no-results">未找到符合条件的资源</div>'.encode(),'text/html')):
                self.assertEqual(r.search_music('好歌')['status'],'not_found')
            for text in ('<div>格式变了</div>', '<div class="search-error">失败</div><div class="no-results">未找到符合条件的资源</div>'):
                with patch('integrations.http',return_value=(text.encode(),'text/html')):
                    self.assertIn(r.search_music('好歌')['status'], ('parse_error', 'upstream_error'))
            with patch('integrations.http',side_effect=Failure('timeout','超时')):
                self.assertEqual(r.search_music('好歌')['status'], 'timeout')

    def test_music_preview_refuses_before_download(self):
        with tempfile.TemporaryDirectory() as root:
            r=Resources(Path(root)); (Path(root)/'assets/music').mkdir(parents=True)
            r.candidates['test']={'id':'10','source':'qq','duration':'121','name':'Sample song'}
            with patch('integrations.DANCE', Path(root)),patch('integrations.json_http',return_value={'valid':True,'preview_only':True}),patch('integrations.http',return_value=(b'[00:05.25] First line','text/plain')) as dl:
                with self.assertRaisesRegex(Failure,'试听'):
                    r.fetch_music('test',nullcontext)
                self.assertEqual(dl.call_count,1)
                self.assertIn('/music/lyric?',dl.call_args.args[0])

    def test_music_reports_missing_lyrics_without_downloading(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root); r=Resources(base); (base/'assets/music').mkdir(parents=True)
            r.candidates['test']={'id':'10','source':'qq','duration':'121','name':'Sample song'}
            with patch('integrations.DANCE',base),patch('integrations.json_http') as inspect,patch('integrations.http',return_value=('纯音乐'.encode(),'text/plain')) as http:
                result=r.fetch_music('test',nullcontext)
            inspect.assert_not_called()
            self.assertEqual(result['status'],'lyrics_required')
            self.assertIs(result['has_lyrics'],False)
            self.assertNotIn('track_id',result)
            self.assertIn('/music/lyric?',http.call_args.args[0])
            self.assertEqual(http.call_count,1)
            self.assertFalse(list((base/'assets/music').rglob('*.m4a')))

    def test_music_import_keeps_source_bytes_and_lyrics(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root); r=Resources(base); (base/'assets/music').mkdir(parents=True)
            r.candidates['test']={'id':'10','source':'qq','duration':'121','name':'Sample song','extra':'{"quality":"lossless"}'}
            def ff(args, **kwargs):
                self.assertEqual(args[-3:], ['-f','null','-'])
                self.assertNotIn('-c:a', args)
                return unittest.mock.Mock(stdout=b'out_time_us=121000000\n',
                                          stderr=b"Input #0, mp3, from 'input':\n", returncode=0)
            import hashlib
            tid=hashlib.sha256(b'live-director/test/Sample song.mp3').hexdigest()[:12]
            r.session=lambda:{'tracks':[{'id':tid}]}
            with patch('integrations.DANCE',base),patch('integrations.ffmpeg',return_value='ffmpeg'),patch('integrations.json_http',return_value={'valid':True,'preview_only':False}) as get,patch('integrations.http',side_effect=[(b'[00:05.250] First line','text/plain'),(b'music','audio/mpeg')]) as http,patch('integrations.subprocess.run',side_effect=ff):
                result=r.fetch_music('test',nullcontext)
                self.assertEqual(result['track_id'],tid)
                song=base/'assets/music/live-director/test/Sample song.mp3'
                self.assertEqual(song.read_bytes(), b'music')
                self.assertEqual(song.with_suffix('.lrc').read_bytes(), b'[00:05.250] First line\n')
                self.assertIn('/music/lyric?', http.call_args_list[0].args[0])
                self.assertIn('/music/download?', http.call_args_list[1].args[0])
                self.assertEqual(r.fetch_music('test',nullcontext)['status'],'existing')
                self.assertEqual(http.call_count,2)
                self.assertEqual(get.call_count,1)
                self.assertIn('/music/inspect?',get.call_args.args[0])
                for url in (get.call_args.args[0], http.call_args_list[1].args[0]):
                    params = parse_qs(urlsplit(url).query)
                    self.assertEqual(params['quality'], ['standard'])
                    self.assertEqual(params['source'], ['qq'])
                    self.assertEqual(params['id'], ['10'])

    def test_reuses_legacy_m4a_with_its_original_track_id(self):
        import hashlib
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)
            r=Resources(base)
            rel='live-director/test/Sample song.m4a'
            song=base/'assets/music'/rel
            song.parent.mkdir(parents=True)
            song.write_bytes(b'existing audio')
            song.with_suffix('.lrc').write_bytes(b'[00:05.250] First line\n')
            tid=hashlib.sha256(rel.encode()).hexdigest()[:12]
            r.session=lambda:{'tracks':[{'id':tid}]}
            r.candidates['test']={'id':'10','source':'qq','duration':'121','name':'Sample song'}
            with patch('integrations.DANCE',base),patch('integrations.http') as upstream:
                result=r.fetch_music('test',nullcontext)
            self.assertEqual((result['status'],result['track_id']),('existing',tid))
            self.assertEqual(song.read_bytes(),b'existing audio')
            upstream.assert_not_called()

    def test_generate_does_not_resubmit_or_auto_queue(self):
        with tempfile.TemporaryDirectory() as root:
            r=Resources(Path(root))
            r.session=lambda:{'token':'fake','tracks':[{'id':TRACK}]}
            r.history=lambda:[]
            with patch('integrations.json_http',side_effect=[{'id':TAKE},{'id':TAKE,'status':'choreographing'}]) as call:
                self.assertEqual(r.generate(TRACK,nullcontext),{'status':'submitted','job_id':TAKE})
                self.assertEqual(r.generate(TRACK,nullcontext),{'status':'in_flight','job_id':TAKE})
                self.assertEqual(sum('/compose' in a.args[0] for a in call.call_args_list),1)
                self.assertEqual(call.call_args_list[0].kwargs['body'],{'track_id':TRACK})

    def test_generate_timeout_is_locked_across_restart(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)
            r=Resources(path); r.session=lambda:{'token':'fake','tracks':[{'id':TRACK}]}; r.history=lambda:[]
            with patch('integrations.json_http',side_effect=Failure('timeout','time')):
                with self.assertRaises(Failure):r.generate(TRACK,nullcontext)
            r=Resources(path);r.history=lambda:[]
            with patch('integrations.json_http') as call:
                with self.assertRaisesRegex(Failure,'锁定重试'):r.generate(TRACK,nullcontext)
                call.assert_not_called()

    def test_wire_model_id_and_tool_result_envelope(self):
        with patch.dict('os.environ',{'MULTI_BASE_URL':'https://example.invalid/v1','MULTI_API_KEY':'fake'},clear=False):
            g=Gateway()
            with patch('integrations.json_http',return_value={'content':[{'type':'text','text':'ok'}]}) as send:
                msg=[{'role':'user','content':[{'type':'tool_result','tool_use_id':'abc','content':'ok'}]}]
                g.reply(msg,'system',[spec('list_avatars')]); call=send.call_args
                self.assertEqual(call.args[0],'https://example.invalid/v1/messages')
                self.assertEqual(call.kwargs['body']['model'],MODEL)
                self.assertEqual(call.kwargs['body']['messages'],msg)
                self.assertEqual(call.kwargs['headers']['anthropic-version'],'2023-06-01')


if __name__ == '__main__':
    unittest.main()
