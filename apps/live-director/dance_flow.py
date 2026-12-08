"""Read-only monitoring of the actual 18790 dispatch archive and request receipts."""
from datetime import datetime
import time

from integrations import DANCE_URL, TAKE, Failure, json_http

PAGE = 25
TERMINAL = {'ready', 'failed', 'unknown', 'interrupted', 'paused'}
RECORD_FIELDS = ('id','title','created','status','events','error','model','requestedModel','requestAttempts',
                 'attemptLabel','sourceSeconds','start','duration','origin','strategy')


def view(record):
    return {k:record[k] for k in RECORD_FIELDS if k in record}


def list_runs(offset=0):
    rows = json_http(DANCE_URL + '/api/history', timeout=4)
    if not isinstance(rows, list):
        raise Failure('parse_error', '18790 历史格式异常')
    rows = [r for r in rows if isinstance(r, dict) and TAKE.fullmatch(str(r.get('id','')))]
    return dict(items=[{k:v for k,v in view(r).items() if k not in ('events','error')} for r in rows[offset:offset+PAGE]],
                next=offset+PAGE if len(rows)>offset+PAGE else None)


def timestamp(value):
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value)
            return dt.timestamp() if dt.tzinfo else None
        except (ValueError, OverflowError, OSError):
            pass
    return None


def request_phase(row):
    marks = (row.get('timing') or {}).get('atMs') or {}
    if row.get('ended') or row.get('outcome'):
        return 'ended'
    if any(k in marks for k in ('end','streamEnd','structuredOutput','parsed')):
        return 'validating'
    if any(k in marks for k in ('firstVisible','firstSdkEvent','firstData')):
        return 'receiving'
    if any(k in marks for k in ('bodySent','headers','sdkTurnStarted')):
        return 'waiting'
    return 'calling'


def run_detail(job_id):
    if not TAKE.fullmatch(job_id):
        raise Failure('invalid_input','调度编号无效')
    record = view(json_http(DANCE_URL + '/api/dance/status/' + job_id, timeout=4))
    results = dict(record=record, requests=[], receipt_error=None, partial=False)
    try:
        receipts = json_http(DANCE_URL + '/api/request-billing/' + job_id, timeout=4)
        results.update(requests=receipts['requests'], partial=bool(receipts.get('partial')))
    except Failure as e:
        results['receipt_error'] = e.code
    attempts = results['requests']
    # The record can move to a new attempt before its first receipt is published.
    phase = record.get('status')
    active = attempts[-1] if attempts else None
    if phase == 'choreographing':
        if active and (record.get('requestAttempts') or 0) <= len(attempts):
            receipt_phase = request_phase(active)
            phase = receipt_phase if receipt_phase != 'ended' else 'between'
        else:
            phase = 'calling' if not results['receipt_error'] else 'receipt_unavailable'
    events = record.get('events') or []
    start = timestamp(record.get('created'))
    end = timestamp(events[-1].get('at')) if events and record.get('status') in TERMINAL else time.time()
    results.update(phase=phase, observed_at=time.time(), elapsed=max(0, end-start) if start is not None and end is not None else None)
    return results
