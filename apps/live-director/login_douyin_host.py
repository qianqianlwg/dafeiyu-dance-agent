"""Interactive QR, SMS, or explicitly pasted Douyin web authorization. Never writes Spider's plaintext .env."""
import argparse
from getpass import GetPassWarning, getpass
from pathlib import Path
import re
import sys
import time
from uuid import uuid4
import warnings
from douyin_credentials import VAULT, SEND_VAULT, load, save, supports_native_send
from douyin import ROOM_ID
from integrations import atomic_json
from spider_host import import_spider
from douyin_http_trace import HttpTrace


class HostLoginFailed(RuntimeError):
    def __init__(self, stage, error):
        super().__init__(f'{stage}（{type(error).__name__}）')


BARRAGE_STATUS = SEND_VAULT.with_name('douyin-barrage-status.json')
AUTH_STAGES = frozenset({
    'starting', 'requesting_qr', 'waiting_scan', 'scanned', 'poll_delayed', 'qr_expired',
    'qr_confirmed', 'qr_failed', 'checking_account', 'account_check_failed',
    'account_mismatch', 'checking_send_material', 'send_material_missing', 'saving',
    'save_failed', 'saved', 'failed', 'cancelled',
})


class BarrageProgress:
    """Persist stage codes only; never write a QR, URL, account or provider reply."""
    def __init__(self, path=BARRAGE_STATUS):
        self.path = path
        self.attempt = uuid4().hex
        self.last = None

    def __call__(self, stage):
        if stage not in AUTH_STAGES or stage == self.last:
            return
        try:
            atomic_json(self.path, {'attempt':self.attempt, 'stage':stage,
                                    'previous_stage':self.last, 'at':time.time()})
            self.last = stage
        except OSError:
            pass  # An optional diagnostic must not prevent authorization.


def qr_failure_stage(error):
    # Classify known failures without printing provider responses or credentials.
    text = str(error)
    if any(mark in text for mark in ('短信验证', '短信验证码', '手机号验证', '二次验证', '二次身份验证')):
        return '抖音要求额外验证 请只在抖音 App 弹出的官方页面完成'
    if re.search(r'(?<![0-9])4031(?![0-9])',text) or any(mark in text for mark in ('网站存在安全风险', '登录风控')):
        return '抖音拦截了这次扫码 本次未保存授权 请按抖音 App 的安全提示处理'
    if any(mark in text for mark in ('访问太频繁', '继续轮询只会', '限频')):
        return '扫码状态持续读取失败（原始错误或空响应需查看诊断）本次未保存授权 请勿连续扫码'
    if isinstance(error, TimeoutError):
        if text == '扫码登录超时':
            return '等候扫码确认超时 未保存授权 仅在抖音提示时才需要额外验证'
        return '登录请求超时 未保存授权 这不是短信验证提示'
    return '扫码登录未完成 未保存授权'


def qr_login(api_type, *, progress=None):
    report = progress if progress is not None else lambda _: None

    class InteractiveQR(api_type):
        scanned = False

        def get_qrcode(self, *args, **kwargs):
            report('requesting_qr')
            result = super().get_qrcode(*args, **kwargs)
            data = result.get('data') if isinstance(result, dict) else None
            if isinstance(data,dict) and data.get('token'):
                report('waiting_scan')
            return result

        def check_qrcode(self, *args, **kwargs):
            result = super().check_qrcode(*args, **kwargs)
            data = result.get('data') if isinstance(result, dict) else None
            status = data.get('status') if isinstance(data, dict) else None
            if status in ('new','scanned','confirmed','expired'):
                report({'new':'waiting_scan','scanned':'scanned','confirmed':'qr_confirmed','expired':'qr_expired'}[status])
            elif isinstance(data,dict) and data.get('error_code') in (7,'7'):
                report('poll_delayed')
            if status == 'scanned' and not self.scanned:
                self.scanned = True
                print('已扫码 等待抖音确认。如果手机弹出短信安全验证，请在抖音里完成，不要关闭这里。',flush=True)
            elif status == 'expired':
                self.scanned = False
            return result

    print('用主播抖音 App 扫码。若抖音要求短信验证，在 App 内完成，终端继续等待。',flush=True)
    try:
        return InteractiveQR().qrcode_login(timeout=300, show_qr=True)
    except Exception as exc:
        report('qr_failed')
        raise HostLoginFailed(qr_failure_stage(exc),exc) from None


def require_interactive_terminal():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise HostLoginFailed('请双击登录脚本，在本机交互终端输入', RuntimeError())


def secret_input(prompt):
    # Do not let getpass fall back to echoed or redirected input.
    require_interactive_terminal()
    with warnings.catch_warnings():
        warnings.simplefilter('error', GetPassWarning)
        try:
            return getpass(prompt).strip()
        except (GetPassWarning, EOFError):
            raise HostLoginFailed('终端无法隐藏输入，已取消短信登录', RuntimeError()) from None


def require_sms_success(response, stage):
    if not isinstance(response, dict):
        raise HostLoginFailed(stage + '：抖音未返回有效回执', ValueError())
    data = response.get('data')
    rows = (response, data) if isinstance(data, dict) else (response,)
    for row in rows:
        code = row.get('error_code')
        if type(code) in (int, str) and code not in (0, '0'):
            # Never display an arbitrary provider string as a numeric status.
            safe = f'（抖音状态码 {code}）' if re.fullmatch(r'[0-9]{1,8}', str(code)) else ''
            raise HostLoginFailed(stage + safe + ' 请按抖音官方页面的提示操作', RuntimeError())
        if code is not None and type(code) not in (int, str):
            raise HostLoginFailed(stage + '：抖音返回异常状态', ValueError())
    if any(str(row.get('message') or '').lower() in {'error','fail','failed'} for row in rows):
        raise HostLoginFailed(stage + ' 请按抖音官方页面的提示操作', RuntimeError())
    if not any(str(row.get('message') or '').lower() == 'success' or
               row.get('error_code') in (0, '0') for row in rows):
        raise HostLoginFailed(stage + '：抖音未确认成功', RuntimeError())


def sms_preflight_failure(error):
    # Upstream exceptions can include full responses. Summarize known cases only.
    text = str(error)
    if '要求匿名 Cookie 有捕获/Set-Cookie/浏览器运行时证据' in text:
        return '短信登录未通过会话检查：当前 Spider 未拿到抖音网页要求的登录会话数据，未发送短信。请改用扫码，并在抖音内完成追加验证'
    return '短信登录会话初始化失败，未发送短信。请先用扫码登录，或在抖音官方页面核对登录是否正常'


def sms_login(api_type):
    require_interactive_terminal()
    print('正在检查抖音短信登录会话，尚未发码…',flush=True)
    try:
        api = api_type()
        # Split Spider's default phone flow so a failed bootstrap never asks for
        # a phone number. Reuse this exact session for both SMS operations.
        pending = api.bootstrap_auth(strict=True)
    except Exception as exc:
        raise HostLoginFailed(sms_preflight_failure(exc),exc) from None
    print('这是独立手机号登录，不是扫码追加核验。请输入开播账号绑定的中国大陆手机号，输入后申请一条短信；Ctrl+C 取消。',flush=True)
    phone = secret_input('手机号（输入不回显）：')
    if not re.fullmatch(r'(?:\+86 ?)?1[0-9]{10}', phone):
        raise HostLoginFailed('手机号格式不对 未申请短信', ValueError())
    print('正在申请短信验证码…',flush=True)
    try:
        response = api.send_sms_code(pending,phone)
    except Exception as exc:
        raise HostLoginFailed('发码请求异常，未收到成功回执，不会自动重发。请先确认手机是否收到短信',exc) from None
    require_sms_success(response,'抖音未接受短信申请')
    print('短信申请已受理 请查看手机短信',flush=True)
    code = secret_input('短信验证码（6 位，输入不回显）：')
    if not re.fullmatch(r'[0-9]{6}', code):
        raise HostLoginFailed('验证码须为 6 位数字 本次未提交', ValueError())
    print('正在核对短信验证码…',flush=True)
    try:
        response, auth = api.phone_login(pending,phone,code)
    except Exception as exc:
        raise HostLoginFailed('短信校验请求未完成 未保存授权',exc) from None
    require_sms_success(response,'抖音未通过短信校验')
    return auth


_COOKIE_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_COOKIE_VALUE = re.compile(r'[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]*')


def parse_web_cookie(header):
    """Accept one Cookie request header, never a request dump or command."""
    if not isinstance(header, str) or len(header) > 24_576 or '\r' in header or '\n' in header:
        raise ValueError('invalid Cookie header')
    value = header.strip()
    if value[:7].lower() == 'cookie:':
        value = value[7:].strip()
    cookies = {}
    for part in value.split(';'):
        name, sep, item = part.strip().partition('=')
        if not sep or not _COOKIE_NAME.fullmatch(name) or not _COOKIE_VALUE.fullmatch(item):
            raise ValueError('invalid Cookie format')
        if name == 'sessionid' and name in cookies and cookies[name] != item:
            raise ValueError('ambiguous session')
        cookies.setdefault(name,item)
    if not cookies.get('sessionid'):
        raise ValueError('missing login session')
    return '; '.join(f'{key}={item}' for key,item in cookies.items())


def prompt_web_cookie():
    """Read only the one header the user intentionally pastes; never scan browser data."""
    import tkinter as tk
    from tkinter import simpledialog
    root = tk.Tk()
    root.withdraw()
    try:
        return simpledialog.askstring(
            '大肥鱼 · 导入抖音主播会话',
            '先在抖音官网用开播账号完成登录和安全验证。\n'
            '仅在这里粘贴 www.douyin.com 的 Cookie 请求标头。\n'
            '输入不显示。请勿粘贴短信验证码或整份请求。',
            show='*', parent=root,
        )
    finally:
        root.destroy()



def douyin_cookie_header(cookies):
    """Only use cookies actually scoped to the Douyin main site."""
    valid = []
    for cookie in cookies:
        name, value = cookie.get('name'), cookie.get('value')
        if (cookie.get('domain') in {'douyin.com', '.douyin.com', 'www.douyin.com', '.www.douyin.com'}
                and isinstance(name,str) and _COOKIE_NAME.fullmatch(name)
                and isinstance(value,str) and _COOKIE_VALUE.fullmatch(value)):
            valid.append(f'{name}={value}')
    return parse_web_cookie('; '.join(valid))


def collect_browser_cookie(*, live_short=None):
    require_interactive_terminal()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise HostLoginFailed('缺少网页登录组件 请安装 requirements-host-login.txt',exc) from None
    # This dedicated directory is never the user's normal Chrome profile.
    # Keep it to let the user resume the same official browser session later.
    profile = VAULT.parent/'host-login-chrome'
    profile.mkdir(parents=True,exist_ok=True)
    site = 'https://www.douyin.com/'
    print('正在打开专用 Chrome 窗口，不会读取日常浏览器资料。',flush=True)
    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                str(profile),channel='chrome',headless=False,
                timeout=20_000, args=['--no-first-run','--disable-sync'],
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(f'https://live.douyin.com/{live_short}' if live_short else site,
                          wait_until='domcontentloaded',timeout=25_000)
                print('请在 Chrome 里用开播账号登录。如需短信或人脸，在抖音官方页面完成。',flush=True)
                for _ in range(3):
                    input('网页登录完成后回这里按回车导入；Ctrl+C 取消：')
                    try:
                        if live_short and not page.locator('.webcast-chatroom___input-container [contenteditable=true]').first.is_visible():
                            print('直播网页还没有弹幕输入框，请在该页完成登录后再按回车。',flush=True)
                            continue
                        return douyin_cookie_header(context.cookies([site]))
                    except ValueError:
                        print('未读到有效登录会话。确认网页已经登录，再按回车。',flush=True)
                raise HostLoginFailed('未确认网页登录完成 未保存授权',ValueError())
            finally:
                context.close()
    except (KeyboardInterrupt,HostLoginFailed):
        raise
    except Exception as exc:
        # Browser diagnostics may contain URLs; don't send raw error output to logs.
        raise HostLoginFailed('网页登录窗口未完成。请确认已安装 Chrome，且未重复运行登录脚本',exc) from None


def import_web_login(auth_type):
    header = prompt_web_cookie()
    if header is None:
        raise HostLoginFailed('已取消网页会话导入 未保存授权', RuntimeError())
    try:
        cookie = parse_web_cookie(header)
    except ValueError as exc:
        raise HostLoginFailed('未识别到已登录的会话。仅粘贴官方网页已登录请求的 Cookie 这一行',exc) from None
    return web_auth_from_cookie(auth_type,cookie)


def web_auth_from_cookie(auth_type,cookie):
    try:
        return auth_type.from_cookie(cookie,bootstrap_creator=False)
    except Exception as exc:
        raise HostLoginFailed('网页会话无法初始化 未保存授权',exc) from None


def capture_account():
    try:
        account = load(VAULT).get('account')
        if not isinstance(account,str) or not ROOM_ID.fullmatch(account):
            raise ValueError('invalid capture account')
        return account
    except Exception as exc:
        raise HostLoginFailed('没有已保存的主播接收账号，无法绑定公屏发送授权',exc) from None


def main(checkout, method='qr', room=None, *, progress=None, response_trace=None):
    report = progress if progress is not None else lambda _: None
    expected = None
    if method == 'barrage':
        report('starting')
        expected = capture_account()
        require_interactive_terminal()
        print('仅授权公屏发送 不改当前收弹幕的会话 不会发送测试弹幕',flush=True)
    server = import_spider(checkout,response_trace=response_trace)
    from dy_apis.login_api import DYLoginApi
    # Do not attempt to clear access challenges; leave verification to Douyin.
    DYLoginApi._solve_gfkadpd = staticmethod(lambda *_: False)
    if method == 'sms':
        auth = sms_login(DYLoginApi)
    elif method == 'browser':
        auth = web_auth_from_cookie(server.DouyinAuth,collect_browser_cookie(live_short=room))
    elif method == 'web':
        auth = import_web_login(server.DouyinAuth)
    else:
        auth = qr_login(DYLoginApi, progress=progress)
    report('checking_account')
    print('已取得登录会话 正在核验主播账号',flush=True)
    try:
        if not (getattr(auth,'cookie',None) or {}).get('sessionid'):
            raise RuntimeError('no login session')
        account = str(server.DouyinAPI.get_my_uid(auth))
        if not ROOM_ID.fullmatch(account):
            raise RuntimeError('login identity unavailable')
    except Exception as exc:
        report('account_check_failed')
        raise HostLoginFailed('登录后账号核验未通过 未保存授权',exc) from None
    if method == 'barrage':
        if account != expected or account != capture_account():
            report('account_mismatch')
            raise HostLoginFailed('扫码账号与当前接收账号不一致 公屏授权未保存',ValueError())
        report('checking_send_material')
        if not supports_native_send(auth):
            report('send_material_missing')
            raise HostLoginFailed('登录确认了，但没有取得匹配的公屏发送凭据 公屏授权未保存',ValueError())
        report('saving')
        try:
            save(auth,account,SEND_VAULT)
        except Exception as exc:
            report('save_failed')
            raise HostLoginFailed('Windows 加密保存公屏授权失败',exc) from None
        report('saved')
        print('公屏发送授权已单独保存 未更改接收会话。公屏发送和回流仍待真实验收。',flush=True)
        return
    try:
        save(auth,account)
    except Exception as exc:
        raise HostLoginFailed('Windows 加密保存失败',exc) from None
    print('主播登录已保存 当前 Windows 用户下的弹幕监听会自动读取',flush=True)
    if method in {'web','browser'}:
        print('房间接收和公屏发送尚未验收。网页会话可能没有 Spider 发送需要的签名凭据。',flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--spider',type=Path,required=True)
    p.add_argument('--method',choices=('qr','sms','web','browser','barrage'),default='qr')
    p.add_argument('--room',help='open the official room in browser mode')
    args = p.parse_args()
    if args.room is not None and (args.method!='browser' or not ROOM_ID.fullmatch(args.room)):
        p.error('--room requires browser mode and a numeric public room ID')
    progress = BarrageProgress() if args.method == 'barrage' else None
    response_trace = HttpTrace()
    print('HTTP 原始响应加密诊断目录：'+str(response_trace.directory),flush=True)
    try:
        main(args.spider,args.method,args.room,progress=progress,response_trace=response_trace)
    except KeyboardInterrupt:
        if progress is not None:
            progress('cancelled')
        sys.exit(1)
    except HostLoginFailed as e:
        response_trace.exception(e)
        if progress is not None and progress.last not in {
            'qr_failed','account_check_failed','account_mismatch','send_material_missing','save_failed'
        }:
            progress('failed')
        print(str(e),file=sys.stderr,flush=True)
        sys.exit(1)
    except Exception as e:
        response_trace.exception(e)
        if progress is not None:
            progress('failed')
        print('主播登录未完成：'+type(e).__name__,file=sys.stderr,flush=True)
        sys.exit(1)
