"""Cross-platform encrypted JSON storage (Windows DPAPI with atomic POSIX 0600 fallback)."""

from __future__ import annotations

import base64
import contextlib
import ctypes
import json
import os
import sys
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import ctypes.wintypes as wt

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    _local_free = ctypes.windll.kernel32.LocalFree
    _local_free.argtypes = [ctypes.c_void_p]
    _local_free.restype = ctypes.c_void_p

    def _dpapi(data: bytes, protect: bool) -> bytes:
        """Encrypt or decrypt bytes bound to the current Windows user account via DPAPI."""
        buf = ctypes.create_string_buffer(data, len(data))
        b_in = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        b_out = _Blob()
        fn = (
            ctypes.windll.crypt32.CryptProtectData
            if protect
            else ctypes.windll.crypt32.CryptUnprotectData
        )
        if not fn(ctypes.byref(b_in), None, None, None, None, 0, ctypes.byref(b_out)):
            raise OSError("Windows DPAPI operation failed")
        try:
            return ctypes.string_at(b_out.pbData, b_out.cbData)
        finally:
            _local_free(ctypes.cast(b_out.pbData, ctypes.c_void_p))
else:

    def _dpapi(data: bytes, protect: bool) -> bytes:
        raise OSError("Windows DPAPI is only available on win32")


def _chmod_private(path: Path) -> None:
    if sys.platform != "win32":
        with contextlib.suppress(OSError):
            os.chmod(path, 0o600)


def save_encrypted_json(path: Path, obj: dict[str, Any]) -> None:
    """Serialize `obj` as JSON and write atomically using DPAPI on Windows or 0600 base64 on POSIX."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    if sys.platform == "win32":
        try:
            enc = _dpapi(raw, True)
            payload = b"DPAPI1:" + base64.b64encode(enc)
        except OSError:
            payload = b"PLAIN1:" + base64.b64encode(raw)
    else:
        payload = b"PLAIN1:" + base64.b64encode(raw)

    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(payload)
    _chmod_private(tmp)
    os.replace(tmp, path)
    _chmod_private(path)


def load_encrypted_json(path: Path) -> dict[str, Any] | None:
    """Load and decrypt a JSON dictionary previously written by `save_encrypted_json`."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        raw = path.read_bytes()
        if raw.startswith(b"DPAPI1:"):
            if sys.platform != "win32":
                return None
            dec = _dpapi(base64.b64decode(raw[7:]), False)
        elif raw.startswith(b"PLAIN1:"):
            dec = base64.b64decode(raw[7:])
        else:
            dec = raw
        parsed = json.loads(dec.decode("utf-8"))
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None
