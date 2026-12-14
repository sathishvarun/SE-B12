"""Try-the-demo page, one-click demo logins, the feedback form, and the platform owner's feedback inbox."""
import csv
import io

from ..security import ROLE_LABELS
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import demo as D
from ..config import settings
from ..db import get_system_db
from ..models import Feedback, Tenant, User, now
from ..security import audit, client_ip, optional_user, rate_limited
from ..seed import DEMO_SHARED_PASSWORD
from ..services.mailer import render_email, send_email
from ..web import NAV, back, nav_for, read_form, render
from .auth import _start_session

router = APIRouter()
ALL_MENUS = [title for title, key, _ in NAV if key != "me"]


def _platform(user: User | None):
    if not user or not user.is_platform_owner:
        raise HTTPException(403, "Only the SK Mini Mart platform owner can open this.")


# ------------------------------------------------------------------ Try the demo
@router.get("/demo")
def demo_page(request: Request, db: Session = Depends(get_system_db)):
    t = D.get_demo_tenant(db)
    groups = []
    if t:
        users = {u.email: u for u in db.scalars(select(User).where(User.tenant_id == t.id))}
        for title, blurb, people in D.GROUPS:
            cards = []
            for key, local, label, what, tip in people:
                u = users.get(D.demo_email(local))
                if not u:
                    continue
                titles = [m["title"] for m in nav_for(u) if m["key"] != "me"]
                cards.append({"key": key, "label": label, "level": "C-level" if u.role == "cxo" else ROLE_LABELS.get(u.role, ""), "name": u.name, "email": u.email, "what": what, "tip": tip, "titles": titles})
            if cards:
                groups.append({"title": title, "blurb": blurb, "cards": cards, "n": len(groups) + 1, "reports": D.REPORTS_TO.get(title, ""), "id": title.lower().replace(" & ", "-").replace(" ", "-")})
    return render(request, "demo/demo.html", groups=groups, password=DEMO_SHARED_PASSWORD, company=t.name if t else "")


@router.post("/demo/login/{key}")
async def demo_login(key: str, request: Request, db: Session = Depends(get_system_db)):
    await read_form(request)
    if key not in D.TOUR_KEYS:
        raise HTTPException(404, "Not found.")
    if rate_limited(f"demo:{client_ip(request)}", 60, 600):
        raise HTTPException(429, "Too many sign-ins from this network. Please wait a few minutes.")
    t = D.get_demo_tenant(db)
    local = next(x[1] for x in D.TOUR if x[0] == key)
    u = db.scalars(select(User).where(User.tenant_id == t.id, User.email == D.demo_email(local))).first() if t else None
    if not u or not u.active:
        raise HTTPException(404, "This demo login isn't available right now.")
    u.failed_logins, u.locked_until, u.last_login = 0, None, now()
    audit(db, request, u, "demo_login", key, tenant_id=t.id)
    db.commit()
    _start_session(request, u)
    return back("/", request, f"You're in the demo as {u.name} ({next(x[2] for x in D.TOUR if x[0] == key)}). Use “Give feedback” any time.")


# ------------------------------------------------------------------ Feedback form
TESTED = [x[2] for x in D.TOUR] + ["Something else"]


@router.get("/feedback")
def feedback_page(request: Request, user: User | None = Depends(optional_user)):
    return render(request, "demo/feedback.html", tested=TESTED, sent=request.query_params.get("sent") == "1")


def _score(v) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return 0
    return n if 1 <= n <= 5 else 0


@router.post("/feedback")
async def feedback_send(request: Request, db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    f = await read_form(request)
    if rate_limited(f"feedback:{client_ip(request)}", 10, 3600):
        return back("/feedback", request, "Thanks! You've sent a lot of feedback already — please try again in an hour.", "error")
    name = (f.get("name") or (user.name if user else "")).strip()[:120]
    overall = _score(f.get("overall"))
    if not name:
        return back("/feedback", request, "Please tell us your name.", "error")
    if not overall:
        return back("/feedback", request, "Please pick an overall rating (1 to 5 stars).", "error")
    tenant = db.get(Tenant, user.tenant_id) if user else None
    fb = Feedback(company_id=tenant.id if tenant else None, company=tenant.name if tenant else "", user_id=user.id if user else None,
                  login_as=(f"{user.name} · {user.job_title}" if user else "")[:120], name=name, contact=f.get("contact", "")[:160],
                  tested_as=f.get("tested_as", "") if f.get("tested_as") in TESTED else "", overall=overall,
                  ease=_score(f.get("ease")), looks=_score(f.get("looks")),
                  voice=f.get("voice", "") if f.get("voice") in ("worked", "problems", "not tried") else "",
                  would_use=f.get("would_use", "") if f.get("would_use") in ("yes", "maybe", "no") else "",
                  liked=f.get("liked", "")[:3000], problems=f.get("problems", "")[:3000], wanted=f.get("wanted", "")[:3000],
                  device=f.get("device", "") if f.get("device") in ("Phone", "Laptop", "Tablet") else "")
    db.add(fb)
    db.commit()
    stars = "★" * overall + "☆" * (5 - overall)
    send_email(settings.OWNER_EMAIL, f"New CRM feedback from {name}: {stars}",
               render_email("alert", "Sathish", [f"{name} tested SK Mini Mart CRM{(' as ' + fb.tested_as) if fb.tested_as else ''} and rated it {overall}/5.",
                                                 f"Liked: {fb.liked[:300] or '—'}", f"Problems: {fb.problems[:300] or '—'}"],
                            button=("Read all feedback", f"{settings.BASE_URL}/platform/feedback")))
    return back("/feedback?sent=1")


# ------------------------------------------------------------------ Platform owner: feedback inbox + demo reset
@router.get("/platform/feedback")
def feedback_inbox(request: Request, db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    _platform(user)
    rows = list(db.scalars(select(Feedback).order_by(Feedback.created_at.desc()).limit(500)))

    def avg(col):
        v = db.scalar(select(func.avg(col)).where(col > 0))
        return round(float(v), 1) if v else None
    summary = {"count": len(rows), "overall": avg(Feedback.overall), "ease": avg(Feedback.ease), "looks": avg(Feedback.looks),
               "use": {k: sum(1 for r in rows if r.would_use == k) for k in ("yes", "maybe", "no")},
               "new": sum(1 for r in rows if r.status == "new")}
    from ..services.feedback_report import REPORT_HOUR, saved_reports
    return render(request, "demo/inbox.html", rows=rows, s=summary, demo=D.get_demo_tenant(db),
                  reports=[(p.name, p.name[16:26], p.stat().st_size) for p in saved_reports()[:60]], report_hour=REPORT_HOUR)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/platform/feedback.xlsx")
def feedback_xlsx(db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    _platform(user)
    from ..services.feedback_report import all_rows, build_workbook
    data = build_workbook(all_rows(db), tested_roles=TESTED)
    return Response(data, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename=crm-feedback-{now():%Y-%m-%d-%H%M}.xlsx"})


@router.get("/platform/reports/{name}")
def saved_report(name: str, user: User | None = Depends(optional_user)):
    _platform(user)
    from ..services.feedback_report import NAME_RE, REPORT_DIR
    path = REPORT_DIR / name
    if not NAME_RE.match(name) or not path.is_file():  # strict name check: no path tricks
        raise HTTPException(404, "Not found.")
    return Response(path.read_bytes(), media_type=XLSX, headers={"Content-Disposition": f"attachment; filename={name}"})


@router.post("/platform/feedback/{fid}")
async def feedback_mark(fid: int, request: Request, db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    f = await read_form(request)
    _platform(user)
    fb = db.get(Feedback, fid)
    if not fb:
        raise HTTPException(404, "Not found.")
    fb.status = f.get("status") if f.get("status") in ("new", "read", "done") else "read"
    db.commit()
    return back("/platform/feedback")


@router.get("/platform/feedback.csv")
def feedback_csv(db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    _platform(user)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Name", "Contact", "Tested as", "Signed in as", "Overall", "Ease", "Looks", "Voice", "Would use", "Device",
                "Liked", "Problems", "Wanted", "Status"])
    for r in db.scalars(select(Feedback).order_by(Feedback.created_at)):
        w.writerow([f"{r.created_at:%Y-%m-%d %H:%M}", r.name, r.contact, r.tested_as, r.login_as, r.overall, r.ease, r.looks,
                    r.voice, r.would_use, r.device, r.liked, r.problems, r.wanted, r.status])
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=crm-feedback.csv"})


@router.post("/platform/demo/reset")
async def demo_reset(request: Request, db: Session = Depends(get_system_db), user: User | None = Depends(optional_user)):
    f = await read_form(request)
    _platform(user)
    if f.get("confirm", "").upper() != "RESET":
        return back("/platform/feedback", request, "Type RESET to confirm.", "error")
    D.reset_demo_company()
    audit(db, request, user, "demo_reset")
    db.commit()
    return back("/platform/feedback", request, "The demo company is fresh again. Feedback was kept.")
