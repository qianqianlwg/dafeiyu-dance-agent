"""Capture provider responses before Spider interprets them; raw data is DPAPI-only."""
import base64
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import threading
import time
import traceback
from urllib.parse import urlsplit
from uuid import uuid4

from douyin_credentials import VAULT, crypt
from integrations import atomic_json

TRACE_ROOT = VAULT.parent / 'diagnostics'
TRACE_PATHS = ('/passport/', '/webcast/room/chat/', '/aweme/v1/web/query/user/')


def safe_text(value):
    text = str(value)[:1200]
    text = re.sub(r'https?://[^\s<>"\']+', '[URL]', text)
    text = re.sub(r'(?i)([a-z_]*(?:token|ticket|cookie|sign|password|mobile|phone|code)[a-z_]*)\s*[=:]\s*[^\s,;]+', r'\1=[REDACTED]', text)
    text = re.sub(r'(?<![0-9])1[3-9][0-9]{9}(?![0-9])', '[PHONE]', text)
    text = re.sub(r'[A-Za-z0-9_+/.=-]{48,}', '[OPAQUE]', text)
    return text


def response_summary(raw, headers):
    text = raw.decode('utf-8', errors='replace')
    kind = 'empty' if not raw.strip() else 'other'
    codes, fields = {}, {}
    try:
        obj = json.loads(text)
        kind = 'json'
        for label, row in (('root', obj), ('data', obj.get('data') if isinstance(obj,dict) else None)):
            if not isinstance(row, dict):
                continue
            for name in ('error_code','status_code','status','message','description'):
                value = row.get(name)
                if type(value) in (str,int,float,bool) and len(str(value)) < 1600:
                    (codes if name in ('error_code','status_code') else fields)[label+'.'+name] = safe_text(value)
    except (ValueError,TypeError):
        if text.lstrip().startswith('<'):
            kind = 'html'
    lower = {str(k).lower():str(v) for k,v in headers}
    return dict(body_kind=kind, body_bytes=len(raw), body_sha256=hashlib.sha256(raw).hexdigest(),
                provider_codes=codes, provider_fields=fields,
                logid=safe_text(lower.get('x-tt-logid','')),
                passport_decision_present=bool(lower.get('x-tt-verify-passport-decision')),
                captcha_parameters_present=bool(lower.get('x-vc-bdturing-parameters')))


class HttpTrace:
    def __init__(self, root=TRACE_ROOT, *, encrypt=None):
        self.encrypt = encrypt if encrypt is not None else lambda value: crypt(value,encrypt=True)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        self.directory = Path(root) / (stamp+'-'+uuid4().hex[:8])
        self.directory.mkdir(parents=True, exist_ok=False)
        self.lock = threading.Lock()
        self.seq = 0
        self.latest = None
        self.scope_depth = ContextVar('douyin_http_trace_depth', default=0)

    def __call__(self, method, url, *, response=None, error=None, elapsed=0):
        # Request parameters, bodies and cookies are deliberately NOT captured.
        u = urlsplit(url)
        if (u.hostname not in ('www.douyin.com','login.douyin.com','live.douyin.com','ttwid.bytedance.com')
                or not u.path.startswith(TRACE_PATHS)):
            return
        with self.lock:
            self.seq += 1
            summary = dict(seq=self.seq, at=time.time(), method=str(method), host=u.hostname,
                           path=u.path, elapsed_ms=round(elapsed*1000), exception=type(error).__name__ if error else None)
            try:
                if response is not None:
                    content = bytes(response.content)
                    header_source = response.headers
                    headers = list(header_source.multi_items() if hasattr(header_source,'multi_items') else header_source.items())
                    summary.update(http_status=response.status_code, **response_summary(content,headers))
                    raw = dict(**summary, headers=headers, body_base64=base64.b64encode(content).decode('ascii'))
                    filename = f'{self.seq:04d}.response.dpapi'
                    # Never fall back to plaintext if encryption fails.
                    encrypted = self.encrypt(json.dumps(raw,ensure_ascii=False).encode('utf-8'))
                    (self.directory/filename).write_bytes(encrypted)
                    summary['encrypted_response'] = filename
            except Exception as exc:
                summary['capture_error'] = type(exc).__name__
            self.latest = summary
            with (self.directory/'summary.jsonl').open('a',encoding='utf-8') as f:
                f.write(json.dumps(summary,ensure_ascii=False)+'\n')
            atomic_json(self.directory/'latest.json',summary)

    def exception(self, exc):
        """Keep a failed stage's exact traceback encrypted, not only its class."""
        try:
            payload=json.dumps({'at':time.time(),'exception':type(exc).__name__,
                                'traceback':''.join(traceback.format_exception(exc))}).encode('utf-8')
            (self.directory/'failure.dpapi').write_bytes(self.encrypt(payload))
            atomic_json(self.directory/'failure.json',{'exception':type(exc).__name__,
                        'encrypted_details':'failure.dpapi'})
        except Exception:
            pass

    def run(self, fn, method, url, **kwargs):
        if self.scope_depth.get():
            return fn(method,url,**kwargs)
        token = self.scope_depth.set(1)
        started = time.monotonic()
        try:
            response = fn(method,url,**kwargs)
        except Exception as exc:
            try:
                self(method,url,error=exc,elapsed=time.monotonic()-started)
            except Exception:
                pass
            raise
        else:
            try:
                self(method,url,response=response,elapsed=time.monotonic()-started)
            except Exception:
                pass
            return response
        finally:
            self.scope_depth.reset(token)
