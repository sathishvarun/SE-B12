"""User side: New research, the live agent tracker, My reports, a report, Profile."""
from __future__ import annotations

import asyncio
import json
import secrets
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import desc, func, select

from ..config import config
from ..crew import runner
from ..crew.builder import AGENT_ORDER, AGENT_SPECS
from ..db import Run, RunEvent, RunMeta, SessionLocal, User, UserSession, get_db, get_setting, run_meta
from ..deps import load_session, redirect, render, require_user
from ..security import client_ip, hash_password, limiter, password_problem, sha256, verify_password
from ..services.events import audit
from ..services.pdf import report_pdf
from ..services.report_view import enrich, to_markdown

router = APIRouter()
IST = ZoneInfo("Asia/Kolkata")
FINISHED = {"done", "failed", "cancelled"}
CITIES = ["Chennai", "Coimbatore", "Madurai", "Tiruchirappalli", "Salem", "Tiruppur", "Erode", "Vellore",
          "Tirunelveli", "Thoothukudi", "Thanjavur", "Dindigul", "Karur", "Namakkal", "Hosur", "Kanchipuram",
          "Nagercoil", "Kumbakonam", "Pollachi", "Ooty", "Puducherry"]


def today_start_utc() -> datetime:
    now = datetime.now(IST)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def runs_today(db, user: User) -> int:
    return db.scalar(select(func.count(Run.id)).where(Run.user_id == user.id, Run.is_sample.is_(False),
                                                      Run.created_at >= today_start_utc())) or 0


def limit_for(db, user: User) -> int:
    if user.daily_limit is not None:
        return user.daily_limit
    return int(get_setting(db, "daily_limit") or 3)


def owned_run(db, user: User, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None or (run.user_id != user.id and not user.is_admin):
        raise HTTPException(status_code=404)
    return run


def finished_report(db, user: User, run_id: str) -> Run:
    run = owned_run(db, user, run_id)
    if run.status != "done" or not run.report_json:
        raise HTTPException(status_code=404)
    return run


def agent_cards() -> list[dict]:
    cards = [{"name": "Manager", "does": "Gives each task to the right agent and checks the work", "ini": "M"}]
    for name, spec in AGENT_SPECS.items():
        cards.append({"name": name, "does": spec["does"], "ini": "".join(w[0] for w in name.split())})
    return cards


# ---------------------------------------------------------------- new research

@router.get("/app")
def app_home():
    return redirect("/app/new")


def _new_ctx(db, user: User, form: dict) -> dict:
    return {"used": runs_today(db, user), "limit": limit_for(db, user), "form": form, "cities": CITIES,
            "agents": agent_cards()}


@router.get("/app/new")
def new_page(request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    return render(request, "app/new.html", {**_new_ctx(db, user, {}), "welcome": request.query_params.get("welcome")},
                  db=db)


def _clean(text: str, n: int) -> str:
    return " ".join((text or "").split())[:n]


def start_research(db, user: User, request: Request, form: dict, compare_with: str = "",
                   fresh: bool = False) -> tuple[Run | None, str, int]:
    """Checks and starts one research. Returns (run, error message, status code)."""
    if get_setting(db, "kill_switch"):
        return None, get_setting(db, "maintenance_message") or "New research is paused for a short while. Try again later.", 503
    if len(form["idea"]) < 8:
        return None, "Describe your business idea in a few words (at least 8 characters).", 400
    if len(form["city"]) < 2:
        return None, "Enter the city where you want to launch.", 400
    limit = limit_for(db, user)
    if runs_today(db, user) >= limit and not user.is_admin:
        return None, f"You've used all {limit} research runs for today. You can start more after midnight.", 429
    if not limiter.allow(f"run:{user.id}", 6, 600):
        return None, "Too many requests. Wait a few minutes.", 429
    simulate = config.SIMULATE_RUNS
    if not simulate and not config.keys_ready():
        return None, "Research can't start yet: the Claude and SerpApi keys still need to be added by the admin.", 503
    run = Run(user_id=user.id, idea=form["idea"], market_a=form["city"], customer=form["customer"],
              known_competitors=form["known"], simulated=simulate, model=get_setting(db, "model"))
    db.add(run)
    db.flush()
    if compare_with or fresh:
        meta = run_meta(db, run.id, create=True)
        meta.compare_with, meta.fresh = compare_with, fresh
    db.commit()
    audit("research_started", f"{run.id}: {run.idea} / {run.market_a}", user_id=user.id, actor=user.email,
          ip=client_ip(request))
    runner.submit(run.id)
    return run, "", 200


@router.post("/app/new")
def new_run(request: Request, idea: str = Form(""), city: str = Form(""), customer: str = Form(""),
            known: str = Form(""), user: User = Depends(require_user), db=Depends(get_db)):
    form = {"idea": _clean(idea, 300), "city": _clean(city, 80), "customer": _clean(customer, 200),
            "known": _clean(known, 400)}
    run, error, code = start_research(db, user, request, form)
    if run is None:
        return render(request, "app/new.html", {**_new_ctx(db, user, form), "error": error}, status_code=code, db=db)
    return redirect(f"/app/runs/{run.id}")


def _form_from(run: Run, city: str | None = None) -> dict:
    return {"idea": run.idea, "city": _clean(city, 80) if city is not None else run.market_a,
            "customer": run.customer, "known": run.known_competitors}


@router.post("/app/reports/{run_id}/rerun")
def rerun(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    old = finished_report(db, user, run_id)
    run, error, _ = start_research(db, user, request, _form_from(old), fresh=True)
    if run is None:
        return redirect(f"/app/reports/{old.id}?err={quote(error)}")
    return redirect(f"/app/runs/{run.id}")


@router.post("/app/reports/{run_id}/another-city")
def another_city(run_id: str, request: Request, city: str = Form(""), user: User = Depends(require_user),
                 db=Depends(get_db)):
    old = finished_report(db, user, run_id)
    if _clean(city, 80).lower() == old.market_a.lower():
        return redirect(f"/app/reports/{old.id}?err={quote('Pick a different city to compare with.')}")
    run, error, _ = start_research(db, user, request, _form_from(old, city), compare_with=old.id)
    if run is None:
        return redirect(f"/app/reports/{old.id}?err={quote(error)}")
    return redirect(f"/app/runs/{run.id}")


# ---------------------------------------------------------------- live tracker

@router.get("/app/runs/{run_id}")
def run_page(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = owned_run(db, user, run_id)
    if run.status == "done" and run.report_json and request.query_params.get("live") != "1":
        return redirect(f"/app/reports/{run.id}")
    meta = run_meta(db, run.id)
    return render(request, "app/run.html", {"run": run, "agents": agent_cards(),
                                            "compare_with": meta.compare_with if meta else ""}, db=db)


@router.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, request: Request, after: int = 0):
    with SessionLocal() as db:
        user = load_session(request, db)[0]
        if user is None:
            raise HTTPException(status_code=401)
        owned_run(db, user, run_id)

    async def stream():
        last = after
        idle = 0
        while True:
            if await request.is_disconnected():
                return
            with SessionLocal() as db:
                rows = list(db.scalars(select(RunEvent).where(RunEvent.run_id == run_id, RunEvent.id > last)
                                       .order_by(RunEvent.id).limit(100)))
                run = db.get(Run, run_id)
                status = run.status if run else "failed"
                stats = {"searches": run.searches, "error": run.error} if run else {}
            for e in rows:
                last = e.id
                payload = {"id": e.id, "kind": e.kind, "agent": e.agent, "target": e.target, "text": e.text,
                           "at": e.at.strftime("%H:%M:%S")}
                yield f"id: {e.id}\nevent: step\ndata: {json.dumps(payload)}\n\n"
            yield f"event: status\ndata: {json.dumps({'status': status, **stats})}\n\n"
            if status in FINISHED and not rows:
                return
            idle = 0 if rows else idle + 1
            if idle > 1800:
                return
            await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/app/runs/{run_id}/stop")
def stop_run(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = owned_run(db, user, run_id)
    if run.status not in FINISHED:
        run.cancel_requested = True
        db.commit()
        from ..services.events import add_event
        add_event(run.id, "info", "Stop requested. The agents will stop after the current step.", agent="Manager")
        audit("research_stopped", run.id, user_id=user.id, actor=user.email, ip=client_ip(request))
    back = request.query_params.get("back", "")
    return redirect(back if back.startswith("/admin") else f"/app/runs/{run.id}")


# ---------------------------------------------------------------- my reports and a report

@router.get("/app/reports")
def reports(request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    runs = list(db.scalars(select(Run).where(Run.user_id == user.id).order_by(desc(Run.created_at))))
    ready = [r for r in runs if r.status == "done" and r.report_json]
    return render(request, "app/reports.html", {"runs": runs, "ready": ready}, db=db)


@router.get("/app/reports/{run_id}")
def report_page(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = finished_report(db, user, run_id)
    return render(request, "app/report.html", {"run": run, "r": enrich(run.report), "public_sample": False,
                                               **report_extras(db, run, request)}, db=db)


def partner_of(db, run: Run) -> Run | None:
    """The finished report in another city that this one is compared with (either direction)."""
    meta = run_meta(db, run.id)
    other = db.get(Run, meta.compare_with) if meta and meta.compare_with else None
    if other is None:
        row = db.scalar(select(RunMeta).where(RunMeta.compare_with == run.id))
        other = db.get(Run, row.run_id) if row else None
    if other is None or other.user_id != run.user_id or other.status != "done" or not other.report_json:
        return None
    return other


def report_extras(db, run: Run, request: Request) -> dict:
    meta = run_meta(db, run.id)
    token = meta.share_token if meta else None
    return {"share_url": f"{config.BASE_URL.rstrip('/')}/r/{token}" if token else "",
            "partner": partner_of(db, run), "cities": CITIES, "err": request.query_params.get("err", "")[:200]}


@router.post("/app/reports/{run_id}/share")
def share_on(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = finished_report(db, user, run_id)
    meta = run_meta(db, run.id, create=True)
    if not meta.share_token:
        meta.share_token = secrets.token_urlsafe(24)
    db.commit()
    audit("report_shared", run.id, user_id=user.id, actor=user.email, ip=client_ip(request))
    return redirect(f"/app/reports/{run.id}#share")


@router.post("/app/reports/{run_id}/unshare")
def share_off(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = finished_report(db, user, run_id)
    meta = run_meta(db, run.id)
    if meta and meta.share_token:
        meta.share_token = None
        db.commit()
        audit("report_unshared", run.id, user_id=user.id, actor=user.email, ip=client_ip(request))
    return redirect(f"/app/reports/{run.id}#share")


@router.get("/r/{token}")
def shared_report(token: str, request: Request, db=Depends(get_db)):
    if not (20 <= len(token) <= 48) or not limiter.allow(f"share:{client_ip(request)}", 60, 60):
        raise HTTPException(status_code=404)
    meta = db.scalar(select(RunMeta).where(RunMeta.share_token == token))
    run = db.get(Run, meta.run_id) if meta else None
    if run is None or run.status != "done" or not run.report_json:
        raise HTTPException(status_code=404)
    resp = render(request, "app/report.html", {"run": run, "r": enrich(run.report), "public_sample": True,
                                               "shared": True}, db=db)
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@router.get("/app/compare/{a}/{b}")
def compare(a: str, b: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    left, right = finished_report(db, user, a), finished_report(db, user, b)
    return render(request, "app/compare.html", {"pair": [(left, enrich(left.report)), (right, enrich(right.report))]},
                  db=db)


@router.get("/app/compare")
def compare_pick(a: str = "", b: str = "", user: User = Depends(require_user)):
    if a and b and a != b:
        return redirect(f"/app/compare/{a}/{b}")
    return redirect("/app/reports?msg=pick_two")


@router.get("/app/reports/{run_id}/download.md")
def download_md(run_id: str, user: User = Depends(require_user), db=Depends(get_db)):
    run = finished_report(db, user, run_id)
    return Response(to_markdown(run.report, run), media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="kalam-report-{run.id}.md"'})


@router.get("/app/reports/{run_id}/report.pdf")
def download_pdf(run_id: str, user: User = Depends(require_user), db=Depends(get_db)):
    run = finished_report(db, user, run_id)
    return Response(report_pdf(run.report, f"Researched on {run.created_at:%d %b %Y}"), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="kalam-report-{run.id}.pdf"'})


@router.post("/app/reports/{run_id}/delete")
def delete_report(run_id: str, request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    run = owned_run(db, user, run_id)
    if run.status in ("queued", "running"):
        run.cancel_requested = True
        db.commit()
        return redirect(f"/app/runs/{run.id}")
    meta = run_meta(db, run.id)
    if meta is not None:
        db.delete(meta)
    for row in db.scalars(select(RunMeta).where(RunMeta.compare_with == run.id)):
        row.compare_with = ""
    db.delete(run)
    db.commit()
    audit("report_deleted", run_id, user_id=user.id, actor=user.email, ip=client_ip(request))
    return redirect("/app/reports?msg=deleted")


# ---------------------------------------------------------------- profile

@router.get("/app/profile")
def profile(request: Request, user: User = Depends(require_user), db=Depends(get_db)):
    return render(request, "app/profile.html", {"msg": request.query_params.get("msg")}, db=db)


@router.post("/app/profile")
def update_profile(name: str = Form(""), user: User = Depends(require_user), db=Depends(get_db)):
    u = db.get(User, user.id)
    if name.strip():
        u.name = name.strip()[:120]
        db.commit()
    return redirect("/app/profile?msg=saved")


@router.post("/app/profile/password")
def change_password(request: Request, current: str = Form(""), new: str = Form(""),
                    user: User = Depends(require_user), db=Depends(get_db)):
    u = db.get(User, user.id)
    if u.password_hash and not verify_password(current, u.password_hash):
        return redirect("/app/profile?msg=wrong_password")
    if password_problem(new, u.email, u.name):
        return redirect("/app/profile?msg=weak_password")
    u.password_hash = hash_password(new)
    me = sha256(request.cookies.get("kalam_sid", ""))
    for s in db.scalars(select(UserSession).where(UserSession.user_id == u.id, UserSession.id != me)):
        s.revoked = True
    db.commit()
    audit("password_changed", "", user_id=u.id, actor=u.email, ip=client_ip(request))
    return redirect("/app/profile?msg=password_changed")


__all__ = ["router", "today_start_utc", "AGENT_ORDER"]
