"""Broadcast safety tests: no provider requests, audio playback, or public sends."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from broadcast_review import ALLOW, BLOCK, UNCERTAIN, UNAVAILABLE, BroadcastReview
from director import Director, spec
from integrations import UNKNOWN, Gateway, atomic_json, inspect_lrc
from test_live import TAKE, event, message

LRC = b'[00:10] first dance\n[00:25] second dance\n[00:50] third dance\n[01:30] last dance\n'
UNSAFE_LRC = LRC.replace(b'last dance', b'explicit lyric')


class BroadcastReviewTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root/'runtime'
        self.track = self.root/'assets/music'/'小舞曲.mp3'
        self.track.parent.mkdir(parents=True)
        self.track.write_bytes(b'dummy full recording')
        self.track.with_suffix('.lrc').write_bytes(LRC)
        self.track_id = hashlib.sha256(self.track.name.encode()).hexdigest()[:12]
        self.take = self.root/'assets/runs'/TAKE
        self.take.mkdir(parents=True)
        self.clip = self.take/'audio.m4a'
        self.clip.write_bytes(b'dummy clip')
        atomic_json(self.take/'snapshot.json', dict(trackId=self.track_id, sourceHash=hashlib.sha256(self.track.read_bytes()).hexdigest()))
        self.record = dict(title='小舞曲', artist='公开艺名', start=8, duration=30, sourceSeconds=120)
        for module in ('integrations', 'song_review', 'music_artwork'):
            p = patch(f'{module}.DANCE', self.root)
            p.start()
            self.addCleanup(p.stop)
        self.gateway = Mock(configured=True, key=None)
        self.gateway.review.return_value = 'ALLOW'
        self.gateway.reply.return_value = [{'type': 'text', 'text': '在呢'}]
        self.director = self.make_director()

    def make_director(self):
        d = Director(self.data, gateway=self.gateway, speech=Mock())
        self.addCleanup(d.pool.shutdown)
        d.enqueue_speech = Mock(return_value=True)
        return d

    def test_local_contact_information_and_insults_do_not_reach_reviewer(self):
        review = self.director.review
        for value in ('号码是１３８ ００００ ００００', '住址：桂花路 3号', '邮箱 demo@example.org',
                      '傻。\u200b逼', 'password = secret123'):
            self.assertEqual(review.reply(value), BLOCK)
        self.gateway.review.assert_not_called()

    def test_only_risky_version_markers_are_blocked_not_version_type(self):
        review = self.director.review
        self.assertEqual(review.song(dict(title='小舞曲（诈骗引流版）'), UNKNOWN, 120), BLOCK)
        self.gateway.review.assert_not_called()
        self.assertEqual(review.song(dict(title='小舞曲（现场翻唱）'), UNKNOWN, 120), ALLOW)
        self.assertEqual(review.song(dict(title='小舞曲（内部泄露版）'), UNKNOWN, 120), ALLOW)
        self.assertEqual(self.gateway.review.call_count, 2)
        self.assertEqual(review.reply('这是 2026-12-09 的现场版'), ALLOW)

    def test_reply_semantic_review_fails_closed_on_timeout_or_unexpected_verdict(self):
        review = self.director.review
        self.gateway.review.side_effect = ['BLOCK', 'UNSURE', 'ALLOW please', RuntimeError(), 'ALLOW']
        for expected in (BLOCK, UNCERTAIN, UNAVAILABLE, UNAVAILABLE, ALLOW):
            self.assertEqual(review.reply('这是一条候选回复'), expected)

    def test_unsafe_speech_is_not_spoken_or_shown_on_stage(self):
        d = self.director
        self.gateway.reply.return_value = [{'type': 'text', 'text': '她今天住哪我知道'}]
        self.gateway.review.return_value = 'BLOCK'
        d.turn([event('entry')], [], [], d.epoch, d.context, d.versions.copy())
        d.enqueue_speech.assert_not_called()
        self.assertIsNone(d.stage()['audience']['reply'])
        self.assertFalse(any(x['kind'] == 'reply' for x in d.logs))
        self.gateway.review.return_value = 'ALLOW'
        self.gateway.reply.return_value = [{'type': 'text', 'text': '来啦'}]
        d.turn([event('entry')], [], [], d.epoch, d.context, d.versions.copy())
        d.enqueue_speech.assert_called_once()
        self.assertEqual(d.stage()['audience']['reply']['text'], '来啦')

    def test_blocked_public_reply_is_not_routed_to_speech_or_outbox(self):
        d = self.director
        self.gateway.review.return_value = 'UNSURE'
        self.gateway.reply.side_effect = [
            [message('submit_barrage', {'text': '她家的事情大家都知道'})],
            [{'type': 'text', 'text': '另走口播继续说'}],
        ]
        with patch.object(d.barrage, 'submit') as outbox:
            d.turn([event()], [], [spec('submit_barrage')], d.epoch, d.context, d.versions.copy())
            outbox.assert_not_called()
        self.gateway.review.assert_called_once()
        d.enqueue_speech.assert_not_called()
        self.assertIsNone(d.stage()['audience']['reply'])

    def test_reviewer_request_has_no_director_history_or_tools(self):
        response = dict(stop_reason='end_turn', content=[dict(type='text', text='ALLOW')])
        with patch('integrations.json_http', return_value=response) as http:
            g = Gateway.__new__(Gateway)
            g.url, g.key, g.configured = 'https://example.invalid/v1/messages', 'fixture', True
            self.assertEqual(BroadcastReview(g.review).reply('来啦'), ALLOW)
            payload = http.call_args.kwargs['body']
            self.assertNotIn('tools', payload)
            self.assertEqual(json.loads(payload['messages'][0]['content']), dict(kind='reply', text='来啦'))
            self.assertEqual(http.call_args.kwargs['timeout'], 8)
            response['stop_reason'] = 'tool_use'
            self.assertEqual(BroadcastReview(g.review).reply('来啦'), UNAVAILABLE)

    def test_missing_lyrics_do_not_automatically_block_a_song(self):
        d = self.director
        self.track.with_suffix('.lrc').unlink()
        with patch.object(d.resources, 'take', return_value=self.record):
            result = d.call('queue_dance', {'take_id': TAKE}, d.epoch, d.context)
        self.assertEqual(result['status'], 'queued')
        self.assertTrue(d.queue)
        payload = json.loads(self.gateway.review.call_args.args[0][0]['content'])
        self.assertIsNone(payload['lyrics'])
        self.assertEqual(payload['recording']['artist'], '公开艺名')
        self.assertEqual(d.song_review.lyrics(TAKE)['lines'], [])

    def test_unsure_about_specific_recording_blocks_automatic_queue(self):
        d = self.director
        self.gateway.review.return_value = 'UNSURE'
        with patch.object(d.resources, 'take', return_value=self.record):
            result = d.call('queue_dance', {'take_id': TAKE}, d.epoch, d.context)
        self.assertEqual(result['status'], 'song_review_required')
        self.assertFalse(d.queue)

    def test_remote_fetch_reviews_lyrics_before_audio_inspection_or_import(self):
        d = self.director
        d.resources.candidates['fixture'] = dict(id='100', source='qq', name='小舞曲', artist='公开艺名', duration='120')
        self.gateway.review.return_value = 'BLOCK'
        with patch.object(d.resources, '_lyrics', return_value=inspect_lrc(UNSAFE_LRC, 120)), patch('integrations.json_http') as http:
            out = d.call('fetch_music', {'candidate_id': 'fixture'}, d.epoch)
        self.assertEqual(out['status'], 'song_not_suitable')
        http.assert_not_called()
        self.assertFalse((self.track.parent/'live-director').exists())
        payload = json.loads(self.gateway.review.call_args.args[0][0]['content'])
        self.assertIn('explicit lyric', payload['lyrics'])
        self.assertEqual(payload['recording']['artist'], '公开艺名')

    def test_choreography_reviews_before_write_ahead_journal_or_submit(self):
        d = self.director
        d.flags['generate'] = True
        self.gateway.review.return_value = 'UNSURE'
        with patch.object(d.resources, 'history', return_value=[]), patch.object(d.resources, 'session', return_value={
                'token': 'fixture', 'tracks': [dict(id=self.track_id, title='小舞曲', duration=120)]}), patch('integrations.json_http') as http:
            out = d.call('generate_dance', {'track_id': self.track_id}, d.epoch)
        self.assertEqual(out['status'], 'song_review_required')
        self.assertFalse(d.resources.jobs_file.exists())
        http.assert_not_called()

    def test_vetted_lyrics_are_pinned_and_changed_audio_cannot_start(self):
        d = self.director
        with patch.object(d.resources, 'take', return_value=self.record):
            self.assertEqual(d.call('queue_dance', {'take_id': TAKE}, d.epoch, d.context)['status'], 'queued')
        projection = d.song_review.lyrics(TAKE)
        self.assertEqual([r['text'] for r in projection['lines']], ['first dance', 'second dance'])
        self.track.with_suffix('.lrc').write_bytes(b'[00:10] unreviewed replacement')
        self.assertEqual(d.song_review.lyrics(TAKE), projection)
        self.clip.write_bytes(b'audio changed after review')
        self.assertEqual(d.song_review.lyrics(TAKE)['lines'], [])
        d.auto_next = d.program_started = True
        state = d.output_event('test', 'heartbeat', {})
        self.assertIsNone(state['current'])
        self.assertEqual(d.program[0]['status'], 'failed')

    def test_legacy_and_hand_arranged_rundown_still_work_without_a_reviewer(self):
        d = self.director
        old = d.add_program(dict(kind='dance', title='小舞曲', take_id=TAKE, source='viewer'))
        d = self.make_director()
        self.assertEqual(d.queue[0]['id'], old['id'])
        d.auto_next = d.program_started = True
        self.assertEqual(d.output_event('stage', 'heartbeat', {})['current']['take_id'], TAKE)
        other = '20261207T111111Z-b2044486b9'
        with patch.object(d.resources, 'take', return_value=self.record):
            result = d.call('queue_dance', {'take_id': other}, d.epoch, manual_plan=True)
        self.assertEqual(result['status'], 'queued')
        self.gateway.review.assert_not_called()

    def test_unreviewed_subtitle_is_screened_without_blocking_the_dance(self):
        d = self.director
        old = d.add_program(dict(kind='dance', title='小舞曲', take_id=TAKE, source='viewer'))
        d.auto_next = d.program_started = True
        self.gateway.review.return_value = 'BLOCK'
        with patch('song_review.source_caption', return_value=dict(status='ok', lines=[dict(text='可疑片段')])):
            self.assertEqual(d.song_review.lyrics(TAKE)['lines'], [])
        self.assertEqual(d.output_event('stage', 'heartbeat', {})['current']['id'], old['id'])
