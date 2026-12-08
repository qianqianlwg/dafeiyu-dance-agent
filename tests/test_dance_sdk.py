import base64
import json
from unittest import TestCase, mock

from src.config.loader import ConfigLoader
from src.dance.provider import ModelOutputError
from src.dance.sdk_provider import Antigravity


class AntigravityDanceTest(TestCase):
    def attempt(self, value):
        import google.antigravity as sdk
        spec={'type':'object','properties':{'heard':{'type':'boolean'}},'required':['heard']}
        parts=[{'text':'only text first'}, {'inlineData':{'mimeType':'audio/ogg',
                                                        'data':base64.b64encode(b'test-audio').decode()}}]
        correction=({'role':'user','parts':[{'text':'fix previously invalid cut'}]},)
        audit={}; captured={}; saved=[]

        async def sample_chunks():
            yield sdk.types.ToolCall(name='finish')

        class Reply:
            stop_reason='sample'
            usage_metadata=sdk.types.UsageMetadata(prompt_token_count=42,cached_content_token_count=0)
            chunks=sample_chunks()
            async def structured_output(self): return value
            async def text(self): return '{"heard":true}'  # Ordinary text must never be used as a score.

        class FakeAgent:
            def __init__(self,config): captured['config']=config
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
            async def chat(self,text):
                captured['content']=text
                return Reply()

        model=Antigravity('https://orca.newrank.cn/api/v1beta','gemini-4-carbon','LOW','test-key')
        with mock.patch.object(sdk,'Agent',FakeAgent):
            result=model(parts,spec,audit,lambda:None,saved.append,tool_history=correction)
        cfg=captured['config']
        self.assertEqual(cfg.model.endpoint.base_url,'https://orca.newrank.cn/api')
        self.assertEqual(cfg.model.endpoint.options.thinking_level,sdk.ThinkingLevel.LOW)
        self.assertEqual(json.loads(cfg.response_schema),spec)
        self.assertEqual(cfg.retry_config.api_retry.max_retries,0)
        self.assertEqual(captured['content'][0],parts[0]['text'])
        self.assertEqual(captured['content'][1].data,b'test-audio')
        self.assertEqual(captured['content'][2],correction[0]['parts'][0]['text'])
        self.assertEqual(audit['usageMetadata'],{'promptTokenCount':42,'cachedContentTokenCount':0})
        self.assertEqual(json.loads(saved[0]),result.args)
        return result

    def test_returns_structured_output_without_native_tool_history(self):
        submission=self.attempt({'heard':True})
        self.assertEqual(submission.args,{'heard':True})
        self.assertIsNone(submission.model_content)

    def test_missing_and_invalid_structured_output_are_errors(self):
        for invalid in (None,{'heard':'yes'}):
            with self.subTest(invalid=invalid),self.assertRaises(ModelOutputError):
                self.attempt(invalid)

    def test_invalid_cut_retries_structured_score_with_same_model(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from src.dance.provider import ScoreSubmission
        from src.dance.service import DanceService
        from src.dance.storage import dump,read
        calls=[]
        valid={'heard':True,'start':1,'end':31,'style':'Hip-hop','moves':[
            {'move':'005','end':(i+1)*2,'hit':i*2+1,'speed':5} for i in range(15)]}
        wrong={**valid,'moves':[dict(valid['moves'][0],end=2.5),*valid['moves'][1:]]}

        class Model:
            model='carbon'
            thinking='LOW'
            structured_output=True
            def __call__(self,parts,schema,audit,publish,save_text,*,tool_history,log_io):
                calls.append(tool_history)
                return ScoreSubmission(valid if tool_history else wrong,None)

        with TemporaryDirectory() as tmp:
            folder=Path(tmp); media=folder/'media'; media.write_bytes(b'track')
            dump(folder/'record.json',{'events':[]})
            svc=DanceService(Model(),prompt=ConfigLoader().get_agent('dance').prompt_config)
            try:
                score=svc._compose_score(folder,[{'text':'test'}],
                    [{'no':5,'id':'x','take':'t','frames':61}],100,None,media)
            finally:
                svc.executor.shutdown()
            self.assertEqual(score['moves'][0]['end'],2)
            self.assertEqual(read(folder/'receipts/attempt-01.json')['outcome'],'structured_score_repair_requested')
            self.assertEqual(read(folder/'receipts/attempt-02.json')['outcome'],'accepted')
            self.assertEqual(len(calls),2)
            self.assertEqual(set(calls[1][0]['parts'][0]),{'text'})
            repair=calls[1][0]['parts'][0]['text']
            self.assertIn('motion_does_not_fit',repair)
            self.assertIn('"move": "005"',repair)

    def test_legacy_mode_uses_sdk_in_dance_agent(self):
        import os
        from unittest.mock import patch
        from src.agents.dance_agent import DanceAgent
        loader=ConfigLoader(); config=loader.get_agent('dance')
        with patch.dict(os.environ, {'DANCE_INPUT_MODE': ''}):
            agent=DanceAgent.from_config(config,loader.get_model_provider(config.model.provider))
        try:
            self.assertIsInstance(agent.dance.provider,Antigravity)
            self.assertTrue(all(isinstance(p,Antigravity) for p in agent.dance.fallback_providers))
        finally:
            agent.dance.executor.shutdown()
