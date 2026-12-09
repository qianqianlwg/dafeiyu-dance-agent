import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import wave

import integrations as i


def pcm(rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as audio:
        audio.setparams((1, 2, rate, 0, 'NONE', ''))
        audio.writeframes(b'\x00\x01'*2400)
    return buf.getvalue()


class SpeechTest(unittest.TestCase):
    def setUp(self):
        self.output = Path(self.enterContext(TemporaryDirectory()))/'speech.wav'
        self.config = self.output.with_name('tts.env')
        self.enterContext(patch.object(i, 'TTS_CONFIG', self.config))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.send = self.enterContext(patch.object(i, 'http', return_value=(pcm(), 'audio/wav')))
        self.piper = self.enterContext(patch.object(i, 'synth_piper', side_effect=lambda text, path: path.write_bytes(pcm())))
        self.notice = Mock()
        self.endpoint = ('http://127.0.0.1:10080/speech', 'local-test-token')
        self.session = Mock()
        self.session.endpoint.return_value = self.endpoint

    def synth(self, **kwargs):
        return i.synth('下一首是 Love Options。', self.output, on_fallback=self.notice, feiyu=self.session, **kwargs)

    def test_default_feiyu_only_sends_text_and_budget_to_loopback(self):
        self.assertEqual(self.synth(), 'feiyu')
        self.send.assert_called_once_with(self.endpoint[0], body={'text': '下一首是 Love Options。', 'budget_seconds': 6.},
            headers={'Authorization': 'Bearer local-test-token'}, timeout=6.1, limit=6_000_000, local=True)
        self.assertEqual(self.output.read_bytes(), pcm())
        self.piper.assert_not_called()
        self.notice.assert_not_called()

    def test_legacy_config_migrates_without_cloud_call(self):
        self.config.write_text('LIVE_TTS_PROVIDER=mimo\nMIMO_API_KEY=unused-stale\n', encoding='utf-8')
        self.assertEqual(self.synth(), 'feiyu')
        self.send.assert_called_once()
        self.assertNotIn('unused-stale', str(self.send.call_args))

    def test_busy_timeout_and_corrupt_wav_each_fall_back_once(self):
        for err in ('http_429', 'http_408', 'timeout', 'offline', 'invalid_audio'):
            with self.subTest(err=err):
                self.send.reset_mock(); self.piper.reset_mock(); self.notice.reset_mock()
                self.send.side_effect = None if err == 'invalid_audio' else i.Failure(err, 'ignored')
                self.send.return_value = (pcm()[:-1], 'audio/wav')
                self.assertEqual(self.synth(), 'piper')
                self.send.assert_called_once()
                self.piper.assert_called_once()
                self.notice.assert_called_once_with(err)

    def test_not_ready_falls_back_without_http(self):
        self.session.endpoint.return_value = None
        self.assertEqual(self.synth(), 'piper')
        self.send.assert_not_called()
        self.notice.assert_called_once_with('feiyu_not_ready')

    def test_piper_override_does_not_start_feiyu(self):
        self.config.write_text('LIVE_TTS_PROVIDER=feiyu\n', encoding='utf-8')
        os.environ['LIVE_TTS_PROVIDER'] = 'piper'
        self.assertEqual(self.synth(), 'piper')
        self.session.endpoint.assert_not_called()
        self.send.assert_not_called()
        self.notice.assert_not_called()

    def test_expired_before_synthesis_aborts_both_providers(self):
        with patch.object(i.time, 'time', return_value=20), self.assertRaisesRegex(i.Failure, '过期'):
            self.synth(deadline=19)
        self.send.assert_not_called()
        self.piper.assert_not_called()

    def test_upstream_receives_remaining_budget_not_full_six_seconds(self):
        with patch.object(i.time, 'time', return_value=20):
            self.assertEqual(self.synth(deadline=22), 'feiyu')
        self.assertAlmostEqual(self.send.call_args.kwargs['body']['budget_seconds'], 1.65)

    def test_wav_arriving_after_deadline_is_not_published_or_retried(self):
        with patch.object(i.time, 'time', side_effect=[20, 20, 23, 23]), self.assertRaisesRegex(i.Failure, '过期'):
            self.synth(deadline=22)
        self.assertFalse(self.output.exists())
        self.piper.assert_not_called()
