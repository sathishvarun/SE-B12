"""Setup (Owner / Admin): company rules, users & seats, departments, access requests, privacy, audit, integrations, data."""
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import DATA_DIR, settings
from ..db import engine, get_db
from ..models import (AccessRequest, Activity, AgentEvent, AuditLog, Base, Contact, Department, Lead, Message, Tenant, User, now)
from ..routes.auth import send_set_password_mail
from ..security import (DEPT_KINDS, HR_SENIOR_ROLES, ROLES, allowed_domains, audit, current_user, email_allowed, get_scoped, need_module,
                        seats_used)
from ..services import llm, whatsapp
from ..services.mailer import OUTBOX, outbox_files, render_email, send_email
from ..web import back, read_form, render

router = APIRouter(prefix="/setup")


def _admin(user: User):
    """System settings: the IT & admin team (System admin role)."""
    need_module(user, "setup")


def _hr(user: User):
    """Logins, roles, departments and joining requests: People & HR."""
    need_module(user, "people_admin")


def _hr_head(user: User) -> bool:
    """The HR head decides heads, CXOs and admins. In a new company with no HR team yet, the CEO does (setup mode)."""
    return (user.role == "dept_head" and user.department is not None and user.department.kind == "hr") or user.role == "owner"


@router.get("")
def company(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _admin(user)
    return render(request, "setup/company.html", t=db.get(Tenant, user.tenant_id), used=seats_used(db, user.tenant_id))


@router.post("")
async def company_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _admin(user)
    t = db.get(Tenant, user.tenant_id)
    s = dict(t.settings or {})
    try:
        mql, sql_, disc = int(f.get("mql_score", 50)), int(f.get("sql_score", 75)), float(f.get("discount_limit", 10))
    except ValueError:
        return back("/setup", request, "Scores and limits must be numbers.", "error")
    if not (0 < mql < sql_ <= 100) or not (0 <= disc <= 50):
        return back("/setup", request, "MQL must be lower than SQL (max 100); discount limit 0–50%.", "error")
    s.update(mql_score=mql, sql_score=sql_, discount_limit=disc, default_meeting_mode=f.get("default_meeting_mode", "Google Meet"))
    doms = [d.strip().lstrip("@").lower() for d in f.get("allowed_domains", "").replace(";", ",").split(",") if d.strip()]
    if doms and user.email.rsplit("@", 1)[-1].lower() not in doms:
        return back("/setup", request, "Your own email must stay inside the allowed domains, or you'd lock yourself out.", "error")
    s["allowed_domains"] = doms
    s["state"] = f.get("state", "Tamil Nadu")[:60] or "Tamil Nadu"
    if f.get("invoice_prefix"):
        s["invoice_prefix"] = f["invoice_prefix"].strip().upper()[:10]
    t.settings = s
    t.gst_number, t.city = f.get("gst_number", "")[:20], f.get("city", "")[:80]
    audit(db, request, user, "company_rules_changed", json.dumps(s))
    db.commit()
    return back("/setup", request, "Company rules saved.")


# ------------------------------------------------------------------ Users & seats
@router.get("/users")
def users(request: Request, dept: int = 0, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    _hr(user)
    t = db.get(Tenant, user.tenant_id)
    everyone = list(db.scalars(select(User).where(User.tenant_id == user.tenant_id).order_by(User.active.desc(), User.name)))
    depts = list(db.scalars(select(Department).where(Department.tenant_id == user.tenant_id).order_by(Department.id)))
    from ..security import ROLE_RANK
    people = [p for p in everyone if (not dept or p.department_id == dept) and (not q or q.lower() in (p.name + p.email + (p.job_title or "")).lower())]
    people.sort(key=lambda p: (not p.active, p.department_id or 0, ROLE_RANK.get(p.role, 9), p.name))
    counts = {d.id: sum(1 for p in everyone if p.department_id == d.id and p.active) for d in depts}
    return render(request, "setup/users.html", people=people, everyone=everyone, depts=depts, roles=ROLES, t=t, used=seats_used(db, t.id),
                  hr_head=_hr_head(user), dept=dept, q=q, counts=counts)


def _apply_user_fields(db: Session, actor: User, target: User, f: dict):
    role = f.get("role")
    if role in ROLES and role != target.role:
        if target.id == actor.id:
            raise HTTPException(403, "You can't change your own role. Ask your HR head.")
        if (role in HR_SENIOR_ROLES or target.role in HR_SENIOR_ROLES) and not _hr_head(actor) and actor.role != "owner":
            raise HTTPException(403, "Only the HR head can make someone a department head, CXO or system admin.")
        if role == "owner" and actor.role != "owner":
            raise HTTPException(403, "Only the CEO can make someone CEO.")
        if target.role == "owner" and role != "owner":
            owners = db.scalar(select(func.count()).select_from(User).where(User.tenant_id == actor.tenant_id, User.role == "owner", User.active.is_(True)))
            if owners <= 1:
                raise HTTPException(400, "The company needs at least one active CEO.")
        target.role = role
    if f.get("department_id"):
        d = db.scalars(select(Department).where(Department.tenant_id == actor.tenant_id, Department.id == int(f["department_id"]))).first()
        target.department_id = d.id if d else None
    elif "department_id" in f:
        target.department_id = None
    if f.get("manager_id"):
        m = db.scalars(select(User).where(User.tenant_id == actor.tenant_id, User.id == int(f["manager_id"]))).first()
        target.manager_id = m.id if m and m.id != target.id else None
    elif "manager_id" in f:
        target.manager_id = None


@router.post("/users")
async def user_invite(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _hr(user)
    t = db.get(Tenant, user.tenant_id)
    email = f.get("email", "").lower()
    if not f.get("name") or "@" not in email:
        return back("/setup/users", request, "Name and email are needed.", "error")
    if not email_allowed(t, email):
        return back("/setup/users", request, "Use a company email: " + ", ".join("@" + d for d in allowed_domains(t)), "error")
    if seats_used(db, t.id) >= t.seat_limit:
        return back("/setup/users", request, f"All {t.seat_limit} seats are in use. Deactivate someone or ask SK Mini Mart for more seats.", "error")
    if db.scalars(select(User).where(User.email == email)).first():
        return back("/setup/users", request, "That email already has a login.", "error")
    u = User(tenant_id=t.id, name=f["name"][:120], email=email[:160], role="member", job_title=f.get("job_title", "")[:80],
             employee_code=f.get("employee_code", "")[:20], joined_on=now())
    _apply_user_fields(db, user, u, f)
    db.add(u)
    db.flush()
    audit(db, request, user, "user_invited", f"{u.name} as {u.role}")
    from ..models import SalaryStructure
    db.add(SalaryStructure(tenant_id=t.id, user_id=u.id))
    db.commit()
    status = send_set_password_mail(u, "welcome", t)
    return back("/setup/users", request, f"{u.name} added. Welcome mail: {status}.")


@router.post("/users/{uid}")
async def user_update(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _hr(user)
    target = get_scoped(db, User, uid, user)
    t = db.get(Tenant, user.tenant_id)
    from ..demo import LOCKED_MSG, locked_ids
    if target.id in locked_ids(t):
        return back("/setup/users", request, LOCKED_MSG, "error")
    if f.get("action") == "toggle":
        if target.id == user.id:
            return back("/setup/users", request, "You can't deactivate yourself.", "error")
        if not target.active and seats_used(db, t.id) >= t.seat_limit:
            return back("/setup/users", request, "No free seat to reactivate this person.", "error")
        if target.role == "owner" and user.role != "owner":
            raise HTTPException(403, "The CEO's login can't be switched off here.")
        if target.role in HR_SENIOR_ROLES and not _hr_head(user):
            raise HTTPException(403, "Only the HR head can switch a head, CXO or system admin on or off.")
        target.active = not target.active
        target.session_version += 1  # signs them out everywhere
        audit(db, request, user, "user_activated" if target.active else "user_deactivated", target.email)
    elif f.get("action") == "reset":
        send_set_password_mail(target, "reset")
        audit(db, request, user, "user_reset_sent", target.email)
    else:
        if target.role == "owner" and user.role != "owner":
            raise HTTPException(403, "The CEO's login can't be changed here.")
        _apply_user_fields(db, user, target, f)
        if "job_title" in f:
            target.job_title = f["job_title"][:80]
        target.session_version += 1
        audit(db, request, user, "user_changed", f"{target.email}: {target.role}")
    db.commit()
    return back("/setup/users", request, "Saved.")


# ------------------------------------------------------------------ Departments
@router.get("/departments")
def departments(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _hr(user)
    depts = list(db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)))
    people = list(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True)).order_by(User.name)))
    sizes = dict(db.execute(select(User.department_id, func.count()).where(User.tenant_id == user.tenant_id, User.active.is_(True))
                            .group_by(User.department_id)).all())
    return render(request, "setup/departments.html", depts=depts, people=people, kinds=DEPT_KINDS, sizes=sizes,
                  names={p.id: p.name for p in people})


@router.post("/departments")
async def department_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _hr(user)
    if f.get("id"):
        d = db.scalars(select(Department).where(Department.tenant_id == user.tenant_id, Department.id == int(f["id"]))).first()
        if not d:
            raise HTTPException(404, "Not found.")
    else:
        if not f.get("name") or f.get("kind") not in DEPT_KINDS:
            return back("/setup/departments", request, "Name and type are needed.", "error")
        d = Department(tenant_id=user.tenant_id, name=f["name"][:80], kind=f["kind"])
        db.add(d); db.flush()
    if f.get("head_user_id") and int(f["head_user_id"]) != (d.head_user_id or 0):
        if not _hr_head(user):
            raise HTTPException(403, "Only the HR head can choose department heads.")
        head = db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.id == int(f["head_user_id"]))).first()
        if head:
            d.head_user_id = head.id
            head.department_id = d.id
            if head.role not in ("owner", "admin"):
                head.role = "dept_head"
            head.session_version += 1
    audit(db, request, user, "department_saved", d.name)
    db.commit()
    return back("/setup/departments", request, "Department saved.")


# ------------------------------------------------------------------ Access requests
@router.get("/requests")
def requests_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _hr(user)
    reqs = list(db.scalars(select(AccessRequest).where(AccessRequest.tenant_id == user.tenant_id).order_by(AccessRequest.created_at.desc())))
    depts = list(db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)))
    t = db.get(Tenant, user.tenant_id)
    return render(request, "setup/requests.html", reqs=reqs, depts=depts, t=t, used=seats_used(db, t.id), roles=ROLES)


@router.post("/requests/{rid}")
async def request_decide(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _hr(user)
    r = db.scalars(select(AccessRequest).where(AccessRequest.tenant_id == user.tenant_id, AccessRequest.id == rid,
                                               AccessRequest.status == "pending")).first()
    if not r:
        raise HTTPException(404, "Not found.")
    t = db.get(Tenant, user.tenant_id)
    if f.get("decision") == "decline":
        r.status = "declined"
        audit(db, request, user, "access_declined", r.email)
        db.commit()
        send_email(r.email, "About your SK Mini Mart CRM access request",
                   render_email("invite", r.name.split()[0], [f"Your request to join {t.name} on SK Mini Mart CRM was not approved.",
                                                              "If you think this is a mistake, please speak to your company owner."]))
        return back("/setup/requests", request, "Request declined.")
    if not email_allowed(t, r.email):
        return back("/setup/requests", request, "That email isn't a company email, so it can't be approved.", "error")
    if seats_used(db, t.id) >= t.seat_limit:
        return back("/setup/requests", request, "No free seats. Deactivate someone or buy more seats first.", "error")
    if db.scalars(select(User).where(User.email == r.email)).first():
        r.status = "duplicate"
        db.commit()
        return back("/setup/requests", request, "That email already has a login.", "error")
    u = User(tenant_id=t.id, name=r.name, email=r.email, phone=r.phone, role="member")
    _apply_user_fields(db, user, u, {"role": f.get("role") or r.role_wanted, "department_id": f.get("department_id", ""), "manager_id": f.get("manager_id", "")})
    db.add(u)
    r.status = "approved"
    db.flush()
    audit(db, request, user, "access_approved", f"{r.email} as {u.role}")
    db.commit()
    send_set_password_mail(u, "welcome", t)
    return back("/setup/requests", request, f"{u.name} approved. They got an email to set their password.")


# ------------------------------------------------------------------ Privacy & data
@router.get("/privacy")
def privacy(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "privacy")
    base = select(Contact).where(Contact.tenant_id == user.tenant_id, Contact.deleted_at.is_(None))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    email_yes = db.scalar(select(func.count()).select_from(base.where(Contact.consent_email.is_(True)).subquery()))
    wa_yes = db.scalar(select(func.count()).select_from(base.where(Contact.consent_whatsapp.is_(True)).subquery()))
    found = list(db.scalars(base.where(Contact.first_name.ilike(f"%{q}%") | Contact.email.ilike(f"%{q}%") | Contact.phone.ilike(f"%{q}%")).limit(20))) if q else []
    blocked = db.scalar(select(func.count()).select_from(Message).where(Message.tenant_id == user.tenant_id, Message.status == "blocked_no_consent"))
    return render(request, "setup/privacy.html", total=total, email_yes=email_yes, wa_yes=wa_yes, found=found, q=q, blocked=blocked)


@router.post("/privacy/{cid}/export")
async def privacy_export(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    need_module(user, "privacy")
    c = get_scoped(db, Contact, cid, user)
    lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
    data = {
        "contact": {k: getattr(c, k) for k in ("first_name", "last_name", "title", "email", "phone", "city", "business_type", "language",
                                               "source", "consent_email", "consent_whatsapp", "consent_note")},
        "lead": {"stage": lead.stage, "score": lead.score, "reasons": lead.score_reasons} if lead else None,
        "messages": [{"channel": m.channel, "direction": m.direction, "body": m.body, "at": m.created_at.isoformat()}
                     for m in db.scalars(select(Message).where(Message.contact_id == c.id))],
        "activities": [{"kind": a.kind, "subject": a.subject, "notes": a.body, "at": a.created_at.isoformat()}
                       for a in db.scalars(select(Activity).where(Activity.contact_id == c.id))],
        "exported_at": now().isoformat(), "exported_by": user.email,
    }
    audit(db, request, user, "contact_exported", f"{c.full_name} (#{c.id}) — data access request")
    db.commit()
    return Response(json.dumps(data, indent=2, ensure_ascii=False, default=str), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="contact-{c.id}-data.json"'})


@router.post("/privacy/{cid}/erase")
async def privacy_erase(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "privacy")
    if user.role not in ("dept_head", "cxo"):
        raise HTTPException(403, "Only the Contact management head can erase a customer's data.")
    c = get_scoped(db, Contact, cid, user)
    if f.get("confirm") != "ERASE":
        return back(f"/setup/privacy?q={c.first_name}", request, "Type ERASE to confirm.", "error")
    name = c.full_name
    c.first_name, c.last_name, c.email, c.phone, c.title = "Erased", f"contact #{c.id}", "", "", ""
    c.consent_email = c.consent_whatsapp = False
    c.agent_paused = True
    c.deleted_at = now()
    for m in db.scalars(select(Message).where(Message.contact_id == c.id)):
        m.body, m.subject, m.to_address = "[erased]", "", ""
    for a in db.scalars(select(Activity).where(Activity.contact_id == c.id)):
        a.body = "[erased]"
    audit(db, request, user, "contact_erased", f"#{c.id} (was {name}) — erasure request under DPDP Act")
    db.commit()
    return back("/setup/privacy", request, f"{name} has been erased and anonymised.")


# ------------------------------------------------------------------ Audit log
@router.get("/audit")
def audit_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _admin(user)
    rows = list(db.scalars(select(AuditLog).where(AuditLog.tenant_id == user.tenant_id).order_by(AuditLog.created_at.desc()).limit(300)))
    names = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    return render(request, "setup/audit.html", rows=rows, names=names)


# ------------------------------------------------------------------ Integrations & mail outbox
@router.get("/integrations")
def integrations(request: Request, user: User = Depends(current_user)):
    _admin(user)
    return render(request, "setup/integrations.html", ai=llm.status(force=True), wa=whatsapp.connected(), smtp=bool(settings.SMTP_HOST),
                  outbox=outbox_files() if user.is_platform_owner else [])


@router.get("/outbox/{name}", response_class=HTMLResponse)
def outbox_view(name: str, user: User = Depends(current_user)):
    if not user.is_platform_owner:
        raise HTTPException(403, "Only the platform owner can read the shared outbox.")
    path = (OUTBOX / Path(name).name)
    if not path.exists() or path.suffix != ".html":
        raise HTTPException(404, "Not found.")
    return HTMLResponse(path.read_text(encoding="utf-8"), headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:"})


@router.post("/integrations/test-mail")
async def test_mail(request: Request, user: User = Depends(current_user)):
    await read_form(request)
    _admin(user)
    status = send_email(user.email, "Test mail from SK Mini Mart CRM",
                        render_email("welcome", user.name.split()[0], ["This is a test. If you can read this, mail sending works."]))
    return back("/setup/integrations", request, f"Test mail: {status}.")


# ------------------------------------------------------------------ Data & storage
@router.get("/data")
def data_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _admin(user)
    counts = []
    for table in Base.metadata.sorted_tables:
        if "tenant_id" in table.c:
            n = db.scalar(select(func.count()).select_from(table).where(table.c.tenant_id == user.tenant_id))
            counts.append((table.name.replace("_", " "), n))
    db_file = DATA_DIR / "crm.db"
    size_mb = round(db_file.stat().st_size / 1_048_576, 2) if settings.DATABASE_URL.startswith("sqlite") and db_file.exists() else None
    return render(request, "setup/data.html", counts=counts, size_mb=size_mb, engine=engine.dialect.name, ai=llm.status())
