"""Single native Gemini SSE call. No retries, redirects, dynamic tool execution, or credential persistence."""
import base64
import http.client
import io
import json
import re
import time
from dataclasses import dataclass
from urllib.parse import quote, urlsplit


SCORE_TOOL = 'submit_dance_score'
UNUSABLE_FINISH = {'MAX_TOKENS','SAFETY','RECITATION','BLOCKLIST','PROHIBITED_CONTENT','SPII',
                   'IMAGE_SAFETY','IMAGE_PROHIBITED_CONTENT','IMAGE_RECITATION'}



def score_call(parts):
    """Select the first score call, joining ORCA's observed name-only + args-only pair."""
    for i, part in enumerate(parts):
        call = part['functionCall']
        if not isinstance(call,dict) or call.get('name')!=SCORE_TOOL:
            continue
        args = call.get('args')
        if (args is None or args == {}) and i+1<len(parts):
            tail = parts[i+1]
            continuation = tail['functionCall']
            if (isinstance(continuation,dict) and not continuation.get('name')
                    and isinstance(continuation.get('args'),dict) and continuation['args']
                    and (not call.get('id') or not continuation.get('id') or call['id']==continuation['id'])):
                joined_call = {**call,'args':continuation['args']}
                if not joined_call.get('id') and continuation.get('id'):
                    joined_call['id'] = continuation['id']
                joined = {**tail,**part,'functionCall':joined_call}
                return i,part,joined,True
        if isinstance(args,dict):
            return i,part,part,False
        if 'args' not in call:
            return i,part,{**part,'functionCall':{**call,'args':{}}},False
    return None,None,None,False


@dataclass(frozen=True)
class ScoreSubmission:
    args: dict
    model_content: dict
    call_id: str | None = None

    def feedback(self, error):
        result = {'name':SCORE_TOOL, 'response':{'error':error}}
        if self.call_id is not None:
            result['id'] = self.call_id
        return self.model_content, {'role':'user','parts':[{'functionResponse':result}]}


class UnknownOutcome(RuntimeError):
    pass


class FirstVisibleTimeout(UnknownOutcome):
    """A sent request gave no score before the deadline; upstream outcome is unknown."""


class ConnectionFailed(RuntimeError):
    """Connection could not be established; no request was sent."""


class ModelOutputError(ValueError):
    """The model responded but did not submit a usable tool call."""


class ConfigurationError(ValueError):
    """Shared gateway credentials/configuration cannot be fixed by changing models."""


class _DeadlineReader(io.RawIOBase):
    """Recalculate the timeout for each socket read, even inside headers/chunks."""

    def __init__(self, sock, before_read):
        # Hold a real socket file so Connection: close cannot release it early.
        self.raw = sock.makefile('rb', buffering=0)
        self.sock, self.before_read = sock, before_read

    def readable(self):
        return True

    def readinto(self, buffer):
        self.before_read(self.sock)
        return self.raw.readinto(buffer)

    def close(self):
        self.raw.close()
        super().close()


class _ResponseSocket:
    def __init__(self, sock, before_read):
        self.sock, self.before_read = sock, before_read

    def makefile(self, mode):
        return io.BufferedReader(_DeadlineReader(self.sock,self.before_read))


def attachment(path, mime):
    return {'inlineData': {'mimeType': mime, 'data': base64.b64encode(path.read_bytes()).decode('ascii')}}


def parse_body(text):
    """Accept one JSON value, optionally wrapped by the gateway's Markdown fence."""
    clean = text.strip()
    fenced = re.fullmatch(r'```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```', clean, flags=re.I)
    if fenced:
        clean = fenced.group(1)
    if not clean:
        raise ValueError('模型已结束，但没有返回舞谱正文')
    try:
        return json.loads(clean)
    except json.JSONDecodeError as exc:
        raise ValueError('模型返回的正文不是有效舞谱 JSON') from exc


class Gemini:
    def __init__(self, endpoint, model, thinking, key, temperature=.25, timeout=480, first_visible_timeout=100):
        self.endpoint = urlsplit(endpoint)
        if (self.endpoint.scheme != 'https' or not self.endpoint.hostname or self.endpoint.username is not None
                or self.endpoint.password is not None or self.endpoint.query or self.endpoint.fragment):
            raise ValueError('Gemini 网关需为 HTTPS API 根路径')
        self.model, self.thinking, self.key = model, thinking, key
        self.temperature, self.timeout = temperature, timeout
        self.first_visible_timeout = first_visible_timeout

    def __call__(self, parts, schema, audit, publish, save_text, *, tool_history=None, log_io=None):
        if not self.key:
            raise ConfigurationError('未配置 ORCA_GEMINI_API_KEY；未发送请求')
        start = time.monotonic()
        timing = audit.setdefault('timing', {})
        timing['firstVisibleTimeoutMs'] = self.first_visible_timeout * 1000
        marks = timing.setdefault('atMs', {})
        def mark(name, at=None):
            if name not in marks:
                marks[name] = round(((time.monotonic() if at is None else at)-start)*1000, 3)
                publish()
        generation = dict(temperature=self.temperature, thinkingConfig={'thinkingLevel': self.thinking})
        request = {'contents':[{'role':'user','parts':parts}], 'generationConfig':generation}
        use_tool = tool_history is not None
        if use_tool:
            request['contents'].extend(tool_history)
            request['tools'] = [{'functionDeclarations':[{'name':SCORE_TOOL,
                'description':'Submit the full choreography score as structured JSON arguments.',
                'parametersJsonSchema':schema}]}]
            request['toolConfig'] = {'functionCallingConfig':{'mode':'ANY','allowedFunctionNames':[SCORE_TOOL]}}
            audit['responseFormat'] = 'function_call'
        else:
            generation.update(responseMimeType='application/json', responseJsonSchema=schema)
        path = self.endpoint.path.rstrip('/')+'/models/'+quote(self.model,safe='')+':streamGenerateContent?alt=sse'
        audit.update(requestedModel=self.model, generationConfig={'temperature':self.temperature,
                     'thinkingConfig':generation['thinkingConfig']})
        mark('attachmentsReady')
        body = json.dumps(request, ensure_ascii=False,separators=(',',':')).encode()
        audit['requestBytes'] = len(body); mark('jsonReady')
        if log_io is not None:
            log_io('request',method='POST',host=self.endpoint.hostname,path=path,body=body)
        connection = http.client.HTTPSConnection(self.endpoint.hostname,self.endpoint.port,timeout=self.timeout)
        sent = False; texts = []; model_parts = []; finish = None; version = None; done = False
        response = deadline = None

        def check_deadline(at=None):
            if deadline is not None and (time.monotonic() if at is None else at) >= deadline:
                mark('firstVisibleTimeout')
                raise FirstVisibleTimeout(f'请求发完 {self.first_visible_timeout:g} 秒未收到首段可见正文；已断开本地连接，上游结果未知')

        def before_read(sock):
            if deadline is not None:
                now = time.monotonic()
                check_deadline(now)
                sock.settimeout(deadline-now)

        def response_class(sock, *args, **kwargs):
            return http.client.HTTPResponse(_ResponseSocket(sock,before_read),*args,**kwargs)

        connection.response_class = response_class

        try:
            mark('connectStart')
            try:
                connection.connect()
            except (OSError,http.client.HTTPException) as e:
                raise ConnectionFailed('未能连接 Gemini 网关，请求尚未发送') from e
            mark('connected')
            # Once send starts a connection failure cannot establish whether the gateway accepted the request.
            sent = True
            connection.request('POST', path, body=body, headers={'Content-Type':'application/json',
                               'Accept':'text/event-stream','x-goog-api-key':self.key,'Authorization':'Bearer '+self.key})
            body_sent = time.monotonic()
            deadline = body_sent + self.first_visible_timeout
            sock = connection.sock
            mark('bodySent',body_sent)
            response = connection.getresponse()
            content_type = response.getheader('Content-Type','')
            if log_io is not None:
                log_io('response_headers',status=response.status,contentType=content_type)
            check_deadline()
            audit['httpStatus'] = response.status; mark('headers')
            if response.status in {502,503,504}:
                raise UnknownOutcome(f'HTTP {response.status}：已发送，结果未知，不自动重试')
            if response.status == 401:
                raise ConfigurationError('Gemini 网关拒绝凭据（HTTP 401）')
            if response.status != 200:
                raise ValueError(f'Gemini 网关返回 HTTP {response.status}')
            if 'text/event-stream' not in content_type.lower():
                raise UnknownOutcome('网关未返回 SSE；结果未知，不自动重试')
            batch = []
            def consume():
                nonlocal version,finish,done,deadline
                if not batch:
                    return
                raw = b'\n'.join(batch); batch.clear()
                if not raw.strip():
                    return
                if raw.strip() == b'[DONE]':
                    done = True
                    return
                event = json.loads(raw)
                if not isinstance(event,dict):
                    raise ValueError('Gemini SSE 数据不是 JSON 对象')
                if not event:
                    return
                received = time.monotonic()
                check_deadline(received)
                mark('firstData',received)
                version = event.get('modelVersion') or version
                audit['returnedModel'] = version
                if 'usageMetadata' in event:
                    audit['usageMetadata'] = {k:v for k,v in event['usageMetadata'].items()
                                              if isinstance(v,(int,float,list))}
                for c in (event.get('candidates') or [])[:1]:
                    finish = c.get('finishReason') or finish
                    audit['finishReason'] = finish
                    for part in c.get('content',{}).get('parts',[]):
                        if use_tool:
                            model_parts.append(part)  # Replay exactly, including any opaque thought signature.
                        if part.get('thought'):
                            continue
                        text = part.get('text')
                        call = part.get('functionCall')
                        if text:
                            texts.append(text)
                        visible = (use_tool and isinstance(call,dict) and call.get('name') == SCORE_TOOL
                                   and isinstance(call.get('args'),dict)) if use_tool else bool(text and text.strip())
                        if visible:
                            if deadline is not None:
                                deadline = None
                                sock.settimeout(self.timeout)
                                mark('firstVisible',received)
                            marks['lastVisible'] = round((received-start)*1000,3)
            while line := response.readline(16*1024*1024):
                if log_io is not None:
                    log_io('sse_line',line=line)
                check_deadline()
                mark('firstStreamLine')
                if line.startswith(b'data:'):
                    batch.append(line[5:].strip())
                elif not line.strip():
                    consume()
            check_deadline()
            consume(); mark('streamEnd')
            call_parts = [p for p in model_parts if 'functionCall' in p and not p.get('thought')]
            call_index, source_part, accepted_part, joined = score_call(call_parts)
            if use_tool:
                audit['toolCallCount'] = len(call_parts)
                if accepted_part is not None:
                    audit['selectedToolCall'] = call_index+1
                if joined:
                    audit['toolCallFragmentsJoined'] = True
                    audit.setdefault('warnings',[]).append('已拼接分开发送的工具名与舞谱参数')
                if len(call_parts)>1:
                    audit.setdefault('warnings',[]).append(f'收到 {len(call_parts)} 条工具调用，仅处理第一条可解析的舞谱调用')
            audit['returnedModel'] = version
            audit['modelVerification'] = 'missing' if version is None else ('matched' if version==self.model else 'different')
            if audit['modelVerification'] == 'missing':
                audit.setdefault('warnings',[]).append('网关未报告实际模型')
            elif audit['modelVerification'] == 'different':
                audit.setdefault('warnings',[]).append('网关报告的模型名与请求不同；不计为指定模型的已确认测试')
            if finish == 'MAX_TOKENS':
                raise ModelOutputError('模型输出达到长度上限，未提交完整舞谱，请缩短说明后重新提交')
            if finish in UNUSABLE_FINISH:
                raise ValueError(f'模型输出被拦截：{finish}')
            if not finish and accepted_part is None:
                if done:
                    raise ModelOutputError('模型请求已结束，但没有返回完整舞谱')
                raise UnknownOutcome('数据流未给出结束状态且没有完整工具调用；不自动重试')
            if finish != 'STOP':
                audit.setdefault('warnings',[]).append('网关未报告结束状态' if not finish else f'网关结束状态为 {finish}')
            if use_tool:
                if accepted_part is None:
                    raise ModelOutputError('模型没有返回参数完整的 submit_dance_score 工具调用')
                call = accepted_part['functionCall']
                args = call['args']
                if self.key in json.dumps(model_parts,ensure_ascii=False):
                    raise ValueError('模型返回包含配置凭据，不保存')
                texts[:] = [json.dumps(args,ensure_ascii=False,separators=(',',':'))]
                mark('parsed')
                # Continuation is for the selected call only; the raw log still has every call.
                history_parts = [accepted_part if p is source_part else p for p in model_parts
                                 if 'functionCall' not in p or p is source_part]
                return ScoreSubmission(args,{'role':'model','parts':history_parts},call.get('id'))
            text = ''.join(texts)
            if self.key in text:
                raise ValueError('返回正文包含配置凭据，不保存')
            value = parse_body(text); mark('parsed')
            return value
        except (OSError, http.client.HTTPException) as exc:
            if isinstance(exc,TimeoutError) and deadline is not None:
                check_deadline(deadline)
            check_deadline()
            if sent:
                raise UnknownOutcome('请求发出后连接中断；不自动重试') from exc
            raise RuntimeError('未能连接 Gemini 网关') from exc
        finally:
            if response is not None:
                response.close()
            connection.close()
            text = ''.join(texts)
            if text and self.key not in text:
                save_text(text)
            mark('end')
