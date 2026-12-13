"""Encrypts sensitive employee data (bank account, PAN) before it is stored. Key comes from SECRET_KEY."""
import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from ..config import settings

_f = Fernet(base64.urlsafe_b64encode(hashlib.sha256(("vault:" + settings.SECRET_KEY).encode()).digest()))


def seal(value: str | dict) -> str:
    if not value:
        return ""
    raw = json.dumps(value) if isinstance(value, dict) else str(value)
    return _f.encrypt(raw.encode()).decode()


def open_(token: str):
    if not token:
        return ""
    try:
        raw = _f.decrypt(token.encode()).decode()
    except InvalidToken:
        return ""
    try:
        return json.loads(raw) if raw.startswith("{") else raw
    except ValueError:
        return raw


def masked(token: str, keep: int = 4) -> str:
    v = open_(token)
    if not v or not isinstance(v, str):
        return "—"
    return "•" * max(0, len(v) - keep) + v[-keep:]
