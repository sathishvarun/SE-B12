"""Admin security: two-step sign-in (password + 6-digit authenticator code), sessions, audit log, IP allow-list.

Settings (.env):
  ADMIN_USER, ADMIN_PASSWORD_HASH      who may sign in (hash made with: python3 -m api.hashpw)
  ADMIN_TOTP_SECRET                    authenticator-app key (make with: python3 -m api.totp_setup); empty = code not asked
  ADMIN_ALLOWED_IPS                    optional, comma-separated; any other address gets "not found"
  SESSION_MINUTES                      idle timeout, default 30 (a session never lasts longer than 8 hours)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import threading
import time
from contextlib import closing
from typing import Optional

SESSION_COOKIE = "ah_admin"
MAX_AGE = 8 * 3600
_sessions: dict = {}
_lock = threading.Lock()
_last_totp_step: dict = {}


# ---------------------------------------------------------------- authenticator codes (RFC 6238, same as Google Authenticator)
def totp_now(secret: str, step: Optional[int] = None) -> str:
    key = base64.b32decode(secret.replace(" ", "").upper() + "=" * (-len(secret.replace(" ", "")) % 8))
    counter = int(time.time() // 30) if step is None else step
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = digest[-1] & 0x0F
    return f"{(struct.unpack('>I', digest[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def totp_ok(secret: str, code: str, user: str) -> bool:
    """Accepts the code for now, 30 s before or after (clock drift); each code works only once."""
    code = (code or "").strip().replace(" ", "")
    if not code.isdigit() or len(code) != 6:
        return False
    now = int(time.time() // 30)
    for step in (now - 1, now, now + 1):
        if hmac.compare_digest(totp_now(secret, step), code):
            if _last_totp_step.get(user, -1) >= step:      # replayed code
                return False
            _last_totp_step[user] = step
            return True
    return False


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


# ---------------------------------------------------------------- sessions
def _ua(ua: str) -> str:
    return hashlib.sha256((ua or "").encode()).hexdigest()[:16]


def create_session(user: str, user_agent: str) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        _sessions[token] = {"user": user, "created": now, "seen": now, "ua": _ua(user_agent), "csrf": secrets.token_urlsafe(24)}
    return token


def get_session(token: Optional[str], user_agent: str) -> Optional[dict]:
    if not token:
        return None
    idle = int(os.environ.get("SESSION_MINUTES", "30")) * 60
    now = time.time()
    with _lock:
        s = _sessions.get(token)
        if not s:
            return None
        if now - s["seen"] > idle or now - s["created"] > MAX_AGE or s["ua"] != _ua(user_agent):
            _sessions.pop(token, None)                     # expired, or the cookie moved to another browser
            return None
        s["seen"] = now
        return s


def end_session(token: Optional[str]) -> None:
    with _lock:
        _sessions.pop(token or "", None)


# ---------------------------------------------------------------- who may even see the sign-in page
def ip_allowed(ip: str) -> bool:
    allowed = [x.strip() for x in os.environ.get("ADMIN_ALLOWED_IPS", "").split(",") if x.strip()]
    return not allowed or ip in allowed


# ---------------------------------------------------------------- audit log (who did what, and when)
def audit(action: str, detail: str, ip: str) -> None:
    from .main import IST, db, ip_hash
    from datetime import datetime
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS admin_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, action TEXT, detail TEXT, ip_hash TEXT)""")
        con.execute("INSERT INTO admin_log (at, action, detail, ip_hash) VALUES (?,?,?,?)",
                    (datetime.now(IST).isoformat(timespec="seconds"), action[:40], detail[:200], ip_hash(ip)))
        con.execute("DELETE FROM admin_log WHERE id NOT IN (SELECT id FROM admin_log ORDER BY id DESC LIMIT 5000)")


def recent_audit(limit: int = 30) -> list:
    from .main import db
    with closing(db()) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS admin_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, action TEXT, detail TEXT, ip_hash TEXT)""")
        return [dict(r) for r in con.execute("SELECT * FROM admin_log ORDER BY id DESC LIMIT ?", (limit,))]
