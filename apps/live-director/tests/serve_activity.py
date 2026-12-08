"""Isolated browser fixture. It will never call a paid model or play audio."""
import argparse
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from director import Director
from integrations import Gateway
from live import Server


def fixture_gateway(url, *, body, **_):
    if body.get('thinking', {}).get('type') == 'disabled':
        return {'content':[{'type':'text','text':'测试摘要：观众在问演员。'}], 'usage':{'total_tokens':1200}}
    latest = body['messages'][-1]['content']
    if isinstance(latest, str) and '演员' in latest:
        return {'content':[
            {'type':'thinking','thinking':'测试：先检查有没有成品舞谱。','signature':'fixture-do-not-log'},
            {'type':'tool_use','name':'search_dances','id':'demo-1','input':{'query':'演员'}},
        ], 'usage':{'total_tokens':100001}, 'stop_reason':'tool_use'}
    return {'content':[{'type':'text','text':'测试回复：已读取本轮消息。'}], 'usage':{'total_tokens':1050}, 'stop_reason':'end_turn'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', type=int, default=18797)
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix='live-activity-test-') as tmp:
        g = Gateway.__new__(Gateway)
        g.configured, g.key, g.url = True, 'fixture-key', 'https://fixture.invalid/v1/messages'
        d = Director(Path(tmp), gateway=g, speech=lambda *_:None)
        d.trace.finish(d.trace.start('operator','旧版手动记录'),'done')
        d.resources.search_dances = lambda query: {'status':'not_found', 'query':query, 'takes':[]}
        d.enqueue_speech = lambda *_:False
        with patch('integrations.json_http', side_effect=fixture_gateway), Server(('127.0.0.1', args.port), d) as s:
            d.start()
            print(s.origin, flush=True)
            s.serve_forever()
