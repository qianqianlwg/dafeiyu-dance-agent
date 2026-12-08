import base64
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import wave

import integrations as i


def pcm():
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as out:
        out.setparams((1, 2, 24000, 0, 'NONE', ''))
        out.writeframes(b'\x01\x00' * 240)
    return buf.getvalue()


def response(audio):
    return {'choices': [{'message': {'audio': {'data': base64.b64encode(audio).decode()}}}]}


class SpeechTest(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.output = Path(temp) / 'voice.wav'
        self.config = self.output.with_name('tts.env')
        self.enterContext(patch.object(i, 'TTS_CONFIG', self.config))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.send = self.enterContext(patch.object(i, 'json_http'))
        self.piper = self.enterContext(patch.object(i, 'synth_piper',
                                                    side_effect=lambda _, path: path.write_bytes(pcm())))
        self.notice = Mock()

    def synth(self):
        return i.synth('下一首是 Love Options。', self.output, on_fallback=self.notice)

    def use_mimo(self):
        self.config.write_text('LIVE_TTS_PROVIDER=mimo\nMIMO_API_KEY=test-value\n', encoding='utf-8')

    def test_mimo_uses_bingtang_wav_and_only_spoken_text(self):
        self.use_mimo()
        self.send.return_value = response(pcm())
        self.assertEqual(self.synth(), 'mimo')
        self.assertEqual(self.output.read_bytes(), pcm())
        self.assertEqual(self.send.call_args.args, (i.MIMO_URL,))
        params = self.send.call_args.kwargs
        self.assertEqual(params['headers'], {'api-key': 'test-value'})
        self.assertEqual(params['body'], {
            'model': 'mimo-v2.5-tts',
            'messages': [{'role': 'user', 'content': i.MIMO_STYLE},
                         {'role': 'assistant', 'content': '下一首是 Love Options。'}],
            'audio': {'voice': '冰糖', 'format': 'wav'}, 'stream': False,
        })
        self.piper.assert_not_called()
        self.notice.assert_not_called()

    def test_timeout_falls_back_once(self):
        self.use_mimo()
        self.send.side_effect = i.Failure('timeout', 'upstream response not printed')
        self.assertEqual(self.synth(), 'piper')
        self.send.assert_called_once()
        self.piper.assert_called_once()
        self.notice.assert_called_once_with('timeout')
        self.assertEqual(self.output.read_bytes(), pcm())

    def test_invalid_audio_falls_back(self):
        self.use_mimo()
        self.send.return_value = response(pcm()[:-20])
        self.assertEqual(self.synth(), 'piper')
        self.notice.assert_called_once_with('invalid_audio')

    def test_offline_override_does_not_contact_mimo(self):
        self.use_mimo()
        os.environ['LIVE_TTS_PROVIDER'] = 'piper'
        self.assertEqual(self.synth(), 'piper')
        self.send.assert_not_called()
        self.notice.assert_not_called()

    def test_missing_key_falls_back_without_network(self):
        os.environ['LIVE_TTS_PROVIDER'] = 'mimo'
        self.assertEqual(self.synth(), 'piper')
        self.send.assert_not_called()
        self.notice.assert_called_once_with('missing_key')
