import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from scripts.analyze_music import beat_marks
from scripts.music_features import SR, powers
from scripts.vocal_accompaniment import render
from src.dance.stem_timeline import (MANIFEST, VOCAL_ACCOMPANIMENT_MANIFEST,
                                     VOCAL_ACCOMPANIMENT_VERSION, cached)
from src.dance.storage import dump


class VocalAccompanimentTest(TestCase):
    def test_short_last_second_and_original_clock(self):
        t = np.arange(round(SR*2.05))/SR
        vocal = np.stack([.1*np.sin(2*np.pi*300*t)*(t < 1.55)]*2).astype('f')
        accompaniment = np.stack([.1*np.sin(2*np.pi*135*t)]*2).astype('f')
        beats, bars = beat_marks('s0.1 mix | B0*,500 A0\ns0.2 mix | B490\ns0.3 mix | B0,60 A0\n')
        text = render(vocal,accompaniment,powers(vocal+accompaniment),2.05,beats,bars,
                      [(1490,'歌词'),(2050,'不在分析范围')],'试例')
        rows = [l for l in text.splitlines() if l.startswith(('s0.','s1.'))]
        self.assertEqual(len(rows),3)
        self.assertIn(' V',rows[0]); self.assertIn(' P',rows[0]); self.assertTrue(rows[0].endswith('| B0*,500'))
        self.assertTrue(rows[2].endswith('| B0'))
        self.assertIn('歌词(s)：1.490 歌词',text)
        self.assertNotIn('不在分析范围',text)

    def test_new_cache_does_not_promote_legacy_data(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            dump(folder/MANIFEST,{'version':'b-stems/1'})
            self.assertIsNone(cached(folder,'source',{},two_route=True))
            data=b'voice and backing\n'; sha=hashlib.sha256(data).hexdigest()
            (folder/f'timeline-b-vocal-accompaniment-{sha}.txt').write_bytes(data)
            dump(folder/VOCAL_ACCOMPANIMENT_MANIFEST,dict(version=VOCAL_ACCOMPANIMENT_VERSION,
                 sourceSha256='source',timelineSha256=sha,inputs={'song.lrc':'a'}))
            self.assertIsNone(cached(folder,'source',{},two_route=True))
            self.assertEqual(cached(folder,'source',{'song.lrc':'a'},two_route=True),data.decode())
