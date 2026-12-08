import unittest

from music_lyrics import clip_lines, parse_lrc, song_rows


class MusicLyricsTest(unittest.TestCase):
    def test_clip_uses_opening_partial_line_and_stops_at_audio_tail(self):
        raw='[ar:demo]\n[offset:500]\n[01:01.00]第一行\n[01:03.0][01:07.00]第二行\n[01:05.00]\n[01:09.20]切段之后'
        lines=clip_lines(parse_lrc(raw),62,7)
        self.assertEqual(lines,[dict(start=0,end=1.5,text='第一行'),dict(start=1.5,end=3.5,text='第二行'),dict(start=5.5,end=7,text='第二行')])
        self.assertEqual(parse_lrc('这是没有时间码的歌词'),[])

    def test_provider_must_match_song_artist_album_and_length(self):
        original=dict(id='1',name='原曲',artist='Artist',album='原曲 (Sample)',duration='194')
        variants=[{**original,'id':'2','name':'原曲 (Live)'},{**original,'id':'3','artist':'Another'},
                  {**original,'id':'4','album':'Different'},{**original,'id':'5','duration':'166'}]
        self.assertEqual(song_rows(variants+[original],'原曲 (Sample)','Artist','原曲 (Sample)',194),[original])
        self.assertEqual(song_rows([original,{**original,'id':'9'}],'原曲 (Sample)','Artist','原曲 (Sample)',194),[])


if __name__=='__main__':
    unittest.main()
