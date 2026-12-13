"""Sign in, sign out, forgot/reset password, access requests (reviewed by People & HR), my account."""
import time

import pyotp
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import AccessRequest, Tenant, User, now
from ..security import (DUMMY_HASH, ROLE_LABELS, allowed_domains, email_allowed, audit, client_ip, current_user, hash_password, lock_check,
                        make_reset_token, password_problem, rate_limited, read_reset_token,
                        register_failed_login, verify_password)
from ..services.mailer import render_email, send_email
from ..web import back, read_form, render

router = APIRouter()
GENERIC_FAIL = "That email and password don't match. Please try again."


def _start_session(request: Request, user: User):
    request.session.clear()
    request.session.update(uid=user.id, sv=user.session_version, t=time.time())


def send_set_password_mail(user: User, kind: str = "welcome", tenant: Tenant | None = None):
    link = f"{settings.BASE_URL}/reset/{make_reset_token(user)}"
    first = user.name.split()[0]
    if kind == "welcome":
        body = render_email("welcome", first, [f"Your access to SK Mini Mart CRM for {tenant.name if tenant else 'your company'} is ready.",
                                                "Please set your own password to sign in. The link works for 24 hours."],
                            details=[("Name", user.name), ("Email", user.email), ("Role", ROLE_LABELS.get(user.role, user.role)),
                                     ("Company", tenant.name if tenant else "")],
                            button=("Set my password", link))
        return send_email(user.email, "Your SK Mini Mart CRM access is ready", body)
    body = render_email("reset", first, ["Someone (hopefully you) asked to reset your password.",
                                         "If it wasn't you, ignore this mail; your password stays the same. The link works for 1 hour."],
                        button=("Choose a new password", link))
    return send_email(user.email, "Reset your SK Mini Mart CRM password", body)


@router.get("/login")
def login_page(request: Request, next: str = "/"):
    if request.session.get("uid"):
        return back("/")
    return render(request, "auth/login.html", next=next if next.startswith("/") and not next.startswith("//") else "/")


@router.post("/login")
async def login(request: Request, db: Session = Depends(get_db)):
    f = await read_form(request)
    email, password, code = f.get("email", "").lower(), f.get("password", ""), f.get("code", "")
    nxt = f.get("next", "/")
    nxt = nxt if nxt.startswith("/") and not nxt.startswith("//") else "/"
    if rate_limited(f"login:{client_ip(request)}", 20, 600):
        return render(request, "auth/login.html", status_code=429, error="Too many tries from this network. Wait 10 minutes.", next=nxt)
    user = db.scalars(select(User).where(User.email == email)).first()
    if not user or not user.active:
        verify_password(password, DUMMY_HASH)  # same time cost either way
        audit(db, request, None, "login_failed", email)
        db.commit()
        return render(request, "auth/login.html", status_code=401, error=GENERIC_FAIL, email=email, next=nxt)
    locked = lock_check(user)
    if locked:
        return render(request, "auth/login.html", status_code=423, error=locked, email=email, next=nxt)
    if not verify_password(password, user.password_hash):
        from ..demo import is_shared_login
        if not is_shared_login(db, user):  # one tester's typos must not lock the shared demo login for everyone
            register_failed_login(user)
        audit(db, request, user, "login_failed")
        db.commit()
        return render(request, "auth/login.html", status_code=401, error=GENERIC_FAIL, email=email, next=nxt)
    if user.totp_secret:
        if not code:
            return render(request, "auth/login.html", need_code=True, email=email, next=nxt)
        if not pyotp.TOTP(user.totp_secret).verify(code, valid_window=1):
            register_failed_login(user)
            db.commit()
            return render(request, "auth/login.html", status_code=401, need_code=True, email=email, error="That code didn't work.", next=nxt)
    tenant = db.get(Tenant, user.tenant_id)
    if not email_allowed(tenant, user.email):
        # Only the company's own email domain (e.g. @skminimart.com) may sign in
        audit(db, request, user, "login_blocked_domain", user.email)
        db.commit()
        return render(request, "auth/login.html", status_code=401, error=GENERIC_FAIL, email=email, next=nxt)
    if tenant.status != "active" and not user.is_platform_owner:
        return render(request, "auth/login.html", status_code=403, error="Your company's access is paused. Please contact SK Mini Mart.", next=nxt)
    user.failed_logins, user.locked_until, user.last_login = 0, None, now()
    audit(db, request, user, "login")
    db.commit()
    _start_session(request, user)
    return back(nxt)


@router.post("/logout")
async def logout(request: Request):
    await read_form(request)
    request.session.clear()
    return back("/login")


@router.get("/forgot")
def forgot_page(request: Request):
    return render(request, "auth/forgot.html")


@router.post("/forgot")
async def forgot(request: Request, db: Session = Depends(get_db)):
    f = await read_form(request)
    if not rate_limited(f"forgot:{client_ip(request)}", 5, 900):
        user = db.scalars(select(User).where(User.email == f.get("email", "").lower(), User.active.is_(True))).first()
        from ..demo import is_shared_login
        if user and not is_shared_login(db, user):
            send_set_password_mail(user, "reset")
            audit(db, request, user, "password_reset_requested")
            db.commit()
    # Same answer whether or not the email exists (no account fishing)
    return render(request, "auth/forgot.html", sent=True)


@router.get("/reset/{token}")
def reset_page(request: Request, token: str, db: Session = Depends(get_db)):
    user = read_reset_token(db, token)
    return render(request, "auth/reset.html", token=token, valid=bool(user), who=user.name if user else "")


@router.post("/reset/{token}")
async def reset(request: Request, token: str, db: Session = Depends(get_db)):
    f = await read_form(request)
    user = read_reset_token(db, token)
    from ..demo import is_shared_login
    if not user or is_shared_login(db, user):
        return render(request, "auth/reset.html", token=token, valid=False)
    pw, pw2 = f.get("password", ""), f.get("password2", "")
    problem = password_problem(pw) or (None if pw == pw2 else "The two passwords don't match.")
    if problem:
        return render(request, "auth/reset.html", token=token, valid=True, who=user.name, error=problem)
    user.password_hash = hash_password(pw)
    user.session_version += 1
    user.failed_logins, user.locked_until = 0, None
    audit(db, request, user, "password_changed", "via email link")
    db.commit()
    send_email(user.email, "Your password was changed",
               render_email("changed", user.name.split()[0], ["Your SK Mini Mart CRM password has been updated. Please sign in with your new password.",
                                                              "If you didn't do this, reply to this mail straight away."],
                            button=("Sign in", f"{settings.BASE_URL}/login")))
    return back("/login", request, "Password saved. Please sign in.")


@router.get("/request-access")
def request_page(request: Request):
    return render(request, "auth/request.html")


@router.post("/request-access")
async def request_access(request: Request, db: Session = Depends(get_db)):
    f = await read_form(request)
    if rate_limited(f"req:{client_ip(request)}", 5, 3600):
        return render(request, "auth/request.html", error="Too many requests from this network. Try again later.")
    if not f.get("name") or "@" not in f.get("email", ""):
        return render(request, "auth/request.html", error="Please give your name and a valid work email.", form=f)
    tenant = db.scalars(select(Tenant).where(Tenant.slug == f.get("company_code", "").lower().strip())).first()
    if tenant and not email_allowed(tenant, f["email"]):
        doms = " or ".join("@" + d for d in allowed_domains(tenant))
        return render(request, "auth/request.html", error=f"Please use your company email ({doms}).", form=f)
    role = f.get("role") if f.get("role") in ("dept_head", "manager", "senior", "member", "viewer") else "member"
    db.add(AccessRequest(tenant_id=tenant.id if tenant else None, company_code=f.get("company_code", "")[:80], name=f["name"][:120],
                         email=f["email"].lower()[:160], phone=f.get("phone", "")[:30], role_wanted=role,
                         department_wanted=f.get("department", "")[:80], note=f.get("note", "")[:500]))
    db.commit()
    if tenant:
        from ..security import department_head
        _, hr_head = department_head(db, tenant.id, "hr")
        reviewers = [hr_head] if hr_head and hr_head.active else list(db.scalars(select(User).where(User.tenant_id == tenant.id, User.role == "owner")))
        for o in reviewers:
            send_email(o.email, f"Access request: {f['name']}",
                       render_email("invite", o.name.split()[0], [f"{f['name']} ({f['email']}) asked for {ROLE_LABELS[role]} access."],
                                    button=("Approve or decline", f"{settings.BASE_URL}/setup/requests")))
    else:
        send_email(settings.MAIL_DEMO, f"New company interested: {f.get('company_code') or f['name']}",
                   render_email("invite", "team", [f"{f['name']} ({f['email']}) asked for access, company: {f.get('company_code') or 'not given'}.",
                                                   f"Note: {f.get('note', '')}"]))
    return render(request, "auth/request.html", sent=True)


@router.get("/me")
def me_page(request: Request, user: User = Depends(current_user)):
    return render(request, "auth/me.html", totp_uri=request.session.get("totp_pending_uri"))


@router.post("/me")
async def me_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    user = db.get(User, user.id)
    action = f.get("action")
    from ..demo import LOCKED_MSG, is_shared_login
    if action != "profile" and is_shared_login(db, user):
        return back("/me", request, LOCKED_MSG, "error")
    if action == "profile":
        user.language = "ta" if f.get("language") == "ta" else "en"
        user.phone = f.get("phone", "")[:30]
        db.commit()
        return back("/me", request, "Saved.")
    if action == "password":
        if not verify_password(f.get("current", ""), user.password_hash):
            return back("/me", request, "Your current password is wrong.", "error")
        problem = password_problem(f.get("new", ""))
        if problem:
            return back("/me", request, problem, "error")
        user.password_hash = hash_password(f["new"])
        user.session_version += 1
        audit(db, request, user, "password_changed")
        db.commit()
        send_email(user.email, "Your password was changed",
                   render_email("changed", user.name.split()[0], ["Your password has been updated. Please sign in again."],
                                button=("Sign in", f"{settings.BASE_URL}/login")))
        request.session.clear()
        return back("/login", request, "Password changed. Please sign in again.")
    if action == "totp_start" and user.role in ("owner", "admin"):
        secret = pyotp.random_base32()
        request.session["totp_pending"] = secret
        request.session["totp_pending_uri"] = pyotp.TOTP(secret).provisioning_uri(user.email, issuer_name="SK Mini Mart CRM")
        return back("/me")
    if action == "totp_confirm" and request.session.get("totp_pending"):
        secret = request.session["totp_pending"]
        if pyotp.TOTP(secret).verify(f.get("code", ""), valid_window=1):
            user.totp_secret = secret
            request.session.pop("totp_pending", None); request.session.pop("totp_pending_uri", None)
            audit(db, request, user, "totp_enabled")
            db.commit()
            return back("/me", request, "Authenticator code turned on.")
        return back("/me", request, "That code didn't match. Try the newest code.", "error")
    if action == "totp_off":
        user.totp_secret = ""
        audit(db, request, user, "totp_disabled")
        db.commit()
        return back("/me", request, "Authenticator code turned off.")
    return back("/me")
