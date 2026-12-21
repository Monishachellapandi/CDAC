"""Python binding for the OpenMP text-cleaning kernel (hpc_native/textclean.c).

The shared library is compiled on first use when gcc is available; otherwise a
pure-Python implementation with identical behaviour is used.
"""
import ctypes
import logging
import re
import shutil
import subprocess
import threading
from pathlib import Path

log = logging.getLogger(__name__)

_HERE = Path(__file__).resolve().parent
_LIB_PATH = _HERE / "libtextclean.so"
_SRC = _HERE.parent.parent / "hpc_native" / "textclean.c"
_lock = threading.Lock()
_lib = None
_tried = False


def _load():
    global _lib, _tried
    with _lock:
        if _tried:
            return _lib
        _tried = True
        try:
            if not _LIB_PATH.exists() and _SRC.exists() and shutil.which("gcc"):
                subprocess.run(
                    ["gcc", "-O3", "-fPIC", "-fopenmp", "-shared", "-o", str(_LIB_PATH), str(_SRC)],
                    check=True,
                    capture_output=True,
                )
            lib = ctypes.CDLL(str(_LIB_PATH))
            lib.clean_pages.argtypes = [
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.POINTER(ctypes.c_int),
                ctypes.c_int,
                ctypes.c_int,
            ]
            lib.clean_pages.restype = ctypes.c_int
            _lib = lib
        except Exception as exc:  # noqa: BLE001
            log.warning("OpenMP kernel unavailable, using Python fallback: %s", exc)
            _lib = None
        return _lib


def openmp_available() -> bool:
    return _load() is not None


_ws = re.compile(r"[ \t\r\f\v\x00-\x09\x0b-\x1f\x7f]+")


def _clean_py(text: str) -> str:
    paragraphs = re.split(r"\n\s*\n", text)
    out = [_ws.sub(" ", p.replace("\n", " ")).strip() for p in paragraphs]
    return "\n".join(p for p in out if p)


def clean_pages(pages: list[str], threads: int = 1) -> list[str]:
    if not pages:
        return []
    lib = _load()
    if lib is None:
        return [_clean_py(p.replace("\xa0", " ")) for p in pages]
    encoded = [p.replace("\xa0", " ").encode("utf-8", "ignore") for p in pages]
    n = len(encoded)
    src = (ctypes.c_char_p * n)(*encoded)
    lens = (ctypes.c_int * n)(*[len(b) for b in encoded])
    buffers = [ctypes.create_string_buffer(len(b) + 1) for b in encoded]
    outs = (ctypes.c_char_p * n)(*[ctypes.cast(b, ctypes.c_char_p) for b in buffers])
    out_lens = (ctypes.c_int * n)()
    lib.clean_pages(src, lens, outs, out_lens, n, max(1, threads))
    return [buffers[i].raw[: out_lens[i]].decode("utf-8", "ignore") for i in range(n)]
