"""Sign up, sign in, Google sign-in, recovery codes and admin two-factor."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy import func, select

from ..config import config
from ..db import LoginAttempt, Run, User, get_db, get_setting, utcnow
from ..deps import end_session, load_session, redirect, render, require_user, safe_next, start_session
from ..security import (
    client_ip, hash_password, limiter, new_recovery_code, normalise_recovery, password_problem,
    valid_email, verify_password,
)
from ..services.events import audit, notify_admins

router = APIRouter()

LOCK_FAILS = 5
LOCK_MINUTES = 15


def is_locked(db, email: str) -> bool:
    since = utcnow() - timedelta(minutes=LOCK_MINUTES)
    fails = db.scalar(select(func.count(LoginAttempt.id)).where(
        LoginAttempt.email == email, LoginAttempt.success.is_(False), LoginAttempt.at >= since)) or 0
    return fails >= LOCK_FAILS


def after_login_url(user: User, nxt: str | None) -> str:
    if user.is_admin and safe_next(nxt) == "/app":
        return "/admin"
    return safe_next(nxt)


def create_sample_for(db, user: User) -> None:
    from ..crew.runner import load_sample

    import json
    sample = load_sample()
    sample["title"] = "Sample report: " + sample["title"]
    db.add(Run(user_id=user.id, idea=sample["idea"], market_a="Coimbatore", market_b="",
               customer=sample["target_customer"], status="done", is_sample=True,
               report_json=json.dumps(sample), started_at=utcnow(), finished_at=utcnow()))


# ---------------------------------------------------------------- sign in

@router.get("/login")
def login_page(request: Request, next: str = "", db=Depends(get_db)):
    if load_session(request, db)[0]:
        return redirect("/app")
    return render(request, "auth/login.html", {"next": next}, db=db)


@router.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form(""), next: str = Form(""),
          db=Depends(get_db)):
    ip = client_ip(request)
    email = email.strip().lower()[:255]
    ctx = {"next": next, "email": email}
    if not limiter.allow(f"login:{ip}", 10, 300):
        return render(request, "auth/login.html", {**ctx, "error": "Too many attempts. Wait five minutes."},
                      status_code=429, db=db)
    if is_locked(db, email):
        return render(request, "auth/login.html",
                      {**ctx, "error": f"This account is locked for {LOCK_MINUTES} minutes after repeated wrong passwords."},
                      status_code=423, db=db)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(password, user.password_hash if user else None)
    db.add(LoginAttempt(email=email, ip=ip, success=ok))
    db.commit()
    if not ok:
        if is_locked(db, email):
            audit("account_locked", f"{email} locked after {LOCK_FAILS} failed attempts", ip=ip, actor=email)
            if user and user.is_admin:
                notify_admins("Admin account locked", f"Repeated failed sign-ins from {ip}.", "/admin/shield")
        return render(request, "auth/login.html", {**ctx, "error": "Email or password is wrong."},
                      status_code=401, db=db)
    resp = redirect(after_login_url(user, next))
    start_session(db, request, resp, user)
    audit("login", "password", user_id=user.id, actor=email, ip=ip)
    return resp


@router.post("/logout")
def logout(request: Request, db=Depends(get_db)):
    resp = redirect("/")
    end_session(db, request, resp)
    return resp


# ---------------------------------------------------------------- sign up

@router.get("/signup")
def signup_page(request: Request, db=Depends(get_db)):
    if load_session(request, db)[0]:
        return redirect("/app")
    return render(request, "auth/signup.html", {}, db=db)


@router.post("/signup")
def signup(request: Request, name: str = Form(""), email: str = Form(""), password: str = Form(""),
           website: str = Form(""), agree: str = Form(""), db=Depends(get_db)):
    ip = client_ip(request)
    name, email = name.strip()[:120], email.strip().lower()[:255]
    ctx = {"name": name, "email": email}
    if website:  # hidden trap field: real people never fill it in
        audit("bot_signup_blocked", f"honeypot from {ip}", ip=ip)
        return render(request, "auth/signup.html", {**ctx, "error": "Sign-up failed. Try again."}, status_code=400, db=db)
    if not get_setting(db, "signup_open"):
        return render(request, "auth/signup.html", {**ctx, "error": "New sign-ups are paused right now."},
                      status_code=403, db=db)
    if not limiter.allow(f"signup:{ip}", 5, 3600):
        return render(request, "auth/signup.html", {**ctx, "error": "Too many sign-ups from this network. Try later."},
                      status_code=429, db=db)
    if not name or not valid_email(email):
        return render(request, "auth/signup.html", {**ctx, "error": "Enter your name and a valid email."},
                      status_code=400, db=db)
    if not agree:
        return render(request, "auth/signup.html", {**ctx, "error": "Please accept the terms to continue."},
                      status_code=400, db=db)
    problem = password_problem(password, email, name)
    if problem:
        return render(request, "auth/signup.html", {**ctx, "error": problem}, status_code=400, db=db)
    if db.scalar(select(User).where(User.email == email)):
        return render(request, "auth/signup.html",
                      {**ctx, "error": "That email already has an account. Sign in instead."}, status_code=400, db=db)
    code = new_recovery_code()
    user = User(email=email, name=name, password_hash=hash_password(password),
                recovery_hash=hash_password(normalise_recovery(code)))
    db.add(user)
    db.flush()
    create_sample_for(db, user)
    db.commit()
    audit("signup", "password", user_id=user.id, actor=email, ip=ip)
    notify_admins("New sign-up", f"{name} ({email})", f"/admin/founders/{user.id}")
    resp = render(request, "auth/recovery_code.html", {"code": code, "user": user, "fresh": True}, db=db)
    start_session(db, request, resp, user)
    return resp


# ---------------------------------------------------------------- forgot password (recovery code)

@router.get("/forgot")
def forgot_page(request: Request, db=Depends(get_db)):
    return render(request, "auth/forgot.html", {}, db=db)


@router.post("/forgot")
def forgot(request: Request, email: str = Form(""), code: str = Form(""), password: str = Form(""),
           db=Depends(get_db)):
    ip = client_ip(request)
    email = email.strip().lower()
    ctx = {"email": email}
    if not limiter.allow(f"forgot:{ip}", 6, 900):
        return render(request, "auth/forgot.html", {**ctx, "error": "Too many attempts. Wait 15 minutes."},
                      status_code=429, db=db)
    user = db.scalar(select(User).where(User.email == email))
    ok = bool(user) and verify_password(normalise_recovery(code), user.recovery_hash)
    if not ok:
        db.add(LoginAttempt(email=email, ip=ip, success=False))
        db.commit()
        return render(request, "auth/forgot.html", {**ctx, "error": "That email and recovery code don't match."},
                      status_code=400, db=db)
    problem = password_problem(password, email, user.name)
    if problem:
        return render(request, "auth/forgot.html", {**ctx, "error": problem}, status_code=400, db=db)
    new_code = new_recovery_code()
    user.password_hash = hash_password(password)
    user.recovery_hash = hash_password(normalise_recovery(new_code))
    from ..db import UserSession
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id)):
        s.revoked = True
    db.commit()
    audit("password_reset", "recovery code", user_id=user.id, actor=email, ip=ip)
    return render(request, "auth/recovery_code.html", {"code": new_code, "user": user, "reset": True}, db=db)


# ---------------------------------------------------------------- recovery code regenerate (signed-in)

@router.post("/app/profile/recovery")
def new_recovery(request: Request, password: str = Form(""), user: User = Depends(require_user), db=Depends(get_db)):
    user = db.get(User, user.id)
    if user.password_hash and not verify_password(password, user.password_hash):
        return redirect("/app/profile?msg=wrong_password")
    code = new_recovery_code()
    user.recovery_hash = hash_password(normalise_recovery(code))
    db.commit()
    audit("recovery_regenerated", "", user_id=user.id, actor=user.email, ip=client_ip(request))
    return render(request, "auth/recovery_code.html", {"code": code, "user": user}, db=db)


# ---------------------------------------------------------------- Google sign-in

_oauth = None


def _google():
    global _oauth
    if _oauth is None:
        from authlib.integrations.starlette_client import OAuth
        _oauth = OAuth()
        _oauth.register(name="google", client_id=config.GOOGLE_CLIENT_ID, client_secret=config.GOOGLE_CLIENT_SECRET,
                        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                        client_kwargs={"scope": "openid email profile"})
    return _oauth.google


@router.get("/auth/google")
async def google_start(request: Request):
    if not config.google_enabled():
        return redirect("/login")
    return await _google().authorize_redirect(request, f"{config.BASE_URL}/auth/google/callback")


@router.get("/auth/google/callback")
async def google_callback(request: Request, db=Depends(get_db)):
    if not config.google_enabled():
        return redirect("/login")
    try:
        token = await _google().authorize_access_token(request)
    except Exception:
        return redirect("/login?error=google")
    info = token.get("userinfo") or {}
    email = (info.get("email") or "").lower()
    if not email or not info.get("email_verified"):
        return redirect("/login?error=google")
    user = db.scalar(select(User).where((User.google_sub == info["sub"]) | (User.email == email)))
    if user is None:
        if not get_setting(db, "signup_open"):
            return redirect("/login?error=closed")
        code = new_recovery_code()
        user = User(email=email, name=info.get("name", "")[:120], google_sub=info["sub"],
                    recovery_hash=hash_password(normalise_recovery(code)))
        db.add(user)
        db.flush()
        create_sample_for(db, user)
        db.commit()
        notify_admins("New sign-up (Google)", f"{user.name} ({email})", f"/admin/founders/{user.id}")
        resp = redirect("/app/new?welcome=1")
    else:
        if not user.google_sub:
            user.google_sub = info["sub"]
            db.commit()
        resp = redirect(after_login_url(user, "/app"))
    start_session(db, request, resp, user)
    audit("login", "google", user_id=user.id, actor=email, ip=client_ip(request))
    return resp
