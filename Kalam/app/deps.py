"""Request helpers: who is signed in, CSRF protection and page rendering."""
from __future__ import annotations

import hmac
import re
from datetime import timedelta
from typing import Any

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select

from .config import config
from .db import Notification, User, UserSession, all_settings, get_db, utcnow
from .security import client_ip, new_token, sha256

SESSION_COOKIE = "kalam_sid"
CSRF_COOKIE = "kalam_csrf"
SESSION_IDLE_DAYS = 14

templates = Jinja2Templates(directory=str(config.BASE_DIR / "app" / "templates"))


def _safe_url(url: str) -> str:
    """Only http(s) links reach an href; anything else (javascript:, data:) becomes '#'."""
    u = (url or "").strip()
    return u if re.match(r"^https?://[^\s\"'<>]+$", u) else "#"


templates.env.filters["safe_url"] = _safe_url


class Redirect(Exception):
    def __init__(self, url: str):
        self.url = url


# ---------------------------------------------------------------- sessions

def start_session(db, request: Request, response, user: User, twofa_ok: bool = False) -> None:
    token = new_token()
    db.add(UserSession(id=sha256(token), user_id=user.id, ip=client_ip(request),
                       user_agent=(request.headers.get("user-agent") or "")[:255], twofa_ok=twofa_ok))
    user.last_login_at = utcnow()
    db.commit()
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=config.COOKIE_SECURE, samesite="lax",
                        max_age=SESSION_IDLE_DAYS * 86400, path="/")


def end_session(db, request: Request, response) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        sess = db.get(UserSession, sha256(token))
        if sess:
            sess.revoked = True
            db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")


def load_session(request: Request, db) -> tuple[User | None, UserSession | None]:
    if hasattr(request.state, "_auth"):
        return request.state._auth
    result: tuple[User | None, UserSession | None] = (None, None)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        sess = db.get(UserSession, sha256(token))
        now = utcnow()
        if sess and not sess.revoked and now - sess.last_seen < timedelta(days=SESSION_IDLE_DAYS):
            user = db.get(User, sess.user_id)
            if user:
                if now - sess.last_seen > timedelta(minutes=1):
                    sess.last_seen = now
                    db.commit()
                result = (user, sess)
    request.state._auth = result
    return result


def optional_user(request: Request, db=Depends(get_db)) -> User | None:
    return load_session(request, db)[0]


def require_user(request: Request, db=Depends(get_db)) -> User:
    user, sess = load_session(request, db)
    if user is None:
        raise Redirect(f"/login?next={request.url.path}")
    if user.status == "paused" and not user.is_admin:
        raise Redirect("/paused")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=404)
    return user


# ---------------------------------------------------------------- CSRF (double-submit cookie)

async def csrf_protect(request: Request) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    cookie = request.cookies.get(CSRF_COOKIE, "")
    sent = request.headers.get("x-csrf-token", "")
    if not sent:
        ctype = request.headers.get("content-type", "")
        if "form" in ctype:
            form = await request.form()
            sent = str(form.get("csrf", ""))
    if not cookie or not sent or not hmac.compare_digest(cookie, sent):
        raise HTTPException(status_code=403, detail="Your form expired. Refresh the page and try again.")


# ---------------------------------------------------------------- rendering

def render(request: Request, name: str, ctx: dict[str, Any] | None = None, status_code: int = 200, db=None):
    ctx = dict(ctx or {})
    user = None
    unread = 0
    settings: dict[str, Any] = {}
    if db is not None:
        user = load_session(request, db)[0]
        settings = all_settings(db)
        if user:
            unread = db.scalar(select(func.count(Notification.id)).where(
                Notification.user_id == user.id, Notification.read.is_(False))) or 0
    ctx.setdefault("user", user)
    ctx.update(request=request, csrf=getattr(request.state, "csrf", ""), unread=unread, settings=settings,
               google_enabled=config.google_enabled(), config=config, path=request.url.path)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


def redirect(url: str, status_code: int = 303) -> RedirectResponse:
    return RedirectResponse(url, status_code=status_code)


def safe_next(url: str | None) -> str:
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return "/app"
