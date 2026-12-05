"""Passwords, sessions, CSRF, rate limits and lockout."""
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

import bcrypt

from . import config, db

SESSION_DAYS = 14
COOKIE = "kk_session"
CSRF_COOKIE = "kk_csrf"

COMMON = {
    "password", "password1", "password123", "12345678", "123456789", "qwerty123", "iloveyou",
    "admin123", "welcome1", "letmein1", "11111111", "abc12345", "kanakku123", "india123",
}


def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


_DUMMY = None


def check_pw(pw: str, h: str | None) -> bool:
    """Same work for 'no such user' and 'wrong password' so timing tells nothing."""
    global _DUMMY
    if not h:
        if _DUMMY is None:
            _DUMMY = hash_pw(secrets.token_hex(8))
        bcrypt.checkpw(pw.encode()[:72], _DUMMY.encode())
        return False
    try:
        return bcrypt.checkpw(pw.encode()[:72], h.encode())
    except ValueError:
        return False


def password_problem(pw: str, name: str = "", email: str = "", business: str = "") -> str | None:
    if len(pw) < 10:
        return "Use at least 10 characters."
    if len(pw) > 128:
        return "Use at most 128 characters."
    if pw.lower() in COMMON:
        return "That password is too common. Pick something only you would know."
    if not any(c.isalpha() for c in pw) or not any(c.isdigit() for c in pw):
        return "Mix letters and at least one number."
    low = pw.lower()
    for part in [name, email.split("@")[0], business]:
        part = (part or "").strip().lower()
        if len(part) >= 4 and part in low:
            return "Don't use your name, email or business name in the password."
    return None


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(user_id: int) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    now = time.time()
    db.run(
        "INSERT INTO sessions(token_hash,user_id,csrf,created_at,expires_at) VALUES(?,?,?,?,?)",
        (_h(token), user_id, csrf, now, now + SESSION_DAYS * 86400),
    )
    db.run("UPDATE users SET last_login=? WHERE id=?", (now, user_id))
    return token, csrf


def session_user(token: str | None):
    if not token:
        return None, None
    s = db.one("SELECT * FROM sessions WHERE token_hash=?", (_h(token),))
    if not s or s["expires_at"] < time.time():
        return None, None
    u = db.one("SELECT * FROM users WHERE id=?", (s["user_id"],))
    if not u or u["blocked"]:
        return None, None
    return u, s["csrf"]


def end_session(token: str | None) -> None:
    if token:
        db.run("DELETE FROM sessions WHERE token_hash=?", (_h(token),))


def end_all_sessions(user_id: int) -> None:
    db.run("DELETE FROM sessions WHERE user_id=?", (user_id,))


def csrf_ok(expected: str | None, got: str | None) -> bool:
    return bool(expected and got and hmac.compare_digest(expected, got))


# ---- rate limits (in memory, per key) ----
_buckets: dict[str, deque] = defaultdict(deque)
_rl_lock = threading.Lock()


def rate_ok(key: str, limit: int, window: int) -> bool:
    now = time.time()
    with _rl_lock:
        b = _buckets[key]
        while b and b[0] < now - window:
            b.popleft()
        if len(b) >= limit:
            return False
        b.append(now)
        return True


def reset_rate_limits() -> None:
    with _rl_lock:
        _buckets.clear()


# ---- lockout: 5 wrong passwords -> 15 minutes ----
LOCK_FAILS = 5
LOCK_SECONDS = 15 * 60


def locked(email: str) -> bool:
    since = time.time() - LOCK_SECONDS
    r = db.one(
        "SELECT COUNT(*) n FROM security_log WHERE kind='login_failed' AND email=? AND ts>?", (email, since)
    )
    return r["n"] >= LOCK_FAILS


def temp_password() -> str:
    return "Kk-" + secrets.token_urlsafe(9) + "7"
