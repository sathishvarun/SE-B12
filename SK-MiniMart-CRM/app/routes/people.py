"""People: org chart, directory, leave, payslips, payroll."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import LeaveRequest, PayrollRun, Payslip, SalaryStructure, Tenant, User, now
from ..security import ROLE_RANK, audit, current_user, modules_for, need_module, team_ids
from ..services import payroll as pay
from ..services.mailer import render_email, send_email
from ..services.notify import approver_for, send
from ..services.calendar import IST
from ..web import back, read_form, render

router = APIRouter()


def _policy(tenant: Tenant) -> dict:
    return (tenant.settings or {}).get("leave_policy") or dict(pay.DEFAULT_LEAVE_POLICY)


def _people(db: Session, user: User) -> list[User]:
    return list(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True))))


# ------------------------------------------------------------------ Org chart & directory
@router.get("/people")
def org_chart(request: Request, id: int | None = None, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Teams-style org chart: open anyone to see who they report to (all the way up to the CEO) and who reports to them."""
    people = _people(db, user)
    by_id = {p.id: p for p in people}
    by_manager: dict[int | None, list[User]] = {}
    for p in sorted(people, key=lambda x: (ROLE_RANK.get(x.role, 9), x.name)):
        key = p.manager_id if p.manager_id in by_id and p.manager_id != p.id else None
        by_manager.setdefault(key, []).append(p)
    matches = []
    if q:
        ql = q.lower()
        matches = [p for p in people if ql in p.name.lower() or ql in (p.job_title or "").lower()
                   or (p.department and ql in p.department.name.lower())][:12]
        if len(matches) == 1:
            id = matches[0].id
    focus = by_id.get(id or user.id) or by_id.get(user.id) or (people[0] if people else None)
    chain = []  # top (CEO) → … → manager
    seen = set()
    cur = focus
    while cur and cur.manager_id in by_id and cur.manager_id not in seen:
        seen.add(cur.manager_id)
        cur = by_id[cur.manager_id]
        chain.insert(0, cur)
    reports = by_manager.get(focus.id, []) if focus else []
    peers = [p for p in by_manager.get(focus.manager_id if focus and focus.manager_id in by_id else None, []) if focus and p.id != focus.id]
    team_size = {}

    def count(pid: int) -> int:
        if pid not in team_size:
            team_size[pid] = sum(1 + count(c.id) for c in by_manager.get(pid, []))
        return team_size[pid]
    for p in people:
        count(p.id)
    open_ids = {c.id for c in chain} | ({focus.id} if focus else set())
    return render(request, "people/org.html", roots=by_manager.get(None, []), by_manager=by_manager, focus=focus, chain=chain,
                  reports=reports, peers=peers[:12], team_size=team_size, open_ids=open_ids, q=q, matches=matches, total=len(people))


# ------------------------------------------------------------------ Leave
def _balances(db: Session, tenant: Tenant, person: User) -> list[dict]:
    year = (now() + IST).year
    taken: dict[str, float] = {}
    for lr in db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == tenant.id, LeaveRequest.user_id == person.id,
                                                    LeaveRequest.status.in_(["pending", "approved"]))):
        if lr.start_date.year == year:
            taken[lr.kind] = taken.get(lr.kind, 0) + lr.days
    out = []
    for kind, allowed in _policy(tenant).items():
        used = taken.get(kind, 0)
        out.append({"kind": kind, "allowed": allowed, "used": used, "left": (allowed - used) if allowed else None})
    return out


def _can_decide(db: Session, user: User, lr: LeaveRequest) -> bool:
    """Leave is decided by People & HR (never by yourself). Managers only hear about it."""
    return lr.user_id != user.id and "people_admin" in modules_for(user)


def _leave_approver(db: Session, user: User) -> User | None:
    """The HR head, or another HR person when the HR head is the one asking. No HR team → the person's manager."""
    from ..security import department_head
    _, head = department_head(db, user.tenant_id, "hr")
    if head and head.active and head.id != user.id:
        return head
    hr = db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True), User.id != user.id,
                                       User.department.has(kind="hr"))).first()
    return hr or approver_for(db, user)


@router.get("/people/leave")
def leave_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not ({"self_service", "people_admin"} & modules_for(user)):
        raise HTTPException(403, "Leave is handled by People & HR.")
    tenant = db.get(Tenant, user.tenant_id)
    mine = list(db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.user_id == user.id)
                           .order_by(LeaveRequest.start_date.desc())))
    pending_all = db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "pending")
                             .order_by(LeaveRequest.start_date)).all()
    to_decide = [lr for lr in pending_all if _can_decide(db, user, lr)]
    team = []
    if "people_admin" in modules_for(user) or user.role in ("dept_head", "manager", "senior", "cxo"):
        visible = None if ("people_admin" in modules_for(user) or user.role == "cxo") else team_ids(db, user)
        stmt = select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "approved",
                                          LeaveRequest.end_date >= datetime.combine(date.today(), datetime.min.time()))
        team = [lr for lr in db.scalars(stmt.order_by(LeaveRequest.start_date)) if visible is None or lr.user_id in visible]
    return render(request, "people/leave.html", balances=_balances(db, tenant, user), mine=mine, to_decide=to_decide,
                  team=team, kinds=list(_policy(tenant).keys()), approver=_leave_approver(db, user))


@router.post("/people/leave")
async def leave_apply(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "self_service")
    tenant = db.get(Tenant, user.tenant_id)
    try:
        start = date.fromisoformat(f.get("start", ""))
        end = date.fromisoformat(f.get("end") or f.get("start", ""))
    except ValueError:
        return back("/people/leave", request, "Please pick the dates.", "error")
    kind = f.get("kind") if f.get("kind") in _policy(tenant) else "Casual leave"
    days = pay.working_days(start, end) * (0.5 if f.get("half") == "on" and start == end else 1)
    if days <= 0:
        return back("/people/leave", request, "The end date must be on or after the start date (Sundays don't count).", "error")
    bal = next(b for b in _balances(db, tenant, user) if b["kind"] == kind)
    if bal["left"] is not None and days > bal["left"]:
        return back("/people/leave", request, f"You have {bal['left']:g} day(s) of {kind} left. Choose Loss of pay for the rest.", "error")
    approver = _leave_approver(db, user)
    lr = LeaveRequest(tenant_id=user.tenant_id, user_id=user.id, kind=kind, start_date=datetime.combine(start, datetime.min.time()),
                      end_date=datetime.combine(end, datetime.min.time()), days=days, reason=f.get("reason", "")[:500],
                      approver_id=approver.id if approver else None, status="pending" if approver else "approved")
    db.add(lr)
    db.commit()
    if not approver:
        return back("/people/leave", request, "Leave recorded.")
    details = [("From", start.strftime("%d %b %Y")), ("To", end.strftime("%d %b %Y")), ("Days", f"{days:g}")]
    send([approver], f"Leave request from {user.name}: {days:g} day(s)",
         [f"{user.name} asked for {kind}.", f"Reason: {lr.reason or '—'}"], "/people/leave", details=details, kind="invite")
    manager = db.get(User, user.manager_id) if user.manager_id else None
    if manager and manager.id != approver.id and manager.role != "owner":
        send([manager], f"For your information: {user.name} asked for leave",
             [f"{user.name} asked for {kind}. People & HR will approve or reject it."], "/people/leave", details=details)
    return back("/people/leave", request, f"Leave request sent to {approver.name} (People & HR).")


@router.post("/people/leave/{lid}")
async def leave_decide(lid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    lr = db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.id == lid)).first()
    if not lr:
        raise HTTPException(404, "Not found.")
    if f.get("decision") == "cancel" and lr.user_id == user.id and lr.status == "pending":
        lr.status = "cancelled"
        db.commit()
        return back("/people/leave", request, "Request cancelled.")
    if lr.status != "pending" or not _can_decide(db, user, lr):
        raise HTTPException(403, "You can't decide this request.")
    lr.status = "approved" if f.get("decision") == "approve" else "rejected"
    lr.decided_by, lr.decision_note = user.id, f.get("note", "")[:300]
    audit(db, request, user, f"leave_{lr.status}", f"{lr.user.name}: {lr.kind} {lr.days:g} day(s)")
    db.commit()
    send([lr.user], f"Your leave was {lr.status}", [f"{user.name} {lr.status} your {lr.kind} ({lr.days:g} day(s), from {lr.start_date:%d %b}).",
                                                   f"Note: {lr.decision_note}" if lr.decision_note else ""], "/people/leave",
         kind="changed" if lr.status == "approved" else "alert")
    return back("/people/leave", request, f"Leave {lr.status}.")


# ------------------------------------------------------------------ My payslips
@router.get("/people/payslips")
def my_payslips(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "self_service")
    slips = list(db.scalars(select(Payslip).join(PayrollRun, PayrollRun.id == Payslip.run_id).where(
        Payslip.tenant_id == user.tenant_id, Payslip.user_id == user.id, PayrollRun.status == "final").order_by(Payslip.month.desc())))
    return render(request, "people/payslips.html", slips=slips)


@router.get("/people/payslips/{pid}")
def payslip_view(pid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    slip = db.scalars(select(Payslip).where(Payslip.tenant_id == user.tenant_id, Payslip.id == pid)).first()
    if not slip or (slip.user_id != user.id and "payroll" not in modules_for(user)):
        raise HTTPException(404, "Not found.")
    run = db.get(PayrollRun, slip.run_id)
    if slip.user_id == user.id and run.status != "final" and "payroll" not in modules_for(user):
        raise HTTPException(404, "Not found.")
    if slip.user_id != user.id:
        audit(db, request, user, "payslip_viewed", f"{slip.user.name} {slip.month}")
        db.commit()
    return render(request, "people/payslip.html", slip=slip, run=run, tenant=db.get(Tenant, user.tenant_id))


# ------------------------------------------------------------------ Payroll (CEO, CFO/CWO, Accounts & HR heads)
@router.get("/payroll")
def payroll_home(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "payroll")
    people = sorted(_people(db, user), key=lambda p: (ROLE_RANK.get(p.role, 9), p.name))
    structs = {s.user_id: s for s in db.scalars(select(SalaryStructure).where(SalaryStructure.tenant_id == user.tenant_id))}
    runs = list(db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == user.tenant_id).order_by(PayrollRun.month.desc())))
    this_month = (now() + IST).strftime("%Y-%m")
    return render(request, "people/payroll.html", people=people, structs=structs, runs=runs, this_month=this_month)


@router.post("/payroll/salary/{uid}")
async def salary_save(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "payroll")
    person = db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.id == uid)).first()
    if not person:
        raise HTTPException(404, "Not found.")
    s = db.scalars(select(SalaryStructure).where(SalaryStructure.user_id == uid)).first() or SalaryStructure(tenant_id=user.tenant_id, user_id=uid)
    try:
        for k in ("basic", "hra", "special", "other", "professional_tax", "monthly_tds"):
            setattr(s, k, max(0.0, float(f.get(k) or 0)))
    except ValueError:
        return back("/payroll", request, "Amounts must be numbers.", "error")
    s.pf, s.esi = f.get("pf") == "on", f.get("esi") == "on"
    db.add(s)
    audit(db, request, user, "salary_changed", person.name)
    db.commit()
    return back("/payroll", request, f"Salary saved for {person.name}.")


@router.post("/payroll/run")
async def payroll_run(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "payroll")
    month = f.get("month", "")
    try:
        m_start, m_end, days = pay.month_bounds(month)
    except (ValueError, IndexError):
        return back("/payroll", request, "Pick a month.", "error")
    run = db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == user.tenant_id, PayrollRun.month == month)).first()
    if run and run.status == "final":
        return back("/payroll", request, f"Payroll for {month} is already final.", "error")
    if run:
        for old in db.scalars(select(Payslip).where(Payslip.run_id == run.id)):
            db.delete(old)
    else:
        run = PayrollRun(tenant_id=user.tenant_id, month=month, created_by=user.id)
        db.add(run)
        db.flush()
    totals = {"gross": 0, "deductions": 0, "net": 0, "people": 0, "pf": 0, "esi": 0, "tds": 0, "pt": 0, "employer": 0}
    for s in db.scalars(select(SalaryStructure).where(SalaryStructure.tenant_id == user.tenant_id)):
        person = db.get(User, s.user_id)
        if not person or not person.active:
            continue
        lop = sum(pay.overlap_days(lr.start_date.date(), lr.end_date.date(), month) * (0.5 if lr.days == 0.5 else 1)
                  for lr in db.scalars(select(LeaveRequest).where(LeaveRequest.user_id == person.id, LeaveRequest.kind == "Loss of pay",
                                                                  LeaveRequest.status == "approved")))
        r = pay.payslip(s, days, lop)
        db.add(Payslip(tenant_id=user.tenant_id, run_id=run.id, user_id=person.id, month=month, days_in_month=days, lop_days=lop,
                       earnings=r["earnings"], deductions=r["deductions"], employer=r["employer"], gross=r["gross"],
                       total_deductions=r["total_deductions"], net=r["net"]))
        totals["people"] += 1
        totals["gross"] += r["gross"]; totals["deductions"] += r["total_deductions"]; totals["net"] += r["net"]
        d = r["deductions"]
        totals["pf"] += d.get("PF (employee 12%)", 0); totals["esi"] += d.get("ESI (0.75%)", 0)
        totals["tds"] += d.get("Income tax (TDS)", 0); totals["pt"] += d.get("Professional tax", 0)
        totals["employer"] += sum(r["employer"].values())
    run.totals = {k: round(v, 2) for k, v in totals.items()}
    audit(db, request, user, "payroll_prepared", month)
    db.commit()
    return back(f"/payroll/{run.id}", request, f"Payroll for {month} prepared as a draft. Check it, then press Finalise.")


@router.get("/payroll/{rid}")
def payroll_view(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "payroll")
    run = db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == user.tenant_id, PayrollRun.id == rid)).first()
    if not run:
        raise HTTPException(404, "Not found.")
    slips = list(db.scalars(select(Payslip).where(Payslip.run_id == run.id)))
    return render(request, "people/payroll_run.html", run=run, slips=slips)


@router.post("/payroll/{rid}/finalise")
async def payroll_finalise(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    need_module(user, "payroll")
    run = db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == user.tenant_id, PayrollRun.id == rid, PayrollRun.status == "draft")).first()
    if not run:
        raise HTTPException(404, "Not found.")
    run.status = "final"
    audit(db, request, user, "payroll_finalised", run.month)
    db.commit()
    for slip in db.scalars(select(Payslip).where(Payslip.run_id == run.id)):
        # Amounts stay inside the CRM; the mail only says the payslip is ready
        send_email(slip.user.email, f"Your payslip for {datetime.strptime(run.month, '%Y-%m'):%B %Y} is ready",
                   render_email("welcome", slip.user.name.split()[0], ["Your payslip is ready. Sign in to see and download it."],
                                button=("Open my payslip", f"{settings.BASE_URL}/people/payslips/{slip.id}")))
    return back(f"/payroll/{run.id}", request, "Payroll finalised. Everyone got an email that their payslip is ready.")


# ------------------------------------------------------------------ My profile (self-service)
def _profile(db: Session, person: User):
    from ..models import EmployeeProfile
    p = db.scalars(select(EmployeeProfile).where(EmployeeProfile.user_id == person.id)).first()
    if not p:
        p = EmployeeProfile(tenant_id=person.tenant_id, user_id=person.id)
        db.add(p)
        db.flush()
    return p


@router.get("/me/profile")
def my_profile(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from ..models import ChangeRequest
    from ..services import vault
    prof = _profile(db, user)
    db.commit()
    s = db.scalars(select(SalaryStructure).where(SalaryStructure.user_id == user.id)).first()
    manager = db.get(User, user.manager_id) if user.manager_id else None
    pending = list(db.scalars(select(ChangeRequest).where(ChangeRequest.user_id == user.id).order_by(ChangeRequest.created_at.desc()).limit(5)))
    from .erp_extra import my_assets
    return render(request, "people/profile.html", p=prof, person=user, s=s, manager=manager, pending=pending, assets=my_assets(db, user),
                  acct=vault.masked(prof.bank_account_enc), pan=vault.masked(prof.pan_enc, 3), self_view=True, can_hr=False, can_pay=False)


@router.post("/me/profile")
async def my_profile_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from ..models import ChangeRequest
    from ..services import vault
    f = await read_form(request)
    prof = _profile(db, user)
    if f.get("action") == "personal":
        prof.personal_email = f.get("personal_email", "")[:160]
        prof.address = f.get("address", "")[:400]
        prof.emergency_name = f.get("emergency_name", "")[:120]
        prof.emergency_phone = f.get("emergency_phone", "")[:30]
        me = db.get(User, user.id)
        me.phone = f.get("phone", "")[:30]
        audit(db, request, user, "profile_updated", "personal details")
        db.commit()
        return back("/me/profile", request, "Saved.")
    if f.get("action") == "bank":
        acct = "".join(ch for ch in f.get("account", "") if ch.isdigit())
        ifsc = f.get("bank_ifsc", "").strip().upper()
        if not (9 <= len(acct) <= 18) or len(ifsc) != 11:
            return back("/me/profile", request, "Account number must be 9–18 digits and IFSC 11 characters.", "error")
        cr = ChangeRequest(tenant_id=user.tenant_id, user_id=user.id, kind="bank",
                           payload_enc=vault.seal({"bank_name": f.get("bank_name", ""), "bank_ifsc": ifsc, "account": acct}),
                           summary=f"New bank: {f.get('bank_name', '')[:40]} ••••{acct[-4:]} ({ifsc})")
        db.add(cr)
        db.commit()
        from ..services.notify import dept_head as _head
        send([_head(db, user.tenant_id, "payroll")], f"Bank details change from {user.name}", [cr.summary, "Please check and approve."], "/approvals",
             kind="invite")
        return back("/me/profile", request, "Sent to Payroll for approval. Your salary keeps going to the old account until they approve.")
    return back("/me/profile")


# ------------------------------------------------------------------ Employee records (HR, Payroll, CEO)
def _records_access(user: User):
    mods = modules_for(user)
    if not ({"people_admin", "people_records", "payroll"} & mods):
        raise HTTPException(403, "Only People & HR and Payroll can open employee records.")
    return "payroll" in mods, "people_admin" in mods


@router.get("/people/employees")
def employees(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    _records_access(user)
    stmt = select(User).where(User.tenant_id == user.tenant_id).order_by(User.active.desc(), User.name)
    if q:
        stmt = stmt.where(User.name.ilike(f"%{q}%") | User.job_title.ilike(f"%{q}%"))
    people = sorted(db.scalars(stmt), key=lambda p: (not p.active, ROLE_RANK.get(p.role, 9), p.name))
    return render(request, "people/employees.html", people=people, q=q)


@router.get("/people/employees/{uid}")
def employee_view(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from ..services import vault
    can_pay, can_hr = _records_access(user)
    person = db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.id == uid)).first()
    if not person:
        raise HTTPException(404, "Not found.")
    prof = _profile(db, person)
    s = db.scalars(select(SalaryStructure).where(SalaryStructure.user_id == person.id)).first() if can_pay else None
    if can_pay:
        acct, pan = vault.open_(prof.bank_account_enc) or "—", vault.open_(prof.pan_enc) or "—"
        audit(db, request, user, "employee_record_viewed", f"{person.name} (bank/PAN shown)")
    else:
        acct, pan = vault.masked(prof.bank_account_enc), vault.masked(prof.pan_enc, 3)
    db.commit()
    return render(request, "people/profile.html", p=prof, person=person, s=s, manager=db.get(User, person.manager_id) if person.manager_id else None,
                  pending=[], acct=acct, pan=pan, self_view=False, can_hr=can_hr, can_pay=can_pay)


@router.post("/people/employees/{uid}")
async def employee_save(uid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from ..services import vault
    f = await read_form(request)
    can_pay, can_hr = _records_access(user)
    person = db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.id == uid)).first()
    if not person:
        raise HTTPException(404, "Not found.")
    prof = _profile(db, person)
    if f.get("action") == "hr" and can_hr:
        person.job_title = f.get("job_title", person.job_title)[:80]
        person.employee_code = f.get("employee_code", person.employee_code)[:20]
        prof.employment_type = f.get("employment_type", prof.employment_type)[:30]
        prof.work_location = f.get("work_location", prof.work_location)[:80]
        for field in ("date_of_birth", "joined_on"):
            if f.get(field):
                try:
                    val = datetime.fromisoformat(f[field])
                except ValueError:
                    return back(f"/people/employees/{uid}", request, "Dates must be valid.", "error")
                setattr(prof if field == "date_of_birth" else person, field, val)
        audit(db, request, user, "employee_hr_updated", person.name)
    elif f.get("action") == "pay" and can_pay:
        if f.get("account"):
            prof.bank_account_enc = vault.seal("".join(ch for ch in f["account"] if ch.isdigit()))
        if f.get("pan"):
            prof.pan_enc = vault.seal(f["pan"].strip().upper()[:10])
        prof.bank_name = f.get("bank_name", prof.bank_name)[:80]
        prof.bank_ifsc = f.get("bank_ifsc", prof.bank_ifsc).upper()[:20]
        prof.uan = f.get("uan", prof.uan)[:20]
        audit(db, request, user, "employee_pay_details_updated", person.name)
    else:
        raise HTTPException(403, "You can't change these details.")
    db.commit()
    return back(f"/people/employees/{uid}", request, "Saved.")
