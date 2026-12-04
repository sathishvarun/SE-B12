"""Admin side: Dashboard, Users, All reports, Settings."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import desc, func, select

from ..config import config
from ..db import (
    AuditLog, ContactMessage, LoginAttempt, Run, User, UserSession, all_settings, get_db, get_setting, set_setting,
    utcnow,
)
from ..deps import redirect, render, require_admin
from ..security import client_ip, hash_password, new_token
from ..services import maintenance
from ..services.events import audit
from .workspace import IST, today_start_utc

router = APIRouter(prefix="/admin")


def _count(db, stmt) -> int:
    return db.scalar(stmt) or 0


# ---------------------------------------------------------------- dashboard

@router.get("")
def dashboard(request: Request, admin: User = Depends(require_admin), db=Depends(get_db)):
    start = today_start_utc()
    week = start - timedelta(days=6)
    stats = [
        ("Users", _count(db, select(func.count(User.id))), f"+{_count(db, select(func.count(User.id)).where(User.created_at >= start))} today"),
        ("Reports today", _count(db, select(func.count(Run.id)).where(Run.created_at >= start, Run.is_sample.is_(False))),
         f"{_count(db, select(func.count(Run.id)).where(Run.created_at >= week, Run.is_sample.is_(False)))} this week"),
        ("Running now", _count(db, select(func.count(Run.id)).where(Run.status.in_(['queued', 'running']))), "agents at work"),
        ("Failed today", _count(db, select(func.count(Run.id)).where(Run.created_at >= start, Run.status == 'failed')), "need a look"),
        ("API cost today", "$%.2f" % cost_summary(db)[0]["total"],
         f"{_count(db, select(func.coalesce(func.sum(Run.searches), 0)).where(Run.created_at >= start))} searches · Claude + SerpApi"),
    ]
    running = db.execute(select(Run, User.email).join(User, User.id == Run.user_id)
                         .where(Run.status.in_(["queued", "running"])).order_by(Run.created_at)).all()
    recent = db.execute(select(Run, User.email).join(User, User.id == Run.user_id).where(Run.is_sample.is_(False))
                        .order_by(desc(Run.created_at)).limit(8)).all()
    messages = list(db.scalars(select(ContactMessage).order_by(desc(ContactMessage.at)).limit(5)))
    return render(request, "admin/dashboard.html", {"stats": stats, "running": running, "recent": recent,
                                                    "messages": messages, "keys_ready": config.keys_ready()}, db=db)


@router.post("/messages/{mid}/read")
def message_read(mid: int, admin: User = Depends(require_admin), db=Depends(get_db)):
    m = db.get(ContactMessage, mid)
    if m:
        m.read = True
        db.commit()
    return redirect("/admin#messages")


# ---------------------------------------------------------------- users

@router.get("/users")
def users(request: Request, q: str = "", admin: User = Depends(require_admin), db=Depends(get_db)):
    stmt = select(User).order_by(desc(User.created_at))
    if q:
        stmt = stmt.where(User.email.contains(q.lower()) | User.name.contains(q))
    rows = list(db.scalars(stmt.limit(500)))
    counts = dict(db.execute(select(Run.user_id, func.count(Run.id)).where(Run.is_sample.is_(False))
                             .group_by(Run.user_id)).all())
    return render(request, "admin/users.html", {"rows": rows, "counts": counts, "q": q}, db=db)


@router.get("/users/{uid}")
def user_detail(uid: int, request: Request, admin: User = Depends(require_admin), db=Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(status_code=404)
    runs = list(db.scalars(select(Run).where(Run.user_id == uid).order_by(desc(Run.created_at)).limit(50)))
    since = utcnow() - timedelta(minutes=15)
    fails = _count(db, select(func.count(LoginAttempt.id)).where(LoginAttempt.email == u.email,
                                                                LoginAttempt.success.is_(False), LoginAttempt.at >= since))
    return render(request, "admin/user.html", {"u": u, "runs": runs, "locked": fails >= 5,
                                               "msg": request.query_params.get("msg")}, db=db)


@router.post("/users/{uid}/action")
def user_action(uid: int, request: Request, action: str = Form(""), daily_limit: str = Form(""),
                admin: User = Depends(require_admin), db=Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(status_code=404)
    if u.id == admin.id and action == "block":
        return redirect(f"/admin/users/{uid}?msg=self")
    temp = ""
    if action == "block":
        u.status = "paused"
        for s in db.scalars(select(UserSession).where(UserSession.user_id == uid)):
            s.revoked = True
    elif action == "unblock":
        u.status = "active"
    elif action == "reset_password":
        temp = new_token(9)
        u.password_hash = hash_password(temp)
        for s in db.scalars(select(UserSession).where(UserSession.user_id == uid)):
            s.revoked = True
    elif action == "unlock":
        for a in db.scalars(select(LoginAttempt).where(LoginAttempt.email == u.email, LoginAttempt.success.is_(False))):
            db.delete(a)
    elif action == "set_limit":
        u.daily_limit = int(daily_limit) if daily_limit.strip().isdigit() else None
    else:
        raise HTTPException(status_code=400)
    db.commit()
    audit(f"admin_{action}", f"user {u.email}", user_id=u.id, actor=admin.email, ip=client_ip(request))
    if temp:
        return render(request, "admin/temp_password.html", {"u": u, "temp": temp}, db=db)
    return redirect(f"/admin/users/{uid}?msg={action}")


# ---------------------------------------------------------------- all reports

@router.get("/reports")
def all_reports(request: Request, status: str = "", admin: User = Depends(require_admin), db=Depends(get_db)):
    stmt = select(Run, User.email).join(User, User.id == Run.user_id).where(Run.is_sample.is_(False))
    if status:
        stmt = stmt.where(Run.status == status)
    rows = db.execute(stmt.order_by(desc(Run.created_at)).limit(300)).all()
    return render(request, "admin/reports.html", {"rows": rows, "status": status, "costs": cost_summary(db)}, db=db)


def cost_summary(db) -> list[dict]:
    """Claude + SerpApi spend for today, the last 7 days and this month (IST)."""
    per_search = float(get_setting(db, "serpapi_cost_per_search") or 0)
    start = today_start_utc()
    month = (datetime.now(IST).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
             .astimezone(ZoneInfo("UTC")).replace(tzinfo=None))
    out = []
    for label, since in (("Today", start), ("Last 7 days", start - timedelta(days=6)), ("This month", month)):
        q = select(func.count(Run.id), func.coalesce(func.sum(Run.cost_usd), 0), func.coalesce(func.sum(Run.searches), 0)
                   ).where(Run.created_at >= since, Run.is_sample.is_(False), Run.simulated.is_(False))
        n, claude, searches = db.execute(q).one()
        serp = searches * per_search
        out.append({"label": label, "reports": n, "claude": claude, "searches": searches, "serp": serp,
                    "total": claude + serp, "avg": (claude + serp) / n if n else 0})
    return out


# ---------------------------------------------------------------- settings

def serpapi_account() -> dict:
    if not config.SERPAPI_API_KEY:
        return {"ok": False, "detail": "Not added in .env"}
    try:
        r = httpx.get("https://serpapi.com/account.json", params={"api_key": config.SERPAPI_API_KEY}, timeout=8)
        if r.status_code != 200:
            return {"ok": False, "detail": f"SerpApi rejected the key ({r.status_code})"}
        d = r.json()
        return {"ok": True, "detail": f"{d.get('total_searches_left', d.get('plan_searches_left', '?'))} searches left"}
    except httpx.HTTPError as exc:
        return {"ok": False, "detail": f"Couldn't reach SerpApi ({type(exc).__name__})"}


def claude_status() -> dict:
    if not config.ANTHROPIC_API_KEY:
        return {"ok": False, "detail": "Not added in .env"}
    try:
        r = httpx.get("https://api.anthropic.com/v1/models", timeout=8,
                      headers={"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"})
        return {"ok": r.status_code == 200,
                "detail": "Working" if r.status_code == 200 else f"Claude rejected the key ({r.status_code})"}
    except httpx.HTTPError as exc:
        return {"ok": False, "detail": f"Couldn't reach Claude ({type(exc).__name__})"}


@router.get("/settings")
def settings_page(request: Request, check: int = 0, admin: User = Depends(require_admin), db=Depends(get_db)):
    return render(request, "admin/settings.html", {
        "s": all_settings(db), "msg": request.query_params.get("msg"),
        "claude": claude_status() if check else None, "serp": serpapi_account() if check else None,
        "anthropic_set": bool(config.ANTHROPIC_API_KEY), "serp_set": bool(config.SERPAPI_API_KEY),
        "backups": maintenance.list_backups()[:7], "simulate": config.SIMULATE_RUNS,
        "logs": list(db.scalars(select(AuditLog).order_by(desc(AuditLog.at)).limit(25))),
    }, db=db)


@router.post("/settings")
def settings_save(request: Request, daily_limit: int = Form(3), model: str = Form(""), worker_model: str = Form(""),
                  max_searches_per_run: int = Form(40), kill_switch: str = Form(""), signup_open: str = Form(""),
                  maintenance_message: str = Form(""), serpapi_cost_per_search: float = Form(0.015),
                  admin: User = Depends(require_admin), db=Depends(get_db)):
    model, worker_model = model.strip(), (worker_model.strip() or model.strip())
    if not all(re.fullmatch(r"claude-[a-z0-9.-]{3,60}", m) for m in (model, worker_model)):
        return redirect("/admin/settings?msg=bad_model")
    values = {"daily_limit": max(0, min(daily_limit, 100)), "model": model, "worker_model": worker_model,
              "max_searches_per_run": max(5, min(max_searches_per_run, 200)),
              "kill_switch": bool(kill_switch), "signup_open": bool(signup_open),
              "maintenance_message": maintenance_message.strip()[:300],
              "serpapi_cost_per_search": max(0.0, min(serpapi_cost_per_search, 1.0))}
    for k, v in values.items():
        set_setting(db, k, v)
    db.commit()
    audit("admin_settings", json.dumps(values), actor=admin.email, ip=client_ip(request))
    return redirect("/admin/settings?msg=saved")


@router.post("/settings/backup")
def backup(request: Request, admin: User = Depends(require_admin)):
    path = maintenance.backup_now()
    audit("admin_backup", str(path.name if path else "not sqlite"), actor=admin.email, ip=client_ip(request))
    return redirect("/admin/settings?msg=backup")
