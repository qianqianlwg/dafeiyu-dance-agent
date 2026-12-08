import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dance_overview import OverviewCache, attempt, summarize_record
from integrations import Failure

TAKE = '20261208T143054Z-a0e2d6781b'
START = '2026-12-08T22:30:54.838+08:00'
END = '2026-12-08T22:31:38.339+08:00'


class OverviewTest(unittest.TestCase):
    def test_request_success_repair_timeout_and_sdk_have_independent_evidence(self):
        row=dict(submitted=START, ended=END, provider='A', requestedModel='m', httpStatus=200)
        fix=attempt({**row, 'outcome':'structured_score_repair_requested'},'首次编舞',0)
        self.assertEqual((fix['api'],fix['state'],fix['issue']),(True,'repair','validation'))
        self.assertIsNone(attempt(row,'编舞',0)['api'])  # headers alone are insufficient
        self.assertFalse(attempt({**row,'outcome':'stream_timeout'},'编舞',0)['api'])
        self.assertEqual(attempt({**row,'httpStatus':429},'编舞',0)['issue'],'limit')
        self.assertEqual(attempt({**row,'httpStatus':502},'编舞',0)['issue'],'gateway')
        refused=attempt({**row,'httpStatus':400,'outcome':'provider_refusal'},'编舞',0)
        self.assertEqual((refused['state'],refused['api']),('repair',False))
        sdk=attempt({**row,'outcome':'accepted','timing':{'atMs':{'sdkTurnStarted':100,'firstSdkEvent':1200,
                                                     'firstVisible':1000,'end':2300}}},'编舞',0)
        self.assertEqual((sdk['firstSdk'],sdk['firstHttp'],sdk['elapsed']),(1.1,None,2.3))
        http=attempt({**row,'outcome':'accepted','timing':{'atMs':{'bodySent':120,'firstVisible':1500}}},'编舞',0)
        self.assertEqual((http['firstHttp'],http['firstSdk']),(1.38,None))

    def test_receipts_keep_actual_channels_and_missing_first_is_never_inferred(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            folder=root/TAKE
            receipts=folder/'receipts'
            receipts.mkdir(parents=True)
            row=dict(id=TAKE, title='歌', created=START, status='ready', model='fallback', requestAttempts=2,
                     events=[{'stage':'extracting','at':START},{'stage':'solving','at':START},{'stage':'ready','at':END}])
            def write(path,**extra):
                path.write_text(json.dumps(dict(submitted=START,ended=END,**extra)),encoding='utf-8')
            first=receipts/'attempt-01.json'
            write(first,provider='A',requestedModel='m',attempt=1,outcome='first_visible_timeout',endpoint='never-display')
            write(receipts/'attempt-02.json',provider='B',requestedModel='m2',attempt=2,outcome='accepted',task='兜底编舞')
            write(folder/'choreography-request.json',provider='B',outcome='accepted')  # duplicate archive ignored
            s=summarize_record(row,root)
            self.assertEqual([(x['provider'],x['model']) for x in s['calls']],[('A','m'),('B','m2')])
            self.assertEqual(s['first'],0)
            self.assertTrue(s['local']>0)
            self.assertNotIn('never-display',str(s))
            first.unlink()
            partial=summarize_record(row,root)
            self.assertTrue(partial['partial'])
            self.assertIsNone(partial['first'])
            (receipts/'attempt-02.json').write_text('{malformed',encoding='utf-8')
            self.assertTrue(summarize_record(row,root)['partial'])

    def test_cache_preserves_previous_timestamp_and_only_whitelists_active_fields(self):
        with TemporaryDirectory() as d:
            cache=OverviewCache(Path(d))
            with patch('dance_overview.json_http',side_effect=[dict(channel='P',model='m',configured=True,token='not-returned'),[]]) as api:
                s=cache.get()
                self.assertEqual(api.call_count,2)
                self.assertEqual(cache.get(),s)
                self.assertEqual(api.call_count,2)
            cache.last_read=float('-inf')
            with patch('dance_overview.json_http',side_effect=Failure('offline','disconnected')):
                stale=cache.get()
            self.assertTrue(stale['stale'])
            self.assertEqual(stale['observed'],s['observed'])
            self.assertNotIn('not-returned',str(stale))


if __name__=='__main__':
    unittest.main()
