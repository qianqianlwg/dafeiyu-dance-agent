"""Real native WebView2 smoke. Never uses the formal director or starts a model call."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'apps/live-director'))
from director import Director
from live import Server


def main():
    capture_id = '20261209T062034Z-5974a5c0a1'
    output = ROOT / 'runtime/desktop-build/evidence'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='bigfish-desktop-test-') as temp:
        d = Director(Path(temp), gateway=SimpleNamespace(configured=False))
        sample = d.add_program(dict(kind='dance', title='郑润泽 - 于是', take_id=capture_id))
        # Arm one manual cue in the fixture; this test does not depend on viewer autoplay.
        d.advance = True
        with Server(('127.0.0.1', 18839), d) as server:
            runner = Thread(target=server.serve_forever, daemon=True)
            runner.start()
            try:
                exe = ROOT / 'runtime/desktop/BigFishManager.exe'
                subprocess.run([str(exe), '--qa', '--smoke-manager', str(output/'manager.png')], cwd=ROOT, check=True, timeout=20)
                receipt = output/'stage.json'
                try:
                    subprocess.run([str(exe), '--qa', '--smoke-stage', str(receipt)], cwd=ROOT, check=True, timeout=140)
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    if receipt.is_file():
                        print(receipt.read_text(encoding='utf-8-sig'), flush=True)
                    raise
                result = json.loads(receipt.read_text(encoding='utf-8-sig'))
                assert result['passed'] and sample['status'] == 'done', (result, sample['status'])
                print('PASS: native manager window; native WebView2 canvas; isolated 42s playback and return to idle')
            finally:
                server.shutdown()
                runner.join()
                d.pool.shutdown()


if __name__ == '__main__':
    main()
