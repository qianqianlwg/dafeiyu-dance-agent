"""Isolated Spider bootstrap. Its legacy TLS flags must not weaken host login."""
from urllib.parse import urlsplit


def install_tls_guard(http, response_trace=None):
    def secure(url, kwargs):
        u = urlsplit(url)
        host = u.hostname or ''
        if (u.scheme != 'https' or u.username or u.password or u.port not in (None,443) or
                not (host == 'douyin.com' or host.endswith('.douyin.com') or host == 'ttwid.bytedance.com')):
            raise ValueError('unexpected Spider transport host')
        return {**kwargs, 'verify':True, 'timeout':kwargs.get('timeout') or 12,
                'allow_redirects':False, 'proxies':None, 'proxy':None}

    session_request = http.Session.request
    module_request = http.request
    def guarded_session(self, method, url, **kwargs):
        options = secure(url,kwargs)
        if response_trace is not None:
            return response_trace.run(lambda m,u,**k:session_request(self,m,u,**k),method,url,**options)
        return session_request(self,method,url,**options)
    def guarded_request(method,url,**kwargs):
        options = secure(url,kwargs)
        if response_trace is not None:
            return response_trace.run(module_request,method,url,**options)
        return module_request(method,url,**options)
    http.Session.request, http.request = guarded_session, guarded_request



def install_params_guard(params_class):
    """Isolate upstream's mutable default and exclude old signatures on re-signing."""
    if getattr(params_class, '_live_director_params_guard', False):
        return
    original_init = params_class.__init__
    original_sign = params_class.with_a_bogus

    def initialize(self, params=None):
        original_init(self, {} if params is None else dict(params))

    def sign(self, *args, **kwargs):
        self.params.pop('a_bogus', None)
        return original_sign(self, *args, **kwargs)

    params_class.__init__ = initialize
    params_class.with_a_bogus = sign
    params_class._live_director_params_guard = True


def import_spider(checkout, *, response_trace=None):
    import sys
    from loguru import logger
    logger.remove()  # no upstream logs, QR tokens, account data, or challenge payloads
    sys.path.insert(0, str(checkout.resolve(strict=True)))
    from utils import http_client
    install_tls_guard(http_client,response_trace)
    from dy_live import server
    from builder.params import Params
    install_params_guard(Params)
    return server
