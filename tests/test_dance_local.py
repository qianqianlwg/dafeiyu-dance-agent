"""Integration against the local media with a fake model; makes no external requests."""
import base64
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from src.config.loader import ConfigLoader
from src.dance.contract import make_prompt, prompt_blocks, validate
from src.dance.service import COMPACT_AUDIO, CLEAR_AUDIO, DanceService, MODEL_AUDIO_BYTES, duration, encode
from src.dance.storage import ASSETS, read


@unittest.skipUnless((ASSETS/'motions/catalog.json').is_file(), 'import dance assets first')
class DanceIntegration(unittest.TestCase):
    def setUp(self):
        self.prompt = ConfigLoader().get_agent('dance').prompt_config

    def test_whole_audio_single_call_real_replay_and_manual_single_call(self):
        with TemporaryDirectory() as tmp:
            # Real imported source/audio/rig, isolated output. No source review changes.
            svc = DanceService(None,prompt=self.prompt)
            out = Path(tmp)
            svc.folder = lambda id: out / id
            moves = svc.library.approved()
            clip = max(moves,key=lambda c:c['seconds'])
            svc.library.approved = lambda: [clip]
            track = svc.tracks()[0]
            calls = []
            class Model:
                model = 'gemini-4-neon'
                thinking = 'LOW'
                def __call__(self,parts,schema,audit,publish,save_text,*,tool_history,log_io):
                    audio = out/'received.ogg'
                    audio.write_bytes(base64.b64decode(parts[2]['inlineData']['data']))
                    auto = 'heard' in schema['required']
                    calls.append((auto,duration(audio)))
                    assert audio.stat().st_size <= MODEL_AUDIO_BYTES
                    assert len(parts)==3 and all(set(p)=={'text'} for p in parts[:2])
                    assert parts[2]['inlineData']['mimeType']=='audio/ogg'
                    assert '图鉴' not in parts[0]['text']
                    assert f'{clip["no"]:03d},{clip["speedScore"]}/10,' in parts[0]['text']
                    assert '"move":"010"' in parts[1]['text']
                    assert ('"heard":false' in parts[1]['text']) == auto
                    width = math.ceil(30/min(clip['seconds'],2.0))
                    end = 30/width
                    speed = [1,10]
                    rows = [dict(move=f'{clip["no"]:03d}',end=30 if i==width-1 else (i+1)*end,hit=(i+.5)*end,lead='脚步',
                                 speed=speed[i%2],name='交叉换重步',sound='鼓组保持律动',idea='收步落重，接入下一句侧移') for i in range(width)]
                    audit.update(requestedModel=self.model,returnedModel=self.model,finishReason='STOP',
                                 httpStatus=200,usageMetadata={'promptTokenCount':100})
                    from src.dance.provider import ScoreSubmission
                    assert not tool_history
                    args = ({'heard':True,'start':3,'end':33,'duration':30} if auto else {}) | {'style':'Hip-hop','moves':rows}
                    return ScoreSubmission(args,{})
            svc.provider = Model()
            for mode in ({},{'start':4,'seconds':30,'card':'choreo'}):
                j = svc.compose(track['id'],**mode)
                deadline = time.monotonic()+90
                while (status:=svc.get_status(j.id))['status'] not in ('ready','failed','unknown') and time.monotonic()<deadline:
                    time.sleep(.1)
                self.assertEqual(status['status'],'ready',status)
                self.assertEqual(status['requestAttempts'],1)
                self.assertEqual(status['start'],mode.get('start',3))
                self.assertEqual(status['playbackDuration'],31)
                f = svc.folder(j.id)
                self.assertEqual(read(f/'receipts/attempt-01.answer.json')['moves'][0]['move'],f'{clip["no"]:03d}')
                self.assertEqual(read(f/'answer.json')['moves'][0]['move'],clip['no'])
                self.assertEqual(read(f/'motion.json')['source']['n'],931)
                p = read(f/'phrases.json')
                self.assertEqual([x['blend'] for x in p[:3]],[0,.5,1.])
                self.assertLessEqual(p[1]['actualBlend'],.5)
                self.assertAlmostEqual(duration(f/'audio.m4a'),31,delta=.08)
                receipt = read(f/'receipts/attempt-01.json')
                self.assertEqual(receipt['mediaPartOrder'],['text','text','audio/ogg'])
                self.assertNotIn('visualBytes',receipt)
                self.assertLessEqual(receipt['audioBytes'],MODEL_AUDIO_BYTES)
                self.assertAlmostEqual(receipt['audioSeconds'],calls[-1][1],delta=.001)
                self.assertTrue((f/'model-audio.ogg').read_bytes().startswith(b'OggS'))
                self.assertFalse(list(f.glob('*.mp4')))
            self.assertEqual(len(calls),2)
            self.assertTrue(calls[0][0]); self.assertAlmostEqual(calls[0][1],track['duration'],delta=.16)
            self.assertFalse(calls[1][0]); self.assertAlmostEqual(calls[1][1],30,delta=.16)
            svc.executor.shutdown()

    def test_clear_audio_has_larger_budget_without_trimming_or_changing_default(self):
        import av
        svc = DanceService(None,prompt=self.prompt)
        self.assertIs(svc.model_audio_profile,COMPACT_AUDIO)
        self.assertEqual((COMPACT_AUDIO.byte_limit,CLEAR_AUDIO.byte_limit),(100_000,500_000))
        try:
            source = max(svc._tracks().values(),key=duration)
            full = duration(source)
            with TemporaryDirectory() as tmp:
                compact = Path(tmp)/'compact.ogg'
                clear = Path(tmp)/'clear.ogg'
                for path,profile in ((compact,COMPACT_AUDIO),(clear,CLEAR_AUDIO)):
                    encode(svc.assets,source,path,full_seconds=full,profile=profile)
                    self.assertLessEqual(path.stat().st_size,profile.byte_limit)
                    self.assertAlmostEqual(duration(path),full,delta=.16)
                    with av.open(str(path)) as audio:
                        self.assertEqual(audio.streams.audio[0].codec_context.channels,1)
                        self.assertEqual(audio.streams.audio[0].codec_context.name,'opus')
                self.assertGreater(clear.stat().st_size,compact.stat().st_size*2)
        finally:
            svc.executor.shutdown()

    def test_lyric_cue_is_kept_in_sound_without_a_new_field(self):
        from src.dance.contract import schema
        sound = schema(True,self.prompt)['properties']['moves']['items']['properties']['sound']['description']
        self.assertIn('原文歌词',sound)
        self.assertIn('不猜词',sound)
        self.assertNotIn('lyrics',schema(True,self.prompt)['properties']['moves']['items']['properties'])

    def test_shared_text_prefix_does_not_depend_on_song_or_segment(self):
        svc = DanceService(None,prompt=self.prompt)
        pool = svc.library.approved()[:2]
        shared_a, task_a = prompt_blocks(pool,'v1',full_seconds=211.2,prompt=self.prompt)
        shared_b, task_b = prompt_blocks(pool,'v1',full_seconds=189,prompt=self.prompt)
        shared_c, task_c = prompt_blocks(pool,'v1',full_seconds=189,prompt=self.prompt,manual=(50,30))
        changed, _ = prompt_blocks(pool[:1],'v1',full_seconds=211.2,prompt=self.prompt)
        self.assertEqual(shared_a,shared_b)
        self.assertEqual(shared_a,shared_c)
        self.assertNotEqual(shared_a,changed)
        self.assertEqual(len({task_a,task_b,task_c}),3)
        svc.executor.shutdown()

    def test_auto_segmentation_uses_lyrics_and_arrangement_without_a_new_output(self):
        from src.dance.contract import schema
        shared,auto = prompt_blocks([], 'v1',full_seconds=180,prompt=self.prompt)
        _,manual = prompt_blocks([], 'v1',full_seconds=180,prompt=self.prompt,manual=(12,30))
        self.assertIn('用歌词换段',auto)
        self.assertIn('按这一遍实际听到的编曲判断',auto)
        self.assertIn('不要切进半句人声',auto)
        self.assertIn('即使歌词还在重复副歌',shared)
        self.assertNotIn('用歌词换段',manual)
        self.assertEqual(set(schema(True,self.prompt)['properties']),{'heard','start','end','style','moves'})

    def test_first_climax_validates_lead_in_and_outro_with_track_limits(self):
        from src.dance.contract import validate_climax_window
        pick=dict(start=25,end=85,climaxStart=40,climaxEnd=70,selectionReason='第一段清晰抬升')
        validate_climax_window(pick,150)
        with self.assertRaisesRegex(ValueError,'前留'):
            validate_climax_window({**pick,'start':35},150)
        # At the start of the track only six seconds of lead-in are possible.
        validate_climax_window({**pick,'start':0,'end':53,'climaxStart':6,'climaxEnd':38},150)
        with self.assertRaisesRegex(ValueError,'前留'):
            validate_climax_window({**pick,'start':2,'end':53,'climaxStart':6,'climaxEnd':38},150)
        # A climax longer than the cap still keeps its entrance.
        validate_climax_window({**pick,'start':20,'end':80,'climaxStart':35,'climaxEnd':115},150)
        with self.assertRaisesRegex(ValueError,'入口'):
            validate_climax_window({**pick,'start':50,'end':110,'climaxStart':35,'climaxEnd':115},150)
        # A 54-second climax retains all its music even if both margins cannot fit.
        validate_climax_window({**pick,'start':30,'end':90,'climaxStart':33,'climaxEnd':87},150)
        validate_climax_window({**pick,'climaxStart':None,'climaxEnd':None},150)

    def test_snapshot_policy_and_rejected_motion(self):
        svc=DanceService(None,prompt=self.prompt)
        approved=svc.library.approved()
        rejected=next(c for c in svc.library.inventory() if not c['enabled'])
        body=make_prompt(approved,'v1',full_seconds=100,prompt=self.prompt)
        self.assertNotIn(f'\n{rejected["no"]:03d},',body)
        self.assertNotIn('offset',body)
        self.assertNotIn('骨架实测',body)
        move=dict(move=rejected['no'],end=30,hit=10,lead='脚',speed=5,name='换重步',sound='鼓点',idea='收步后接侧移')
        answer=dict(style='Hip-hop',heard=True,start=0,end=30,duration=30,moves=[move])
        with self.assertRaisesRegex(ValueError,'不在本次已审动作池'):
            validate(answer,approved,100)
        svc.executor.shutdown()


if __name__ == '__main__':
    unittest.main()
