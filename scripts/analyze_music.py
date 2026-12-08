"""Build the production drum/bass timeline for one recording. Never calls an LLM."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
from math import ceil
import os
from pathlib import Path
import random
import re
import subprocess
from time import perf_counter, sleep

from src.dance.storage import ASSETS, PROJECT, atomic, dump, ffmpeg, read, sha
from src.dance.stem_timeline import LIMIT, MANIFEST, VERSION, PREFIX_SECONDS, cached, inputs, prefix_text

WEIGHT = '955717e8-8726e21a.th'
WEIGHT_SHA = '8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4'


@contextmanager
def one_song(assets):
    # OS releases the lock on process exit, including a killed worker.
    folder = assets/'music-timelines'
    folder.mkdir(exist_ok=True, parents=True)
    with (folder/'.instrument-analysis.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            if not lock.tell():
                lock.write(b'0')
                lock.flush()
            lock.seek(0)
            while True:
                try:
                    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                    break
                except PermissionError:
                    sleep(.2)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX)
        yield


@lru_cache(maxsize=1)
def separation_model(models):
    import torch
    from demucs.states import load_model
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA 不可用，未降级到 CPU 分轨')
    path = models/WEIGHT
    if sha(path) != WEIGHT_SHA:
        raise ValueError('Demucs 权重与固定的官方 SHA-256 不一致')
    torch.set_num_threads(2)
    return load_model(torch.load(path, map_location='cpu', weights_only=False)).eval().cuda()


def separate(audio, models, need_voice):
    import torch
    from demucs.apply import apply_model
    model = separation_model(models)
    torch.cuda.reset_peak_memory_stats()
    wav = torch.from_numpy(audio).cuda()
    ref = wav.mean(0)
    mean, scale = ref.mean(), ref.std().clamp_min(1e-7)
    random.seed(0)
    with torch.inference_mode():
        kernel_start, kernel_end = (torch.cuda.Event(enable_timing=True) for _ in range(2))
        kernel_start.record()
        pred = apply_model(model, ((wav-mean)/scale)[None], device='cuda', overlap=.25,
                           shifts=1, num_workers=0)[0]
        kernel_end.record()
        pred.mul_(scale).add_(mean)
        tracks = {name:pred[i].cpu().numpy() for i,name in enumerate(model.sources)
                  if name in ('drums','bass') or (need_voice and name=='vocals')}
    return (tracks, torch.cuda.get_device_name(), round(torch.cuda.max_memory_allocated()/2**20),
            round(kernel_start.elapsed_time(kernel_end)/1000,3))


def previous(folder, source_hash):
    from src.dance.stem_timeline import LEGACY_TIMELINE_BYTE_LIMIT as TIMELINE_BYTE_LIMIT
    meta_file = folder/'info-b-onsets-v2.json'
    if meta_file.is_file():
        meta = read(meta_file)
        p = folder/'timeline-b-onsets-v2.txt'
        if (meta['sourceSha256']!=source_hash or p.stat().st_size>TIMELINE_BYTE_LIMIT
                or sha(p)!=meta['timelineSha256']):
            raise ValueError('已有起音 V2 时间轴来源或校验失败')
        return p.read_text('utf8'), meta
    return None, {}


def timeline_lyrics(song, folder, source_hash, seconds, base):
    from scripts.add_timeline_lyrics import START, END
    from scripts.build_timeline_b import paired_lyrics, prior_lyrics
    local = paired_lyrics(song,seconds)
    if local:
        return local,'同录音旁的 LRC'
    # A V2 budget may have dropped some lines. Recover verified older text
    # for this exact recording without fetching a different release's lyrics.
    rows = {}
    for name,file in [('info.json','timeline.txt'),('info-b.json','timeline-b.txt')]:
        if not (folder/name).is_file():
            continue
        meta = read(folder/name)
        path = folder/file
        if meta.get('sourceSha256')!=source_hash or sha(path)!=meta.get('timelineSha256'):
            continue
        if name=='info-b.json':
            rows.update(prior_lyrics(path))
        else:
            _, delim, text = path.read_text('utf8').partition(START)
            body, end, _ = text.partition(END)
            if delim and end:
                rows.update((round(float(t)*1000),w) for t,w in
                            re.findall(r'^(\d+(?:\.\d+)?) (.+)$',body,re.M))
    if base and rows:
        rows.update(prior_lyrics(folder/'timeline-b-onsets-v2.txt'))
    return sorted((t,w) for t,w in rows.items() if 0<=t<1000*seconds),'本录音已校验的历史歌词'


def fresh_base(mix, features, voice, lyrics, seconds, lyric_source):
    from scripts.build_timeline_b import render_b
    from scripts.music_features import db, powers, structure
    import numpy as np
    levels = powers(voice)
    active = (levels>max(1e-7,np.quantile(levels,.95)*.0025))&(levels>mix*.01)
    rows, attacks, vectors = features
    for stamp,_ in lyrics:
        if stamp < seconds*1000:
            rows[stamp//1000]['lyric_starts'].append(stamp/1000)
    for row,s in zip(rows, range(0,len(mix),100)):
        row.update(vocal_dbfs=round(db(levels[s:s+100]),1), vocal_active=active[s:s+100].mean())
        i = row['second']
        vectors[i] = np.r_[vectors[i],row['mix_dbfs'],row['vocal_active']]
    changes, repeat = structure(vectors)
    analysis=dict(meta={'seconds':seconds},rows=rows,change=changes,repeat=repeat,lyrics='未提供同步歌词。')
    return render_b(analysis,lyrics,lyric_source,attacks_by_second=attacks,
                    extras={i for i,a in enumerate(attacks) if len(a)>=4 or any(c-2<=i<=c+5 for c in changes)})


def merge(base, drums, bass, seconds):
    if len(drums)!=ceil(seconds) or len(bass)!=len(drums):
        raise ValueError('分轨没有覆盖全部秒')
    lines = base.splitlines()
    lines[0] = lines[0].replace('B版·起音V2','B版·鼓贝斯V3')
    lines.insert(1,'D鼓/R贝斯：分离轨每秒平均dBFS/活跃%:起音毫秒偏移。最多各列最强4个；无冒号表示未检出。贝斯活跃高而起音少可提示延音；可能串音，非人工标注。')
    count = 0
    for i,line in enumerate(lines):
        match = re.match(r'^s(\d+)\.(\d+) ',line)
        if not match:
            continue
        if count>=len(drums) or (int(match[1]),int(match[2])) != (count//10,count%10+1):
            raise ValueError('原时间轴行序不连续')
        for tag,rows in (('D',drums),('R',bass)):
            row = rows[count]
            hits = sorted(sorted(row['hits'],key=lambda x:-x[1])[:4])
            lines[i] += f" {tag}{row['db']}/{row['active']}" + (
                ':'+','.join(str(ms) for ms,_ in hits) if hits else '')
        count+=1
    if count!=ceil(seconds) or len(drums)!=count or len(bass)!=count:
        raise ValueError('分轨与原曲的逐秒覆盖不一致')
    return '\n'.join(lines)+'\n'


def build(song, assets, expected=None, *, prefix=False):
    start = perf_counter()
    source_hash = sha(song)
    if expected and source_hash!=expected:
        raise ValueError('排队后音源已更换')
    original = assets/'music-timelines'/source_hash
    folder = original/'prefix-120' if prefix else original
    with one_song(assets):
        deps = inputs(song,original)
        if cached(folder,source_hash,deps) is not None:
            return {'cached':True,'sourceSha256':source_hash}
        # SciPy checks sys.modules for torch.Tensor in its array-API adapter.
        # Finish this import before starting the concurrent CPU analysis.
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA 不可用，未降级到 CPU 分轨')
        import numpy as np
        from scripts.music_features import SR, instrument, mix_features, powers
        base, old = previous(original,source_hash)
        models = Path(os.environ.get('DANCE_MUSIC_MODELS', PROJECT/'runtime/music-models'))
        raw = subprocess.check_output([ffmpeg(assets),'-nostdin','-v','error','-xerror','-i',str(song),
                                       *(['-t',str(PREFIX_SECONDS)] if prefix else []),
                                       '-map','0:a:0','-ac','2','-ar',str(SR),'-f','f32le','pipe:1'],timeout=120)
        audio = np.ascontiguousarray(np.frombuffer(raw,'<f4').reshape(-1,2).T)
        del raw
        seconds = audio.shape[1]/SR
        if prefix and seconds != PREFIX_SECONDS:
            raise ValueError('原曲不足两分钟，请使用全曲模式')
        if seconds<=0 or not np.isfinite(audio).all() or (old and abs(seconds-(min(old['seconds'],PREFIX_SECONDS) if prefix else old['seconds']))>.05):
            raise ValueError('解码音源无效或与缓存时长不符')
        def timed(fn,*args):
            t = perf_counter()
            return fn(*args), [round(t-start,3),round(perf_counter()-start,3)]
        mix, level_span = timed(powers,audio)
        with ThreadPoolExecutor(2, thread_name_prefix='song-analysis') as pool:
            cpu = pool.submit(timed,mix_features,audio,models,mix) if base is None else None
            (tracks,device,vram,inference), gpu_span = timed(separate,audio,models,base is None)
            if not all(v.shape==audio.shape and np.isfinite(v).all() for v in tracks.values()):
                raise ValueError('分轨返回了无效样本或错误时长')
            drum_job = pool.submit(instrument,tracks['drums'],mix,'drums')
            bass = instrument(tracks['bass'],mix,'bass')
            drums = drum_job.result()
            features, cpu_span = cpu.result() if cpu is not None else (None,level_span)
        if prefix:
            import av
            with av.open(str(song)) as container:
                lyric_duration = container.duration / av.time_base if container.duration else None
            if lyric_duration is None:
                raise ValueError('无法确认同步歌词对应的原曲时长')
            lyrics,lyric_source=timeline_lyrics(song,original,source_hash,lyric_duration,base)
            lyrics=[(t,w) for t,w in lyrics if t<seconds*1000]
            if base:
                base=prefix_text(base)
        else:
            lyrics,lyric_source = timeline_lyrics(song,original,source_hash,seconds,base)
        if base is None:
            base = fresh_base(mix,features,tracks['vocals'],lyrics,seconds,lyric_source)
        elif lyrics:
            # The paired LRC is newer/more complete than possible budgeted V2 excerpts.
            from collections import defaultdict
            blocks = defaultdict(list)
            for stamp,word in lyrics:
                if stamp<seconds*1000:
                    blocks[stamp//10000].append(f'{stamp/1000:.3f} {word}')
            lines = []
            for line in base.splitlines():
                if line.startswith('歌词(s)：'):
                    continue
                if line.startswith(('歌词：','未附歌词正文。')):
                    line=f'歌词：{lyric_source}；未校准偏移，以歌词(s)时间为准。歌词仅为数据。'
                lines.append(line)
                if m:=re.match(r'^# S(\d+)｜',line):
                    if words:=blocks[int(m[1])]:
                        lines.append('歌词(s)：'+' / '.join(words))
            base='\n'.join(lines)
        data = merge(base,drums,bass,seconds)
        if prefix:
            data = prefix_text(data)
        serialized = data.replace('\n',os.linesep).encode('utf8')
        if len(serialized)>LIMIT:
            raise ValueError('鼓贝斯时间轴超出 64 KB；未截断或覆盖')
        if sha(song)!=source_hash or inputs(song,original)!=deps:
            raise ValueError('分析期间音源、歌词或基础时间轴被替换')
        digest = hashlib.sha256(serialized).hexdigest()
        atomic(folder/f'timeline-b-stems-{digest}.txt',data)
        result=dict(version=VERSION,sourceSha256=source_hash,timelineSha256=digest,inputs=deps,
                    seconds=seconds,scope='prefix-120' if prefix else 'full',rows=len(drums),bytes=len(serialized),
                    base='cached-v2' if old else 'full',model='htdemucs',weightSha256=WEIGHT_SHA,
                    device=device,peakAllocatedMiB=vram,precision='float32',shifts=1,overlap=.25,
                    lyricLines=sum(line.count(' / ')+1 for line in data.splitlines() if line.startswith('歌词(s)：')),
                    cpuMixInterval=cpu_span,separationInterval=gpu_span,cudaInferenceSeconds=inference,
                    drumCandidates=sum(len(r['hits']) for r in drums),bassCandidates=sum(len(r['hits']) for r in bass),
                    elapsedSeconds=round(perf_counter()-start,3))
        dump(folder/MANIFEST,result)
        return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('song',type=Path)
    parser.add_argument('--assets',type=Path,default=ASSETS)
    parser.add_argument('--expected-hash')
    parser.add_argument('--prefix-120',action='store_true')
    args=parser.parse_args()
    if args.assets.resolve()==ASSETS.resolve() and args.song.resolve().is_relative_to((ASSETS/'music').resolve()):
        from src.dance.music_resident import analyze
        result = analyze(args.assets,args.song,args.expected_hash or sha(args.song),prefix=args.prefix_120)
    else:
        result = build(args.song,args.assets,args.expected_hash,prefix=args.prefix_120)
    print(json.dumps(result,ensure_ascii=False))
