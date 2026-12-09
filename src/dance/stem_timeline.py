"""Read and prepare the full-track instrument timeline without importing GPU libraries."""
import hashlib
import os
from pathlib import Path
import subprocess
from threading import Lock

from .storage import ASSETS, PROJECT, read, sha

VERSION = 'b-stems/1'
LIMIT = 64_000
LEGACY_TIMELINE_BYTE_LIMIT = 16_000
MANIFEST = 'info-b-stems.json'
VOCAL_ACCOMPANIMENT_LABEL = 'B版·人声＋伴奏'
VOCAL_ACCOMPANIMENT_VERSION = 'b-vocal-accompaniment/1'
VOCAL_ACCOMPANIMENT_MANIFEST = 'info-b-vocal-accompaniment.json'
_queue = Lock()
PREFIX_SECONDS = 120


def prefix_text(text):
    """Slice whole ten-second blocks. Remove globals whose evidence extends past the cut."""
    import re
    lines = []
    for line in text.splitlines():
        section = re.match(r'^# S(\d+)｜', line)
        if section and int(section[1])*10 >= PREFIX_SECONDS:
            break
        if not lines:
            line = f'B版·鼓贝斯V3｜仅覆盖原曲 [0,{PREFIX_SECONDS}) 秒；原曲未裁剪。'
        elif line.startswith('声音变化候选(s)：'):
            prefix, values = line.split('：',1)
            line = prefix+'：'+','.join(v for v in values.split(',') if v.isdigit() and int(v)<PREFIX_SECONDS)
        elif line.startswith('8秒近似重复候选：'):
            prefix, values = line.split('：',1)
            line = prefix+'：'+'；'.join(v for v in values.split('；') if
                (m:=re.fullmatch(r'(\d+)–(\d+)≈(\d+)–(\d+)',v)) and max(map(int,m.groups()))<=PREFIX_SECONDS)
        lines.append(line)
    rows=[(int(a),int(b)) for a,b in re.findall(r'^s(\d+)\.(\d+) ', '\n'.join(lines), re.M)]
    if rows != [(s//10,s%10+1) for s in range(PREFIX_SECONDS)]:
        raise ValueError('前两分钟时间轴缺少逐秒证据')
    return '\n'.join(lines).rstrip()+'\n'


def inputs(song, folder):
    lrc = song.with_suffix('.lrc')
    return {p.name: sha(p) for p in (folder/'info-b-onsets-v2.json', folder/'info-b.json',
                                     folder/'info.json', lrc) if p.is_file()}


def load(folder, source_hash, *, two_route=False):
    manifest, version, filename = (
        (VOCAL_ACCOMPANIMENT_MANIFEST, VOCAL_ACCOMPANIMENT_VERSION, 'timeline-b-vocal-accompaniment')
        if two_route else (MANIFEST, VERSION, 'timeline-b-stems'))
    meta = read(folder/manifest)
    digest = meta['timelineSha256']
    if (meta.get('version') != version or meta.get('sourceSha256') != source_hash
            or not isinstance(digest, str) or len(digest) != 64
            or any(c not in '0123456789abcdef' for c in digest)):
        raise ValueError('音乐时间轴版本或来源不匹配')
    path = folder/f'{filename}-{digest}.txt'
    if path.stat().st_size > LIMIT:
        raise ValueError('音乐时间轴超出大小限制')
    data = path.read_bytes()
    if not data.strip() or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('音乐时间轴校验失败')
    return data.decode('utf8').replace('\r\n','\n')


def cached(folder, source_hash, dependencies, *, two_route=False):
    manifest, version = ((VOCAL_ACCOMPANIMENT_MANIFEST, VOCAL_ACCOMPANIMENT_VERSION)
                         if two_route else (MANIFEST, VERSION))
    if (folder/manifest).is_file():
        meta = read(folder/manifest)
        if meta.get('version') == version and meta.get('inputs') == dependencies:
            return load(folder, source_hash, two_route=two_route)


def prepare(assets, song, source_hash, *, prefix=False):
    folder = assets/'music-timelines'/source_hash
    with _queue:
        deps = inputs(song, folder)
        if prefix:
            folder = folder/'prefix-120'
        # Calculate each scope independently: normalizations and structure depend on the scope.
        hit = cached(folder, source_hash, deps, two_route=True)
        if hit is not None:
            return hit
        if assets.resolve()==ASSETS.resolve() and song.resolve().is_relative_to((ASSETS/'music').resolve()):
            from .music_resident import analyze
            analyze(assets,song,source_hash,prefix=prefix)
            return load(folder,source_hash,two_route=True)
        python = Path(os.environ.get('DANCE_MUSIC_PYTHON', PROJECT/'runtime/music-gpu/Scripts/python.exe'))
        if not python.is_file():
            raise ValueError('未安装音乐分析环境，请按 docs-knowledge/鼓贝斯分析.md 配置')
        cmd = [str(python), '-m', 'scripts.analyze_music', str(song), '--assets', str(assets),
               '--expected-hash', source_hash]
        if prefix:
            cmd.append('--prefix-120')
        result = subprocess.run(cmd, cwd=PROJECT, env={**os.environ, 'PYTHONUTF8': '1'},
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=900)
        if result.returncode:
            error = result.stderr.decode('utf8', errors='replace').strip().splitlines()
            raise ValueError('音乐分析失败：' + (error[-1][:400] if error else str(result.returncode)))
        return load(folder, source_hash)
