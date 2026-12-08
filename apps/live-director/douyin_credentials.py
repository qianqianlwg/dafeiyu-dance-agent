"""Windows current-user encrypted authorization storage, shared only by Spider commands."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import tempfile


from local_paths import PRIVATE

VAULT = PRIVATE / 'douyin-host.dpapi'
SEND_VAULT = VAULT.with_name('douyin-barrage.dpapi')
NATIVE_SEND_FIELDS = ('ticket','ts_sign','private_key')
SECRET_FIELDS = ('ticket','ts_sign','client_cert','private_key','dtrait_blob','session_dtrait')


def supports_native_send(auth):
    try:
        return (all(getattr(auth, field, None) for field in NATIVE_SEND_FIELDS)
                and bool(auth.ticket_matches_session()))
    except Exception:
        return False


class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_byte))]


def crypt(data, *, encrypt):
    buffer = ctypes.create_string_buffer(data)
    source, result = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))), Blob()
    library = ctypes.WinDLL('crypt32', use_last_error=True)
    fn = library.CryptProtectData if encrypt else library.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        free = ctypes.WinDLL('kernel32').LocalFree
        free.argtypes, free.restype = [ctypes.c_void_p], ctypes.c_void_p
        free(result.data)


def load(path=VAULT):
    data = path.read_bytes()
    if not 0 < len(data) <= 262_144:
        raise ValueError('invalid session file')
    return json.loads(crypt(data, encrypt=False))


def save(auth, account, path=VAULT):
    data = {'account':account, 'cookie':auth.cookie_str,
            **{key:getattr(auth,key,None) for key in SECRET_FIELDS}}
    encoded = crypt(json.dumps(data).encode(), encrypt=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(encoded)
            f.close()
            os.replace(temp,path)
        finally:
            temp.unlink(missing_ok=True)
