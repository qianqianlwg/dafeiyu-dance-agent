"""Offline Feiyu Cute WAV service; run only through the live director."""
from contextlib import asynccontextmanager
import hmac
import io
import json
import logging
import os
from pathlib import Path
import socket
import sys
import threading
import time


log = logging.getLogger('feiyu')


def watch_owner(pid, endpoint):
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            raise RuntimeError('Could not open director process handle')

        def alive():
            return kernel.WaitForSingleObject(handle, 500) == 258  # WAIT_TIMEOUT
    else:
        def alive():
            time.sleep(.5)
            return os.getppid() == pid

    def monitor():
        while alive() and endpoint.exists():
            pass
        try:
            endpoint.unlink(missing_ok=True)
        finally:
            os._exit(0)

    threading.Thread(target=monitor, name='director-watch', daemon=True).start()


def own_gpu(runtime):
    # One model per installation, also when a second director is started for QA.
    f = (runtime/'worker.lock').open('a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        raise RuntimeError('Feiyu is already owned by another director') from None
    return f


def load_voice(runtime):
    import numpy  # Load the isolated venv NumPy before resolving the shared CUDA torch.
    repo = runtime/'cosy-runtime'
    package = runtime/'package'
    sys.path.insert(0, str(runtime.parent/'music-gpu/Lib/site-packages'))
    try:
        import torch
        import torchaudio
    finally:
        sys.path.pop(0)
    sys.path[:0] = [str(repo), str(repo/'third_party/Matcha-TTS')]
    import onnxruntime as ort
    import wetext.wetext as wetext_impl
    from cosyvoice.cli.cosyvoice import AutoModel
    from cosyvoice.cli.model import CosyVoice3Model

    if not torch.cuda.is_available():
        raise RuntimeError('Feiyu CUDA unavailable')
    torch.set_num_threads(4)
    manifest = json.loads((package/'manifest.json').read_text(encoding='utf-8'))
    if manifest['schema'] != 'feiyu-voice-local-release-v1' or manifest['styles']['cute']['candidate'] != 'F6':
        raise RuntimeError('Unexpected Feiyu model package')
    chosen = manifest['styles']['cute']
    ref = str(package/chosen['reference_audio'])
    weights = package/chosen['llm_checkpoint']
    model_dir = package/manifest['base_model_dir']
    rules = runtime/'wetext-fst'
    for lang in ('zh', 'en'):
        for name in ('tagger.fst','verbalizer.fst'):
            if not (rules/lang/'tn'/name).is_file():
                raise RuntimeError('Local WeText rule files missing')
    base_load = CosyVoice3Model.load
    onnx_init = ort.InferenceSession.__init__
    original_download = wetext_impl.snapshot_download

    def load_cpu_first(model, llm_path, flow_path, hift_path):
        # Load the Cute LLM directly, preserving FP32 and avoiding a second GPU copy.
        for name, path in [('llm', weights), ('flow', flow_path), ('hift', hift_path)]:
            state = torch.load(path, map_location='cpu', weights_only=True)
            if name == 'hift':
                state = {k.removeprefix('generator.'): v for k, v in state.items()}
            net = getattr(model, name)
            net.load_state_dict(state, strict=True)
            del state
            net.to(model.device).eval()

    def cpu_onnx(session, *args, **kwargs):
        kwargs['providers'] = ['CPUExecutionProvider']
        onnx_init(session, *args, **kwargs)

    def local_rules(repo_id):
        if repo_id != 'pengzhendong/wetext':
            raise RuntimeError('Unexpected normalization model')
        return str(rules)

    CosyVoice3Model.load = load_cpu_first
    ort.InferenceSession.__init__ = cpu_onnx
    wetext_impl.snapshot_download = local_rules
    try:
        voice = AutoModel(model_dir=str(model_dir), fp16=False, load_trt=False, load_vllm=False)
    finally:
        CosyVoice3Model.load = base_load
        ort.InferenceSession.__init__ = onnx_init
        wetext_impl.snapshot_download = original_download
    if voice.sample_rate != 24000 or voice.frontend.text_frontend != 'wetext':
        raise RuntimeError('Unexpected Feiyu audio format or text frontend')
    if any(next(getattr(voice.model, name).parameters()).device.type != 'cuda' for name in ('llm','flow','hift')):
        raise RuntimeError('Feiyu networks did not load on CUDA')
    prompt = manifest['inference']['prompt_prefix'] + chosen['reference_text']
    with torch.inference_mode():
        voice.add_zero_shot_spk(prompt, ref, 'feiyu_cute')
    torch.cuda.synchronize()
    return voice, prompt, ref


def abort_worker(reason):
    log.error(reason)
    os._exit(1)  # Reset CUDA if the vendor call cannot be unwound safely.


def main(runtime, endpoint, pid):
    logging.basicConfig(level=logging.ERROR, format='%(asctime)s %(levelname)s %(message)s')
    log.setLevel(logging.INFO)  # Vendor INFO/WARNING can contain the source text.
    watch_owner(pid, endpoint)
    token = os.environ.pop('LIVE_FEIYU_TOKEN')
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', OMP_NUM_THREADS='4', TOKENIZERS_PARALLELISM='false')
    from fastapi import FastAPI, HTTPException, Request, Response
    from pydantic import BaseModel, Field
    import uvicorn

    class Speech(BaseModel):
        text: str = Field(min_length=1, max_length=180)
        budget_seconds: float = Field(gt=0, le=6)

    slots = threading.BoundedSemaphore(2)
    gpu_lock = threading.Lock()
    state = None

    with own_gpu(runtime), socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]

        @asynccontextmanager
        async def lifespan(app):
            nonlocal state
            timer = threading.Timer(90, abort_worker, args=('Feiyu startup exceeded 90 seconds',))
            timer.daemon = True
            timer.start()
            try:
                state = load_voice(runtime)
            finally:
                timer.cancel()
            # Update the existing file in place; never recreate the stop signal.
            with endpoint.open('r+', encoding='utf-8') as f:
                json.dump({'port': port}, f)
                f.truncate()
            log.info('Feiyu ready on loopback port %d', port)
            yield

        app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

        @app.post('/speech')
        def speech(body: Speech, request: Request):
            import numpy as np
            import soundfile as sf
            import torch
            from cosyvoice.utils.common import set_all_random_seed

            if not hmac.compare_digest(request.headers.get('authorization','').encode(), f'Bearer {token}'.encode()):
                raise HTTPException(401)
            text = body.text.strip()
            if not text:
                raise HTTPException(422)
            received = time.monotonic()
            if not slots.acquire(False):
                raise HTTPException(429)
            try:
                if not gpu_lock.acquire(timeout=body.budget_seconds):
                    raise HTTPException(408)
                try:
                    started = time.monotonic()
                    if started - received >= body.budget_seconds - .15:
                        raise HTTPException(408)
                    voice, prompt, ref = state
                    timer = threading.Timer(20, abort_worker, args=('Feiyu synthesis exceeded 20 seconds',))
                    timer.daemon = True
                    timer.start()
                    try:
                        set_all_random_seed(42)
                        with torch.inference_mode():
                            parts = [item['tts_speech'].detach().cpu().numpy()[0] for item in voice.inference_zero_shot(
                                text, prompt, ref, zero_shot_spk_id='feiyu_cute', stream=False, speed=1.)]
                        audio = np.concatenate(parts) if parts else np.empty(0)
                    except Exception:
                        log.error('Feiyu inference failed; worker will restart on next demand')
                        abort_worker('Resetting failed Feiyu worker')
                    finally:
                        timer.cancel()
                    if len(audio) < 2400 or not np.isfinite(audio).all() or abs(audio).max() <= 1e-4:
                        raise HTTPException(502)
                    if time.monotonic() - received >= body.budget_seconds:
                        raise HTTPException(408)
                    out = io.BytesIO()
                    sf.write(out, audio * min(1., .98 / float(abs(audio).max())), 24000, subtype='PCM_16', format='WAV')
                    log.info('Feiyu WAV: chars=%d queue=%.3fs synth=%.3fs', len(text), started-received, time.monotonic()-started)
                    return Response(out.getvalue(), media_type='audio/wav')
                finally:
                    gpu_lock.release()
            finally:
                slots.release()

        uvicorn.Server(uvicorn.Config(app, access_log=False)).run(sockets=[sock])


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
