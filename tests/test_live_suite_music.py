import io
import json
from pathlib import Path
from zipfile import ZipFile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.dance.music_gateway import relay, upstream
from src.dance.music_lyrics import inspect_lrc


class MusicGatewayTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.get('/music/{route:path}')(relay)
        self.client = TestClient(app)

    @patch('src.dance.music_gateway.upstream')
    def test_not_generic_or_cross_site(self, target):
        self.assertEqual(self.client.get('/music/settings').status_code, 404)
        self.assertEqual(self.client.post('/music/download').status_code, 405)
        self.assertEqual(self.client.get('/music/download', headers={'Sec-Fetch-Site':'cross-site'}).status_code,403)
        target.assert_not_called()

    @patch('src.dance.music_gateway.upstream')
    def test_structured_results(self, target):
        pages = b''.join(f'<li class="song-card" data-id="{i}" data-source="qq" data-name="Song &amp; Artist"></li>'.encode() for i in range(4))
        lyrics = [b'[00:10.25] First line', '纯音乐'.encode(), b'Untimed line', b'{"error":"upstream"}']
        def get(route, pairs):
            if route == 'search':
                self.assertEqual(pairs, [('q','a&b')])
                return io.BytesIO(pages), 'text/html'
            self.assertEqual(route, 'lyric')
            self.assertEqual(dict(pairs)['source'], 'qq')
            return io.BytesIO(lyrics[int(dict(pairs)['id'])]), 'text/plain'
        target.side_effect = get
        response = self.client.get('/music/results?q=a%26b')
        tracks = response.json()['tracks']
        self.assertEqual(tracks[0]['name'], 'Song & Artist')
        self.assertEqual([(t['lyric_status'],t['has_lyrics']) for t in tracks],
                         [('available',True),('missing',False),('unsynced',True),('unknown',None)])

    @patch('src.dance.music_gateway.upstream')
    def test_returned_html_is_sandboxed(self, target):
        target.return_value = (io.BytesIO(b'<script>alert(1)</script>'),'text/html')
        response = self.client.get('/music/search')
        self.assertEqual(response.status_code,200)
        self.assertIn('sandbox', response.headers['content-security-policy'])

    @patch('src.dance.music_gateway.upstream')
    def test_missing_lyrics_never_requests_audio(self, target):
        target.return_value = (io.BytesIO('纯音乐'.encode()), 'text/plain')
        response = self.client.get('/music/download?source=qq&id=1&duration=120')
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['status'], 'lyrics_required')
        self.assertEqual([call.args[0] for call in target.call_args_list], ['lyric'])

    def mock_package(self, target, body, size):
        body.headers = {'Content-Length':str(size)}
        def get(route, pairs):
            params = dict(pairs)
            self.assertEqual({k: params[k] for k in ('source','id','extra')},
                             {'source':'qq','id':'1','extra':'x&y'})
            self.assertNotIn('save_local', params)
            if route == 'lyric':
                return io.BytesIO(b'[00:10.250] First line'), 'text/plain'
            if route == 'inspect':
                return io.BytesIO(json.dumps(dict(valid=True,preview_only=False)).encode()), 'application/json'
            self.assertEqual(route, 'download')
            return body, 'audio/mpeg'
        target.side_effect = get
        return self.client.get('/music/package', params=dict(source='qq', id='1', extra='x&y', duration='120',
                                                            name='../../Song', save_local='true'))

    @patch('src.dance.music_gateway.upstream')
    def test_download_rejects_truncated_bytes(self, target):
        body = io.BytesIO(b'1234')
        self.assertEqual(self.mock_package(target, body, 8).status_code,502)
        self.assertTrue(body.closed)

    @patch('src.dance.music_gateway.upstream')
    @patch('src.dance.music_gateway.verify_audio', return_value=('mp3', 120))
    def test_package_contains_same_name_audio_and_lyrics(self, verify, target):
        response = self.mock_package(target, io.BytesIO(b'1234'), 4)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'], 'application/zip')
        with ZipFile(io.BytesIO(response.content)) as archive:
            audio, lyric = archive.namelist()
            self.assertNotIn('/', audio)
            self.assertEqual(Path(audio).stem, Path(lyric).stem)
            self.assertEqual(archive.read(audio), b'1234')
            self.assertEqual(archive.read(lyric), b'[00:10.250] First line\n')
        verify.assert_called_once_with(b'1234', 120)

    def test_lyrics_placeholder_is_ambiguous(self):
        self.assertEqual(inspect_lrc('[00:00.00] 纯音乐 / 无歌词'.encode()).status,'unknown')
        self.assertEqual(inspect_lrc('[00:00.00] 作曲：测试'.encode()).status,'missing')

    @patch('src.dance.music_gateway.build_opener')
    def test_query_values_do_not_control_upstream(self, opener):
        reply = opener.return_value.open.return_value
        reply.headers.get_content_type.return_value='application/json'
        upstream('inspect', [('id','http://outside.test/a?foo=bar')])
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.host, '127.0.0.1:18771')
        self.assertTrue(req.full_url.startswith('http://127.0.0.1:18771/music/inspect?id='))
        self.assertIn('http%3A%2F%2Foutside.test',req.full_url)

if __name__ == '__main__': unittest.main()
