from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import hashlib

import numpy as np

from scripts.analyze_music import merge
from scripts.music_features import instrument, powers, SR
from src.dance.stem_timeline import load, MANIFEST, VERSION
from src.dance.storage import dump


class InstrumentFeatures(TestCase):
    def test_sustained_out_of_phase_bass_and_silent_drum(self):
        t = np.arange(SR*3)/SR
        tone = np.where((t>=.5)&(t<2.5),.25*np.sin(2*np.pi*55*t),0).astype('f')
        track = np.stack([tone,-tone])
        mix = powers(track)
        bass = instrument(track,mix,'bass')
        self.assertEqual([r['active'] for r in bass],[50,100,50])
        self.assertTrue(any(445<=ms<=545 for ms,_ in bass[0]['hits']))
        self.assertFalse(bass[1]['hits'] or bass[2]['hits'])
        self.assertTrue(all(not r['hits'] and r['active']==0 for r in instrument(track*0,mix,'drums')))

    def test_rows_keep_tail_and_lyrics(self):
        base='B版·起音V2\n歌词(s)：0.100 first\ns0.1 -10/-20 50 8/2 | B80 A0\ns0.2 -20/-30 0 2/0 | A0\n'
        rows=[dict(db=-20,active=50,hits=[(230,1.)]),dict(db=-90,active=0,hits=[])]
        text=merge(base,rows,rows,1.05)
        self.assertIn('歌词(s)：0.100 first',text)
        self.assertIn('B80 A0 D-20/50:230 R-20/50:230',text)
        self.assertIn('s0.2 -20/-30 0 2/0 | A0 D-90/0 R-90/0',text)
        with self.assertRaises(ValueError):
            merge(base.replace('s0.2','s1.2'),rows,rows,1.05)

    def test_rejects_changed_payload(self):
        with TemporaryDirectory() as d:
            folder=Path(d)
            data=b'expected\r\n'; digest=hashlib.sha256(data).hexdigest()
            path=folder/f'timeline-b-stems-{digest}.txt'
            path.write_bytes(data)
            dump(folder/MANIFEST,dict(version=VERSION,sourceSha256='example',timelineSha256=digest))
            self.assertEqual(load(folder,'example'),'expected\n')
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                load(folder,'example')
