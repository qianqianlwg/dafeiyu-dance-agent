"""Antigravity SDK transport for one structured dance-score turn."""
import asyncio
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit, urlunsplit

from .provider import (ConfigurationError, ConnectionFailed, FirstVisibleTimeout,
                       ModelOutputError, ScoreSubmission, UnknownOutcome)


class Antigravity:
    structured_output = True

    def __init__(self, endpoint, model, thinking, key, *, label='ORCA', timeout=100):
        self.endpoint = urlsplit(endpoint)
        u = self.endpoint
        if u.scheme != 'https' or not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment:
            raise ValueError('SDK 网关需为 HTTPS API 根路径')
        # The SDK appends /v1beta itself. Keep all other gateway path segments intact.
        path = u.path.rstrip('/').removesuffix('/v1beta')
        self.base_url = urlunsplit((u.scheme,u.netloc,path,'',''))
        self.model, self.thinking, self.key = model, thinking, key
        self.label, self.timeout = label, timeout

    def __call__(self, parts, schema, audit, publish, save_text, *, tool_history=(), log_io=None):
        if not self.key:
            raise ConfigurationError(f'未配置 {self.label} 的 API Key，未发送请求')
        try:
            from google.antigravity import (Agent, Audio, CapabilitiesConfig, GeminiAPIEndpoint,
                                            GeminiModelOptions, LocalAgentConfig, ModelTarget, ThinkingLevel, types)
            from jsonschema import Draft202012Validator
        except ImportError as exc:
            raise ConfigurationError('未安装 Antigravity SDK，请安装 dance-requirements.txt') from exc

        def safe(text):
            return str(text).replace(self.key,'[REDACTED]')

        def trace(event, **data):
            if log_io is not None:
                log_io(event,**data)

        history = []
        for message in tool_history:
            payloads = message.get('parts',[])
            if any(set(p) != {'text'} for p in payloads):
                raise ConfigurationError('结构化 SDK 请求不能续接原生 Gemini 的函数回执')
            history.extend(p['text'] for p in payloads)
        content = []
        for part in parts:
            if 'text' in part:
                content.append(part['text'])
            else:
                media = part['inlineData']
                content.append(Audio(data=base64.b64decode(media['data'],validate=True),mime_type=media['mimeType']))
        content.extend(history)
        start = time.monotonic()
        audit.update(responseFormat='antigravity_structured',sdkModelOutputRetries=2,sdkApiRetries=0,
                     generationConfig={'thinkingConfig':{'thinkingLevel':self.thinking}})
        marks = audit.setdefault('timing',{'unit':'ms','atMs':{}})['atMs']

        def mark(name):
            if name not in marks:
                marks[name] = round((time.monotonic()-start)*1000,3)
                publish()

        trace('sdk_request',endpoint=self.base_url,model=self.model,schema=schema,
              parts=[c if isinstance(c,str) else {'mimeType':c.mime_type,'bytes':len(c.data)} for c in content])
        mark('sdkStarting')
        submitted = False

        async def run(scratch):
            nonlocal submitted
            model = ModelTarget(name=self.model,endpoint=GeminiAPIEndpoint(base_url=self.base_url,api_key=self.key,
                                options=GeminiModelOptions(thinking_level=ThinkingLevel(self.thinking.lower()))))
            cfg = LocalAgentConfig(api_key=self.key,model=model,response_schema=schema,
                workspaces=[scratch],app_data_dir=str(Path(scratch)/'state'),
                capabilities=CapabilitiesConfig(enabled_tools=[],enable_subagents=False),
                retry_config=types.RetryConfig(api_retry=types.ModelAPIRetryConfig(max_retries=0),
                                               model_output_retry=types.ModelOutputRetryConfig(max_retries=2)),
                budget_config=types.BudgetConfig(max_model_calls=3))
            async with Agent(cfg) as agent:
                mark('sdkReady')
                submitted = True
                mark('sdkTurnStarted')
                reply = await agent.chat(content)
                try:
                    async for chunk in reply.chunks:
                        mark('firstSdkEvent')  # Not an HTTP/SSE opening timestamp.
                        if isinstance(chunk,types.ToolCall):
                            trace('sdk_tool_call',name=safe(chunk.name))
                    value = await reply.structured_output()
                    audit['sdkStopReason'] = str(reply.stop_reason)
                    trace('sdk_visible_text',text=safe(await reply.text()))
                    return value
                finally:
                    usage = reply.usage_metadata
                    if usage is not None:
                        counts = {'prompt_token_count':'promptTokenCount','cached_content_token_count':'cachedContentTokenCount',
                                  'candidates_token_count':'candidatesTokenCount','thoughts_token_count':'thoughtsTokenCount',
                                  'total_token_count':'totalTokenCount'}
                        audit['usageMetadata'] = {v:getattr(usage,k) for k,v in counts.items() if getattr(usage,k,None) is not None}

        try:
            with TemporaryDirectory(prefix='agentdance-sdk-',ignore_cleanup_errors=True) as scratch:
                value = asyncio.run(asyncio.wait_for(run(scratch),timeout=self.timeout))
            if value is None:
                raise ModelOutputError('SDK 未返回结构化舞谱，不从聊天正文提取')
            try:
                text = json.dumps(value,ensure_ascii=False,allow_nan=False)
            except (TypeError,ValueError) as exc:
                raise ModelOutputError('SDK 结构化对象不能编码为标准 JSON') from exc
            if safe(text) != text:
                raise ModelOutputError('模型输出包含凭据，未保存')
            trace('sdk_structured_output',text=text)
            save_text(text)
            err = next(Draft202012Validator(schema).iter_errors(value),None)
            if err:
                raise ModelOutputError(f'SDK 结构化舞谱的 {err.json_path} 不符合约定：{safe(err.message)[:180]}')
            mark('structuredOutput')
            return ScoreSubmission(value,None)
        except TimeoutError as exc:
            error = FirstVisibleTimeout if submitted else ConfigurationError
            raise error(f'SDK 在 {self.timeout:g} 秒内未返回结构化舞谱') from exc
        except (types.AntigravityExecutionError,types.AntigravityConnectionError,types.AntigravityValidationError) as exc:
            detail = safe(exc)[:300]
            lower = detail.lower()
            if any(s in lower for s in ('api endpoint only','api key not valid','invalid api key','unauthenticated','permission_denied','http 401','http 403')):
                raise ConfigurationError(detail) from exc
            if any(s in lower for s in ('improper format','malformed_function_call','model output error')) or isinstance(exc,types.AntigravityValidationError):
                raise ModelOutputError(detail) from exc
            if submitted and any(s in lower for s in ('connection refused','no such host')):
                raise ConnectionFailed(detail) from exc
            raise (UnknownOutcome if submitted else ConfigurationError)(detail) from exc
        finally:
            mark('end')
