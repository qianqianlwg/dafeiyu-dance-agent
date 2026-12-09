"""Loopback-only HTTP surface. Assets, saved answers and credentials are not a generic static mount."""
from functools import lru_cache
from contextlib import asynccontextmanager
import os
from typing import Literal
import hmac
from pathlib import Path
import re
import secrets

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt

from .storage import ASSETS, PROJECT, child, read
from .stem_timeline import VOCAL_ACCOMPANIMENT_LABEL

HOST = re.compile(r'(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?',re.I)
TOKEN = secrets.token_urlsafe(32)
WEB = PROJECT/'web/dance'
RUN_PUBLIC = {'record.json','replay.js','audio.m4a','archived-arrays.js','model-score.json','execution-score.json'}
WEB_PUBLIC = {'app.js','deck.css','desk-size.js','plan-panel.js','plan-panel.css','live-choreography.js','score-arrays.js',
              'cast-wall.js','request-timing.js','request-billing.js','views.bundle.js','mmd-avatars.bundle.js',
              'mmd-spring-worker.bundle.js','review.js','review.css','compose.js','compose.css'}


def local(request: Request):
    if request.client is None or request.client.host not in {'127.0.0.1','::1'} or not HOST.fullmatch(request.headers.get('host','')):
        raise HTTPException(403,'仅允许本机回环访问')


def write_guard(request: Request):
    origin = f'{request.url.scheme}://{request.headers.get("host","")}'
    if request.headers.get('origin')!=origin or not hmac.compare_digest(
        request.headers.get('X-Studio-Key','').encode(),TOKEN.encode()
    ):
        raise HTTPException(403,'请求不是来自当前调度台')


router = APIRouter(dependencies=[Depends(local)])


@lru_cache(maxsize=1)
def service():
    from src.agents.factory import AgentFactory
    from src.config.loader import ConfigLoader
    return AgentFactory(ConfigLoader()).create('dance').dance


def file(root: Path, path: str, *, allowed=None, cache=False):
    if allowed is not None and path not in allowed:
        raise HTTPException(404)
    try:
        f = child(root,path)
    except (ValueError,OSError):
        raise HTTPException(404) from None
    if not f.is_file():
        raise HTTPException(404)
    return FileResponse(f,headers={'X-Content-Type-Options':'nosniff','Cache-Control':'private, max-age=3600' if cache else 'no-store'})


@router.get('/dance')
@router.get('/dance/')
def stage():
    return file(WEB,'index.html')


@router.get('/dance/compose')
def compose_page():
    return file(WEB,'compose.html')


@router.get('/dance/motions')
def motion_page():
    return file(WEB,'motions.html')


@router.get('/dance/avatar.js')
def avatar():
    return file(ASSETS/'characters','avatar.js',cache=True)


@router.get('/dance/avatars/{name}')
def avatars(name: str):
    if not re.fullmatch(r'[a-z0-9-]+\.js',name):
        raise HTTPException(404)
    return file(ASSETS/'characters/avatars',name,cache=True)


@router.get('/dance/game-models/{name:path}')
def game_characters(name: str):
    if Path(name).suffix.lower() not in {'.pmx','.bmp','.png','.tga','.jpg','.jpeg'}:
        raise HTTPException(404)
    return file(ASSETS/'characters/games',name,cache=True)


@router.get('/dance/runs/{job_id}/{name}')
def replay_asset(job_id: str,name: str):
    try:
        folder = service().folder(job_id)
    except ValueError:
        raise HTTPException(404) from None
    return file(folder,name,allowed=RUN_PUBLIC)


@router.get('/dance/{name}')
def web_asset(name: str):
    return file(WEB,name,allowed=WEB_PUBLIC)


@router.get('/api/history')
def history():
    return service().records()


@router.get('/api/dance/session')
def session():
    s=service()
    try:
        count=len(s.library.approved())
    except FileNotFoundError:
        count=0
    provider = s.active_provider()
    return JSONResponse(dict(token=TOKEN,tracks=s.tracks(),model=provider.model,thinking=provider.thinking,
                             channel=getattr(provider,'label','ORCA'),
                             timelineRequired=hasattr(provider,'timeline'),
                               musicAnalysisVersion=VOCAL_ACCOMPANIMENT_LABEL if hasattr(provider,'prepare_timeline') else None,
                             streamOpenTimeoutSeconds=getattr(provider,'first_timeout',None),
                             firstTokenTimeoutSeconds=getattr(provider,'first_token_timeout',None),
                             fallbackChannel=getattr(s.channels.fallback,'label',None) if s.channels else None,
                             fallbackModel=s.channels.fallback.model if s.channels else None,
                             configured=bool(provider.key),approvedCount=count),headers={'Cache-Control':'no-store'})


@router.get('/api/dance/status/{job_id}')
def status(job_id: str):
    try:
        return service().get_status(job_id)
    except (ValueError,FileNotFoundError):
        raise HTTPException(404,'找不到调度记录') from None


class Dispatch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    track_id: str
    start: StrictInt | None = None
    seconds: StrictInt | None = None
    card: str = 'v1'
    reasoning_effort: Literal['low','medium','high'] | None = None


@router.post('/api/dance/compose',status_code=202,dependencies=[Depends(write_guard)])
def compose(spec: Dispatch):
    try:
        job=service().compose(**spec.model_dump())
    except (ValueError,FileNotFoundError) as e:
        raise HTTPException(400,str(e) if isinstance(e,ValueError) else '请先导入原曲和动作素材') from None
    return {'id':job.id}


@router.get('/api/move-review')
def move_review():
    try:
        return JSONResponse({'items':service().library.public(),'token':TOKEN},headers={'Cache-Control':'no-store'})
    except FileNotFoundError:
        raise HTTPException(404,'请先导入动作库') from None


class Review(BaseModel):
    model_config = ConfigDict(extra='forbid')
    no: StrictInt
    enabled: StrictBool | None


@router.post('/api/move-review',dependencies=[Depends(write_guard)])
def review_change(spec: Review):
    try:
        return service().library.change(spec.no,spec.enabled)
    except ValueError as e:
        raise HTTPException(400,str(e)) from None


@router.get('/api/move-review/{no}/motion')
def move_preview(no: int):
    try:
        return service().library.motion(no)
    except FileNotFoundError:
        raise HTTPException(404,'找不到动作素材') from None


@router.get('/api/request-billing/{job_id}')
def request_receipts(job_id: str):
    try:
        folder=service().folder(job_id)
        record=service().get_status(job_id)
    except (ValueError,FileNotFoundError):
        raise HTTPException(404) from None
    sources = []
    sel = folder/'receipts/selection.json'
    if sel.is_file():
        sources.append(('全曲选段',sel))
    attempts = sorted((folder/'receipts').glob('request-*.json'))
    sources.extend(('编舞',p) for p in attempts)
    new_attempts = sorted((folder/'receipts').glob('attempt-??.json'))
    sources.extend((None,p) for p in new_attempts)
    receipt = folder/'choreography-request.json'
    if not attempts and not new_attempts and receipt.is_file():
        sources.append(('单次编舞' if record.get('strategy')=='dance-one-call/1' else '编舞',receipt))
    requests=[]
    for i,(stage,path) in enumerate(sources,1):
        v=read(path)
        requests.append(dict(stage=stage or v.get('task','编舞'),attempt=v.get('attempt',i),model=v.get('returnedModel') or v.get('requestedModel') or record['model'],
                             requestedModel=v.get('requestedModel'),returnedModel=v.get('returnedModel'),
                             modelVerification=v.get('modelVerification'),warnings=v.get('warnings',[]),
                             provider=v.get('provider'),thinkingLevel=(v.get('generationConfig') or {}).get('thinkingConfig',{}).get('thinkingLevel'),
                             usage=v.get('usageMetadata',{}),httpStatus=v.get('httpStatus'),finishReason=v.get('finishReason'),
                             error=bool(v.get('error')),outcome=v.get('outcome'),errorDetail=v.get('errorDetail'),timing=v.get('timing',{}),submitted=v.get('submitted'),ended=v.get('ended')))
    return {'requests':requests,'partial':False}


@router.get('/music')
def music_page():
    return file(PROJECT/'web/music', 'index.html')


@router.get('/music/ui.js')
def music_script():
    return file(PROJECT/'web/music', 'ui.js')


@router.get('/music/{route:path}')
def music_route(route: str, request: Request):
    from .music_gateway import relay
    return relay(route, request)


@asynccontextmanager
async def lifespan(app):
    # The regular web service preheats in the background; QA and non-timeline
    # services do not allocate a GPU worker on startup.
    from src.config import settings  # loads the same project .env used by DanceAgent
    if os.getenv('DANCE_INPUT_MODE')=='bb-timeline' and os.getenv('DANCE_PORT','18790')=='18790':
        from .music_resident import prewarm_in_background
        prewarm_in_background()
    yield


app = FastAPI(title='Agent Dance · 本机调度台',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
app.include_router(router)
