import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from src.dance.channel import DanceChannels
from src.dance.provider import ScoreSubmission
from src.dance.service import DanceService, RetryBudgetExhausted
from src.dance.storage import dump, read
from src.dance.text_provider import BBMusicText, ChannelFailure, ChannelRefusal


class ChannelStreamTests(TestCase):
    def run_stream(self, stream, token_limit=.2):
        def handler(request):
            data = json.loads(request.content)
            self.assertTrue(data['stream'])
            self.assertTrue(request.url.path.endswith('/v1/responses'))
            self.assertEqual(data['input'], [{'role':'user','content':'test'}])
            self.assertFalse(data['store'])
            self.assertEqual(data['model'], 'gpt-6.2-sol')
            return httpx.Response(200, headers={'content-type':'text/event-stream'}, stream=stream)
        client = httpx.AsyncClient
        provider = BBMusicText('fake', first_timeout=.1, first_token_timeout=token_limit, total_timeout=1)
        self.audit = {}
        with patch('src.dance.text_provider.httpx.AsyncClient',
                   side_effect=lambda **kw: client(transport=httpx.MockTransport(handler), **kw)):
            return provider([{'text':'test'}], None, self.audit, lambda: None, lambda text: None)

    def test_headers_role_and_heartbeat_do_not_reset_open_deadline(self):
        class Idle(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.created","response":{"model":"gpt-6.2-sol"}}\n\n'
                while True:
                    await asyncio.sleep(.02)
                    yield b': heartbeat\n\n'
        with self.assertRaises(ChannelFailure) as e:
            self.run_stream(Idle())
        self.assertEqual(e.exception.outcome, 'first_visible_timeout')
        self.assertIn('headers', self.audit['timing']['atMs'])
        self.assertNotIn('firstVisible', self.audit['timing']['atMs'])

    def test_reasoning_opens_stream_but_does_not_satisfy_first_token_deadline(self):
        class Thinking(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.reasoning_summary_text.delta","delta":"thinking"}\n\n'
                await asyncio.sleep(.35)
                yield b'data: {"type":"response.output_text.delta","delta":"late"}\n\n'
        with self.assertRaises(ChannelFailure) as e:
            self.run_stream(Thinking())
        self.assertEqual(e.exception.outcome, 'first_token_timeout')
        marks = self.audit['timing']['atMs']
        self.assertIn('streamOpened', marks)
        self.assertNotIn('firstVisible', marks)

    def test_first_token_switches_from_token_deadline_to_total_deadline(self):
        class ThinkingThenText(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"type":"response.reasoning_summary_text.delta","delta":"thinking"}\n\n'
                yield b'data: {"type":"response.output_text.delta","delta":"{}"}\n\n'
                await asyncio.sleep(.3)
                yield b'data: {"type":"response.completed","response":{"model":"gpt-6.2-sol","status":"completed"}}\n\n'
        self.assertEqual(self.run_stream(ThinkingThenText()).args, {})
        self.assertIn('firstVisible', self.audit['timing']['atMs'])
        self.assertGreaterEqual(self.audit['timing']['atMs']['end'], 250)

    def test_stream_collects_body_usage_and_model(self):
        class Complete(httpx.AsyncByteStream):
            async def __aiter__(self):
                for chunk in [dict(type='response.created',response={'model':'gpt-6.2-sol'}),
                              dict(type='response.output_text.delta',delta='{"ok":true}'),
                              dict(type='response.completed',response=dict(model='gpt-6.2-sol',status='completed',
                                   usage={'input_tokens':100,'input_tokens_details':{'cached_tokens':40}}))]:
                    yield ('data: ' + json.dumps(chunk) + '\n\n').encode()
                yield b'data: [DONE]\n\n'
        self.assertEqual(self.run_stream(Complete()).args, {'ok':True})
        self.assertEqual(self.audit['usageMetadata']['cachedContentTokenCount'], 40)
        self.assertEqual(self.audit['returnedModel'], 'gpt-6.2-sol')


    def test_policy_refusal_inside_terminal_response_is_not_a_channel_failure(self):
        class Refused(httpx.AsyncByteStream):
            async def __aiter__(self):
                event = dict(type='response.completed', response=dict(model='gpt-6.2-sol', status='completed',
                    output=[dict(type='message', content=[dict(type='refusal', refusal='Policy refusal')])]))
                yield ('data: ' + json.dumps(event) + '\n\n').encode()
        with self.assertRaises(ChannelRefusal):
            self.run_stream(Refused())


class ChannelRoutingTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls = []
        self.primary = self.channel('BB')
        self.fallback = self.channel('APIPaths')
        self.channels = DanceChannels(self.primary, self.fallback)
        self.service = DanceService(self.primary, prompt={}, assets=self.root, channels=self.channels)
        self.addCleanup(self.service.executor.shutdown)
        self.n = 0

    def channel(self, label):
        calls = self.calls
        class Fake:
            model = 'gpt-6.2-sol'
            thinking = 'LOW'
            key = 'fake'
            steps = []
            def __call__(self, *args, **kwargs):
                calls.append(label)
                result = self.steps.pop(0)
                if isinstance(result, Exception):
                    raise result
                return ScoreSubmission({'ok': True}, None)
        provider = Fake()
        provider.label = label
        provider.steps = []
        return provider

    def run_job(self):
        self.n += 1
        folder = self.root / str(self.n)
        dump(folder/'record.json', {'events':[]})
        (folder/'music-timeline.txt').write_text('timeline')
        with patch('src.dance.service.score_tool') as tool:
            tool.return_value.invoke.side_effect = lambda raw: raw
            self.service._compose_score(folder,[{'text':'music'}],[],100,None,None)
        return folder

    def test_retry_success_and_refusal(self):
        self.primary.steps = [ChannelFailure('timeout', 'first_visible_timeout'), None, ChannelRefusal('policy')]
        path = self.run_job()
        self.assertEqual(self.calls, ['BB','BB'])
        self.assertEqual(read(path/'receipts/attempt-01.json')['outcome'], 'first_visible_timeout')
        with self.assertRaises(ChannelRefusal):
            self.run_job()
        self.assertEqual(self.calls, ['BB','BB','BB'])

    def test_two_failures_use_apipaths_once_and_next_song_starts_on_bb(self):
        open_timeout = ChannelFailure('open timeout', 'first_visible_timeout')
        token_timeout = ChannelFailure('token timeout', 'first_token_timeout')
        self.primary.steps = [open_timeout, token_timeout, None]
        self.fallback.steps = [None]
        folder = self.run_job()
        self.assertEqual(self.calls, ['BB', 'BB', 'APIPaths'])
        self.assertEqual(read(folder/'receipts/attempt-02.json')['outcome'], 'first_token_timeout')
        self.assertEqual(read(folder/'receipts/attempt-03.json')['outcome'], 'accepted')
        self.run_job()
        self.assertEqual(self.calls[-1], 'BB')

    def test_failed_final_attempt_has_no_fourth_call_and_keeps_technical_receipt(self):
        self.primary.steps = [ChannelFailure('HTTP 502'), ChannelFailure('HTTP 502')]
        self.fallback.steps = [ChannelFailure('APIPaths 30 秒内未收到首个正文 token', 'first_token_timeout')]
        with self.assertRaises(RetryBudgetExhausted):
            self.run_job()
        self.assertEqual(self.calls, ['BB', 'BB', 'APIPaths'])
        receipt = read(self.root/str(self.n)/'receipts/attempt-03.json')
        self.assertEqual(receipt['outcome'], 'first_token_timeout')
        self.assertEqual(receipt['provider'], 'APIPaths')

    def test_run_marks_retry_failure_for_live_room(self):
        folder = self.root/'test'
        song = self.root/'song.wav'
        song.write_bytes(b'fixture')
        from src.dance.storage import sha
        dump(folder/'record.json', {'events':[]})
        dump(folder/'snapshot.json', {'sourceHash':sha(song)})
        self.service.provider.timeline = lambda *a: 'music'
        self.service.prompt = {'shared':'', 'selection':{}, 'output':{}, 'fields':{'move':{'sound':''}}}
        with patch('src.dance.service.prompt_blocks', return_value=('prompt','task')), \
             patch.object(self.service, '_compose_score', side_effect=RetryBudgetExhausted('APIPaths timeout')):
            self.service._run(folder, song, [], 100, None, 'v1')
        record = read(folder/'record.json')
        self.assertEqual((record['status'], record['error'], record['publicMessage']),
                         ('failed', 'APIPaths timeout', '显卡负载过高，请重试'))
