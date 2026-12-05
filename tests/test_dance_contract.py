import http.client
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase, mock

from src.config.loader import ConfigLoader
from src.dance.provider import (ConnectionFailed, FirstVisibleTimeout, Gemini, ModelOutputError,
                                SCORE_TOOL, ScoreSubmission, UnknownOutcome)
from src.dance.library import Library
from src.dance.storage import dump


class ProviderTests(TestCase):
    def run_fake(self, events, code=200):
        response = mock.Mock()
        response.status = code
        response.getheader.return_value = 'text/event-stream'
        response.readline.side_effect = io.BytesIO(b''.join(b'data: '+json.dumps(e).encode()+b'\n\n' for e in events)).readline
        gateway = mock.Mock()
        gateway.getresponse.return_value = response
        client = Gemini('https://model.invalid/api/v1beta','gemini-4-neon','LOW','test-only-value')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            audit={}; text=[]
            if code==504 or not any('finishReason' in c for e in events for c in e.get('candidates',[])):
                with self.assertRaises(UnknownOutcome):
                    client([{'text':'test'}],{},audit,lambda:None,text.append)
            else:
                self.assertEqual(client([{'text':'test'}],{},audit,lambda:None,text.append),{'ok':True})
                self.assertEqual(audit['usageMetadata']['cachedContentTokenCount'],5)
                self.assertEqual(text,['{"ok":true}'])
            self.assertEqual(gateway.request.call_count,1)
            self.assertNotIn('test-only-value',str(audit))
        return audit,text

    def test_streaming_token_receipt_and_thought_filter(self):
        self.run_fake([{'modelVersion':'gemini-4-neon','candidates':[{'content':{'parts':[
            {'thought':True,'text':'do not persist'},{'text':'{"ok":'}]}}]},
            {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'true}'}]}}],
             'usageMetadata':{'promptTokenCount':10,'cachedContentTokenCount':5,'candidatesTokenCount':3}}])

    def test_native_tool_continuation_preserves_the_signed_model_turn(self):
        parts = [{'text':'原始提示词'},{'inlineData':{'mimeType':'audio/mpeg','data':'dGVzdA=='}}]
        spec = {'type':'object','properties':{'ok':{'type':'boolean'}}}
        call = {'functionCall':{'name':SCORE_TOOL,'args':{'ok':False},'id':'call-1'},'thoughtSignature':'opaque'}
        corrected = {'functionCall':{'name':SCORE_TOOL,'args':{'ok':True}}}
        responses = []
        for part in (call,corrected):
            response = mock.Mock(status=200)
            response.getheader.return_value = 'text/event-stream'
            event = {'modelVersion':'gemini-4-neon','candidates':[{'finishReason':'STOP','content':{'parts':[part]}}]}
            response.readline.side_effect = io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n\n').readline
            responses.append(response)
        gateway = mock.Mock()
        gateway.getresponse.side_effect = responses
        client = Gemini('https://model.invalid/api/v1beta','gemini-4-neon','LOW','test-only-value')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            audit = {}; saved = []
            first = client(parts,spec,audit,lambda:None,saved.append,tool_history=())
            result = client(parts,spec,{},lambda:None,saved.append,tool_history=first.feedback({'code':'test'}))
        one,two = [json.loads(c.kwargs['body']) for c in gateway.request.call_args_list]
        self.assertEqual(one['contents'],[{'role':'user','parts':parts}])
        self.assertEqual(one['tools'][0]['functionDeclarations'][0]['parametersJsonSchema'],spec)
        self.assertNotIn('responseJsonSchema', one['generationConfig'])
        self.assertEqual(two['contents'][1],{'role':'model','parts':[call]})
        self.assertEqual(two['contents'][2]['parts'][0]['functionResponse'],
                         {'name':SCORE_TOOL,'id':'call-1','response':{'error':{'code':'test'}}})
        self.assertEqual(result.args,{'ok':True})
        self.assertEqual(saved,['{"ok":false}','{"ok":true}'])
        self.assertIn('firstVisible',audit['timing']['atMs'])

    def test_complete_tool_does_not_require_model_version_or_stop(self):
        spec = {'type':'object'}
        for version,reason,verification in ((None,None,'missing'),('other','OTHER','different'),
                                            (None,'STOP','missing'),(None,'MAX_TOKENS',None),
                                            ('gemini-4-neon','SAFETY',None)):
            with self.subTest(version=version,reason=reason):
                candidate = {'content':{'parts':[{'functionCall':{'name':SCORE_TOOL,'args':{'moves':[]}}}]}}
                if reason is not None:
                    candidate['finishReason'] = reason
                event = {'candidates':[candidate]}
                if version is not None:
                    event['modelVersion'] = version
                response = mock.Mock(status=200)
                response.getheader.return_value = 'text/event-stream'
                response.readline.side_effect = io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n\n').readline
                gateway = mock.Mock()
                gateway.getresponse.return_value = response
                client = Gemini('https://model.invalid/api/v1beta','gemini-4-neon','LOW','test-key')
                with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
                    audit = {}
                    if verification is None:
                        with self.assertRaisesRegex(ValueError,'长度上限|被拦截'):
                            client([],spec,audit,lambda:None,lambda _:None,tool_history=())
                    else:
                        result = client([],spec,audit,lambda:None,lambda _:None,tool_history=())
                        self.assertEqual(result.args,{'moves':[]})
                        self.assertEqual(audit['modelVerification'],verification)
                        self.assertTrue(audit['warnings'])

    def test_log_keeps_all_calls_while_first_tool_call_wins(self):
        from src.dance.io_log import AttemptLog
        key = 'test-only-value'
        part = {'functionCall':{'name':SCORE_TOOL,'args':{'style':'流行','moves':[]}}}
        event = {'candidates':[{'content':{'parts':[part]},'finishReason':'STOP'}]}
        line = b'data: '+json.dumps(event,ensure_ascii=False).encode()+b'\r\n'
        later = line.replace('流行'.encode(),'后来一条'.encode())
        body = [line,b'\r\n',later,b'\r\n',b': '+key.encode()+b' \xff\n']
        response = mock.Mock(status=200)
        response.getheader.return_value = 'text/event-stream'
        response.readline.side_effect = io.BytesIO(b''.join(body)).readline
        gateway = mock.Mock()
        gateway.getresponse.return_value = response
        client = Gemini('https://model.invalid/api/v1beta','gemini-4-neon','LOW',key)
        with TemporaryDirectory() as tmp:
            log = AttemptLog(Path(tmp)/'model-io'/'attempt-01.jsonl',key)
            with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
                audit = {}
                result = client([{'inlineData':{'mimeType':'audio/mpeg','data':'dGVzdA=='}}],{},audit,lambda:None,
                                lambda _:None,tool_history=(),log_io=log)
                self.assertEqual(result.args['style'],'流行')
                self.assertEqual(result.model_content['parts'],[part])
                self.assertEqual((audit['toolCallCount'],audit['selectedToolCall']),(2,1))
                self.assertEqual(gateway.request.call_count,1)
            log.close()
            raw = log.path.read_text(encoding='utf-8')
            self.assertNotIn(key,raw)
            self.assertNotIn('Authorization',raw)
            rows = [json.loads(x) for x in raw.splitlines()]
            self.assertEqual(rows[0]['body'].encode(),gateway.request.call_args.kwargs['body'])
            self.assertEqual(rows[1]['status'],200)
            actual = [r['line'].encode('utf-8',errors='surrogateescape') for r in rows[2:]]
            self.assertEqual(actual,body[:-1]+[b': [REDACTED] \xff\n'])

    def test_orca_split_score_call_is_joined_before_invoking_tool(self):
        head = {'functionCall':{'name':SCORE_TOOL,'args':{}},'thoughtSignature':'opaque'}
        continuation = {'functionCall':{'name':'','args':{'moves':[],'style':'流行'}}}
        unrelated = {'functionCall':{'name':SCORE_TOOL,'args':{'moves':[],'style':'忽略'}}}
        events = [dict(candidates=[dict(content={'parts':[p]},finishReason='STOP')])
                  for p in (head,continuation,unrelated)]
        response = mock.Mock(status=200)
        response.getheader.return_value = 'text/event-stream'
        response.readline.side_effect = io.BytesIO(b''.join(b'data: '+json.dumps(e).encode()+b'\n\n' for e in events)).readline
        gateway = mock.Mock()
        gateway.getresponse.return_value = response
        client = Gemini('https://model.invalid/api/v1beta','gemini-3.8-flash','LOW','test-key')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            audit = {}
            submission = client([],{},audit,lambda:None,lambda _:None,tool_history=())
        self.assertEqual(submission.args,continuation['functionCall']['args'])
        self.assertEqual(submission.model_content['parts'],[{'functionCall':{'name':SCORE_TOOL,
            'args':submission.args},'thoughtSignature':'opaque'}])
        self.assertEqual((audit['toolCallCount'],audit['selectedToolCall']),(3,1))
        self.assertTrue(audit['toolCallFragmentsJoined'])
        self.assertEqual(audit['timing']['firstVisibleTimeoutMs'],100000)

    def test_split_tool_calls_with_different_ids_are_not_joined(self):
        from src.dance.provider import score_call
        head = {'functionCall':{'name':SCORE_TOOL,'args':{},'id':'one'}}
        tail = {'functionCall':{'name':'','args':{'moves':[]},'id':'two'}}
        self.assertEqual(score_call([head,tail]),(0,head,head,False))

    def test_orca_stream_reassembles_json_argument_substrings(self):
        from src.dance.provider import score_call
        head = {'functionCall':{'name':SCORE_TOOL,'args':{}},'thoughtSignature':'opaque'}
        blank = {'functionCall':{'name':'','args':{}}}
        def fragment(text, ident='call-1'):
            return {'functionCall':{'args':{'arguments':text},'id':ident}}
        args = {'heard':True,'start':2,'end':32,'style':'流行','moves':[{'move':'010'}]}
        raw = json.dumps(args,ensure_ascii=False)
        pieces = [fragment(raw[i:i+7]) for i in range(0,len(raw),7)]
        later = {'functionCall':{'name':SCORE_TOOL,'args':{'style':'另一次'}}}
        index,source,parsed,joined = score_call([head,blank,*pieces,later])
        self.assertEqual((index,source,joined),(0,head,True))
        self.assertEqual(parsed,{'thoughtSignature':'opaque','functionCall':{'name':SCORE_TOOL,'args':args,'id':'call-1'}})
        self.assertIs(score_call([head,blank,pieces[0],fragment(raw[7:],'other'),later])[2],later)
        self.assertIsNone(score_call([head,blank,pieces[0]])[2])

    def test_escaped_text_score_is_not_invented_as_a_tool_call(self):
        status = {'heard':False,'start':0,'end':0,'style':'','moves':[]}
        model_parts = [{'text':'ignored','thought':True},{'text':'<escape>'+json.dumps(status)+'</escape>'}]
        event = {'candidates':[{'finishReason':'STOP','content':{'parts':model_parts}}]}
        response = mock.Mock(status=200)
        response.getheader.return_value = 'text/event-stream'
        response.readline.side_effect = io.BytesIO(b'data: '+json.dumps(event).encode()+b'\n\n').readline
        gateway = mock.Mock()
        gateway.getresponse.return_value = response
        client = Gemini('https://model.invalid/api/v1beta','gemini-3.8-flash','LOW','test-key')
        audit = {}
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            submission = client([],{},audit,lambda:None,lambda _:None,tool_history=())
        self.assertEqual(submission.args,status)
        self.assertEqual(audit['scoreSource'],'text_json')
        self.assertIsNone(submission.model_content)
        with self.assertRaises(ValueError):
            submission.feedback({'code':'test'})

    def test_connect_failure_is_classified_before_request_is_sent(self):
        gateway = mock.Mock()
        gateway.connect.side_effect = OSError('refused')
        client = Gemini('https://model.invalid/api/v1beta','gemini-4-carbon','LOW','test-key')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            with self.assertRaises(ConnectionFailed):
                client([],{}, {},lambda:None,lambda _:None,tool_history=())
        gateway.request.assert_not_called()
        gateway.connect.side_effect = None
        gateway.request.side_effect = OSError('broken after send started')
        with mock.patch('src.dance.provider.http.client.HTTPSConnection',return_value=gateway):
            with self.assertRaises(UnknownOutcome):
                client([],{}, {},lambda:None,lambda _:None,tool_history=())

    def test_orca_json_fence_with_false_heard_is_not_success(self):
        from src.dance.provider import parse_body
        from src.dance.contract import validate

        result=parse_body('```json\n{"heard": false, "moves": []}\n```')
        with self.assertRaisesRegex(ValueError,'heard=false'):
            validate(result,[],100)
        with self.assertRaisesRegex(ValueError,'没有返回舞谱正文'):
            parse_body(' ')

    def test_gateway_timeout_does_not_retry(self):
        self.run_fake([],504)

    def test_partial_text_recoverable_without_retry(self):
        _,text=self.run_fake([{'candidates':[{'content':{'parts':[{'text':'{"ok":'}]}}]}])
        self.assertEqual(text,['{"ok":'])


    def run_delayed_stream(self, phase):
        limit = .2
        release = Event()
        first = b'data: {"modelVersion":"gemini-4-neon"}\n\n'
        last = b'data: {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]}\n\n'

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                if phase == 'headers':
                    release.wait(3)
                    return
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()  # HTTP/1.0 detaches the socket in getresponse.
                try:
                    if phase == 'heartbeats':
                        while not release.is_set():
                            self.wfile.write(b': heartbeat\n\ndata: \n\ndata: {}\n\n')
                            release.wait(.02)
                    elif phase == 'partial':
                        self.wfile.write(first[:-1])  # No dispatch delimiter yet.
                        release.wait(3)
                    else:
                        self.wfile.write(first)
                        if phase == 'visible':
                            self.wfile.write(b'data: {"candidates":[{"content":{"parts":[{"text":"{"}]}}]}\n\n')
                            if not release.wait(limit * 2):
                                self.wfile.write(last.replace(b'"{}"',b'"}"'))
                        else:
                            while not release.is_set():
                                self.wfile.write(b'data: {"candidates":[{"content":{"parts":[{"thought":true,"text":"reasoning"},{"text":"  "}]}}],"usageMetadata":{"promptTokenCount":5}}\n\n')
                                release.wait(.02)
                except OSError:
                    pass

            def log_message(self,*args):
                pass

        audit = {}
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            thread = Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
            thread.start()
            client = Gemini(f'https://127.0.0.1:{server.server_port}','gemini-4-neon','LOW','test-key',
                            timeout=2,first_visible_timeout=limit)
            try:
                with mock.patch('src.dance.provider.http.client.HTTPSConnection',http.client.HTTPConnection):
                    if phase == 'visible':
                        self.assertEqual(client([{'text':'test'}],{},audit,lambda:None,lambda text:None),{})
                    else:
                        with self.assertRaises(FirstVisibleTimeout):
                            client([{'text':'test'}],{},audit,lambda:None,lambda text:None)
            finally:
                release.set()
                server.shutdown()
                thread.join()
        return audit['timing']['atMs'], limit * 1000

    def test_hard_deadline_until_first_visible_text(self):
        for phase in ('headers','heartbeats','partial','thoughts'):
            with self.subTest(phase=phase):
                marks, limit = self.run_delayed_stream(phase)
                elapsed = marks['firstVisibleTimeout']-marks['bodySent']
                self.assertAlmostEqual(elapsed,limit,delta=limit)
                self.assertEqual('firstData' in marks,phase == 'thoughts')
                self.assertNotIn('firstVisible',marks)
                self.assertEqual('headers' in marks,phase != 'headers')
                self.assertEqual('firstStreamLine' in marks,phase != 'headers')

    def test_finishes_on_done_or_short_grace_even_if_socket_stays_open(self):
        for done in (False,True):
            with self.subTest(done=done):
                release = Event()
                part = {'functionCall':{'name':SCORE_TOOL,'args':{'moves':[]}}}
                score = {'candidates':[{'finishReason':'STOP','content':{'parts':[part]}}]}
                usage = {'usageMetadata':{'promptTokenCount':57}}
                class Handler(BaseHTTPRequestHandler):
                    def do_POST(self):
                        self.rfile.read(int(self.headers['Content-Length']))
                        self.send_response(200)
                        self.send_header('Content-Type','text/event-stream')
                        self.end_headers()
                        try:
                            for event in (score,usage):
                                self.wfile.write(b'data: '+json.dumps(event).encode()+b'\n\n')
                            if done:
                                self.wfile.write(b'data: [DONE]\n\n')
                            while not release.wait(.02):
                                self.wfile.write(b': heartbeat\n\n')
                        except OSError:
                            pass
                    def log_message(self,*args):
                        pass
                with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
                    thread = Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
                    thread.start()
                    audit = {}
                    client = Gemini(f'https://127.0.0.1:{server.server_port}','gemini-3.8-flash','LOW','test-key',
                                    timeout=2,first_visible_timeout=1)
                    try:
                        with mock.patch('src.dance.provider.http.client.HTTPSConnection',http.client.HTTPConnection), \
                             mock.patch('src.dance.provider.TERMINAL_DRAIN_SECONDS',.15):
                            sub = client([],{},audit,lambda:None,lambda _:None,tool_history=())
                    finally:
                        release.set()
                        server.shutdown()
                        thread.join()
                self.assertEqual(sub.args,{'moves':[]})
                self.assertEqual(audit['usageMetadata']['promptTokenCount'],57)
                self.assertEqual(audit['streamClosure'],'done' if done else 'terminal_grace_elapsed')
                marks = audit['timing']['atMs']
                self.assertLess(marks['streamEnd']-marks['finishSeen'],800)

    def test_first_visible_text_releases_deadline_for_remaining_output(self):
        marks, limit = self.run_delayed_stream('visible')
        self.assertLess(marks['firstData']-marks['bodySent'],limit)
        self.assertLess(marks['firstVisible']-marks['bodySent'],limit)
        self.assertGreater(marks['lastVisible']-marks['bodySent'],limit)
        self.assertNotIn('firstVisibleTimeout',marks)


class ScoreContractTests(TestCase):
    def test_compact_v1_retains_action_poses_and_nonredundant_cues(self):
        from src.dance.contract import compact_v1
        base = '侧移收腕回位｜双腕靠近时短促｜身体向左侧移并回到原位，双腕短促靠近，双脚先后向外打开｜起止姿态相同：双腕低于肩，双脚位置较窄。'
        self.assertEqual(compact_v1(base),
            '向左侧移后回位，双腕短促靠近，双脚先后向外打开｜起收均为：双腕低于肩，双脚位置较窄。')
        first = base.replace('双腕靠近时短促','首次双腕靠近较短促')
        self.assertTrue(compact_v1(first).endswith('｜首次双腕靠近较短促'))
        self.assertEqual(compact_v1('无分栏的说明。'),'无分栏的说明。')

    def test_yaml_field_text_updates_prompt_and_schema_together(self):
        from src.dance.contract import prompt_blocks, schema
        prompt = ConfigLoader().get_agent('dance').prompt_config
        prompt['fields']['move']['sound'] = '测试：只描述当前音乐重音。'
        shared, task = prompt_blocks([], 'v1', full_seconds=169.35, prompt=prompt)
        self.assertIn(prompt['system'].translate(str.maketrans('。，、；', '.,,;')),shared)
        self.assertIn('约 169.35 秒',task)
        self.assertIn('sound(测试:只描述当前音乐重音.)',task)
        sound = schema(True,prompt)['properties']['moves']['items']['properties']['sound']
        self.assertEqual(sound,{'type':'string','description':'测试:只描述当前音乐重音.'})

    def test_model_text_normalizes_separators_but_preserves_structure(self):
        from src.dance.contract import prompt_blocks
        prompt = ConfigLoader().get_agent('dance').prompt_config
        src = '向左侧移。｜起收均为：双脚并拢|短促回位。'
        clip = dict(no=2, group='LA Hip-hop', speedScore=1, speedOrder=0, seconds=2.,
                    descriptions={'v1':src, 'choreo':src})
        for arm in ('v1','choreo'):
            with self.subTest(arm=arm):
                shared,task = prompt_blocks([clip],arm,full_seconds=169.35,prompt=prompt)
                self.assertIn('LA Hip-hop:\n002,1/10,2.0s\n向左侧移. 起收均为:双脚并拢. 短促回位.',shared)
                self.assertNotRegex(shared + task, r'[｜|【】。，、；：（）–]')
                self.assertIn('30-60 秒',task)
                self.assertEqual(json.loads(task.splitlines()[-1])['move'],'010')
        self.assertEqual(clip['descriptions']['v1'],src)

    def test_model_contract_describes_clocks_and_normalizes_approved_ids(self):
        from src.dance.contract import decode_model_score, schema
        prompt=ConfigLoader().get_agent('dance').prompt_config
        spec=schema(True,prompt)
        self.assertIn('原曲',spec['properties']['end']['description'])
        fields=spec['properties']['moves']['items']['properties']
        self.assertEqual(fields['move']['type'],'string')
        self.assertIn('选段内',fields['end']['description'])
        self.assertEqual((fields['speed']['minimum'],fields['speed']['maximum']),(1,10))
        self.assertNotIn('heard',schema(False,prompt)['properties'])
        original={'moves':[{'move':'010'},{'move':'1234'}]}
        catalog=[{'no':10},{'no':1234}]
        self.assertEqual([m['move'] for m in decode_model_score(original,catalog)['moves']],[10,1234])
        self.assertEqual(original['moves'][0]['move'],'010')
        for good in (10,'10','0010',' 010'):
            self.assertEqual(decode_model_score({'moves':[{'move':good}]},catalog)['moves'][0]['move'],10)
        for bad in ('011',True,10.1,[],None):
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,'不在本次已审动作池'):
                decode_model_score({'moves':[{'move':bad}]},catalog)
        with self.assertRaisesRegex(ValueError,'heard=false'):
            decode_model_score({'heard':False,'start':0,'end':0,'duration':0,'style':'','moves':[]},catalog)


    def test_normalizes_display_fields_duration_and_only_subframe_time_errors(self):
        from src.dance.contract import decode_model_score, validate
        catalog = [{'no':10,'title':'换重步'}]
        raw = dict(heard=True,start=10,end=40,duration=99,other='ignored',moves=[
            dict(move='10',end=15,hit=3,speed='7',sound='鼓点\n留白',extra='ignored'),
            dict(move=10,end=29.98,hit=30.01,speed=None)])
        warnings=[]
        answer = decode_model_score(raw,catalog,warnings=warnings)
        self.assertEqual(validate(answer,catalog,50),(10,30))
        self.assertEqual([r['speed'] for r in answer['moves']],[7,5])
        self.assertEqual(answer['moves'][0]['sound'],'鼓点 留白')
        self.assertEqual(answer['moves'][1]['name'],'换重步')
        self.assertEqual(answer['moves'][1]['idea'],'')
        self.assertEqual((answer['moves'][1]['end'],answer['moves'][1]['hit']),(30,30))
        self.assertEqual(len(warnings),2)
        self.assertNotIn('other',answer)
        self.assertNotIn('extra',answer['moves'][0])
        raw['moves'][1].update(end=29.8,hit=29)
        with self.assertRaisesRegex(ValueError,'末句'):
            validate(decode_model_score(raw,catalog),catalog,50)
        raw['moves'][1].update(end=30,hit=32)
        with self.assertRaisesRegex(ValueError,'重音无效'):
            validate(decode_model_score(raw,catalog),catalog,50)


class LibraryTests(TestCase):
    def test_english_card_details_are_snapshotted_only_for_matching_source(self):
        from hashlib import sha256
        from src.dance.contract import description, prompt_blocks
        with TemporaryDirectory() as tmp:
            lib=Library(Path(tmp))
            text='侧移收腕回位｜2.00 秒｜中幅度 · 整体中速｜向左侧移。'
            dump(lib.root/'catalog.json',{'clips':[dict(no=2,id='m',take='v',scope='full',researchOnly=False,
                file='clips/002.npz',group='流行基础',speedScore=1,speedOrder=0,seconds=2.0,descriptions={'v1':text,'choreo':text})]})
            lib.change(2,True)
            dump(lib.root/'card-details-en.json',{'translations':{
                '002:v1':{'sha256':sha256(description(text,'v1').encode()).hexdigest(),'text':'Step left and return.'},
                '002:choreo':{'sha256':'stale','text':'Never send stale translation.'}}})
            catalog=lib.approved()
            self.assertEqual(catalog[0]['descriptionsEn'],{'v1':'Step left and return.'})
            self.assertEqual(catalog[0]['descriptions']['v1'],text)
            prompt=ConfigLoader().get_agent('dance').prompt_config
            prompt['catalog']['description_language']='zh'
            prompt['catalog']['compact_v1']=False
            shared,_=prompt_blocks(catalog,'v1',full_seconds=169.35,prompt=prompt)
            self.assertIn('002,1/10,2.0s\n侧移收腕回位. 向左侧移.',shared)
            self.assertNotIn('Step left and return.',shared)
            prompt['catalog']['description_language']='en'
            shared,_=prompt_blocks(catalog,'v1',full_seconds=169.35,prompt=prompt)
            self.assertIn('编号,速度,时长\n流行基础:\n002,1/10,2.0s\nStep left and return.',shared)
            self.assertNotIn('中幅度',shared)
            self.assertNotIn('2.00 秒',shared)
            self.assertNotIn('侧移收腕回位',shared)

    def test_review_reset_disables_pending_in_subsequent_snapshots(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); lib=Library(root)
            dump(lib.root/'catalog.json',{'clips':[{'no':5,'id':'m','take':'v','scope':'full','researchOnly':False,'file':'clips/005.npz'}]})
            self.assertEqual(lib.approved(),[])
            lib.change(5,True)
            snap=lib.approved()
            self.assertEqual(len(snap),1)
            lib.change(5,False)
            self.assertEqual(lib.approved(),[])
            self.assertTrue(snap[0]['enabled'])
            self.assertEqual(lib.change(5,None),{'no':5,'reviewed':False,'enabled':False})
            self.assertEqual(lib.approved(),[])


class FallbackTests(TestCase):
    def scenario(self, primary, neon, flash):
        from src.dance.service import DanceService
        from src.dance.storage import read
        from src.dance.provider import ConfigurationError
        from pathlib import Path

        valid={'heard':True,'start':2,'end':32,'duration':30,'style':'Hip-hop',
               'moves':[dict(move='005',end=(i+1)*2,hit=i*2+1,speed=5,name='交叉步',lead='脚步',
                             sound='鼓点',idea='换重接下句') for i in range(15)]}
        calls=[]
        refs=[]
        histories=[]
        class Fake:
            thinking='LOW'
            def __init__(self,name,items):
                self.model=name
                self.responses=iter(items)
            def __call__(self,parts,schema,audit,publish,save_text,*,tool_history,log_io):
                calls.append(self.model); refs.append((id(parts),json.dumps(schema,sort_keys=True))); histories.append(tool_history)
                audit['usageMetadata']={'promptTokenCount':16}
                audit['httpStatus']=200
                value=next(self.responses)
                if isinstance(value,Exception):
                    raise value
                if value == 'escaped_invalid':
                    return ScoreSubmission({**valid,'moves':[]},None)
                if value == 'short_motion':
                    value = {**valid, 'moves':[dict(valid['moves'][0],end=2.4),*valid['moves'][1:]]}
                args = valid if value=='valid' else value
                part = {'functionCall':{'name':SCORE_TOOL,'id':'test-call','args':args}}
                save_text('saved'); return ScoreSubmission(args,{'role':'model','parts':[part]},'test-call')
        with TemporaryDirectory() as tmp:
            path=Path(tmp); fixture=path/'media'; fixture.write_bytes(b'track')
            dump(path/'record.json',{'events':[]})
            svc=DanceService(Fake('carbon',primary),prompt=ConfigLoader().get_agent('dance').prompt_config,
                             fallback_providers=(Fake('neon',neon),Fake('flash',flash)))
            try:
                result=svc._compose_score(path,[{'text':'fixture'}],
                    [{'no':5,'id':'x','take':'v','frames':61}],100,None,fixture)
            except (UnknownOutcome,ConfigurationError,ValueError,RuntimeError) as e:
                result=e
            finally:
                svc.executor.shutdown()
            receipts=[read(p) for p in sorted((path/'receipts').glob('attempt-??.json'))]
            for receipt in receipts:
                io_path = path/receipt['ioLog']
                self.assertEqual(io_path.parent.name,'model-io')
                last = json.loads(io_path.read_text(encoding='utf-8').splitlines()[-1])
                self.assertEqual(last['event'],'attempt_finished')
                self.assertEqual(last['outcome'],receipt['outcome'])
            self.assertEqual(len(set(refs)),1)
            self.assertEqual(read(path/'record.json')['requestAttempts'],len(calls))
            self.assertEqual(read(path/'record.json')['model'],calls[-1])
            for i,r in enumerate(receipts):
                if r['outcome']=='tool_retry_requested':
                    self.assertEqual(histories[i+1][0]['role'],'user')
                    retry = histories[i+1][0]['parts'][0]
                    self.assertEqual(set(retry),{'text'})
                    self.assertIn('submit_dance_score',retry['text'])
                    self.assertIn(r['errorDetail'],retry['text'])
                if r['outcome']=='text_score_repair_requested':
                    old_model,correction = histories[i+1]
                    self.assertEqual(old_model['role'],'model')
                    self.assertEqual(correction['role'],'user')
                    self.assertNotIn('functionResponse',correction['parts'][0])
                    self.assertIn(r['errorDetail'],correction['parts'][0]['text'])
                if r['outcome']=='repair_requested':
                    feedback = histories[i+1][1]['parts'][0]['functionResponse']
                    self.assertEqual(feedback['response']['error'],r['validationError'])
                    self.assertEqual(feedback['id'],'test-call')
            return result,calls,receipts

    def test_first_carbon_success_never_calls_fallback(self):
        result,calls,receipts=self.scenario(['valid'],['valid'],['valid'])
        self.assertEqual(calls,['carbon']); self.assertEqual(receipts[0]['outcome'],'accepted')
        self.assertEqual(result['start'],2)

    def test_neon_fallback_stops_on_success(self):
        _,calls,receipts=self.scenario([ConnectionFailed('建联失败')],['valid'],['valid'])
        self.assertEqual(calls,['carbon','neon'])
        self.assertEqual([r['outcome'] for r in receipts],['connection_failed','accepted'])

    def test_fallback_chain_is_only_for_connection_failures(self):
        failure = ConnectionFailed('请求尚未发送')
        _,calls,receipts=self.scenario([failure],[failure],['valid'])
        self.assertEqual(calls,['carbon','neon','flash'])
        self.assertEqual([r['outcome'] for r in receipts],['connection_failed','connection_failed','accepted'])
        reason = ValueError('HTTP 400')
        result,calls,receipts=self.scenario([reason],['valid'],['valid'])
        self.assertIs(result,reason)
        self.assertEqual(calls,['carbon'])
        self.assertEqual(receipts[-1]['outcome'],'failed')

    def test_no_usable_tool_call_retries_the_same_model(self):
        missing = ModelOutputError('模型没有返回参数完整的 submit_dance_score 工具调用')
        result,calls,receipts=self.scenario([missing,'valid'],['valid'],['valid'])
        self.assertEqual(result['start'],2)
        self.assertEqual(calls,['carbon','carbon'])
        self.assertEqual([r['outcome'] for r in receipts],['tool_retry_requested','accepted'])
        for second,outcome in ((missing,'invalid_tool_output'),
                               (ConnectionFailed('修正轮未建联'),'connection_failed')):
            result,calls,receipts=self.scenario([missing,second],['valid'],['valid'])
            self.assertIs(result,second)
            self.assertEqual(calls,['carbon','carbon'])
            self.assertEqual(receipts[-1]['outcome'],outcome)

    def test_escaped_invalid_score_retries_same_model_without_fake_function_response(self):
        result,calls,receipts=self.scenario(['escaped_invalid','valid'],['valid'],['valid'])
        self.assertEqual(result['start'],2)
        self.assertEqual(calls,['carbon','carbon'])
        self.assertEqual([r['outcome'] for r in receipts],['text_score_repair_requested','accepted'])

    def test_short_motion_repaired_by_the_same_model(self):
        result,calls,receipts=self.scenario(['short_motion','valid'],['valid'],['valid'])
        self.assertEqual(calls,['carbon','carbon'])
        self.assertEqual(result['start'],2)
        self.assertEqual([r['outcome'] for r in receipts],['repair_requested','accepted'])
        error=receipts[0]['validationError']
        self.assertEqual((error['code'],error['phrase'],error['move']),('motion_does_not_fit',1,'005'))
        self.assertEqual((error['requiredSeconds'],error['sourceSeconds']),(2.4,2.0))

    def test_reports_all_motion_fit_errors_without_altering_authored_spans(self):
        from src.dance.native_tempo import TempoFitError, resolve_tempo
        catalog = [{'no':5,'id':'sample','take':'one','frames':61}]
        row = dict(move=5,speed=5,lead='',idea='')
        authored = {'moves':[{**row,'end':2.4,'hit':1.2},{**row,'end':4.4,'hit':3.4},
                             {**row,'end':7.0,'hit':5.7}]}
        with self.assertRaises(TempoFitError) as caught:
            resolve_tempo(authored,catalog)
        issues = caught.exception.details['issues']
        self.assertEqual([(e['phrase'],e['move'],e['start'],e['end'],e['requiredSeconds']) for e in issues],
                         [(1,'005',0.0,2.4,2.4),(3,'005',4.4,7.0,2.6)])

    def test_feedback_reports_coverage_and_fit_in_one_repair(self):
        moves = [dict(move='005',end=2.4,hit=1)]+[
            dict(move='005',end=2.4+i*1.9,hit=2.4+(i-1)*1.9+.8) for i in range(1,15)]
        score = dict(heard=True,start=2,end=32,style='流行',moves=moves)
        result,calls,receipts=self.scenario([score,'valid'],['valid'],['valid'])
        self.assertEqual(result['start'],2)
        self.assertEqual(calls,['carbon','carbon'])
        err=receipts[0]['validationError']
        self.assertEqual((err['code'],err['missingSeconds']),('score_coverage_gap',1.0))
        self.assertEqual([(e['code'],e['phrase']) for e in err['issues']],
                         [('score_coverage_gap',15),('motion_does_not_fit',1)])

    def test_second_invalid_score_does_not_switch_models(self):
        error,calls,receipts=self.scenario([{'moves':[]},'short_motion'],['valid'],['valid'])
        self.assertIsInstance(error,ValueError)
        self.assertEqual(calls,['carbon','carbon'])
        self.assertEqual([r['outcome'] for r in receipts],['repair_requested','validation_failed'])

    def test_unheard_audio_does_not_trigger_repair(self):
        error,calls,receipts=self.scenario([{'heard':False,'moves':[]}],['valid'],['valid'])
        self.assertIsInstance(error,ValueError)
        self.assertEqual(calls,['carbon'])
        self.assertEqual(receipts[0]['outcome'],'validation_failed')

    def test_sent_request_timeout_does_not_switch_models(self):
        timeout = FirstVisibleTimeout('没有可见正文')
        result,calls,receipts=self.scenario([timeout],['valid'],['valid'])
        self.assertIs(result,timeout)
        self.assertEqual(calls,['carbon'])
        self.assertEqual([r['outcome'] for r in receipts],['first_visible_timeout'])

    def test_unknown_and_authentication_errors_stop(self):
        from src.dance.provider import ConfigurationError
        for err in (UnknownOutcome('发送后断开'),ConfigurationError('网关未授权')):
            result,calls,receipts=self.scenario([err],['valid'],['valid'])
            self.assertIs(result,err); self.assertEqual(calls,['carbon']); self.assertTrue(receipts[0]['error'])
