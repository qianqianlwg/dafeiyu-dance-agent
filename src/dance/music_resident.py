"""Client for the single local music worker. This module does not import torch."""
import hmac
import json
import os
from pathlib import Path
import subprocess
from threading import Thread
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from .storage import ASSETS, PROJECT, read

PRIVATE = PROJECT/'runtime/private/music-resident'
STATE = PRIVATE/'endpoint.json'


def rpc(endpoint, route, data=None, timeout=3):
    req = Request(f"http://127.0.0.1:{int(endpoint['port'])}/{route}",
                  data=json.dumps(data).encode() if data is not None else None,
                  headers={'Authorization':'Bearer '+endpoint['key'],'Content-Type':'application/json'})
    try:
        with build_opener(ProxyHandler({})).open(req,timeout=timeout) as resp:
            return json.load(resp)
    except HTTPError as exc:
        try:
            message = json.load(exc).get('error','请求失败')
        except (ValueError, AttributeError):
            message = f'HTTP {exc.code}'
        raise RuntimeError('音乐分析：'+str(message)[:400]) from None


def endpoint():
    try:
        state = read(STATE)
        health = rpc(state,'health',timeout=2)
        if hmac.compare_digest(health['instance'], state['instance']):
            return state,health
    except (OSError, ValueError, KeyError, RuntimeError):
        pass
    return None,None


def ensure_ready():
    deadline = monotonic()+120
    process = None
    while monotonic()<deadline:
        state,health = endpoint()
        if health:
            if health['state']=='ready':
                return state,health
            if health['state']=='failed':
                raise RuntimeError('音乐模型预热失败：'+health['error'])
        elif process is None:
            python = Path(os.environ.get('DANCE_MUSIC_PYTHON',PROJECT/'runtime/music-gpu/Scripts/python.exe'))
            if not python.is_file():
                raise ValueError('未安装音乐分析环境，请按 docs-knowledge/鼓贝斯分析.md 配置')
            PRIVATE.mkdir(parents=True,exist_ok=True)
            with (PRIVATE/'worker.log').open('ab') as log:
                process = subprocess.Popen([str(python),'-u','-m','scripts.music_worker'],cwd=PROJECT,
                    env={**os.environ,'PYTHONUTF8':'1'},stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        elif process.poll() not in (None,0):
            raise RuntimeError('常驻音乐进程启动失败，请查看 runtime/private/music-resident/worker.log')
        sleep(.15)
    raise TimeoutError('音乐模型未在 120 秒内就绪')


def analyze(assets,song,source_hash,*,prefix=False):
    if Path(assets).resolve()!=ASSETS.resolve():
        raise ValueError('常驻音乐进程只服务当前项目的素材目录')
    relative = Path(song).resolve().relative_to((ASSETS/'music').resolve())
    state,_ = ensure_ready()
    return rpc(state,'analyze',dict(song=str(relative),sourceHash=source_hash,prefix=prefix),timeout=900)


def prewarm_in_background():
    def run():
        import logging
        try:
            ensure_ready()
        except Exception:
            logging.getLogger(__name__).exception('音乐模型后台预热失败')
    Thread(target=run,name='music-prewarm',daemon=True).start()
