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
