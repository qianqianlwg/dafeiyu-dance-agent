"""Text-only music timeline adapter for the regular DanceAgent score workflow."""
import json
import asyncio
import httpx
from .provider import ScoreSubmission, ModelOutputError, ConfigurationError
from .storage import read, sha


from .stem_timeline import LEGACY_TIMELINE_BYTE_LIMIT as TIMELINE_BYTE_LIMIT


class ChannelFailure(RuntimeError):
    def __init__(self, detail, outcome='channel_failed'):
        super().__init__(detail)
        self.outcome = outcome


class ChannelRefusal(RuntimeError):
    pass


def policy_refusal(text):
    return ((('反蒸馏措施' in text or '反蒸餾措施' in text) and
             ('停止一切自动化' in text or '停止一切自動化' in text)) or
            any(code in text.lower() for code in
                ('content_policy_violation', 'safety_violation', 'content_filter')))



class BBMusicText:
    label='BB'
    thinking='默认'
    structured_output=True
    selection_flag='timelineRead'

    def __init__(self, key, model='gpt-6.2-sol', effort=None, *, label='BB',
                 base_url='https://www.bb-api.com/v1', first_timeout=15, first_token_timeout=30, total_timeout=180):
        self.label = label
        self.endpoint = base_url.rstrip('/') + '/responses'
        self.first_timeout = first_timeout
        self.first_token_timeout = first_token_timeout
        self.total_timeout = total_timeout
        if effort not in (None, 'low', 'medium', 'high'):
            raise ValueError('BB 思考档位须为 low、medium 或 high')
        self.effort=effort
        self.thinking=effort.upper() if effort else '默认'
        self.key=key
        self.model=model

    def timeline(self, assets, source_hash):
        root=assets/'music-timelines'/source_hash
        from .stem_timeline import MANIFEST, load
        if (root/MANIFEST).is_file():
            return load(root, source_hash)
        latest = root/'info-b-onsets-v2.json'
        info = latest if latest.is_file() else root/'info-b.json'
        if not info.is_file():
            raise ValueError('这首原曲还没有生成匹配的 B 版逐秒时间轴')
        meta=read(info)
        path=root/('timeline-b-onsets-v2.txt' if info == latest else 'timeline-b.txt')
        if meta['sourceSha256']!=source_hash or sha(path)!=meta['timelineSha256'] or path.stat().st_size>TIMELINE_BYTE_LIMIT:
            raise ValueError('时间轴哈希或大小校验失败')
        text=path.read_text('utf8')
        if not text.strip():raise ValueError('音乐时间轴为空')
        return text

    def prepare_timeline(self, assets, song, source_hash):
        from .stem_timeline import prepare
        return prepare(assets, song, source_hash)

    def prepare_prefix(self, assets, song, source_hash):
        from .stem_timeline import prepare
        return prepare(assets, song, source_hash, prefix=True)

    async def _stream(self, payload, audit, publish, save_text):
        loop = asyncio.get_running_loop()
        start = loop.time()
        at = audit['timing']['atMs']

        def stamp(name):
            at[name] = round((loop.time() - start) * 1000)

        def reject(text):
            if text:
                save_text(text.replace(self.key, '[redacted]'))
            raise ChannelRefusal(f'{self.label} 政策拒绝；未重试或切换渠道') from None

        text = []
        model = finish = usage = request_id = effort = None
        try:
            async with asyncio.timeout_at(start + self.first_timeout) as deadline:
                async with httpx.AsyncClient(timeout=None, follow_redirects=False) as client:
                    async with client.stream('POST', self.endpoint, json=payload,
                                             headers={'Authorization': 'Bearer ' + self.key}) as res:
                        audit['httpStatus'] = res.status_code
                        stamp('headers')
                        request_id = res.headers.get('x-request-id')
                        if not res.is_success:
                            if res.status_code in (400, 403, 422):
                                body = b''
                                async for piece in res.aiter_bytes():
                                    body += piece[:4096-len(body)]
                                    if len(body) >= 4096:
                                        break
                                detail = body.decode('utf-8', errors='replace')
                                if policy_refusal(detail):
                                    reject(detail)
                            raise ChannelFailure(f'{self.label} HTTP {res.status_code}')
                        if 'text/event-stream' not in res.headers.get('content-type', '').lower():
                            raise ChannelFailure(f'{self.label} 未返回 SSE 流')
                        async for line in res.aiter_lines():
                            if not line.startswith('data:'):
                                continue
                            value = line[5:].strip()
                            if not value:
                                continue
                            if value == '[DONE]':
                                break
                            try:
                                had_visible = 'firstVisible' in at
                                event = json.loads(value)
                                kind = event.get('type')
                                response = event.get('response') or {}
                                reported = response.get('model')
                                if reported is not None:
                                    audit['returnedModel'] = reported
                                    if reported != self.model:
                                        raise ChannelFailure(f'{self.label} 返回模型与请求不符')
                                    model = reported
                                if isinstance(response.get('service_tier'), str):
                                    audit['returnedServiceTier'] = response['service_tier']
                                if isinstance(response.get('usage'), dict):
                                    usage = response['usage']
                                returned = (response.get('reasoning') or {}).get('effort')
                                if isinstance(returned, str):
                                    effort = returned
                                if kind in ('error', 'response.failed', 'response.incomplete'):
                                    details = response.get('error') or response.get('incomplete_details') or event
                                    detail = json.dumps(details, ensure_ascii=False)
                                    if policy_refusal(detail) or policy_refusal(''.join(text)):
                                        reject(''.join(text) or detail)
                                    if kind == 'response.incomplete' and isinstance(details, dict) and details.get('reason') == 'max_output_tokens':
                                        finish = 'incomplete'
                                        break
                                    raise ChannelFailure(f'{self.label} Responses 流返回服务错误')
                                if kind in ('response.refusal.delta', 'response.refusal.done'):
                                    reject(str(event.get('refusal') or event.get('delta') or ''))
                                part = event.get('delta') if kind == 'response.output_text.delta' else None
                                if isinstance(part, str):
                                    text.append(part)
                                    if part.strip() and 'firstVisible' not in at:
                                        stamp('firstVisible')
                                if kind == 'response.output_text.done':
                                    if policy_refusal(str(event.get('text') or '')):
                                        reject(event['text'])
                                if kind == 'response.completed':
                                    if response.get('status') != 'completed':
                                        raise ChannelFailure(f'{self.label} 完成事件没有完整状态')
                                    output = []
                                    for item in response.get('output') or []:
                                        if item.get('type') != 'message':
                                            continue
                                        for content in item.get('content') or []:
                                            if content.get('type') == 'refusal':
                                                reject(str(content.get('refusal') or ''))
                                            if content.get('type') == 'output_text':
                                                output.append(content['text'])
                                    if policy_refusal(''.join(text)):
                                        reject(''.join(text))
                                    if output:
                                        text = output
                                        if any(part.strip() for part in output) and 'firstVisible' not in at:
                                            stamp('firstVisible')
                                    finish = 'stop'
                                meaningful = (isinstance(part, str) and part.strip()) or finish or (
                                    kind in ('response.reasoning_text.delta', 'response.reasoning_summary_text.delta')
                                    and event.get('delta'))
                                if 'streamOpened' not in at and meaningful:
                                    stamp('streamOpened')
                                    limit = self.total_timeout if 'firstVisible' in at else min(self.first_token_timeout, self.total_timeout)
                                    deadline.reschedule(start + limit)
                                    publish()
                                elif not had_visible and 'firstVisible' in at:
                                    deadline.reschedule(start + self.total_timeout)
                                    publish()
                                if finish:
                                    break
                            except (ValueError, IndexError, KeyError, TypeError, AttributeError):
                                raise ChannelFailure(f'{self.label} SSE 数据格式无效') from None
        except TimeoutError:
            if policy_refusal(''.join(text)):
                reject(''.join(text))
            if 'streamOpened' not in at:
                raise ChannelFailure(f'{self.label} {self.first_timeout:g} 秒内未开流', 'first_visible_timeout') from None
            if 'firstVisible' not in at and self.first_token_timeout <= self.total_timeout:
                raise ChannelFailure(f'{self.label} {self.first_token_timeout:g} 秒内未收到首个正文 token', 'first_token_timeout') from None
            raise ChannelFailure(f'{self.label} 流式生成超过 {self.total_timeout:g} 秒', 'stream_timeout') from None
        except httpx.RequestError as exc:
            if policy_refusal(''.join(text)):
                reject(''.join(text))
            raise ChannelFailure(f'{self.label} 连接异常：{type(exc).__name__}') from None
        finally:
            stamp('end')
        txt = ''.join(text)
        if policy_refusal(txt):
            reject(txt)
        if txt:
            save_text(txt.replace(self.key, '[redacted]'))
        if not model or not finish:
            raise ChannelFailure(f'{self.label} 流未返回模型身份或完整结束状态')
        return txt, finish, usage, request_id, effort

    def __call__(self, parts, schema, audit, publish, save_text, *, tool_history=(), log_io=None, reasoning_effort=None):
        if not self.key:
            raise ConfigurationError(f'未配置 {self.label} 编舞密钥')
        if any(set(p) != {'text'} for p in parts):
            raise ValueError('音乐时间轴模式只接受文字')
        messages = [dict(role='user', content='\n\n'.join(p['text'] for p in parts))]
        for m in tool_history:
            messages.append(dict(role='assistant' if m['role']=='model' else 'user',
                                 content='\n'.join(p['text'] for p in m['parts'])))
        payload = dict(model=self.model, input=messages, text={'format':{'type':'json_object'}},
                       stream=True, store=False)
        requested_effort = reasoning_effort or self.effort
        if requested_effort:
            payload['reasoning'] = {'effort': requested_effort}
            audit['requestedReasoningEffort'] = requested_effort
        audit.update(endpoint=self.endpoint, protocol='responses', responseFormat='json_object', timing={'unit':'ms','atMs':{}})
        if log_io:
            log_io('timeline_request', **payload)
        txt, finish, usage, request_id, effort = asyncio.run(self._stream(payload, audit, publish, save_text))
        u = usage or {}
        audit.update(finishReason=finish, usageMetadata={k:u[j] for k,j in [
            ('promptTokenCount','input_tokens'), ('candidatesTokenCount','output_tokens'),
            ('totalTokenCount','total_tokens')] if j in u})
        if log_io:
            log_io('timeline_usage', usage=usage, requestId=request_id)
        prompt_details=u.get('input_tokens_details')
        cache_fields=(
            ('cachedContentTokenCount','cached_tokens','prompt_cache_hit_tokens'),
            ('cacheCreationTokenCount','cache_write_tokens','cache_creation_input_tokens'),
        )
        for public, detail_key, flat_key in cache_fields:
            value=prompt_details.get(detail_key) if isinstance(prompt_details,dict) else None
            if value is None:
                value=u.get(flat_key)
            if type(value) is int and value >= 0:
                audit['usageMetadata'][public]=value
        details=u.get('output_tokens_details')
        if isinstance(details,dict) and type(details.get('reasoning_tokens')) is int:
            audit['usageMetadata']['reasoningTokenCount']=details['reasoning_tokens']
        if effort:
            audit['returnedReasoningEffort'] = effort
        try:
            ans = json.loads(txt.strip().removeprefix('```json').removesuffix('```').strip())
            if not isinstance(ans, dict) or finish != 'stop':
                raise ValueError()
        except ValueError:
            raise ModelOutputError(f'{self.label} 未返回完整舞谱 JSON') from None
        return ScoreSubmission(ans, None)
