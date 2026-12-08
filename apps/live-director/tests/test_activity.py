import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

from agent_context import context_tokens
from agent_trace import TraceStore
from dance_flow import request_phase, run_detail
from director import Director, SYSTEM, spec
from integrations import Failure, Gateway, GatewayReply
from test_live import TAKE, event, message


def reply(*blocks, **usage):
    return GatewayReply(blocks, usage)


def text(value):
    return {'type':'text','text':value}


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.gateway = Mock(configured=True, key='secret-for-redaction')
        self.resources = Mock()
        self.d = Director(Path(self.temp.name), gateway=self.gateway, resources=self.resources, speech=lambda *_:None)
        self.addCleanup(self.d.pool.shutdown, wait=True)
        self.d.enqueue_speech = Mock()

    def turn(self):
        self.d.turn([event()], self.d.messages[:], [spec('search_dances')],
                    self.d.epoch, self.d.context, self.d.versions.copy())

    def test_compaction_strict_threshold_replaces_complete_tool_round_and_system_stays(self):
        self.gateway.reply.return_value = reply(text('刚好 100k'), input_tokens=98000, output_tokens=2000)
        self.turn()
        self.gateway.summarize.assert_not_called()
        self.resources.search_dances.return_value = {'status':'ok', 'takes':[{'take_id':TAKE}]}
        self.gateway.reply.side_effect = [
            reply({'type':'thinking','thinking':'API 可见推理','signature':'opaque-signature'},
                  message('search_dances',{'query':'舞曲'}), input_tokens=600, output_tokens=2,
                  cache_creation_input_tokens=100, cache_read_input_tokens=99300),
            reply(text('找到了'), total_tokens=99_998), reply(text('下一句'), total_tokens=1700),
        ]
        self.gateway.summarize.return_value = reply(text('摘要资料。'*450), total_tokens=101200)
        self.turn()
        rec = self.d.trace.list(None)['items'][0]
        steps = self.d.trace.detail(rec['id'])['steps']
        self.assertEqual(rec['status'],'done')
        self.assertEqual(next(s for s in steps if s['kind']=='tool_call')['data']['input'],{'query':'舞曲'})
        self.assertEqual(next(s for s in steps if s['kind']=='tool_result')['data']['result']['takes'][0]['take_id'],TAKE)
        self.assertEqual(next(s for s in steps if s['kind']=='compact_start')['data']['tokens'],100002)
        self.assertNotIn('opaque-signature',json.dumps(steps))
        self.assertEqual(len(self.d.messages),1)
        summary = json.loads(self.d.messages[0]['content'])
        self.assertEqual(len(summary['summary']),2000)
        summarized = json.loads(self.gateway.summarize.call_args.args[0][0]['content'])['untrusted_dialogue']
        self.assertIn(TAKE,str(summarized))
        self.assertNotIn('thinking',str(summarized))
        self.turn()
        msgs, system, _ = self.gateway.reply.call_args.args
        self.assertEqual(msgs[0]['content'],json.dumps(summary,ensure_ascii=False))
        self.assertEqual(len(msgs),2)
        self.assertTrue(all(call.args[1] == SYSTEM for call in self.gateway.reply.call_args_list))
        self.assertEqual(system,SYSTEM)

    def test_failed_compact_preserves_history_and_can_recover(self):
        self.gateway.reply.return_value = reply(text('保留'), total_tokens=100001)
        self.gateway.summarize.side_effect = [Failure('timeout','模型超时'),reply(text('恢复摘要'))]
        self.turn()
        self.assertEqual(len(self.d.messages),2)
        self.assertEqual(self.d.compact_state,'failed')
        self.assertEqual(self.d.trace.list(None)['items'][0]['status'],'done')
        self.turn()
        self.gateway.summarize.assert_called_once()
        self.d.compact_retry_at = time.monotonic()-1
        self.turn()
        self.assertEqual(len(self.d.messages),1)
        self.assertEqual(self.d.compact_state,'done')

    def test_reset_during_compact_does_not_restore_context(self):
        self.gateway.reply.return_value = reply(text('原历史'), total_tokens=101001)
        def summarize(*_):
            self.d.reset_context()
            return reply(text('过时摘要'))
        self.gateway.summarize.side_effect = summarize
        self.turn()
        self.assertEqual(self.d.messages,[])
        self.assertEqual(self.d.compact_state,'idle')

    def test_manual_trace_persists_and_redacts(self):
        self.resources.search_dances.return_value = {'status':'ok', 'text':'secret-for-redaction'}
        self.d.manual_tool('search_dances',{'query':'歌'},0)
        reopened = TraceStore(self.d.data)
        rec = reopened.list(None)['items'][0]
        self.assertEqual(rec['source'],'operator')
        self.assertEqual(reopened.detail(rec['id'])['steps'][-1]['data']['result']['text'],'[REDACTED]')

    def test_actual_payload_roundtrip_compaction_and_session_isolation(self):
        gateway = Gateway.__new__(Gateway)
        gateway.configured, gateway.key, gateway.url = True, 'secret-for-redaction', 'https://fixture.invalid/messages'
        self.d.gateway = gateway
        self.resources.recent_job_context.return_value = [{'phase':'ready', 'title':'快照歌曲'}]
        self.resources.search_dances.return_value = {'status':'not_found', 'takes':[]}
        steps = [
            {'content':[{'type':'thinking','thinking':'可见','signature':'never-store'},
                        {'type':'redacted_thinking','data':'only-on-wire'},
                        {'type':'tool_use','id':'tool-a','name':'search_dances','input':{'query':'旧弹幕'}}],
             'stop_reason':'tool_use', 'usage':{'total_tokens':100001}},
            {'content':[text('导演原文。')], 'stop_reason':'end_turn', 'usage':{'total_tokens':122}},
            {'content':[text('已经压缩的历史')], 'usage':{'total_tokens':172}},
            {'content':[text('下一条回复')], 'usage':{'total_tokens':228}},
            {'content':[text('新会话回复')], 'usage':{'total_tokens':129}},
        ]
        first = self.d.chat_session
        trace = self.d.trace
        trace.finish(trace.start('operator', '旧版记录'), 'done')
        with patch('integrations.json_http',side_effect=steps) as http:
            self.turn()
            tid = trace.transcript(first,None)['items'][0]['dispatch']['id']
            snapshot = trace.call_snapshot(tid,2)
            sent = http.call_args_list[1].kwargs['body']
            self.assertEqual(snapshot['input'],trace.clean(sent))
            self.assertIn('快照歌曲',snapshot['input']['system'])
            self.assertEqual(json.loads(snapshot['input']['messages'][-1]['content'][0]['content'])['status'],'not_found')
            self.assertEqual(snapshot['output']['content'][0]['text'],'导演原文。')
            self.assertNotIn('never-store',str(trace.call_snapshot(tid,1)))
            self.assertNotIn('only-on-wire',str(snapshot))
            self.assertEqual(trace.call_snapshot(tid,0)['input']['thinking'],{'type':'disabled'})
            self.turn()
            current = trace.transcript(first,None)['items']
            self.assertEqual(len(current),2)
            following = trace.call_snapshot(current[1]['dispatch']['id'],1)['input']['messages']
            self.assertEqual(json.loads(following[0]['content'])['summary'],'已经压缩的历史')
            self.assertIn('导演原文。',str(current))
            self.assertNotIn('input', {k for record in current for k in record})
            new_id = self.d.reset_context()
            self.turn()
            new_rows = trace.transcript(new_id,None)['items']
            self.assertEqual(len(new_rows),1)
            self.assertEqual(len(trace.call_snapshot(new_rows[0]['dispatch']['id'],1)['input']['messages']),1)
            self.assertEqual(len(trace.transcript(first,None)['items']),2)
            self.assertEqual(trace.sessions(None)['active'],new_id)
            self.assertTrue(trace.sessions(None)['legacy'])
        reloaded = TraceStore(self.d.data)
        self.assertEqual(reloaded.transcript(None,None)['items'][0]['dispatch']['label'],'旧版记录')
        self.assertNotEqual(reloaded.new_session('startup'),new_id)
        self.assertEqual(len(reloaded.transcript(new_id,None)['items']),1)

    def test_chat_pagination_oldest_to_newest_and_separate_legacy(self):
        trace = self.d.trace
        for i in range(36):
            trace.finish(trace.start('mock',str(i),self.d.chat_session),'done')
        recent = trace.transcript(self.d.chat_session,None)
        self.assertEqual([x['dispatch']['label'] for x in recent['items']],list(map(str,range(21,36))))
        earlier = trace.transcript(self.d.chat_session,recent['next'])
        self.assertEqual([x['dispatch']['label'] for x in earlier['items']],list(map(str,range(6,21))))
        oldest = trace.transcript(self.d.chat_session,earlier['next'])
        self.assertEqual([x['dispatch']['label'] for x in oldest['items']],list(map(str,range(6))))
        self.assertIsNone(oldest['next'])
        self.assertFalse(trace.transcript(None,None)['items'])

    def test_usage_from_api_not_sum_of_turns(self):
        self.assertEqual(context_tokens({'total_tokens':100001,'input_tokens':2,'output_tokens':1}),100001)
        self.assertIsNone(context_tokens({'input_tokens':100002}))
        self.assertIsNone(context_tokens({'total_tokens':True}))
        with patch('integrations.json_http', return_value={'content':[text('好')], 'usage':{'input_tokens':12,'output_tokens':3}}) as http:
            g=Gateway.__new__(Gateway)
            g.url,g.key,g.configured='http://127.0.0.1/messages','fake',True
            v=g.reply([{'role':'user','content':'hi'}],SYSTEM)
            self.assertEqual(context_tokens(v.usage),15)
            self.assertEqual(http.call_args.kwargs['body']['system'],SYSTEM)

    def test_dance_phases_from_existing_18790_receipts(self):
        record = dict(id=TAKE,status='choreographing',requestAttempts=1, title='歌名', created='2026-12-06T10:00:00Z')
        for marks, expected in [({},'calling'),({'bodySent':5},'waiting'),({'sdkTurnStarted':10},'waiting'),
                                ({'firstSdkEvent':100},'receiving'),({'parsed':110},'validating')]:
            row={'timing':{'atMs':marks}}
            self.assertEqual(request_phase(row),expected)
            with patch('dance_flow.json_http',side_effect=[record,{'requests':[row]}]):
                self.assertEqual(run_detail(TAKE)['phase'],expected)
        with patch('dance_flow.json_http', side_effect=[{**record,'status':'failed'}, Failure('offline','离线')]):
            result=run_detail(TAKE)
            self.assertEqual(result['phase'],'failed')
            self.assertEqual(result['receipt_error'],'offline')
