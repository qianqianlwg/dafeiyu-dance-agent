"""Project-local FP32 Demucs + Beat This worker. One recording at a time."""
from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
from threading import Lock, Thread
from time import perf_counter

from src.dance.music_resident import PRIVATE, STATE
from src.dance.storage import ASSETS, PROJECT, child, dump


@contextmanager
def singleton():
    PRIVATE.mkdir(parents=True,exist_ok=True)
    with (PRIVATE/'worker.lock').open('a+b') as f:
        if not f.tell():
            f.write(b'0')
            f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except (PermissionError, BlockingIOError):
            yield False
            return
        yield True


def serve():
    from scripts.analyze_music import build, one_song, separate
    key,instance = secrets.token_urlsafe(32),secrets.token_hex(12)
    info = dict(state='warming',instance=instance,pid=os.getpid())
    queue = Lock()

    def warmup():
        try:
            start = perf_counter()
            import torch
            import numpy as np
            from scripts.music_features import SR,beat_this
            models = Path(os.environ.get('DANCE_MUSIC_MODELS',PROJECT/'runtime/music-models'))
            with one_song(ASSETS):
                # Exercise actual kernels, including a full-size beat window, before accepting work.
                separate(np.zeros((2,SR*8),dtype='float32'),models,False)
                beat_this(np.zeros(441*1680,dtype='float32'),models)
            info.update(state='ready',seconds=round(perf_counter()-start,3),gpu=torch.cuda.get_device_name(),
                        allocatedMiB=round(torch.cuda.memory_allocated()/2**20))
        except Exception as exc:
            info.update(state='failed',error=str(exc)[:400])
        print('warmup:',info,flush=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def reply(self,status,value):
            data=json.dumps(value,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def authorized(self):
            if not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+key):
                self.reply(403,{'error':'需要本机服务凭据'})
                return False
            return True
        def do_GET(self):
            if self.authorized():
                self.reply(200,info.copy()) if self.path=='/health' else self.reply(404,{})
        def do_POST(self):
            if not self.authorized():
                return
            if self.path!='/analyze' or info['state']!='ready':
                return self.reply(409,{'error':'未就绪或任务无效'})
            try:
                n=int(self.headers.get('Content-Length',0))
                if not 0<n<=8192:
                    raise ValueError('请求大小无效')
                request=json.loads(self.rfile.read(n))
                song=child(ASSETS/'music',request['song'])
                if not song.is_file() or not re.fullmatch('[0-9a-f]{64}',request['sourceHash']) or type(request['prefix']) is not bool:
                    raise ValueError('音源或分析范围无效')
                with queue:
                    result=build(song,ASSETS,request['sourceHash'],prefix=request['prefix'])
                self.reply(200,{**result,'workerPid':os.getpid()})
            except Exception as exc:
                self.reply(400,{'error':str(exc)[:400]})

    with singleton() as owner:
        if not owner:
            return
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            dump(STATE,dict(port=server.server_port,key=key,instance=instance))
            Thread(target=warmup,daemon=True).start()
            try:
                server.serve_forever()
            finally:
                STATE.unlink(missing_ok=True)


if __name__=='__main__':
    serve()
