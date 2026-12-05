import io
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase, mock

from src.dance.provider import Gemini, UnknownOutcome
from src.dance.library import Library
from src.dance.storage import dump


class ProviderTests(TestCase):
    def run_fake(self, events, code=200):
        response = mock.Mock()
        response.status = code
        response.getheader.return_value = 'text/event-stream'
        response.readline.side_effect = io.BytesIO(b''.join(b'data: '+json.dumps(e).encode()+b'\n\n' for e in events)).readline
        gateway = mock.Mock()
        gateway.getresponse.return_value = response
        client = Gemini('https://model.invalid/api/v1beta','gemini-4-neon','LOW','test-only-value')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            audit={}; text=[]
            if code==504 or not any('finishReason' in c for e in events for c in e.get('candidates',[])):
                with self.assertRaises(UnknownOutcome):
                    client([{'text':'test'}],{},audit,lambda:None,text.append)
            else:
                self.assertEqual(client([{'text':'test'}],{},audit,lambda:None,text.append),{'ok':True})
                self.assertEqual(audit['usageMetadata']['cachedContentTokenCount'],5)
                self.assertEqual(text,['{"ok":true}'])
            self.assertEqual(gateway.request.call_count,1)
            self.assertNotIn('test-only-value',str(audit))
        return audit,text

    def test_streaming_token_receipt_and_thought_filter(self):
        self.run_fake([{'modelVersion':'gemini-4-neon','candidates':[{'content':{'parts':[
            {'thought':True,'text':'do not persist'},{'text':'{"ok":'}]}}]},
            {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'true}'}]}}],
             'usageMetadata':{'promptTokenCount':10,'cachedContentTokenCount':5,'candidatesTokenCount':3}}])

    def test_orca_json_fence_with_false_heard_is_not_success(self):
        from src.dance.provider import parse_body
        from src.dance.contract import validate

        result=parse_body('```json\n{"heard": false, "moves": []}\n```')
        with self.assertRaisesRegex(ValueError,'heard=false'):
            validate(result,[],100)
        with self.assertRaisesRegex(ValueError,'没有返回舞谱正文'):
            parse_body(' ')

    def test_gateway_timeout_does_not_retry(self):
        self.run_fake([],504)

    def test_partial_text_recoverable_without_retry(self):
        _,text=self.run_fake([{'candidates':[{'content':{'parts':[{'text':'{"ok":'}]}}]}])
        self.assertEqual(text,['{"ok":'])


class LibraryTests(TestCase):
    def test_review_reset_disables_pending_in_subsequent_snapshots(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); lib=Library(root)
            dump(lib.root/'catalog.json',{'clips':[{'no':5,'id':'m','take':'v','scope':'full','researchOnly':False,'file':'clips/005.npz'}]})
            self.assertEqual(lib.approved(),[])
            lib.change(5,True)
            snap=lib.approved()
            self.assertEqual(len(snap),1)
            lib.change(5,False)
            self.assertEqual(lib.approved(),[])
            self.assertTrue(snap[0]['enabled'])
            self.assertEqual(lib.change(5,None),{'no':5,'reviewed':False,'enabled':False})
            self.assertEqual(lib.approved(),[])


class FallbackTests(TestCase):
    def scenario(self, primary, flash=None):
        from src.dance.service import DanceService
        from src.dance.storage import read
        from src.dance.provider import ConfigurationError
        from pathlib import Path

        valid={'heard':True,'start':2,'end':32,'duration':30,'style':'Hip-hop',
               'moves':[dict(move=5,end=(i+1)*2,hit=i*2+1,speed=5,name='交叉步',lead='脚步',
                             sound='鼓点',idea='换重接下句') for i in range(15)]}
        calls=[]
        refs=[]
        class Fake:
            thinking='LOW'
            def __init__(self,name,items):
                self.model=name
                self.responses=iter(items)
            def __call__(self,parts,schema,audit,publish,save_text):
                calls.append(self.model); refs.append((id(parts),id(schema)))
                audit['usageMetadata']={'promptTokenCount':16}
                audit['httpStatus']=200
                value=next(self.responses)
                if isinstance(value,Exception):
                    raise value
                save_text('saved'); return valid if value=='valid' else value
        with TemporaryDirectory() as tmp:
            path=Path(tmp); fixture=path/'media'; fixture.write_bytes(b'track')
            dump(path/'record.json',{'events':[]})
            svc=DanceService(Fake('neon',primary),retry_on_failure=True,
                             fallback_provider=Fake('flash',flash) if flash else None)
            try:
                result=svc._compose_score(path,[{'text':'fixture'}],
                    [{'no':5,'id':'x','take':'v','frames':61}],100,None,fixture,fixture)
            except (UnknownOutcome,ConfigurationError,ValueError,RuntimeError) as e:
                result=e
            finally:
                svc.executor.shutdown()
            receipts=[read(p) for p in sorted((path/'receipts').glob('attempt-??.json'))]
            self.assertEqual(len(set(refs)),1)
            self.assertEqual(read(path/'record.json')['requestAttempts'],len(calls))
            self.assertEqual(read(path/'record.json')['model'],calls[-1])
            return result,calls,receipts

    def test_first_neon_success_never_calls_fallback(self):
        result,calls,receipts=self.scenario(['valid'],['valid'])
        self.assertEqual(calls,['neon']); self.assertEqual(receipts[0]['outcome'],'accepted')
        self.assertEqual(result['start'],2)

    def test_neon_retries_once_then_stops_on_success(self):
        _,calls,receipts=self.scenario([ValueError('空舞谱'),'valid'],['valid'])
        self.assertEqual(calls,['neon','neon']); self.assertEqual([r['outcome'] for r in receipts],['failed','accepted'])

    def test_neon_invalid_response_and_http_error_fall_back_only_once(self):
        _,calls,receipts=self.scenario([{'moves':[]},ValueError('HTTP 400')],['valid'])
        self.assertEqual(calls,['neon','neon','flash']); self.assertEqual([r['outcome'] for r in receipts],['failed','failed','accepted'])
        self.assertEqual([r['usageMetadata']['promptTokenCount'] for r in receipts],[16,16,16])
        error,calls,receipts=self.scenario([ValueError('a'),ValueError('b')],[ValueError('c')])
        self.assertIsInstance(error,ValueError)
        self.assertEqual(calls,['neon','neon','flash']); self.assertEqual(receipts[-1]['outcome'],'failed')

    def test_unknown_and_authentication_errors_stop(self):
        from src.dance.provider import ConfigurationError
        for err in (UnknownOutcome('发送后断开'),ConfigurationError('网关未授权')):
            result,calls,receipts=self.scenario([err,'valid'],['valid'])
            self.assertIs(result,err); self.assertEqual(calls,['neon']); self.assertTrue(receipts[0]['error'])
