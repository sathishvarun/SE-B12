"""More ERP: tasks, attendance and holidays, notice board, expense claims, company assets, suppliers and purchase orders,
and accounting exports for Tally / the CA."""
import csv
import io
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Announcement, Asset, Attendance, Expense, ExpenseClaim, Holiday, Invoice, LeaveRequest, Payment, Product,
                      PurchaseRequest, Supplier, Task, Tenant, User, now)
from ..security import ROLE_RANK, audit, can_edit, current_user, dept_kind, modules_for, need_module, team_ids
from ..services.calendar import IST
from ..services.mailer import render_email, send_email
from ..services.notify import approver_for, dept_head, send
from ..services.payroll import financial_year
from ..web import back, read_form, render

router = APIRouter()


def _today() -> str:
    return (now() + IST).strftime("%Y-%m-%d")


def _date(v: str | None) -> datetime | None:
    """A YYYY-MM-DD from a form → a UTC datetime at 10:00 India time (or None)."""
    if not v:
        return None
    try:
        return datetime.strptime(v, "%Y-%m-%d").replace(hour=10) - IST
    except ValueError:
        return None


def _range(month: str) -> tuple[datetime, datetime]:
    """UTC start and end of a YYYY-MM month in India time."""
    y, m = int(month[:4]), int(month[5:])
    return datetime(y, m, 1) - IST, datetime(y + (m == 12), m % 12 + 1, 1) - IST


def _people(db: Session, user: User) -> list[User]:
    return list(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True)).order_by(User.name)))


# ====================================================================== Tasks
def _can_assign_to(db: Session, user: User, owner_id: int) -> bool:
    """You can give a task to yourself or anyone below you; HR, heads and CXOs can give to anyone in the company."""
    return owner_id == user.id or owner_id in team_ids(db, user) or user.role in ("owner", "cxo", "dept_head")


@router.get("/tasks")
def tasks_page(request: Request, show: str = "mine", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "tasks")
    stmt = select(Task).where(Task.tenant_id == user.tenant_id)
    if show == "given":
        stmt = stmt.where(Task.created_by == user.id, Task.owner_id != user.id)
    elif show == "team":
        stmt = stmt.where(Task.owner_id.in_(team_ids(db, user) or {user.id}))
    else:
        stmt = stmt.where(Task.owner_id == user.id)
    tasks = list(db.scalars(stmt.order_by(Task.status, Task.due_on.is_(None), Task.due_on)))
    people = [p for p in _people(db, user) if _can_assign_to(db, user, p.id)]
    return render(request, "erp/tasks.html", tasks=tasks, show=show, people=people, today=_today(), now_utc=now())


@router.post("/tasks")
async def task_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "tasks")
    title = (f.get("title") or "").strip()
    if not title:
        return back("/tasks", request, "Write what needs to be done.", "error")
    owner_id = int(f.get("owner_id") or user.id)
    if not _can_assign_to(db, user, owner_id):
        raise HTTPException(403, "You can give tasks to yourself and the people who report to you.")
    link = (f.get("link") or "").strip()
    if link and not link.startswith("/"):
        link = ""
    t = Task(tenant_id=user.tenant_id, title=title[:200], owner_id=owner_id, created_by=user.id, due_on=_date(f.get("due_on")),
             priority=f.get("priority") if f.get("priority") in ("high", "normal", "low") else "normal", link=link[:200])
    db.add(t)
    if owner_id != user.id:
        send([db.get(User, owner_id)], f"New task from {user.name}: {t.title}",
             [f"{user.name} gave you a task: {t.title}."] + ([f"Due {f['due_on']}."] if f.get("due_on") else []), "/tasks")
    db.commit()
    return back(request.headers.get("x-back", "/tasks"), request, "Task added.")


@router.post("/tasks/{tid}")
async def task_update(tid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    t = db.scalars(select(Task).where(Task.tenant_id == user.tenant_id, Task.id == tid)).first()
    if not t or not (t.owner_id == user.id or t.created_by == user.id or t.owner_id in team_ids(db, user)):
        raise HTTPException(404, "Not found.")
    if f.get("action") == "done":
        t.status, t.done_at = "done", now()
        if t.created_by and t.created_by != user.id:
            send([db.get(User, t.created_by)], f"Done: {t.title}", [f"{user.name} finished the task you gave: {t.title}."], "/tasks?show=given")
    elif f.get("action") == "reopen":
        t.status, t.done_at = "open", None
    db.commit()
    return back(f.get("next") if (f.get("next") or "").startswith("/") else "/tasks", request, "Updated.")


def remind_tasks(db: Session) -> int:
    """Task reminder agent: once a day, email each person their tasks that are due today or late."""
    today = _today()
    end_of_today = datetime.strptime(today, "%Y-%m-%d") + timedelta(days=1) - IST
    due = list(db.scalars(select(Task).where(Task.status == "open", Task.due_on < end_of_today, Task.reminded_on != today)))
    by_owner: dict[int, list[Task]] = {}
    for t in due:
        by_owner.setdefault(t.owner_id, []).append(t)
    for uid, items in by_owner.items():
        u = db.get(User, uid)
        if u and u.active:
            send([u], f"{len(items)} task(s) due today or late",
                 [f"• {t.title} (due {(t.due_on + IST):%d %b})" for t in items[:10]], "/tasks")
        for t in items:
            t.reminded_on = today
    return len(due)


# ====================================================================== Attendance & holidays
MODES = ["Office", "Field visit", "Work from home"]


@router.get("/attendance")
def attendance_me(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "self_service")
    today = _today()
    row = db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.user_id == user.id, Attendance.day == today)).first()
    month = today[:7]
    mine = list(db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.user_id == user.id,
                                                    Attendance.day.like(f"{month}-%")).order_by(Attendance.day.desc())))
    holidays = list(db.scalars(select(Holiday).where(Holiday.tenant_id == user.tenant_id, Holiday.day >= today).order_by(Holiday.day).limit(6)))
    return render(request, "erp/attendance.html", row=row, mine=mine, modes=MODES, holidays=holidays, today=today)


@router.post("/attendance")
async def attendance_mark(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "self_service")
    today = _today()
    row = db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.user_id == user.id, Attendance.day == today)).first()
    if f.get("action") == "in":
        if row:
            return back("/attendance", request, "You have already checked in today.")
        db.add(Attendance(tenant_id=user.tenant_id, user_id=user.id, day=today, check_in=now(),
                          mode=f.get("mode") if f.get("mode") in MODES else "Office", note=f.get("note", "")[:200]))
        msg = "Checked in. Have a good day!"
    elif f.get("action") == "out":
        if not row or row.check_out:
            return back("/attendance", request, "Check in first." if not row else "You have already checked out.", "error")
        row.check_out = now()
        msg = "Checked out. See you tomorrow!"
    else:
        msg = "Nothing changed."
    db.commit()
    return back(request.headers.get("x-back", "/attendance"), request, msg)


@router.get("/people/attendance")
def attendance_register(request: Request, month: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """HR: who came in, who was on leave, who was absent, for the month."""
    need_module(user, "people_admin")
    month = month if month and len(month) == 7 else _today()[:7]
    y, m = int(month[:4]), int(month[5:])
    start, end = _range(month)
    hols = {h.day for h in db.scalars(select(Holiday).where(Holiday.tenant_id == user.tenant_id, Holiday.day.like(f"{month}-%")))}
    last_day = min((end + IST - timedelta(seconds=1)).date(), (now() + IST).date())
    days = []
    d = datetime(y, m, 1).date()
    while d <= last_day:
        if d.weekday() != 6 and d.isoformat() not in hols:  # Sundays and holidays off
            days.append(d.isoformat())
        d += timedelta(days=1)
    rows = []
    att = {}
    for a in db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.day.like(f"{month}-%"))):
        att.setdefault(a.user_id, {})[a.day] = a
    leaves = list(db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "approved",
                                                        LeaveRequest.end_date >= start, LeaveRequest.start_date < end)))
    for p in _people(db, user):
        on_leave = set()
        for lr in leaves:
            if lr.user_id == p.id:
                cur = (lr.start_date + IST).date()
                while cur <= (lr.end_date + IST).date():
                    on_leave.add(cur.isoformat())
                    cur += timedelta(days=1)
        mine = att.get(p.id, {})
        present = sum(1 for dd in days if dd in mine)
        leave = sum(1 for dd in days if dd in on_leave and dd not in mine)
        late = sum(1 for dd in days if dd in mine and mine[dd].check_in and (mine[dd].check_in + IST).hour * 60 + (mine[dd].check_in + IST).minute > 9 * 60 + 45)
        rows.append({"u": p, "present": present, "leave": leave, "absent": max(0, len(days) - present - leave), "late": late,
                     "today": mine.get(_today())})
    rows.sort(key=lambda r: (r["u"].department.name if r["u"].department else "~", ROLE_RANK.get(r["u"].role, 9), r["u"].name))
    prev = f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"
    nxt = f"{y + (m == 12)}-{m % 12 + 1:02d}"
    return render(request, "erp/attendance_register.html", rows=rows, month=month, workdays=len(days), prev=prev, nxt=nxt,
                  month_label=datetime(y, m, 1).strftime("%B %Y"))


@router.get("/people/holidays")
def holidays_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "people_admin")
    hols = list(db.scalars(select(Holiday).where(Holiday.tenant_id == user.tenant_id).order_by(Holiday.day)))
    return render(request, "erp/holidays.html", hols=hols)


@router.post("/people/holidays")
async def holidays_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "people_admin")
    if f.get("delete"):
        h = db.scalars(select(Holiday).where(Holiday.tenant_id == user.tenant_id, Holiday.id == int(f["delete"]))).first()
        if h:
            db.delete(h)
    else:
        d = _date(f.get("day"))
        if not d or not f.get("name"):
            return back("/people/holidays", request, "Give the date and the name of the holiday.", "error")
        db.add(Holiday(tenant_id=user.tenant_id, day=f["day"], name=f["name"][:120]))
    db.commit()
    return back("/people/holidays", request, "Holiday list updated.")


# ====================================================================== Notice board
@router.get("/announcements")
def announcements(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    items = list(db.scalars(select(Announcement).where(Announcement.tenant_id == user.tenant_id).order_by(Announcement.created_at.desc()).limit(50)))
    names = {u.id: u.name for u in _people(db, user)}
    return render(request, "erp/announcements.html", items=items, names=names, can_post="announce" in modules_for(user))


@router.post("/announcements")
async def announce(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "announce")
    if f.get("delete"):
        a = db.scalars(select(Announcement).where(Announcement.tenant_id == user.tenant_id, Announcement.id == int(f["delete"]))).first()
        if a:
            db.delete(a)
            db.commit()
        return back("/announcements", request, "Removed.")
    if not f.get("title"):
        return back("/announcements", request, "Give it a title.", "error")
    days = int(f.get("days") or 14)
    db.add(Announcement(tenant_id=user.tenant_id, title=f["title"][:160], body=f.get("body", "")[:2000], posted_by=user.id,
                        show_until=now() + timedelta(days=max(1, min(days, 90)))))
    audit(db, request, user, "announcement", f["title"][:80])
    db.commit()
    return back("/announcements", request, "Posted. Everyone sees it on their Home page.")


def current_announcements(db: Session, tenant_id: int) -> list[Announcement]:
    return list(db.scalars(select(Announcement).where(Announcement.tenant_id == tenant_id, Announcement.show_until > now())
                           .order_by(Announcement.created_at.desc()).limit(3)))


# ====================================================================== Expense claims
CLAIM_KINDS = ["Travel & fuel", "Food (client meeting)", "Courier", "Phone & internet", "Office supplies", "Customer visit", "Other"]


def _claim_approver(db: Session, user: User) -> User | None:
    """Your manager (team lead or head). CXOs, and anyone whose line ends at the CEO, go to the Finance head."""
    a = approver_for(db, user)
    if a is None or a.role == "owner" or a.id == user.id:
        a = dept_head(db, user.tenant_id, "accounts")
    return a if a and a.id != user.id else None


@router.get("/claims")
def claims_mine(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "self_service")
    mine = list(db.scalars(select(ExpenseClaim).where(ExpenseClaim.tenant_id == user.tenant_id, ExpenseClaim.user_id == user.id)
                           .order_by(ExpenseClaim.created_at.desc())))
    return render(request, "erp/claims.html", mine=mine, kinds=CLAIM_KINDS, approver=_claim_approver(db, user), today=_today())


@router.post("/claims")
async def claim_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "self_service")
    try:
        amt = round(float(f.get("amount") or 0), 2)
    except ValueError:
        amt = 0
    if amt <= 0 or amt > 200000:
        return back("/claims", request, "Amount must be between ₹1 and ₹2,00,000.", "error")
    if f.get("category") not in CLAIM_KINDS:
        return back("/claims", request, "Choose what it was for.", "error")
    spent = _date(f.get("spent_on")) or now()
    if spent > now() + timedelta(days=1):
        return back("/claims", request, "The date can't be in the future.", "error")
    approver = _claim_approver(db, user)
    c = ExpenseClaim(tenant_id=user.tenant_id, user_id=user.id, spent_on=spent, category=f["category"], amount=amt,
                     description=f.get("description", "")[:300], bill_ref=f.get("bill_ref", "")[:80], approver_id=approver.id if approver else None)
    db.add(c)
    if approver:
        send([approver], f"Expense claim from {user.name}: ₹{amt:,.0f}", [f"{user.name} spent ₹{amt:,.2f} on {c.category}.", c.description or ""],
             "/approvals")
    db.commit()
    return back("/claims", request, f"Claim sent to {approver.name if approver else 'Finance'}.")


def claims_to_approve(db: Session, user: User) -> list[ExpenseClaim]:
    return list(db.scalars(select(ExpenseClaim).where(ExpenseClaim.tenant_id == user.tenant_id, ExpenseClaim.status == "pending",
                                                      ExpenseClaim.approver_id == user.id).order_by(ExpenseClaim.created_at)))


@router.post("/claims/{cid}")
async def claim_decide(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    c = db.scalars(select(ExpenseClaim).where(ExpenseClaim.tenant_id == user.tenant_id, ExpenseClaim.id == cid)).first()
    if not c or c.user_id == user.id:
        raise HTTPException(404, "Not found.")
    action = f.get("action")
    owner = db.get(User, c.user_id)
    if action in ("approve", "reject") and c.status == "pending":
        if c.approver_id != user.id:
            raise HTTPException(403, "This claim is waiting for someone else.")
        c.status, c.decided_by, c.note = ("approved" if action == "approve" else "rejected"), user.id, f.get("note", "")[:300]
        send([owner], f"Your expense claim was {c.status}", [f"₹{c.amount:,.2f} for {c.category}: {c.status} by {user.name}.", c.note or ""], "/claims")
        if c.status == "approved":
            send([dept_head(db, user.tenant_id, "accounts")], f"Claim to pay: {owner.name} ₹{c.amount:,.0f}", ["Approved by " + user.name + "."], "/finance/claims")
        back_to = "/approvals"
    elif action == "pay" and c.status == "approved":
        need_module(user, "finance")
        if not can_edit(user):
            raise HTTPException(403, "Read only.")
        c.status, c.paid_by, c.paid_ref = "paid", user.id, f.get("paid_ref", "")[:60]
        db.add(Expense(tenant_id=user.tenant_id, spent_on=c.spent_on, category="Staff reimbursements", vendor=owner.name,
                       description=f"{c.category}: {c.description}"[:300], amount=c.amount, gst_rate=0, gst_amount=0, created_by=user.id))
        send([owner], "Your expense claim was paid", [f"₹{c.amount:,.2f} for {c.category} was paid." + (f" Reference {c.paid_ref}." if c.paid_ref else "")], "/claims")
        back_to = "/finance/claims"
    else:
        raise HTTPException(400, "That can't be done now.")
    audit(db, request, user, f"claim_{action}", f"#{c.id} ₹{c.amount}")
    db.commit()
    return back(back_to, request, "Done.")


@router.get("/finance/claims")
def claims_finance(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "finance")
    items = list(db.scalars(select(ExpenseClaim).where(ExpenseClaim.tenant_id == user.tenant_id, ExpenseClaim.status.in_(["approved", "paid"]))
                            .order_by(ExpenseClaim.status, ExpenseClaim.created_at.desc()).limit(100)))
    return render(request, "erp/claims_finance.html", items=items)


# ====================================================================== Assets (IT & admin)
ASSET_KINDS = ["Laptop", "Desktop", "Phone", "Tablet", "Printer", "Two-wheeler", "Vehicle", "Weighing scale", "Billing machine", "Furniture", "Other"]


@router.get("/assets")
def assets_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "assets")
    items = list(db.scalars(select(Asset).where(Asset.tenant_id == user.tenant_id).order_by(Asset.status, Asset.tag)))
    value = sum(a.cost for a in items if a.status != "retired")
    return render(request, "erp/assets.html", items=items, people=_people(db, user), kinds=ASSET_KINDS, value=value)


@router.post("/assets")
async def asset_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "assets")
    if not can_edit(user):
        raise HTTPException(403, "Read only.")
    if f.get("id"):
        a = db.scalars(select(Asset).where(Asset.tenant_id == user.tenant_id, Asset.id == int(f["id"]))).first()
        if not a:
            raise HTTPException(404, "Not found.")
        holder = int(f["assigned_to"]) if f.get("assigned_to") else None
        if holder and not db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.id == holder)).first():
            raise HTTPException(404, "Not found.")
        a.assigned_to = holder
        a.status = f.get("status") if f.get("status") in ("in_use", "in_store", "repair", "retired") else a.status
        if holder and a.status == "in_store":
            a.status = "in_use"
        if not holder and a.status == "in_use":
            a.status = "in_store"
        msg = "Asset updated."
    else:
        if not f.get("name"):
            return back("/assets", request, "Give the asset a name.", "error")
        count = db.scalar(select(func.count()).select_from(Asset).where(Asset.tenant_id == user.tenant_id))
        try:
            cost = float(f.get("cost") or 0)
        except ValueError:
            cost = 0
        a = Asset(tenant_id=user.tenant_id, tag=f.get("tag") or f"AST-{count + 1:04d}", name=f["name"][:160],
                  kind=f.get("kind") if f.get("kind") in ASSET_KINDS else "Other", serial=f.get("serial", "")[:80],
                  bought_on=_date(f.get("bought_on")), cost=cost, note=f.get("note", "")[:300])
        db.add(a)
        msg = f"Asset {a.tag} added."
    audit(db, request, user, "asset_saved", a.name)
    db.commit()
    return back("/assets", request, msg)


def my_assets(db: Session, user: User) -> list[Asset]:
    return list(db.scalars(select(Asset).where(Asset.tenant_id == user.tenant_id, Asset.assigned_to == user.id, Asset.status != "retired")))


# ====================================================================== Suppliers & purchase orders
@router.get("/inventory/suppliers")
def suppliers(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "inventory")
    items = list(db.scalars(select(Supplier).where(Supplier.tenant_id == user.tenant_id).order_by(Supplier.active.desc(), Supplier.name)))
    spend = dict(db.execute(select(PurchaseRequest.supplier_id, func.sum(PurchaseRequest.est_cost))
                            .where(PurchaseRequest.tenant_id == user.tenant_id, PurchaseRequest.status.in_(["ordered", "received"]))
                            .group_by(PurchaseRequest.supplier_id)).all())
    return render(request, "erp/suppliers.html", items=items, spend=spend)


@router.post("/inventory/suppliers")
async def supplier_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "inventory")
    if not can_edit(user):
        raise HTTPException(403, "Read only.")
    if f.get("id"):
        s = db.scalars(select(Supplier).where(Supplier.tenant_id == user.tenant_id, Supplier.id == int(f["id"]))).first()
        if not s:
            raise HTTPException(404, "Not found.")
        if f.get("rating"):
            s.rating = max(0, min(5, int(f["rating"])))
        if f.get("action") == "toggle":
            s.active = not s.active
        db.commit()
        return back("/inventory/suppliers", request, "Supplier updated.")
    if not f.get("name"):
        return back("/inventory/suppliers", request, "Give the supplier's name.", "error")
    gst = (f.get("gstin") or "").strip().upper()
    if gst and len(gst) != 15:
        return back("/inventory/suppliers", request, "A GSTIN has 15 characters.", "error")
    db.add(Supplier(tenant_id=user.tenant_id, name=f["name"][:160], contact_person=f.get("contact_person", "")[:120], phone=f.get("phone", "")[:30],
                    email=f.get("email", "").strip().lower()[:160], gstin=gst, city=f.get("city", "")[:80], supplies=f.get("supplies", "")[:300],
                    payment_terms=int(f.get("payment_terms") or 30)))
    db.commit()
    return back("/inventory/suppliers", request, "Supplier added.")


@router.post("/inventory/purchases/{pid}/order")
async def purchase_order(pid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """After approval: choose the supplier and rate, and send them a purchase order (PO) by email."""
    f = await read_form(request)
    need_module(user, "inventory")
    if not can_edit(user):
        raise HTTPException(403, "Read only.")
    pr = db.scalars(select(PurchaseRequest).where(PurchaseRequest.tenant_id == user.tenant_id, PurchaseRequest.id == pid)).first()
    if not pr or pr.status != "approved":
        raise HTTPException(404, "Not found.")
    sup = db.scalars(select(Supplier).where(Supplier.tenant_id == user.tenant_id, Supplier.id == int(f.get("supplier_id") or 0))).first()
    if not sup:
        return back("/inventory/purchases", request, "Choose a supplier first (add them in Suppliers).", "error")
    try:
        rate = float(f.get("rate") or 0)
    except ValueError:
        rate = 0
    if rate <= 0:
        return back("/inventory/purchases", request, "Give the agreed rate per unit.", "error")
    total = round(rate * pr.qty, 2)
    t = db.get(Tenant, user.tenant_id)
    fy = financial_year(now() + IST)
    n = db.scalar(select(func.count()).select_from(PurchaseRequest).where(PurchaseRequest.tenant_id == t.id, PurchaseRequest.po_number.like(f"PO/{fy}/%")))
    pr.po_number, pr.supplier_id, pr.vendor, pr.rate, pr.status = f"PO/{fy}/{n + 1:04d}", sup.id, sup.name, rate, "ordered"
    pr.ordered_at, pr.expected_on = now(), _date(f.get("expected_on")) or now() + timedelta(days=5)
    if total > pr.est_cost * 1.1 and pr.est_cost:
        send([dept_head(db, t.id, "accounts")], f"{pr.po_number} is above the approved cost",
             [f"Approved about ₹{pr.est_cost:,.0f}; ordered for ₹{total:,.0f} from {sup.name}."], "/inventory/purchases", kind="alert")
    pr.est_cost = total
    if sup.email:
        p = db.get(Product, pr.product_id)
        html = render_email("invoice", sup.contact_person or sup.name,
                            [f"Please supply the items below against our purchase order {pr.po_number}.",
                             f"Deliver by {(pr.expected_on + IST):%d %b %Y} to {t.name}. Payment within {sup.payment_terms} days of delivery and your GST invoice."],
                            details=[("PO number", pr.po_number), ("Item", p.name if p else "—"), ("Quantity", f"{pr.qty:g} {p.unit if p else ''}"),
                                     ("Rate", f"₹{rate:,.2f}"), ("Total before GST", f"₹{total:,.2f}")],
                            sign_off_team=f"{user.name}, Procurement, {t.name}")
        send_email(sup.email, f"Purchase order {pr.po_number} from {t.name}", html, reply_to=user.email)
    audit(db, request, user, "po_sent", f"{pr.po_number} to {sup.name} ₹{total:,.0f}")
    db.commit()
    return back("/inventory/purchases", request, f"{pr.po_number} sent to {sup.name}." if sup.email else f"{pr.po_number} made. {sup.name} has no email; share it by phone.")


# ====================================================================== Exports for Tally / the CA
@router.get("/finance/export")
def export_page(request: Request, user: User = Depends(current_user)):
    need_module(user, "finance")
    return render(request, "erp/export.html", month=_today()[:7])


@router.get("/finance/export/{kind}.csv")
def export_csv(kind: str, month: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "finance")
    if kind not in ("sales", "receipts", "expenses") or len(month) != 7:
        raise HTTPException(404, "Not found.")
    start, end = _range(month)
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "sales":
        w.writerow(["Voucher type", "Date", "Invoice no", "Party", "Party GSTIN", "Place of supply", "Taxable", "CGST", "SGST", "IGST", "Total", "Status"])
        for i in db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.issued_on >= start, Invoice.issued_on < end).order_by(Invoice.issued_on)):
            w.writerow(["Sales", f"{(i.issued_on + IST):%d-%m-%Y}", i.number, i.customer_name, i.customer_gstin, i.customer_state,
                        f"{i.taxable:.2f}", f"{i.cgst:.2f}", f"{i.sgst:.2f}", f"{i.igst:.2f}", f"{i.total:.2f}", i.status])
    elif kind == "receipts":
        w.writerow(["Voucher type", "Date", "Invoice no", "Party", "Mode", "Reference", "Amount"])
        rows = db.execute(select(Payment, Invoice).join(Invoice, Invoice.id == Payment.invoice_id)
                          .where(Payment.tenant_id == user.tenant_id, Payment.received_on >= start, Payment.received_on < end).order_by(Payment.received_on))
        for p, i in rows:
            w.writerow(["Receipt", f"{(p.received_on + IST):%d-%m-%Y}", i.number, i.customer_name, p.mode, p.reference, f"{p.amount:.2f}"])
    else:
        w.writerow(["Voucher type", "Date", "Ledger", "Party", "Party GSTIN", "Description", "Amount", "GST %", "GST", "Total"])
        for e in db.scalars(select(Expense).where(Expense.tenant_id == user.tenant_id, Expense.spent_on >= start, Expense.spent_on < end).order_by(Expense.spent_on)):
            w.writerow(["Purchase" if e.gst_amount else "Payment", f"{(e.spent_on + IST):%d-%m-%Y}", e.category, e.vendor, e.vendor_gstin, e.description,
                        f"{e.amount:.2f}", f"{e.gst_rate:g}", f"{e.gst_amount:.2f}", f"{e.amount + e.gst_amount:.2f}"])
    audit(db, request, user, "export", f"{kind} {month}")
    db.commit()
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{kind}-{month}.csv"'})
