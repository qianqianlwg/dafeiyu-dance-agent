"""Local rehearsal test instance; never attaches Douyin or talks to the LLM."""
import argparse
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from director import Director
from live import Server

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18796)
    parser.add_argument('--audience-demo', action='store_true', help='seed a multi-row sample queue without a live connection')
    parser.add_argument('--audience-layout', type=Path, help='restore prior sandbox preview settings')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='live-cast-test-') as tmp:
        d = Director(Path(tmp), gateway=SimpleNamespace(configured=False))
        if args.audience_layout:
            import json
            d.save_audience_layout(json.loads(args.audience_layout.read_text('utf-8-sig')))
        if args.audience_demo:
            titles = [
                'BESTie - Love Options', '日不落', '夏日风铃', '海芋恋', '后来',
            ]
            for i, title in enumerate(titles):
                take = '20261205T164250Z-b2044486b9' if i == 0 else None
                d.add_program(dict(kind='dance', title=title, take_id=take, source='demo'))
        try:
            with Server(('127.0.0.1', args.port), d) as server:
                print('Local rehearsal:', server.origin + ('/audience?preview=1' if args.audience_demo else '/avatars'), flush=True)
                server.serve_forever()
        finally:
            d.pool.shutdown(wait=False, cancel_futures=True)
