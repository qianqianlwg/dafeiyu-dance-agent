from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from douyin_credentials import SEND_VAULT, VAULT
from login_douyin_host import BarrageProgress, HostLoginFailed, collect_browser_cookie, douyin_cookie_header, import_web_login, main, parse_web_cookie, qr_failure_stage, qr_login, secret_input, sms_login


class HostLoginDiagnosticsTests(TestCase):
    def test_timeout_does_not_imply_second_factor(self):
        self.assertIn('扫码确认超时', qr_failure_stage(TimeoutError('扫码登录超时')))
        self.assertIn('登录请求超时', qr_failure_stage(TimeoutError('network request timed out')))

    def test_report_verification_only_if_requested_without_raw_response(self):
        exc = RuntimeError('需要短信验证 token=private-example')
        text = str(HostLoginFailed(qr_failure_stage(exc), exc))
        self.assertIn('抖音要求额外验证', text)
        self.assertNotIn('private-example', text)

    def test_distinguishes_rate_limit_and_blocked(self):
        self.assertIn('原始错误或空响应需查看诊断', qr_failure_stage(RuntimeError('访问太频繁')))
        self.assertIn('拦截了这次扫码', qr_failure_stage(RuntimeError('返回 4031')))

    def test_scan_reports_app_verification_once_and_keeps_polling_to_confirmation(self):
        session=object()
        poll=Mock(side_effect=[{'data':{'status':s}} for s in ('scanned','scanned','confirmed')])
        class API:
            def check_qrcode(self):
                return poll()
            def qrcode_login(self, *, timeout, show_qr):
                assert timeout==300 and show_qr
                for _ in range(3):
                    if self.check_qrcode()['data']['status']=='confirmed':
                        return session
        stdout=StringIO()
        stages=[]
        with redirect_stdout(stdout):
            self.assertIs(qr_login(API,progress=stages.append),session)
        self.assertEqual(stages,['scanned','scanned','qr_confirmed'])
        self.assertEqual(poll.call_count,3)
        self.assertEqual(stdout.getvalue().count('已扫码 等待抖音确认'),1)


class HostSmsTests(TestCase):
    phone='13800000000'
    code='179245'

    def setUp(self):
        self.pending=object()
        self.auth=SimpleNamespace(cookie={'sessionid':'fake-credential'})
        self.api=SimpleNamespace(bootstrap_auth=Mock(return_value=self.pending),
                                 send_sms_code=Mock(return_value={'message':'success'}),
                                 phone_login=Mock(return_value=({'message':'success'},self.auth)))
        terminal = patch('login_douyin_host.require_interactive_terminal')
        terminal.start()
        self.terminal = terminal
        self.addCleanup(terminal.stop)

    def test_submit_once_in_the_same_auth_and_do_not_echo_secrets(self):
        out=StringIO()
        with patch('login_douyin_host.secret_input',side_effect=[self.phone,self.code]), redirect_stdout(out):
            self.assertIs(sms_login(lambda:self.api),self.auth)
        self.api.bootstrap_auth.assert_called_once_with(strict=True)
        self.api.send_sms_code.assert_called_once_with(self.pending,self.phone)
        self.api.phone_login.assert_called_once_with(self.pending,self.phone,self.code)
        self.assertNotIn(self.phone,out.getvalue())
        self.assertNotIn(self.code,out.getvalue())

    def test_refused_send_does_not_prompt_for_a_code_or_retry(self):
        self.api.send_sms_code.return_value={'message':'error','data':{'error_code':16,'description':'private-example'}}
        with patch('login_douyin_host.secret_input',return_value=self.phone) as prompt, redirect_stdout(StringIO()):
            with self.assertRaises(HostLoginFailed) as error:
                sms_login(lambda:self.api)
        self.assertIn('16',str(error.exception))
        self.assertNotIn('private-example',str(error.exception))
        self.api.send_sms_code.assert_called_once()
        self.api.phone_login.assert_not_called()
        prompt.assert_called_once()

    def test_preflight_without_required_web_session_never_requests_phone_or_sends(self):
        self.api.bootstrap_auth.side_effect=RuntimeError(
            '严格 passport 要求匿名 Cookie 有捕获/Set-Cookie/浏览器运行时证据 private-example')
        with patch('login_douyin_host.secret_input') as prompt, redirect_stdout(StringIO()):
            with self.assertRaises(HostLoginFailed) as failure:
                sms_login(lambda:self.api)
        self.assertIn('未发送短信',str(failure.exception))
        self.assertNotIn('private-example',str(failure.exception))
        prompt.assert_not_called()
        self.api.send_sms_code.assert_not_called()

    def test_invalid_input_does_not_make_the_corresponding_request(self):
        with patch('login_douyin_host.secret_input',return_value='abc'), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(HostLoginFailed,'手机号格式不对'):
                sms_login(lambda:self.api)
        self.api.send_sms_code.assert_not_called()
        with patch('login_douyin_host.secret_input',side_effect=[self.phone,'123']), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(HostLoginFailed,'验证码须为 6 位数字'):
                sms_login(lambda:self.api)
        self.api.phone_login.assert_not_called()

    def test_noninteractive_secret_input_is_refused(self):
        self.terminal.stop()
        with patch('sys.stdin',StringIO()), patch('login_douyin_host.getpass') as prompt:
            with self.assertRaisesRegex(HostLoginFailed,'本机交互终端'):
                secret_input('验证码')
        prompt.assert_not_called()

    def test_only_verified_session_is_saved(self):
        module=SimpleNamespace(DYLoginApi=type('API',(),{}))
        identity=Mock(return_value=123)
        server=SimpleNamespace(DouyinAPI=SimpleNamespace(get_my_uid=identity))
        with patch.dict(sys.modules,{'dy_apis.login_api':module}), patch('login_douyin_host.import_spider',return_value=server), patch('login_douyin_host.sms_login',return_value=self.auth), patch('login_douyin_host.save') as save, redirect_stdout(StringIO()):
            main(Path('.'),'sms')
            save.assert_called_once_with(self.auth,'123')
            save.reset_mock()
            identity.return_value=0
            with self.assertRaisesRegex(HostLoginFailed,'账号核验未通过'):
                main(Path('.'),'sms')
            save.assert_not_called()


class HostWebImportTests(TestCase):
    def test_requires_single_browser_header_with_one_consistent_session(self):
        self.assertEqual(parse_web_cookie('Cookie: ttwid=a; sessionid=sample; ttwid=b'),
                         'ttwid=a; sessionid=sample')
        for header in ('sessionid=', 'ttwid=anonymous', 'sessionid=a; sessionid=b',
                       'Cookie: sessionid=a\r\nAuthorization: data', 'curl https://www.douyin.com',
                       'sessionid=a; bad name=b', 'sessionid=a b', 'sessionid='+('a'*25000)):
            with self.subTest(header=header[:22]), self.assertRaises(ValueError):
                parse_web_cookie(header)

    def test_import_passes_session_to_spider_without_creator_bootstrap(self):
        spider=SimpleNamespace(from_cookie=Mock())
        with patch('login_douyin_host.prompt_web_cookie',return_value='Cookie: sessionid=sample'):
            self.assertIs(import_web_login(spider),spider.from_cookie.return_value)
        spider.from_cookie.assert_called_once_with('sessionid=sample',bootstrap_creator=False)

    def test_cancel_never_initializes_session(self):
        spider=SimpleNamespace(from_cookie=Mock())
        with patch('login_douyin_host.prompt_web_cookie',return_value=None):
            with self.assertRaisesRegex(HostLoginFailed,'已取消'):
                import_web_login(spider)
        spider.from_cookie.assert_not_called()

    def test_only_verified_browser_session_reaches_vault(self):
        module=SimpleNamespace(DYLoginApi=type('API',(),{}))
        auth=SimpleNamespace(cookie={'sessionid':'sample'})
        identity=Mock(return_value=-1)
        server=SimpleNamespace(DouyinAPI=SimpleNamespace(get_my_uid=identity),
                               DouyinAuth=SimpleNamespace(from_cookie=Mock(return_value=auth)))
        with patch.dict(sys.modules,{'dy_apis.login_api':module}), patch('login_douyin_host.import_spider',return_value=server), patch('login_douyin_host.prompt_web_cookie',return_value='sessionid=sample'), patch('login_douyin_host.save') as save, redirect_stdout(StringIO()):
            with self.assertRaisesRegex(HostLoginFailed,'账号核验未通过'):
                main(Path('.'),'web')
            save.assert_not_called()
            identity.return_value=123
            main(Path('.'),'web')
            save.assert_called_once_with(auth,'123')


class HostBarrageAuthorizationTests(TestCase):
    def setUp(self):
        self.auth=SimpleNamespace(cookie={'sessionid':'separate-session'}, ticket='test', ts_sign='test',
                                  private_key='test', ticket_matches_session=Mock(return_value=True))
        self.lookup=Mock(return_value=123)
        self.server=SimpleNamespace(DouyinAPI=SimpleNamespace(get_my_uid=self.lookup, sendMsgInRoom=Mock()))
        self.module=SimpleNamespace(DYLoginApi=type('API',(),{}))

    def check(self, *, expected_error=None, accounts=None):
        with (patch.dict(sys.modules,{'dy_apis.login_api':self.module}),
              patch('login_douyin_host.load',side_effect=[{'account':a} for a in (accounts or ['123','123'])]),
              patch('login_douyin_host.require_interactive_terminal'),
              patch('login_douyin_host.import_spider',return_value=self.server),
              patch('login_douyin_host.qr_login',return_value=self.auth) as qr,
              patch('login_douyin_host.save') as save, redirect_stdout(StringIO()) as output):
            if expected_error is None:
                main(Path('.'),'barrage')
                save.assert_called_once_with(self.auth,'123',SEND_VAULT)
                self.assertNotEqual(save.call_args.args[2],VAULT)
                self.assertIn('公屏发送授权已单独保存',output.getvalue())
            else:
                with self.assertRaisesRegex(HostLoginFailed,expected_error):
                    main(Path('.'),'barrage')
                save.assert_not_called()
            qr.assert_called_once_with(self.module.DYLoginApi,progress=None)
            self.server.DouyinAPI.sendMsgInRoom.assert_not_called()
            self.assertNotIn('separate-session',output.getvalue())

    def test_progress_persists_only_allowlisted_stages_and_last_transition(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'status.json'
            progress=BarrageProgress(path)
            progress('starting')
            progress('waiting_scan')
            progress('waiting_scan')
            progress('qr_failed')
            progress('not-a-stage-with-private-data')
            saved=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(set(saved),{'attempt','stage','previous_stage','at'})
            self.assertEqual((saved['stage'],saved['previous_stage']),('qr_failed','waiting_scan'))

    def test_matching_authorization_is_saved_separately(self):
        self.check()

    def test_different_account_or_changed_capture_account_is_rejected(self):
        self.lookup.return_value=456
        self.check(expected_error='扫码账号与当前接收账号不一致')
        self.lookup.return_value=123
        self.check(expected_error='扫码账号与当前接收账号不一致',accounts=['123','456'])

    def test_login_without_matching_send_material_is_not_saved(self):
        self.auth.ts_sign=None
        self.check(expected_error='没有取得匹配的公屏发送凭据')
        self.auth.ts_sign='test'
        self.auth.ticket_matches_session.return_value=False
        self.check(expected_error='没有取得匹配的公屏发送凭据')

class HostBrowserTests(TestCase):
    def test_cookie_scope_and_conflicting_sessions(self):
        def item(domain,name,value):
            return dict(domain=domain,name=name,value=value)
        cookies=[item('.douyin.com','sessionid','example'),item('www.douyin.com','ttwid','okay'),
                 item('douyin.com.other','sessionid','wrong'),item('.bytedance.com','foreign','ignored'),
                 item('live.douyin.com','live_only','ignored')]
        self.assertEqual(douyin_cookie_header(cookies),'sessionid=example; ttwid=okay')
        with self.assertRaises(ValueError):
            douyin_cookie_header([item('douyin.com.other','sessionid','foreign')])
        with self.assertRaises(ValueError):
            douyin_cookie_header(cookies+[item('www.douyin.com','sessionid','ambiguous')])

    def test_no_session_read_before_operator_confirmation_and_context_closes(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            context=Mock()
            page=Mock()
            context.pages=[page]
            browser=Mock()
            browser.launch_persistent_context.return_value=context
            manager=Mock()
            manager.__enter__=Mock(return_value=SimpleNamespace(chromium=browser))
            manager.__exit__=Mock(return_value=False)
            module=SimpleNamespace(sync_playwright=Mock(return_value=manager))
            context.cookies.side_effect=[[],[dict(domain='.douyin.com',name='sessionid',value='test')]]
            clicks=[]
            def confirm(_):
                self.assertEqual(context.cookies.call_count,len(clicks))
                clicks.append(True)
                return ''
            with patch.dict(sys.modules,{'playwright.sync_api':module}), patch('login_douyin_host.VAULT',Path(temp)/'vault'), patch('login_douyin_host.require_interactive_terminal'), patch('builtins.input',side_effect=confirm), redirect_stdout(StringIO()) as out:
                self.assertEqual(collect_browser_cookie(),'sessionid=test')
            page.goto.assert_called_once_with('https://www.douyin.com/',wait_until='domcontentloaded',timeout=25_000)
            self.assertEqual(context.cookies.call_count,2)
            self.assertEqual(context.cookies.call_args.args,(['https://www.douyin.com/'],))
            context.close.assert_called_once()
            self.assertEqual(browser.launch_persistent_context.call_args.args,(str(Path(temp)/'host-login-chrome'),))
            self.assertNotIn('sessionid=test',out.getvalue())
