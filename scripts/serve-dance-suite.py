"""Absolute project entry point for the Windows launcher and process verification."""
import os
from pathlib import Path
import sys

import uvicorn

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
if __name__ == '__main__':
    uvicorn.run('src.dance.web:app', host='127.0.0.1', port=int(os.environ.get('DANCE_PORT','18790')),
                proxy_headers=False, access_log=False)
