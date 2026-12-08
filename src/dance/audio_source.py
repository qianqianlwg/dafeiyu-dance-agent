"""Validate full audio by decoding it without writing an encoded copy."""
import re
import subprocess


# Use recognized container names, not untrusted HTTP filenames or content types.
EXTENSIONS = {b'mp3': '.mp3', b'flac': '.flac', b'mov': '.m4a', b'wav': '.wav',
              b'aac': '.aac', b'ogg': '.ogg', b'asf': '.wma', b'matroska': '.mka', b'aiff': '.aiff'}
LIBRARY_AUDIO = frozenset({'.mp3', '.m4a', '.wav', '.flac', '.aac', '.ogg', '.opus'})


class AudioDecodeError(ValueError):
    pass


def inspect_audio(source, ffmpeg, *, timeout):
    result = subprocess.run([str(ffmpeg), '-nostdin', '-hide_banner', '-xerror', '-i', str(source),
                             '-map', '0:a:0', '-vn', '-progress', 'pipe:1', '-f', 'null', '-'],
                            capture_output=True, timeout=timeout,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    elapsed = re.findall(rb'^out_time_us=(\d+)', result.stdout, re.M)
    if result.returncode or not elapsed or int(elapsed[-1]) == 0:
        raise AudioDecodeError('audio could not be fully decoded')
    match = re.search(rb'^Input #0, (.*?), from ', result.stderr, re.M)
    container = match[1].split(b',', 1)[0] if match else b''
    return EXTENSIONS.get(container), int(elapsed[-1]) / 1e6
