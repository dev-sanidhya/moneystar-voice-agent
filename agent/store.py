"""Do-not-call list and call logs on disk."""
from __future__ import annotations
import hashlib, os, time
from . import config as C, numbers as N


def _h(phone: str) -> str:
    return hashlib.sha256(("moneystar:" + phone).encode()).hexdigest()


def _file():
    return C.ROOT / "data" / "do_not_call.txt"


def add_dnc(phone: str):
    """Kept as a hash: enough to block the number, useless to anyone who reads the file."""
    p = N.phone(phone or "")
    if p and not is_dnc(p):
        _file().parent.mkdir(exist_ok=True)
        with open(_file(), "a") as f:
            f.write(_h(p) + "\n"); f.flush(); os.fsync(f.fileno())


def is_dnc(phone: str) -> bool:
    p = N.phone(phone or "")
    return bool(p and _file().exists() and _h(p) in _file().read_text().split())


def purge_logs():
    """Call logs hold salary details: keep them LOG_DAYS, then delete."""
    d = C.ROOT / "calls"
    for f in d.glob("*.json") if d.exists() else ():
        if time.time() - f.stat().st_mtime > C.LOG_DAYS * 86400: f.unlink()
