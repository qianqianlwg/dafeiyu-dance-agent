"""Create the per-snapshot reference; never include a pending or disabled motion."""
import hashlib
import json
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock

from .storage import dump, ffmpeg, read

LOCK = Lock()


def grid(catalog, assets):
    from .atlas import BG, CH, CW, FPS, np, prepare, render_cell
    key = hashlib.sha256(json.dumps([(c['no'],c['clipSha256']) for c in catalog]).encode()).hexdigest()[:24]
    cache = assets / 'motions' / 'reference-cache'
    folder = cache / key
    with LOCK:
        if (folder/'pages.json').is_file() and (folder/'grid.mp4').is_file():
            return folder/'grid.mp4', read(folder/'pages.json')
        cache.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=cache) as tmp:
            from pathlib import Path
            staging = Path(tmp)/'grid'; staging.mkdir()
            out = staging/'grid.mp4'
            cmd = [ffmpeg(assets),'-hide_banner','-loglevel','error','-nostdin','-f','rawvideo','-pix_fmt','bgr24',
                   '-s',f'{CW*3}x{CH*3}','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-threads','4',
                   '-crf','24','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
            pages = []; at = 0
            with subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                try:
                    for start in range(0,len(catalog),9):
                        group = catalog[start:start+9]; clips = [prepare(c,c) for c in group]
                        counts = [min(FPS*2,(len(c[0])+1)//2) for c in clips]
                        n = max(counts)
                        for k in range(n):
                            image = np.full((CH*3,CW*3,3),BG,dtype=np.uint8)
                            for i,clip in enumerate(clips):
                                y,x = (i//3)*CH,(i%3)*CW
                                if k<counts[i]:
                                    render_cell(image[y:y+CH,x:x+CW],clip,k)
                            proc.stdin.write(image.tobytes())
                        pages.append(dict(start=at,end=at+n,ids=[c['no'] for c in group])); at += n
                    proc.stdin.close()
                    if proc.wait():
                        raise RuntimeError('动作图鉴编码失败')
                finally:
                    if proc.poll() is None:
                        proc.kill(); proc.wait()
            import av
            with av.open(str(out)) as f:
                v = f.streams.video[0]
                if (v.width,v.height,v.frames)!=(CW*3,CH*3,at) or f.streams.audio:
                    raise RuntimeError('动作图鉴帧数或布局不符')
            dump(staging/'pages.json',pages)
            staging.rename(folder)
        return folder/'grid.mp4', pages
