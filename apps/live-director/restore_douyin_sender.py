"""Recover Spider sending from this app's dedicated browser, without another login."""
import argparse
from hmac import compare_digest
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from douyin_credentials import VAULT, SEND_VAULT, SECRET_FIELDS, load, save, supports_native_send
from douyin_http_trace import HttpTrace
from login_douyin_host import douyin_cookie_header
from spider_host import import_spider

SECURITY_KEYS = ('security-sdk/s_sdk_sign_data_key/web_protect',
                 'security-sdk/s_sdk_sign_data_key/login')


def existing_cookie(cookies):
    values={c['value'] for c in cookies if c.get('name')=='sessionid'}
    if len(values)!=1 or not next(iter(values)):
        raise RuntimeError('dedicated browser has no unambiguous existing login')
    # Only the explicitly dedicated browser's Douyin cookies may enter the sender.
    selected={}
    for c in cookies:
        name,value=c['name'],c['value']
        if name in selected and selected[name]!=value:
            if name in ('sessionid','bd_ticket_guard_ts_sign_id'):
                raise RuntimeError('conflicting session-bound browser cookies')
            continue
        selected[name]=value
    return '; '.join(name+'='+value for name,value in selected.items())


def parse_material(value):
    if not isinstance(value,str) or len(value)>100000:
        return None
    try:
        obj=json.loads(value)
        data=obj.get('data') if isinstance(obj,dict) else None
        for _ in range(3):
            if not isinstance(data,str):
                break
            data=json.loads(data)
        if not isinstance(data,dict):
            return None
        if not all(isinstance(data.get(k),str) and data[k] for k in ('ticket','ts_sign','private_key')):
            return None
        # Export only the session-bound material, not arbitrary localStorage.
        return {k:data[k] for k in ('ticket','ts_sign','private_key','client_cert') if k in data}
    except (ValueError,TypeError):
        return None


def upgrade_receive_metadata(*, receive_path=VAULT, send_path=SEND_VAULT):
    """Enrich this SAME session for legacy senders; never replace receiver cookies."""
    receiver, sender = load(receive_path), load(send_path)
    if receiver.get('account')!=sender.get('account'):
        raise RuntimeError('sender/receiver account mismatch')
    def session(header):
        return dict(part.strip().split('=',1) for part in header.split(';') if '=' in part).get('sessionid','')
    a,b=session(receiver.get('cookie','')),session(sender.get('cookie',''))
    cookies=dict(part.strip().split('=',1) for part in receiver.get('cookie','').split(';') if '=' in part)
    sign_id=cookies.get('bd_ticket_guard_ts_sign_id')
    if sign_id and not str(sender.get('ts_sign','')).startswith(sign_id):
        raise RuntimeError('receiver signing id differs from recovered signature')
    if not a or not b or not compare_digest(a,b):
        raise RuntimeError('sender/receiver login session mismatch')
    # Only absent signing metadata is filled. Existing credentials are not replaced.
    for field in ('ticket','ts_sign','private_key'):
        if receiver.get(field) and receiver[field]!=sender.get(field):
            raise RuntimeError('receiver already has different signing material')
    enriched={field:receiver.get(field) or sender.get(field) for field in SECRET_FIELDS}
    if not all(enriched.get(k) for k in ('ticket','ts_sign','private_key')):
        raise RuntimeError('sender signing metadata missing')
    auth=SimpleNamespace(cookie_str=receiver['cookie'],**enriched)
    # Preserve the prior encrypted record for recovery; no plaintext file is written.
    backup=receive_path.with_name(receive_path.stem+'-before-native.dpapi')
    if not backup.exists():
        backup.write_bytes(receive_path.read_bytes())
    save(auth,receiver['account'],receive_path)
    after=load(receive_path)
    if after.get('account')!=receiver['account'] or after.get('cookie')!=receiver['cookie']:
        raise RuntimeError('receiver session preservation check failed')
    return True


def restore(checkout, *, short, trace=None):
    from playwright.sync_api import sync_playwright
    trace=trace or HttpTrace()
    saved=load(VAULT)
    account=saved.get('account')
    if not isinstance(account,str) or not account.isdecimal():
        raise RuntimeError('no verified receiver account')
    print('复用专用浏览器已有会话 不扫码 不发短信 不发送弹幕',flush=True)
    server=import_spider(checkout,response_trace=trace)
    profile=VAULT.parent/'host-login-chrome'
    if not profile.is_dir():
        raise RuntimeError('dedicated browser profile missing')
    candidates=[]
    with sync_playwright() as p:
        context=p.chromium.launch_persistent_context(str(profile),channel='chrome',headless=True,
                    args=['--no-first-run','--disable-sync'],timeout=25000)
        try:
            page=context.pages[0] if context.pages else context.new_page()
            page.goto('https://www.douyin.com/',wait_until='domcontentloaded',timeout=30000)
            cookie=douyin_cookie_header(context.cookies(['https://www.douyin.com/']))
            receive_values={p.split('=',1)[0].strip():p.split('=',1)[1] for p in saved['cookie'].split(';') if '=' in p}
            browser_values={p.split('=',1)[0].strip():p.split('=',1)[1] for p in cookie.split(';') if '=' in p}
            print('browser_session_matches_receiver:', compare_digest(receive_values.get('sessionid',''),browser_values.get('sessionid','')),flush=True)
            page.wait_for_timeout(1500)
            for origin in ('www','live'):
                if origin=='live':
                    page.goto('https://live.douyin.com/'+short,wait_until='domcontentloaded',timeout=30000)
                    page.wait_for_timeout(1500)
                storage=page.evaluate('(keys)=>Object.fromEntries(keys.map(k=>[k,localStorage.getItem(k)]))',list(SECURITY_KEYS))
                origin_cookie=(cookie if origin=='www' else existing_cookie(context.cookies(['https://live.douyin.com/'])))
                for key,value in storage.items():
                    data=parse_material(value)
                    if data:
                        candidates.append((origin,key,origin_cookie,data))
        finally:
            context.close()
    print('existing_native_material_candidates:',len(candidates),flush=True)
    for origin,key,cookie,material in sorted(candidates,key=lambda item:item[0]!='live'):
        auth=server.DouyinAuth.from_cookie(cookie,bootstrap_creator=False,**material)
        if not supports_native_send(auth):
            continue
        identity=str(server.DouyinAPI.get_my_uid(auth))
        if identity!=account:
            raise RuntimeError('dedicated browser account differs from verified receiver')
        from builder.header import HeaderBuilder, HeaderType
        # This only constructs a signature and reads the public signing certificate.
        # It does NOT call /webcast/room/chat/ or post a public message.
        header=HeaderBuilder().build(HeaderType.GET)
        header.with_bd('/webcast/room/chat/',auth,origin='https://live.douyin.com')
        if not header.get().get('bd-ticket-guard-client-data'):
            raise RuntimeError('native signing preflight failed')
        save(auth,account,SEND_VAULT)
        print('公屏发送授权已从已有会话恢复并单独加密保存 身份与签名预检通过',flush=True)
        print('material_origin:',origin,'public_send_not_attempted: True',flush=True)
        return True
    raise RuntimeError('existing browser has no matching native send material')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spider',type=Path,required=True)
    parser.add_argument('--short',required=True)
    parser.add_argument('--enrich-existing-receiver',action='store_true',help='Fill absent signing metadata only when the exact same session is confirmed')
    args=parser.parse_args()
    if not args.short.isdecimal() or len(args.short)>30:
        parser.error('numeric public room required')
    trace=HttpTrace()
    print('诊断目录：'+str(trace.directory),flush=True)
    try:
        restore(args.spider,short=args.short,trace=trace)
        if args.enrich_existing_receiver:
            upgrade_receive_metadata()
            print('已补齐现有会话的发送签名 Cookie 和账号保持原样 监听器将自动重读',flush=True)
    except Exception as exc:
        trace.exception(exc)
        print('恢复未完成：'+type(exc).__name__+'（详情保留在加密诊断中 不影响接收）',file=sys.stderr,flush=True)
        raise SystemExit(1)
