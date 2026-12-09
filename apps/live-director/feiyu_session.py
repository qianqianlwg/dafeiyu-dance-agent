"""Own the local Feiyu sidecar without importing CUDA in the live director."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from threading import Lock
from time import monotonic, sleep

from local_paths import PROJECT, local_path


RETRY_SECONDS = 30


class FeiyuSession:
    def __init__(self, data):
        self.runtime = local_path('LIVE_FEIYU_HOME', PROJECT/'runtime/feiyu-tts')
        self.data = data
        self.token = secrets.token_urlsafe(32)
        self.process = self.endpoint_file = None
        self.retry_at = 0.0
        self.closed = False
        self.lock = Lock()

    def start(self):
        with self.lock:
            if self.closed or (self.process and self.process.poll() is None) or monotonic() < self.retry_at:
                return
            self.retry_at = monotonic() + RETRY_SECONDS
            python = self.runtime/'.venv'/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            try:
                if self.endpoint_file:
                    self.endpoint_file.unlink(missing_ok=True)
                if not python.is_file():
                    return
                self.data.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=self.data, prefix='feiyu-', suffix='.endpoint', delete=False) as tmp:
                    self.endpoint_file = Path(tmp.name)
                # The GPU child has no need for the director's provider settings or keys.
                allowed = {'path','systemroot','windir','temp','tmp','userprofile','appdata','localappdata',
                           'programfiles','programfiles(x86)','homedrive','homepath','home'}
                env = {k: v for k, v in os.environ.items() if k.lower() in allowed}
                env.update(PYTHONUTF8='1', LIVE_FEIYU_TOKEN=self.token)
                cmd = [str(python), '-B', '-u', str(Path(__file__).with_name('feiyu_worker.py')),
                       str(self.runtime), str(self.endpoint_file), str(os.getpid())]
                with (self.data/'feiyu.log').open('ab') as log:
                    self.process = subprocess.Popen(cmd, cwd=self.runtime, env=env, stdin=subprocess.DEVNULL,
                        stdout=log, stderr=log, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except OSError as error:
                print('肥鱼启动失败:', type(error).__name__, flush=True)

    def endpoint(self):
        self.start()
        with self.lock:
            if not self.process or self.process.poll() is not None or not self.endpoint_file or self.closed:
                return None
            try:
                port = json.loads(self.endpoint_file.read_text(encoding='utf-8'))['port']
            except (OSError, ValueError, TypeError, KeyError):
                return None
            if type(port) is int and 1 <= port <= 65535:
                return f'http://127.0.0.1:{port}/speech', self.token
            return None

    def close(self):
        with self.lock:
            self.closed = True
            if self.endpoint_file:
                for _ in range(3):
                    try:
                        self.endpoint_file.unlink(missing_ok=True)
                        break
                    except OSError:
                        sleep(.05)
            # A missing endpoint is also the worker's stop signal. Forced director
            # termination is covered by the worker's OS parent-process handle.
            if self.process and self.process.poll() is None:
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=2)
