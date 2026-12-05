from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
ASSETS = PROJECT / 'assets'


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def atomic(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        pending = Path(f.name)
        try:
            f.write(text)
            f.close()
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def dump(path: Path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2))


def sha(path: Path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def child(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise ValueError('路径越界')
    return path


def ffmpeg(assets: Path = ASSETS):
    path = os.environ.get('DANCE_FFMPEG') or (assets / 'ffmpeg.exe')
    exe = shutil.which(str(path)) or shutil.which('ffmpeg')
    if not exe:
        raise RuntimeError('找不到 FFmpeg；请先导入素材或配置 DANCE_FFMPEG')
    return exe
