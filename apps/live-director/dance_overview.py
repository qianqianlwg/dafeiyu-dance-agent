"""Read-only, bounded batch snapshot for the live director's choreography overview.

Uses the running scheduler for record/configuration status and the same receipt files
as its per-task API. Never consults model IO logs or submits a provider request.
"""
from datetime import datetime, timedelta, timezone
import json
import re
from threading import Lock
import time

from dance_flow import TERMINAL, timestamp
from integrations import DANCE, DANCE_URL, TAKE, Failure, json_http

ZONE = timezone(timedelta(hours=8))
DAYS = 30
LIMIT = 650
RECEIPT_BYTES = 1_250_000
CACHE_SECONDS = 18
CONFIG_SECONDS = 75
TERMINAL = TERMINAL | {'trial-draft'}
REPAIR = {'validation_failed', 'repair_requested', 'structured_score_repair_requested',
          'text_score_repair_requested', 'tool_retry_requested', 'structured_retry_requested', 'invalid_tool_output'}
TIMEOUT = {'first_visible_timeout', 'first_token_timeout', 'stream_timeout', 'timeout', 'total_timeout'}
GATEWAY = {'connection_failed', 'gateway_error', 'rate_limited', 'http_error', 'provider_error'}


def label(v, cap=96):
    return v[:cap] if isinstance(v, str) and v.strip() else None


def number(v):
    return float(v) if type(v) in (int, float) and 0 <= v < 10**9 else None


def mark_ms(marks, key, base):
    v = number(marks.get(key))
    return round((v-base)/1000, 3) if base is not None and v is not None and v >= base else None


def read_receipt(path, root):
    if not path.resolve().is_relative_to(root):
        raise ValueError('receipt outside archive')
    with path.open('rb') as f:
        data = f.read(RECEIPT_BYTES+1)
    if len(data) > RECEIPT_BYTES:
        raise ValueError('receipt too large')
    result = json.loads(data)
    if not isinstance(result, dict):
        raise ValueError('invalid receipt')
    return result


def attempt(v, stage, order):
    timing = v.get('timing')
    marks = timing.get('atMs') if isinstance(timing, dict) else None
    if not isinstance(marks, dict):
        marks = {}
    outcome = label(v.get('outcome'))
    http = v.get('httpStatus')
    http = http if type(http) is int and 100 <= http < 600 else None
    start, end = timestamp(v.get('submitted')), timestamp(v.get('ended'))
    complete = bool(outcome or end is not None)
    if outcome in TIMEOUT:
        state, issue, api = 'error', 'timeout', False
    elif http == 429 or outcome == 'rate_limited':
        state, issue, api = 'error', 'limit', False
    elif outcome == 'provider_refusal':
        state, issue, api = 'repair', 'refusal', http is None or http < 400
    elif (http is not None and http >= 400) or outcome in GATEWAY:
        state, issue, api = 'error', 'gateway', False
    elif outcome == 'accepted':
        state, issue, api = 'pass', None, True
    elif outcome in REPAIR:
        state, issue, api = 'repair', 'validation', True
    elif not complete:
        state, issue, api = 'running', None, None
    elif (not outcome and v.get('error') is not True and v.get('finishReason')
          and (http is not None and 200 <= http < 300 or v.get('returnedModel') or v.get('usageMetadata'))):
        state, issue, api = 'response', None, True
    else:
        state, issue, api = 'unknown', 'unknown', None
    sdk = number(marks.get('sdkTurnStarted'))
    # SDK events are not visible text. HTTP uses the receipt clock's start if bodySent is absent.
    first_http = mark_ms(marks, 'firstVisible', number(marks['bodySent']) if 'bodySent' in marks else 0) if sdk is None else None
    first_sdk = mark_ms(marks, 'firstSdkEvent', sdk)
    total = mark_ms(marks, 'end', 0)
    if total is None and start is not None and end is not None and end >= start:
        total = round(end-start, 3)
    return dict(stage=stage, order=order, provider=label(v.get('provider')), model=label(v.get('requestedModel')),
                returned=label(v.get('returnedModel')), started=start, state=state, issue=issue, api=api,
                outcome=outcome, http=http, firstHttp=first_http, firstSdk=first_sdk, elapsed=total if complete else None)


def summarize_record(row, root):
    folder = (root/row['id']).resolve()
    stage = row.get('status')
    missing = False
    calls = []
    valid_first = set()
    receipts = folder/'receipts'
    if folder.is_relative_to(root) and receipts.resolve().is_relative_to(root):
        modern = sorted(p for p in receipts.glob('attempt-??.json') if re.fullmatch(r'attempt-\d\d.json', p.name))
        old = sorted(p for p in receipts.glob('request-*.json') if re.fullmatch(r'request-\d+\.json', p.name))
        selection = receipts/'selection.json'
        sources = [(selection,'全曲选段')] if selection.is_file() else []
        sources += [(p,None) for p in modern] if modern else [(p,'编舞') for p in old]
        fallback = folder/'choreography-request.json'
        if not modern and not old and fallback.is_file():
            sources.append((fallback, '单次编舞' if row.get('strategy')=='dance-one-call/1' else '编舞'))
        if len(sources) > 41:
            missing = True
        for i,(p, name) in enumerate(sources[:41]):
            try:
                v = read_receipt(p, root)
            except (ValueError, OSError, RecursionError):
                missing = True
                continue
            info = attempt(v, name or label(v.get('task')) or '编舞', i)
            ordinal = re.fullmatch(r'(?:attempt|request)-(\d+)\.json',p.name)
            actual_number = v.get('attempt', int(ordinal[1]) if ordinal else None)
            legacy_zero = not modern and ordinal is not None and int(ordinal[1]) == 0
            if info['stage'] != '全曲选段' and (actual_number in (None, 1) or legacy_zero):
                valid_first.add(i)
            if stage in TERMINAL and info['state']=='running':
                info.update(state='unknown', issue='unknown')
                missing = True
            calls.append(info)
    else:
        missing = True
    events = [e for e in row.get('events',[]) if isinstance(e,dict)]
    actual = [q for q in calls if q['stage']!='全曲选段']
    expected = row.get('requestAttempts')
    if type(expected) is int and expected > len(actual):
        missing = True
    # A local draft/re-render can be ready with no model dispatch. Don't count it as a model success.
    if not calls and (expected or any(e.get('stage')=='choreographing' for e in events)):
        missing = True
    first_pos = 1 if calls and calls[0]['stage']=='全曲选段' else 0
    first = next((q for q in actual if q['order']==first_pos and first_pos in valid_first),None)
    start = timestamp(row.get('created'))
    end = timestamp(events[-1].get('at')) if events and stage in TERMINAL else None
    def stage_at(v):
        return next((timestamp(e.get('at')) for e in events if e.get('stage')==v), None)
    def dur(a,b):
        return round(b-a,3) if a is not None and b is not None and b>=a else None
    pre, solving = stage_at('extracting'), stage_at('solving')
    playable = None
    if stage == 'ready':
        def usable_file(name):
            p = folder/name
            try:
                return p.resolve().is_relative_to(folder) and p.resolve().is_relative_to(root) and p.is_file() and p.stat().st_size > 0
            except OSError:
                return False
        playable = all(usable_file(name) for name in ('replay.js','audio.m4a'))
    local_failed = (stage=='failed' and solving is not None) or playable is False
    return dict(id=row['id'], title=label(row.get('title'),150) or row['id'], created=start,
                status=stage, playable=playable, calls=calls, first=first['order'] if first else None, partial=missing,
                queue=dur(start,pre), local=dur(solving,end), elapsed=dur(start,end), localFailed=local_failed,
                source=label(row.get('origin')))


def snapshot(root, active, now):
    rows = json_http(DANCE_URL+'/api/history',timeout=5)
    if not isinstance(rows,list):
        raise Failure('parse_error','18790 历史格式异常')
    today = datetime.fromtimestamp(now, ZONE).replace(hour=0,minute=0,second=0,microsecond=0)
    floor = (today-timedelta(days=DAYS-1)).timestamp()
    suitable = []
    excluded = 0
    for r in rows:
        if not isinstance(r,dict) or not TAKE.fullmatch(str(r.get('id',''))):
            continue
        at = timestamp(r.get('created'))
        if at is None or not floor <= at <= now:
            continue
        if 'trial' in str(r.get('origin','')).lower() or r.get('status')=='trial-draft':
            excluded += 1
            continue
        suitable.append((at,r))
    suitable.sort(key=lambda item:item[0],reverse=True)
    collected = [summarize_record(r,root.resolve()) for _,r in suitable[:LIMIT]]
    return dict(records=collected, observed=now, active=active, coverage=dict(total=len(suitable),
                omitted=max(0,len(suitable)-LIMIT), excludedTrials=excluded), stale=False)


class OverviewCache:
    def __init__(self, root=None):
        self.root = root if root is not None else DANCE/'assets'/'runs'
        self.lock = Lock()
        self.last = None
        self.last_read = self.last_config = -float('inf')
        self.active = None

    def get(self):
        with self.lock:
            now = time.monotonic()
            if now-self.last_read < CACHE_SECONDS:
                if self.last is not None:
                    return self.last
                raise Failure('overview_unavailable','暂时无法读取 18790 编舞记录')
            self.last_read = now
            if now-self.last_config >= CONFIG_SECONDS:
                self.last_config = now
                try:
                    cfg = json_http(DANCE_URL+'/api/dance/session',timeout=4)
                    provider,model = label(cfg.get('channel')),label(cfg.get('model'))
                    self.active = dict(provider=provider,model=model,configured=cfg.get('configured') is True) if provider and model else None
                except (Failure, AttributeError):
                    self.active = None
            try:
                self.last = snapshot(self.root,self.active,time.time())
            except Failure:
                if self.last is None:
                    raise Failure('overview_unavailable','暂时无法读取 18790 编舞记录') from None
                self.last = {**self.last,'stale':True}
            return self.last


OVERVIEW = OverviewCache()
