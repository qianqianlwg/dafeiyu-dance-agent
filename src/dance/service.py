"""Track → model score submission → local validation and replay. Web and Python share this service."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from string import Template
from threading import RLock
from uuid import uuid4

import av

from .contract import (FIRST_CLIMAX_FIELDS, FIRST_CLIMAX_RULE, MAX_SEGMENT_SECONDS, MIN_SEGMENT_SECONDS,
                       prompt_blocks, validate)
from .io_log import AttemptLog
from .library import Library
from .provider import (ConfigurationError, ConnectionFailed, FirstVisibleTimeout,
                       ModelOutputError, UnknownOutcome, attachment)
from .score_tool import score_tool
from .text_provider import ChannelFailure, ChannelRefusal
from .storage import ASSETS, atomic, child, dump, ffmpeg, read, sha
from .audio_source import LIBRARY_AUDIO as AUDIO
from .stem_timeline import PREFIX_SECONDS

TERMINAL = {'ready','failed','unknown','interrupted','trial-draft'}
MODEL_AUDIO_BYTES = 100_000
MODEL_AUDIO_MIME = 'audio/ogg'
MAX_PENDING = 3
ID = re.compile(r'[a-zA-Z0-9_-]{1,75}')


@dataclass(frozen=True)
class ModelAudioProfile:
    byte_limit: int
    sample_rate: int
    max_bitrate: int
    frame_ms: int


COMPACT_AUDIO = ModelAudioProfile(MODEL_AUDIO_BYTES,16_000,24_000,60)
CLEAR_AUDIO = ModelAudioProfile(500_000,24_000,48_000,20)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def duration(path):
    with av.open(str(path)) as f:
        if not f.streams.audio or not f.duration:
            raise ValueError('没有可识别的音轨')
        return f.duration / 1_000_000


def encode(assets, source, dest, *, manual=None, replay=False, full_seconds=None, profile=COMPACT_AUDIO):
    command = [ffmpeg(assets),'-hide_banner','-loglevel','error','-nostdin','-y']
    if manual is not None:
        command += ['-ss',str(manual[0])]
    command += ['-i',str(source),'-map','0:a:0','-vn']
    if replay:
        seconds = manual[1]
        command += ['-af',f'atrim=duration={seconds},asetpts=PTS-STARTPTS,apad=pad_dur=1','-t',str(seconds+1),
                    '-c:a','aac','-b:a','128k','-movflags','+faststart']
        subprocess.run(command+[str(dest)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,check=True)
        if abs(duration(dest)-(seconds+1))>.16:
            raise ValueError('回放音频编码校验不通过')
        return

    seconds = manual[1] if manual is not None else full_seconds
    if manual is not None:
        command += ['-t',str(seconds)]
    # Budget encoded media (not Base64), reserving room for Ogg pages and packet headers.
    # Round down to keep short songs close to the cap without ever trimming a full track.
    limit = profile.byte_limit
    reserve = min(7000,limit//10)
    bitrate = min(profile.max_bitrate,int((limit-reserve)*8/seconds)//200*200)
    for _ in range(4):
        if bitrate < 500:
            break
        subprocess.run(command+['-ar',str(profile.sample_rate),'-ac','1','-c:a','libopus','-b:a',str(bitrate),
                       '-vbr','off','-application','audio','-frame_duration',str(profile.frame_ms),str(dest)],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,check=True)
        size = dest.stat().st_size
        if size<=limit:
            if abs(duration(dest)-seconds)>.16:
                raise ValueError('音频编码校验不通过，未提交错误时钟')
            return
        bitrate = min(bitrate-200,int(bitrate*limit/size*.95)//200*200)
    raise ValueError(f'音频无法在 {limit//1000} KB 以内完整编码；未裁短或发送')


@dataclass(frozen=True)
class Job:
    id: str


class DanceService:
    def __init__(self, provider, *, prompt, assets=ASSETS, render_fn=None, fallback_providers=(),
                 model_audio_profile=COMPACT_AUDIO, channels=None):
        self.assets = Path(assets)
        self.library = Library(self.assets)
        self.provider, self.prompt = provider, prompt
        self.fallback_providers = tuple(fallback_providers)
        self.channels = channels
        self.render_fn = render_fn
        self.model_audio_profile = model_audio_profile
        self.executor = ThreadPoolExecutor(max_workers=MAX_PENDING,thread_name_prefix='dance')
        self.lock = RLock()
        self.pending = set()

    def active_provider(self):
        return self.channels.active() if self.channels else self.provider

    def _tracks(self):
        root = self.assets/'music'
        return {hashlib.sha256(p.relative_to(root).as_posix().encode()).hexdigest()[:12]:p
                for p in sorted(root.rglob('*')) if p.is_file() and p.suffix.lower() in AUDIO
                and p.resolve().is_relative_to(root.resolve())}

    def tracks(self):
        out = []
        for key,p in self._tracks().items():
            try:
                seconds = duration(p)
                if seconds>=30:
                    out.append(dict(id=key,title=p.stem,duration=round(seconds,2),fullTrackCandidate=True))
            except (OSError,ValueError):
                continue
        return out

    def folder(self, job_id):
        if not isinstance(job_id,str) or not ID.fullmatch(job_id):
            raise ValueError('调度编号无效')
        return child(self.assets/'runs',job_id)

    def get_status(self, job_id):
        with self.lock:
            record = read(self.folder(job_id)/'record.json')
            if record['status'] not in TERMINAL and job_id not in self.pending:
                last = record['events'][-1]['at']
                stale = (datetime.now(timezone.utc)-datetime.fromisoformat(last)).total_seconds()>900
                if stale:
                    record.update(status='interrupted', error='调度长时间没有更新；不会自动重新提交模型请求')
            return record

    def records(self):
        root = self.assets/'runs'
        return sorted([self.get_status(f.parent.name) for f in root.glob('*/record.json') if ID.fullmatch(f.parent.name)
                       and f.resolve().is_relative_to(root.resolve())], key=lambda r:r['created'], reverse=True)

    def state(self, folder, stage, **values):
        with self.lock:
            rec = read(folder/'record.json'); rec.update(status=stage,**values)
            rec['events'].append(dict(stage=stage,at=now())); dump(folder/'record.json',rec)

    def compose(self, track_id, *, start=None, seconds=None, card='v1', reasoning_effort=None):
        if card not in {'v1','choreo'}:
            raise ValueError('请选择一种动作卡版本')
        path = self._tracks().get(track_id)
        if path is None:
            raise ValueError('找不到原曲')
        full = duration(path)
        manual = None
        if start is not None or seconds is not None:
            if type(start) is not int or type(seconds) is not int or not (0<=start and MIN_SEGMENT_SECONDS<=seconds<=MAX_SEGMENT_SECONDS and start+seconds<=full):
                raise ValueError('指定区间须在原曲范围内、长度 30–60 整秒')
            manual = (start,seconds)
        elif full < MIN_SEGMENT_SECONDS:
            raise ValueError('原曲不足 30 秒')
        provider = self.active_provider()
        prefix = manual is None and full>PREFIX_SECONDS and hasattr(provider,'prepare_prefix')
        selection_end = PREFIX_SECONDS if prefix else full
        if reasoning_effort is not None and (not hasattr(provider, 'timeline') or reasoning_effort not in ('low','medium','high')):
            raise ValueError('思考强度仅支持 GPT 文字编舞的 low、medium 或 high')
        if hasattr(provider,'key') and not provider.key:
            raise ValueError('当前编舞提供商未配置密钥，未发出请求')
        source_hash = sha(path)
        if hasattr(provider, 'timeline') and not hasattr(provider, 'prepare_timeline'):
            provider.timeline(self.assets, source_hash)
        catalog = self.library.approved()
        if not catalog:
            raise ValueError('没有可用的过审全身动作，请先在动作库审核')
        with self.lock:
            if len(self.pending)>=MAX_PENDING:
                raise ValueError('调度队列已满，请稍后再提交')
            job_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:10]
            folder = self.folder(job_id); folder.mkdir(parents=True)
            title = path.stem
            dump(folder/'record.json',dict(id=job_id,title=title,created=now(),model=provider.model,
                thinkingLevel=reasoning_effort.upper() if reasoning_effort else provider.thinking,requestedModel=provider.model,
                **({'requestedReasoningEffort': reasoning_effort} if reasoning_effort else {}),
                channel=getattr(provider,'label','ORCA'),segmentMode='manual' if manual else ('model-prefix-120' if prefix else 'model-full-track'),
                strategy='dance-one-call/1',origin='bb-music-timeline' if hasattr(self.provider,'timeline') else 'gemini',status='queued',
                events=[dict(stage='queued',at=now())],card=card,approvedCount=len(catalog),requestAttempts=0,
                maxSegmentSeconds=MAX_SEGMENT_SECONDS,
                sourceSeconds=full,analysisEnd=selection_end,start=start,duration=seconds,
                **({'selectionPolicy':'first-climax/1'} if manual is None and hasattr(self.provider,'timeline') else {})))
            dump(folder/'snapshot.json',dict(trackId=track_id,sourceHash=source_hash,manual=manual,fullSeconds=full,analysisEnd=selection_end,
                  catalog=[{k:v for k,v in c.items() if k!='path'} for c in catalog]))
            self.pending.add(job_id)
            self.executor.submit(self._run,folder,path,catalog,full,manual,card)
        return Job(job_id)

    def _bake(self, folder, path, catalog, response, full, manual):
        rec=read(folder/'record.json')
        flag='timelineRead' if rec.get('origin')=='bb-music-timeline' else 'heard'
        first_climax=rec.get('selectionPolicy')=='first-climax/1'
        start,seconds = validate(response,catalog,full,manual,selection_flag=flag,first_climax=first_climax,max_seconds=rec.get('maxSegmentSeconds',100))
        self.state(folder,'solving',start=start,duration=seconds,selectedEnd=start+seconds,style=response['style'],
                   **({k:response[k] for k in FIRST_CLIMAX_FIELDS} if first_climax else {}))
        render = self.render_fn
        if render is None:
            from .render import render
        count = render(folder,response,catalog,seconds)
        encode(self.assets,path,folder/'audio.m4a',manual=(start,seconds),replay=True)
        self.state(folder,'ready',count=count,playbackDuration=seconds+1,standingTailSeconds=1,
                   uniqueMoves=len({m['move'] for m in response['moves']}),commandUnit='舞句',error=None)

    def _run(self,folder,path,catalog,full,manual,card):
        try:
            self.state(folder,'extracting')
            snapshot = read(folder/'snapshot.json')
            if sha(path)!=snapshot['sourceHash'] or any(sha(c['path'])!=c['clipSha256'] for c in catalog):
                raise ValueError('原曲或动作素材在排队后被替换，未提交请求')
            text_mode=hasattr(self.provider,'timeline')
            prompt=self.prompt
            if text_mode:
                from copy import deepcopy
                prompt=deepcopy(prompt)
                prefix = snapshot.get('analysisEnd',full) < full
                timeline=(self.provider.prepare_prefix(self.assets,path,snapshot['sourceHash']) if prefix else
                          self.provider.prepare_timeline(self.assets,path,snapshot['sourceHash'])
                          if hasattr(self.provider,'prepare_timeline') else
                          self.provider.timeline(self.assets,snapshot['sourceHash']))
                atomic(folder/'music-timeline.txt',timeline)
                upload=None
                prompt['shared']=prompt['shared'].replace('唯一的媒体附件是要听的音频。','音乐输入为本机提取的全曲文字时间轴。只依据给出的证据，不猜歌词或乐器。')
                prompt['selection']['auto']=(
                    '读取完整音乐时间轴（原曲 $full_seconds 秒）。'+FIRST_CLIMAX_RULE+
                    '输出 timelineRead:true，原曲绝对起止整秒 start/end，第一段高潮的原曲绝对秒 climaxStart/climaxEnd，'
                    '以及选段依据 selectionReason。无法确认高潮时两项高潮时间均填 null，依据必须说明原因。'
                    '在同一次回答中完成舞谱。moves 使用片内相对秒且覆盖全段；每句时长留出素材余量。')
                prompt['selection']['manual']='只编原曲指定的 $seconds 秒，moves 使用片内秒，连续覆盖全段。'
                prompt['output']['selection_fields']='，以及 timelineRead/start/end/climaxStart/climaxEnd/selectionReason'
                prompt['fields']['move']['sound']='说明此句在音乐时间轴上有依据的声响和变化，没有歌词正文就不引用。'
                if prefix:
                    full = snapshot['analysisEnd']
                    prompt['shared']=prompt['shared'].replace('全曲文字时间轴','原曲前两分钟的文字时间轴')
                    prompt['selection']['auto']=prompt['selection']['auto'].replace(
                        '读取完整音乐时间轴（原曲 $full_seconds 秒）',
                        '只使用原曲前 $full_seconds 秒。选段和高潮都不得超过此范围，不能推断后半首').replace('全曲','分析范围内')
            else:
                upload = folder/'model-audio.ogg'
                encode(self.assets,path,upload,manual=manual,full_seconds=full,profile=self.model_audio_profile)
            shared, task = prompt_blocks(catalog,card,full_seconds=full,manual=manual,prompt=prompt,
                                        structured=getattr(self.provider,'structured_output',False))
            if text_mode:
                task+='\n'+(f'指定原曲起点 {manual[0]} 秒。\n' if manual else '')+timeline
            atomic(folder/'prompt.txt',shared+'\n\n'+task)
            parts = [{'text':shared},{'text':task}]
            if upload is not None:parts.append(attachment(upload,MODEL_AUDIO_MIME))
            response = self._compose_score(folder, parts, catalog, full, manual, upload)
            self._bake(folder,path,catalog,response,full,manual)
        except UnknownOutcome as e:
            self.state(folder,'unknown',error=str(e))
        except Exception as e:
            self.state(folder,'failed',error=str(e)[:300] if isinstance(e,(ValueError,RuntimeError)) else type(e).__name__)
        finally:
            with self.lock:
                self.pending.discard(folder.name)

    def _compose_score(self, folder, parts, catalog, full, manual, upload):
        first_climax=upload is None and manual is None
        record=read(folder/'record.json')
        effort=record.get('requestedReasoningEffort')
        attempts = [('首次编舞', self.active_provider(), ())]
        attempts.extend((f'第 {i} 次兜底',provider,()) for i,provider in enumerate(self.fallback_providers,1))
        input_audit = dict(audioBytes=0,audioInputMode='whole-track-text-timeline',timelineSha256=sha(folder/'music-timeline.txt'),mediaPartOrder=['text','text']) if upload is None else dict(audioBytes=upload.stat().st_size,audioSha256=sha(upload),
                           audioByteLimit=self.model_audio_profile.byte_limit,
                           audioEncodeSampleRate=self.model_audio_profile.sample_rate,
                           audioInputMode='whole-track-base64' if manual is None else 'segment-base64',
                           audioSeconds=duration(upload) if upload.suffix.lower() in AUDIO else None,
                           mediaPartOrder=[p.get('inlineData',{}).get('mimeType','text') for p in parts])
        if parts and 'text' in parts[0]:
            input_audit['sharedPrefixSha256'] = hashlib.sha256(parts[0]['text'].encode()).hexdigest()
        fallback_used = False
        primary_retry = False
        fallback_open_retry = False
        for count,(label,provider,history) in enumerate(attempts,1):
            if self.channels and provider is self.channels.primary and self.active_provider() is self.channels.fallback:
                provider = self.channels.fallback
                label = '切换后编舞' if not history else '切换后修正'
            if self.channels and provider is self.channels.fallback:
                fallback_used = True
            self.state(folder,'choreographing',requestAttempts=count,attemptLabel=label,
                       model=provider.model,thinkingLevel=effort.upper() if effort else provider.thinking,
                       channel=getattr(provider,'label','ORCA'))
            prefix = folder / 'receipts' / f'attempt-{count:02d}'
            receipt = prefix.with_suffix('.json')
            log_path = folder / 'model-io' / (prefix.name+'.jsonl')
            log_io = AttemptLog(log_path,getattr(provider,'key',None))
            audit = dict(submitted=now(),task=label,provider=getattr(provider,'label','ORCA'),attempt=count,requestedModel=provider.model,
                         ioLog=log_path.relative_to(folder).as_posix(),**input_audit)

            def publish():
                dump(receipt,audit)

            def save_text(text):
                atomic(prefix.with_suffix('.txt'),text)
                atomic(folder/'response.txt',text)

            # Same structured-tool pattern as the other agent: declare args_schema, then invoke(args).
            tool = score_tool(catalog,full,manual,self.prompt,
                              save_score=lambda score:dump(folder/'answer.json',score),
                              warnings=audit.setdefault('warnings',[]),selection_flag=getattr(provider,'selection_flag','heard'),first_climax=first_climax)
            try:
                submission = provider(parts,tool.args_schema,audit,publish,save_text,tool_history=history,log_io=log_io,
                                      **({'reasoning_effort': effort} if effort else {}))
                if self.channels:
                    audit.update(self.channels.observe(provider, failed=False))
                    primary_retry = False
                    fallback_open_retry = False
                raw = submission.args
                dump(prefix.with_suffix('.answer.json'),raw)  # Keep the model's original string IDs.
                try:
                    response = tool.invoke(raw)
                except ValueError as e:
                    detail = str(e)[:300]
                    error = {'code':'invalid_score', **getattr(e,'details',{}), 'message':detail}
                    audit.update(error=True,errorDetail=detail,validationError=error,
                                 outcome='validation_failed')
                    if history or raw.get('heard') is False:
                        raise
                    if getattr(provider,'structured_output',False):
                        correction = Template(self.prompt['output']['sdk_repair']).substitute(
                            error=json.dumps(error,ensure_ascii=False), score=json.dumps(raw,ensure_ascii=False))
                        if first_climax and '高潮' in detail:
                            correction += '\n如当前选段未通过高潮留量校验，必须修正选段与对应舞句；不得为了通过而虚报高潮时间。'
                        repair = ({'role':'user','parts':[{'text':correction}]},)
                        audit['outcome'] = 'structured_score_repair_requested'
                    elif submission.model_content is not None:
                        # Continue the original model turn with a genuine tool response.
                        repair = submission.feedback(error)
                        audit['outcome'] = 'repair_requested'
                    else:
                        # An escaped/ordinary JSON response isn't a real tool call.
                        correction = Template(self.prompt['output']['retry_without_tool']).substitute(
                            error=json.dumps(error,ensure_ascii=False))
                        repair = ({'role':'model','parts':[{'text':json.dumps(raw,ensure_ascii=False)}]},
                                  {'role':'user','parts':[{'text':correction}]})
                        audit['outcome'] = 'text_score_repair_requested'
                    attempts.insert(count,('同模型修正',provider,repair))
                    continue
                audit['outcome'] = 'accepted'
                return response
            except ChannelFailure as e:
                audit.update(error=True, outcome=e.outcome, errorDetail=str(e)[:300])
                if not self.channels:
                    raise
                if provider is self.channels.fallback:
                    if e.outcome != 'first_visible_timeout' or fallback_open_retry:
                        raise
                    fallback_open_retry = True
                    attempts.insert(count, (f"{getattr(provider, 'label', 'ORCA')} 开流超时重试", provider, history))
                    continue
                if provider is not self.channels.primary:
                    raise
                audit.update(self.channels.observe(provider, failed=True))
                if not primary_retry and self.active_provider() is provider:
                    primary_retry = True
                    attempts.insert(count, ('主渠道重试', provider, history))
                elif not fallback_used:
                    attempts.insert(count, ('兜底编舞' if not history else '兜底修正', self.channels.fallback, history))
                else:
                    raise
            except ChannelRefusal as e:
                audit.update(error=True, outcome='provider_refusal', errorDetail=str(e)[:300])
                raise
            except ModelOutputError as e:
                if self.channels:
                    audit.update(self.channels.observe(provider, failed=False))
                    primary_retry = False
                    fallback_open_retry = False
                detail = str(e)[:300]
                audit.update(error=True,errorDetail=detail,outcome='invalid_tool_output')
                if history:
                    raise
                # No valid call exists to attach a functionResponse to. Ask the same model
                # again, with the original prompt/audio and a short correction instruction.
                template = 'sdk_retry' if getattr(provider,'structured_output',False) else 'retry_without_tool'
                correction = Template(self.prompt['output'][template]).substitute(error=detail)
                retry = ({'role':'user','parts':[{'text':correction}]},)
                attempts.insert(count,('同模型重试工具提交',provider,retry))
                audit['outcome'] = 'tool_retry_requested'
                continue
            except ConnectionFailed as e:
                audit.update(error=True,outcome='connection_failed',errorDetail=str(e)[:300])
                if history or count==len(attempts):
                    raise
            except FirstVisibleTimeout as e:
                audit.update(error=True,outcome='first_visible_timeout',errorDetail=str(e)[:300])
                raise
            except (UnknownOutcome,ConfigurationError) as e:
                audit.update(error=True,outcome='unknown' if isinstance(e,UnknownOutcome) else 'configuration',errorDetail=str(e)[:300])
                raise
            except (ValueError,RuntimeError) as e:
                if audit.get('outcome') != 'validation_failed':
                    audit.update(error=True,outcome='failed',errorDetail=str(e)[:300])
                raise
            finally:
                audit['ended'] = now()
                log_io('attempt_finished',task=label,outcome=audit.get('outcome'),
                       errorDetail=audit.get('errorDetail'),validationError=audit.get('validationError'))
                log_io.close()
                if log_io.error:
                    audit.setdefault('warnings',[]).append(f'模型输入输出日志写入失败：{log_io.error}')
                publish()
                dump(folder/'choreography-request.json',audit)

    def render_saved(self, job_id, answer=None):
        """Repair local playback using a saved or corrected response, without making any paid call."""
        folder = self.folder(job_id)
        with self.lock:
            status = self.get_status(job_id)
            if job_id in self.pending or status['strategy']!='dance-one-call/1' or status['status'] not in TERMINAL:
                raise ValueError('该记录不能用单请求的本地重解算')
            if status['status']=='ready':
                raise ValueError('已经可回放，不覆盖成品')
            snap = read(folder/'snapshot.json')
            source = self._tracks().get(snap['trackId'])
            catalog = [{**c, 'path':child(self.library.root,c['file'])} for c in snap['catalog']]
            if source is None or sha(source)!=snap['sourceHash'] or any(sha(c['path'])!=c['clipSha256'] for c in catalog):
                raise ValueError('原始素材已变化，无法重解算')
            if answer is None:
                answer = read(folder/'answer.json')
            selection_end = snap.get('analysisEnd',snap['fullSeconds'])
            validate(answer,catalog,selection_end,snap['manual'],selection_flag='timelineRead' if status.get('origin')=='bb-music-timeline' else 'heard',first_climax=status.get('selectionPolicy')=='first-climax/1',max_seconds=status.get('maxSegmentSeconds',100))
            dump(folder/'local-answer.json',answer)
            self.pending.add(job_id)
            try:
                self._bake(folder,source,catalog,answer,selection_end,snap['manual'])
            except Exception:
                self.state(folder,'failed',error='本地重解算失败；没有新增模型调用')
                raise
            finally:
                self.pending.discard(job_id)
        return self.get_status(job_id)
