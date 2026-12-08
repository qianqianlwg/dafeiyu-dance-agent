import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from src.dance.channel import DanceChannels
from src.dance.provider import ScoreSubmission
from src.dance.service import DanceService
from src.dance.storage import dump, read
from src.dance.text_provider import BBMusicText, ChannelFailure, ChannelRefusal


class ChannelStreamTests(TestCase):
    def run_stream(self, stream):
        def handler(request):
            data = json.loads(request.content)
            self.assertTrue(data['stream'])
            self.assertTrue(request.url.path.endswith('/v1/responses'))
            self.assertEqual(data['input'], [{'role':'user','content':'test'}])
            self.assertFalse(data['store'])
            self.assertEqual(data['model'], 'gpt-6.2-sol')
            return httpx.Response(200, headers={'content-type':'text/event-stream'}, stream=stream)
        client = httpx.AsyncClient
        provider = BBMusicText('fake', first_timeout=.1, total_timeout=1)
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
        self.fallback = self.channel('ORCA')
        self.path = self.root/'channels.json'
        self.channels = DanceChannels(self.primary, self.fallback, self.path)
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
        self.assertEqual(self.channels.failures, 0)
        self.assertEqual(read(path/'receipts/attempt-01.json')['outcome'], 'first_visible_timeout')
        with self.assertRaises(ChannelRefusal):
            self.run_job()
        self.assertEqual(self.calls, ['BB','BB','BB'])
        self.assertEqual(self.channels.failures, 0)

    def test_two_failures_use_fallback_and_fifth_promotes_across_restart(self):
        self.primary.steps = [ChannelFailure('HTTP 502') for _ in range(5)]
        self.fallback.steps = [None]*4
        self.run_job()
        self.run_job()
        self.assertEqual(self.calls, ['BB','BB','ORCA']*2)
        folder = self.run_job()
        self.assertTrue(read(folder/'receipts/attempt-01.json')['promotedFallback'])
        self.assertEqual(self.calls[-2:], ['BB','ORCA'])
        self.channels.observe(self.primary, failed=False)  # Previously dispatched call finished late.
        self.service.channels = DanceChannels(self.primary, self.fallback, self.path)
        self.run_job()
        self.assertEqual(self.calls[-1], 'ORCA')
        self.assertEqual(self.calls.count('BB'), 5)

    def test_fallback_retries_open_timeout_once_even_after_promotion(self):
        failure = lambda: ChannelFailure('timeout', 'first_visible_timeout')
        self.primary.steps = [failure(), failure()]
        self.fallback.steps = [failure(), None]
        folder = self.run_job()
        self.assertEqual(self.calls, ['BB', 'BB', 'ORCA', 'ORCA'])
        self.assertEqual(read(folder/'receipts/attempt-04.json')['task'], 'ORCA 开流超时重试')
        for _ in range(3):
            self.channels.observe(self.primary, failed=True)
        self.fallback.steps = [failure(), failure()]
        with self.assertRaises(ChannelFailure):
            self.run_job()
        self.assertEqual(self.calls, ['BB', 'BB', 'ORCA', 'ORCA', 'ORCA', 'ORCA'])
