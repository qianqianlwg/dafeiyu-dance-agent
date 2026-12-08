import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from douyin_credentials import crypt, load, save
from douyin_http_trace import HttpTrace, response_summary
from restore_douyin_sender import parse_material, existing_cookie, upgrade_receive_metadata
from spider_host import install_tls_guard


class RawHttpTraceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.trace=HttpTrace(Path(self.tmp.name))

    def response(self, content, headers=None):
        return SimpleNamespace(content=content,status_code=200,headers=headers or {})

    def test_complete_original_body_and_headers_are_dpapi_encrypted(self):
        content=b'{"data":{"error_code":2046,"token":"secret-token","verify_ways":["sms"]}}'
        response=self.response(content,{'Set-Cookie':'sessionid=secret-session','X-Tt-Logid':'example-log-id'})
        self.trace('POST','https://login.douyin.com/passport/web/check_qrconnect/?token=secret-url',response=response)
        latest=self.trace.latest
        self.assertEqual(latest['provider_codes'],{'data.error_code':'2046'})
        blob=(self.trace.directory/latest['encrypted_response']).read_bytes()
        self.assertNotIn(b'secret-token',blob)
        raw=json.loads(crypt(blob,encrypt=False))
        self.assertEqual(base64.b64decode(raw['body_base64']),content)
        self.assertEqual(raw['headers'],list(map(list,response.headers.items())))
        for file in self.trace.directory.glob('*.json*'):
            text=file.read_text(encoding='utf-8')
            for secret in ('secret-token','secret-session','secret-url','Set-Cookie'):
                self.assertNotIn(secret,text)

    def test_empty_response_is_not_reported_as_provider_error_seven(self):
        empty=response_summary(b'',[])
        seven=response_summary(b'{"data":{"error_code":7,"description":"too frequent"}}',[])
        self.assertEqual(empty['body_kind'],'empty')
        self.assertEqual(empty['provider_codes'],{})
        self.assertEqual(seven['body_kind'],'json')
        self.assertEqual(seven['provider_codes'],{'data.error_code':'7'})

    def test_header_only_verification_is_captured_before_upstream_decoding(self):
        header={'X-Tt-Verify-Passport-Decision':'{"event_params":{"verify_scene":"creator"}}'}
        response=self.response(b'',header)
        self.assertIs(self.trace.run(lambda *a,**k:response,'POST','https://www.douyin.com/passport/web/check_qrconnect/'),response)
        self.assertTrue(self.trace.latest['passport_decision_present'])
        self.assertEqual(self.trace.latest['body_kind'],'empty')

    def test_encryption_failure_never_falls_back_to_plaintext(self):
        self.trace.encrypt=Mock(side_effect=OSError('blocked'))
        self.trace('POST','https://login.douyin.com/passport/web/check_qrconnect/',response=self.response(b'private-body'))
        self.assertEqual(self.trace.latest['capture_error'],'OSError')
        self.assertEqual(list(self.trace.directory.glob('*.dpapi')),[])
        self.assertNotIn('private-body',(self.trace.directory/'summary.jsonl').read_text())

    def test_request_errors_keep_exact_exception_but_not_request_parameters(self):
        error=TimeoutError('original error with cookie=private-value')
        def fail(*args,**kwargs):
            raise error
        with self.assertRaises(TimeoutError) as caught:
            self.trace.run(fail,'POST','https://login.douyin.com/passport/web/check_qrconnect/',data={'token':'request-token'})
        self.assertIs(caught.exception,error)
        self.trace.exception(error)
        raw=json.loads(crypt((self.trace.directory/'failure.dpapi').read_bytes(),encrypt=False))
        self.assertIn('original error with cookie=private-value',raw['traceback'])
        summary=(self.trace.directory/'failure.json').read_text()
        self.assertNotIn('private-value',summary)
        self.assertNotIn('request-token',(self.trace.directory/'summary.jsonl').read_text())

    def test_tls_guard_keeps_transport_security_and_observes_nested_call_once(self):
        response=self.response(b'{"data":{"error_code":7}}')
        transport=Mock(return_value=response)
        class Session:
            def request(self,method,url,**kwargs):
                return transport(method,url,**kwargs)
        session=Session()
        http=SimpleNamespace(Session=Session,request=lambda method,url,**kwargs:session.request(method,url,**kwargs))
        install_tls_guard(http,self.trace)
        result=http.request('POST','https://login.douyin.com/passport/web/check_qrconnect/',verify=False,allow_redirects=True)
        self.assertIs(result,response)
        self.assertEqual(self.trace.seq,1)
        self.assertTrue(transport.call_args.kwargs['verify'])
        self.assertFalse(transport.call_args.kwargs['allow_redirects'])
        with self.assertRaises(ValueError):
            http.request('GET','https://evil.example/passport/web/check_qrconnect/')
        self.assertEqual(transport.call_count,1)

    def test_irrelevant_assets_are_not_captured(self):
        self.trace('GET','https://www.douyin.com/static/asset.js',response=self.response(b'large asset'))
        self.assertEqual(list(self.trace.directory.iterdir()),[])


class BrowserMaterialTest(unittest.TestCase):
    def test_browser_sdk_double_serialized_data_preserves_only_expected_fields(self):
        material=dict(ticket='test',ts_sign='test',private_key='test',client_cert='test',unrelated='drop')
        for data in (material,json.dumps(material)):
            result=parse_material(json.dumps({'data':data}))
            self.assertEqual(set(result),{'ticket','ts_sign','private_key','client_cert'})
        for value in ('encrypted-not-json',None,json.dumps({'data':{'ticket':'x'}})):
            self.assertIsNone(parse_material(value))

    def test_ambiguous_sessions_are_not_merged(self):
        self.assertEqual(existing_cookie([{'name':'sessionid','value':'test'}]),'sessionid=test')
        for values in ([],[{'name':'sessionid','value':'a'},{'name':'sessionid','value':'b'}]):
            with self.assertRaises(RuntimeError):
                existing_cookie(values)


class ExistingSessionUpgradeTest(unittest.TestCase):
    def test_same_session_is_enriched_without_changing_cookie_or_account(self):
        with TemporaryDirectory() as temp:
            receiver,sender=Path(temp)/'receiver.dpapi',Path(temp)/'sender.dpapi'
            cookie='sessionid=same-test; ttwid=unchanged-order'
            save(SimpleNamespace(cookie_str=cookie),'200',receiver)
            save(SimpleNamespace(cookie_str='sessionid=same-test',ticket='test',ts_sign='test',private_key='test'),'200',sender)
            original=receiver.read_bytes()
            self.assertTrue(upgrade_receive_metadata(receive_path=receiver,send_path=sender))
            result=load(receiver)
            self.assertEqual(result['cookie'],cookie)
            self.assertEqual(result['account'],'200')
            self.assertEqual(result['private_key'],'test')
            self.assertEqual(receiver.with_name('receiver-before-native.dpapi').read_bytes(),original)

    def test_other_session_or_account_does_not_touch_existing_authorization(self):
        with TemporaryDirectory() as temp:
            receiver,sender=Path(temp)/'receiver.dpapi',Path(temp)/'sender.dpapi'
            save(SimpleNamespace(cookie_str='sessionid=first'),'200',receiver)
            original=receiver.read_bytes()
            for cookie,account in [('sessionid=second','200'),('sessionid=first','201')]:
                save(SimpleNamespace(cookie_str=cookie,ticket='test',ts_sign='test',private_key='test'),account,sender)
                with self.assertRaises(RuntimeError):
                    upgrade_receive_metadata(receive_path=receiver,send_path=sender)
                self.assertEqual(receiver.read_bytes(),original)
                self.assertFalse(receiver.with_name('receiver-before-native.dpapi').exists())

    def test_different_signature_id_does_not_touch_receiver(self):
        with TemporaryDirectory() as temp:
            receiver,sender=Path(temp)/'receiver.dpapi',Path(temp)/'sender.dpapi'
            save(SimpleNamespace(cookie_str='sessionid=same; bd_ticket_guard_ts_sign_id=first'),'200',receiver)
            save(SimpleNamespace(cookie_str='sessionid=same',ticket='test',ts_sign='second.signature',private_key='test'),'200',sender)
            original=receiver.read_bytes()
            with self.assertRaises(RuntimeError):
                upgrade_receive_metadata(receive_path=receiver,send_path=sender)
            self.assertEqual(receiver.read_bytes(),original)
