"""Helpdesk (employee asks another team) and the Approvals centre (everything waiting for my yes/no)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..agents import helpdesk_agent
from ..agents.base import log
from ..db import get_db
from ..models import (AgentEvent, ChangeRequest, Department, EmployeeProfile, LeaveRequest, PurchaseRequest, Ticket,
                      TicketMessage, User)
from ..security import (DEPT_KINDS, audit, current_user, dept_kind, modules_for, overseen_kinds, scoped_events)
from ..services import vault
from ..services.notify import send
from ..web import back, read_form, render

router = APIRouter()
PURCHASE_LIMIT_HEAD = 50000  # above this the CFO approves (the CEO never has to)


def _ticket_stmt(user: User):
    stmt = select(Ticket).where(Ticket.tenant_id == user.tenant_id)
    kinds = overseen_kinds(user) if user.role == "cxo" else ({dept_kind(user)} - {None})
    conds = [Ticket.raised_by == user.id, Ticket.assigned_to == user.id]
    if kinds:
        conds.append(Ticket.dept_kind.in_(kinds))
    return stmt.where(or_(*conds))


def _get_ticket(db: Session, user: User, tid: int) -> Ticket:
    t = db.scalars(_ticket_stmt(user).where(Ticket.id == tid)).first()
    if not t:
        raise HTTPException(404, "Not found.")
    return t


def _is_team(user: User, t: Ticket) -> bool:
    return t.assigned_to == user.id or dept_kind(user) == t.dept_kind or \
        (user.role == "cxo" and t.dept_kind in overseen_kinds(user))


@router.get("/helpdesk")
def helpdesk(request: Request, view: str = "mine", db: Session = Depends(get_db), user: User = Depends(current_user)):
    db.commit()
    helpdesk_agent.escalate_overdue(db, user.tenant_id)
    db.commit()
    mine = list(db.scalars(select(Ticket).where(Ticket.tenant_id == user.tenant_id, Ticket.raised_by == user.id)
                           .order_by(Ticket.updated_at.desc())))
    queue = [t for t in db.scalars(_ticket_stmt(user).order_by(Ticket.updated_at.desc()).limit(300)) if _is_team(user, t) and t.raised_by != user.id]
    return render(request, "helpdesk/list.html", mine=mine, queue=queue, view=view if queue else "mine",
                  cats=list(helpdesk_agent.CATEGORIES.keys()), kinds=DEPT_KINDS)


@router.post("/helpdesk")
async def helpdesk_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    if not f.get("subject") or not f.get("body"):
        return back("/helpdesk", request, "Write what you need help with.", "error")
    cat = f.get("category") if f.get("category") in helpdesk_agent.CATEGORIES else "Other"
    t = Ticket(tenant_id=user.tenant_id, subject=f["subject"][:200], category=cat, raised_by=user.id,
               priority="high" if f.get("urgent") == "on" else "normal")
    db.add(t)
    db.flush()
    db.add(TicketMessage(tenant_id=user.tenant_id, ticket_id=t.id, author_id=user.id, body=f["body"][:6000]))
    log(db, user.tenant_id, "Main agent", "New helpdesk request", f"#{t.id} from {user.name}. Ask Router agent.",
        handover="main → router", target_type="ticket", target_id=t.id)
    helpdesk_agent.route(db, t, f["body"])
    helpdesk_agent.suggest_answer(db, t, f["body"], user)
    db.commit()
    dept = db.get(Department, t.department_id) if t.department_id else None
    return back(f"/helpdesk/{t.id}", request, f"Sent to {dept.name if dept else 'the right team'}. You'll get an email when they reply.")


@router.get("/helpdesk/{tid}")
def ticket_view(tid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    t = _get_ticket(db, user, tid)
    team = _is_team(user, t)
    msgs = [m for m in db.scalars(select(TicketMessage).where(TicketMessage.ticket_id == t.id).order_by(TicketMessage.created_at))
            if team or not m.internal]
    people = {u.id: u for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    teammates = [u for u in people.values() if t.department_id and u.department_id == t.department_id and u.active]
    depts = list(db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)))
    return render(request, "helpdesk/ticket.html", t=t, msgs=msgs, team=team, people=people, teammates=teammates, depts=depts)


@router.post("/helpdesk/{tid}")
async def ticket_act(tid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    t = _get_ticket(db, user, tid)
    team = _is_team(user, t)
    action = f.get("action", "reply")
    if action == "reply" and f.get("body"):
        internal = team and f.get("internal") == "on"
        db.add(TicketMessage(tenant_id=t.tenant_id, ticket_id=t.id, author_id=user.id, body=f["body"][:6000], internal=internal))
        if team and not internal and t.raised_by != user.id:
            t.status = "waiting" if f.get("resolve") != "on" else "resolved"
            send([t.raiser], f"Reply on your request #{t.id}: {t.subject[:60]}", [f"{user.name} replied:", f["body"][:500]], f"/helpdesk/{t.id}",
                 kind="case")
        elif t.raised_by == user.id:
            t.status = "open"
            if t.assignee:
                send([t.assignee], f"{user.name} replied on #{t.id}", [f["body"][:500]], f"/helpdesk/{t.id}", kind="case")
        if f.get("resolve") == "on" and (team or t.raised_by == user.id):
            t.status = "resolved"
    elif action == "assign" and team:
        who = db.scalars(select(User).where(User.tenant_id == t.tenant_id, User.id == int(f.get("user_id") or 0))).first()
        if who:
            t.assigned_to, t.status = who.id, "in_progress"
            send([who], f"Request #{t.id} assigned to you", [f"{user.name} gave you: {t.subject}"], f"/helpdesk/{t.id}", kind="case")
    elif action == "move" and team:
        d = db.scalars(select(Department).where(Department.tenant_id == t.tenant_id, Department.id == int(f.get("department_id") or 0))).first()
        if d:
            t.department_id, t.dept_kind, t.assigned_to = d.id, d.kind, None
            t.confidential = d.kind == "payroll"
            log(db, t.tenant_id, "Person", "Request moved", f"#{t.id} → {d.name} by {user.name}", target_type="ticket", target_id=t.id)
            helpdesk_agent.route(db, t, "")
            db.commit()
            return back("/helpdesk", request, f"Moved to {d.name}.")
    elif action == "status" and team and f.get("status") in ("open", "in_progress", "waiting", "resolved"):
        t.status = f["status"]
    db.commit()
    return back(f"/helpdesk/{t.id}", request, "Saved.")


# ------------------------------------------------------------------ Approvals centre
@router.get("/approvals")
def approvals(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    from .people import _can_decide
    mods = modules_for(user)
    if "approvals" not in mods:
        raise HTTPException(403, "Approvals are handled by the teams: HR for leave, Payroll for bank changes, Procurement and the CFO for purchases.")
    leave = [lr for lr in db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "pending"))
             if _can_decide(db, user, lr)]
    events = list(db.scalars(scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id,
                                                                              AgentEvent.status == "needs_approval")))) \
        if user.role in ("cxo", "dept_head") else []
    changes = list(db.scalars(select(ChangeRequest).where(ChangeRequest.tenant_id == user.tenant_id, ChangeRequest.status == "pending"))) \
        if "payroll" in mods else []
    purchases = []
    if "inventory" in mods or "finance" in mods or user.role == "cxo":
        for pr in db.scalars(select(PurchaseRequest).where(PurchaseRequest.tenant_id == user.tenant_id, PurchaseRequest.status == "pending")):
            if _can_approve_purchase(db, user, pr):
                purchases.append(pr)
    from .erp_extra import claims_to_approve
    claims = claims_to_approve(db, user)
    total = len(leave) + len(events) + len(changes) + len(purchases) + len(claims)
    return render(request, "helpdesk/approvals.html", leave=leave, events=events, changes=changes, purchases=purchases, total=total, claims=claims,
                  limit=PURCHASE_LIMIT_HEAD)


def _big_purchase_approvers(db: Session, tenant_id: int) -> str:
    """Above the Procurement head's limit: the CFO (a CXO who looks after Finance or Procurement), else the Finance head."""
    cxos = db.scalars(select(User).where(User.tenant_id == tenant_id, User.role == "cxo", User.active.is_(True))).all()
    return "cxo" if any({"accounts", "procurement"} & overseen_kinds(c) for c in cxos) else "accounts_head"


def _can_approve_purchase(db: Session, user: User, pr: PurchaseRequest) -> bool:
    """The CEO doesn't approve purchases: Procurement head up to the limit, the CFO above it."""
    if pr.raised_by == user.id:
        return False
    if pr.est_cost <= PURCHASE_LIMIT_HEAD:
        return user.role == "dept_head" and dept_kind(user) == "procurement"
    if _big_purchase_approvers(db, user.tenant_id) == "cxo":
        return user.role == "cxo" and bool({"accounts", "procurement"} & overseen_kinds(user))
    return user.role == "dept_head" and dept_kind(user) == "accounts"


@router.post("/approvals/change/{cid}")
async def decide_change(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    if "payroll" not in modules_for(user):
        raise HTTPException(403, "Only Payroll can approve bank or tax detail changes.")
    cr = db.scalars(select(ChangeRequest).where(ChangeRequest.tenant_id == user.tenant_id, ChangeRequest.id == cid,
                                                ChangeRequest.status == "pending")).first()
    if not cr or cr.user_id == user.id:
        raise HTTPException(404, "Not found.")
    approve = f.get("decision") == "approve"
    if approve and cr.kind == "bank":
        data = vault.open_(cr.payload_enc) or {}
        prof = db.scalars(select(EmployeeProfile).where(EmployeeProfile.user_id == cr.user_id)).first() or \
            EmployeeProfile(tenant_id=cr.tenant_id, user_id=cr.user_id)
        prof.bank_name, prof.bank_ifsc = data.get("bank_name", "")[:80], data.get("bank_ifsc", "")[:20].upper()
        prof.bank_account_enc = vault.seal(data.get("account", ""))
        db.add(prof)
    cr.status, cr.decided_by = ("approved" if approve else "rejected"), user.id
    cr.payload_enc = ""  # don't keep a second copy of the bank number
    audit(db, request, user, f"change_{cr.status}", f"{cr.user.name}: {cr.summary}")
    db.commit()
    send([cr.user], f"Your {cr.kind} details change was {cr.status}", [f"{user.name} {cr.status} your request: {cr.summary}."], "/me/profile",
         kind="changed" if approve else "alert")
    return back("/approvals", request, f"Change {cr.status}.")
