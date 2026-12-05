"""Passwords, session cookie, rate limits."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException, Request

from . import config, db

COOKIE = "kural_session"
SESSION_HOURS = 12
COMMON = {"password", "password1", "12345678", "123456789", "qwerty123", "iloveyou", "admin123", "welcome1",
          "letmein1", "11111111", "abc12345", "password123", "kural123", "coimbatore"}


def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()


_DUMMY = hash_pw("timing-equaliser-not-a-password")


def check_pw(pw: str, h: str | None) -> bool:
    if not h:
        bcrypt.checkpw(pw.encode(), _DUMMY.encode())  # same timing for unknown users
        return False
    return bcrypt.checkpw(pw.encode(), h.encode())


def weak_reason(pw: str, *personal: str) -> str | None:
    if len(pw) < 10:
        return "Use at least 10 characters."
    if pw.lower() in COMMON or len(set(pw)) < 5:
        return "This password is too common. Pick something harder to guess."
    low = pw.lower()
    for p in personal:
        for part in (p or "").lower().replace("@", " ").replace(".", " ").split():
            if len(part) >= 4 and part in low:
                return "Don't use your name, email or organisation name in the password."
    if not any(c.isdigit() for c in pw) or not any(c.isalpha() for c in pw):
        return "Mix letters and numbers."
    return None


def make_token(user) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    return jwt.encode({"sub": str(user["id"]), "v": user["token_version"], "exp": exp}, config.SECRET_KEY,
                      algorithm="HS256")


def set_cookie(resp, token: str) -> None:
    resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=config.APP_URL.startswith("https"),
                    max_age=SESSION_HOURS * 3600, path="/")


def current_user(request: Request):
    tok = request.cookies.get(COOKIE)
    if not tok:
        raise HTTPException(401, "Please sign in.")
    try:
        data = jwt.decode(tok, config.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Your session ended. Please sign in again.")
    with db.tx() as con:
        u = con.execute("SELECT * FROM users WHERE id=?", (int(data["sub"]),)).fetchone()
    if not u or u["token_version"] != data.get("v") or not u["active"]:
        raise HTTPException(401, "Your session ended. Please sign in again.")
    return u


def require_admin(request: Request):
    u = current_user(request)
    if u["role"] != "admin":
        raise HTTPException(403, "Admin only.")
    return u


_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request, bucket: str, limit: int, per_seconds: int) -> None:
    ip = request.client.host if request.client else "?"
    key = f"{bucket}:{ip}"
    q = _hits[key]
    t = time.monotonic()
    while q and t - q[0] > per_seconds:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many attempts. Please wait a minute and try again.")
    q.append(t)


def reset_limits() -> None:
    _hits.clear()
