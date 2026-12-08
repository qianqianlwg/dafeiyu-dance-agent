"""Code, assets and private runtime are rooted in agentdance, not the launch cwd."""
import os
from pathlib import Path

APP = Path(__file__).resolve().parent
PROJECT = APP.parents[1]


def local_path(name, default):
    value = Path(os.environ.get(name) or default)
    return (PROJECT / value).resolve()


DATA = local_path('LIVE_DATA_DIR', PROJECT / 'runtime/live-director')
PRIVATE = local_path('LIVE_PRIVATE_DIR', PROJECT / 'runtime/private/live-director')
VOICES = local_path('LIVE_VOICES_DIR', PROJECT / 'runtime/live-director/voices')
