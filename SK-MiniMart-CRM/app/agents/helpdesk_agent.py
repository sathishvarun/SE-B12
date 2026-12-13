"""Helpdesk agents: connect any employee to the right team inside the company.

  Router agent  — reads the request, picks the team (Payroll, Finance, Legal, IT, HR, Procurement, Contact management),
                  sets priority and due time, and assigns the least-busy person in that team.
  Answer agent  — looks in the help pages; if there is a clear answer it replies straight away (the ticket stays open).
  SLA agent     — anything past its due time is escalated to that team's head.
Every step goes through the Main agent's log, like the sales agents.
"""
import re
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Department, Ticket, TicketMessage, User, now
from ..services import llm
from ..services.knowledge import search
from ..services.notify import send
from .base import log

CATEGORIES = {
    "Salary & payslip": ("payroll", True),
    "Bank / tax details": ("payroll", True),
    "Leave & attendance": ("hr", False),
    "HR policy question": ("hr", False),
    "Reimbursement & expenses": ("accounts", False),
    "Invoice & payment": ("accounts", False),
    "Contract & legal": ("legal", False),
    "Laptop, email & access": ("it", False),
    "Stock & purchase": ("procurement", False),
    "Customer data": ("contacts", False),
    "Other": ("", False),
}
KEYWORDS = [
    ("Salary & payslip", r"salary|payslip|pay slip|credited|deduction|\bpf\b|esi|tds|சம்பளம்"),
    ("Bank / tax details", r"bank|ifsc|account number|\bpan\b|form 16|uan"),
    ("Leave & attendance", r"leave|attendance|holiday|lop|விடுப்பு|லீவ்"),
    ("Reimbursement & expenses", r"reimburse|claim|expense|bill|travel allowance"),
    ("Invoice & payment", r"invoice|gst|payment from|customer paid|receipt"),
    ("Contract & legal", r"contract|agreement|nda|legal|notice|lease|court"),
    ("Laptop, email & access", r"laptop|password|login|email|wifi|printer|access|computer|system"),
    ("Stock & purchase", r"stock|purchase|vendor|order|inventory|godown"),
    ("Customer data", r"duplicate|customer data|contact details|consent"),
    ("HR policy question", r"policy|appraisal|joining|resign|hr|insurance"),
]
URGENT = r"urgent|not received|not credited|immediately|asap|today|blocked|அவசரம்"
SLA_HOURS = {"high": 4, "normal": 24, "low": 72}
NAME = "Router agent"


def classify(text: str) -> str:
    t = text.lower()
    for cat, pattern in KEYWORDS:
        # whole words only ("please" must not match "lease")
        if re.search(r"(?<![a-z])(?:" + pattern + r")", t):
            return cat
    ai = llm.generate("Pick the one best category for this employee request. Reply with the category name only. Categories: "
                      + ", ".join(c for c in CATEGORIES if c != "Other"), data=text[:600], fast=True, max_tokens=12)
    if ai:
        for c in CATEGORIES:
            if c.lower() in ai.lower():
                return c
    return "HR policy question"


def _least_busy(db: Session, tenant_id: int, dept: Department) -> User | None:
    members = list(db.scalars(select(User).where(User.tenant_id == tenant_id, User.department_id == dept.id, User.active.is_(True))))
    if not members:
        return db.get(User, dept.head_user_id) if dept.head_user_id else None
    load = dict(db.execute(select(Ticket.assigned_to, func.count()).where(Ticket.tenant_id == tenant_id, Ticket.status != "resolved")
                           .group_by(Ticket.assigned_to)).all())
    workers = [m for m in members if m.id != dept.head_user_id] or members
    return min(workers, key=lambda m: (load.get(m.id, 0), m.id))


def route(db: Session, ticket: Ticket, text: str) -> None:
    if ticket.category not in CATEGORIES or ticket.category == "Other":
        ticket.category = classify(ticket.subject + " " + text)
    kind, confidential = CATEGORIES[ticket.category]
    kind = kind or "hr"
    ticket.dept_kind, ticket.confidential = kind, confidential
    ticket.priority = "high" if re.search(URGENT, (ticket.subject + " " + text).lower()) else ticket.priority
    ticket.sla_due = now() + timedelta(hours=SLA_HOURS.get(ticket.priority, 24))
    dept = db.scalars(select(Department).where(Department.tenant_id == ticket.tenant_id, Department.kind == kind)).first()
    if dept:
        ticket.department_id = dept.id
        person = _least_busy(db, ticket.tenant_id, dept)
        ticket.assigned_to = person.id if person else None
    db.flush()
    who = db.get(User, ticket.assigned_to) if ticket.assigned_to else None
    log(db, ticket.tenant_id, NAME, "Routed request",
        f"#{ticket.id} '{ticket.subject[:60]}' → {dept.name if dept else kind} · {ticket.priority} priority · with {who.name if who else 'team'}",
        handover="main → router → main", target_type="ticket", target_id=ticket.id)
    if who:
        send([who], f"New request #{ticket.id} for {dept.name if dept else 'your team'}: {ticket.subject[:60]}",
             [f"From {ticket.raiser.name}.", f"Priority: {ticket.priority}. Please reply by {(ticket.sla_due + timedelta(hours=5, minutes=30)):%d %b, %I:%M %p}."],
             f"/helpdesk/{ticket.id}", kind="case")


def suggest_answer(db: Session, ticket: Ticket, text: str, asker: User) -> None:
    docs = search(ticket.subject + " " + text, asker)
    if not docs:
        return
    body = re.sub(r"^#+\s*", "", docs[0]["text"], flags=re.M).strip()[:600]
    db.add(TicketMessage(tenant_id=ticket.tenant_id, ticket_id=ticket.id, by_agent="Answer agent",
                         body=f"While the team looks at this, here's what the help pages say:\n\n{body}"))
    log(db, ticket.tenant_id, "Answer agent", "Suggested an answer", f"#{ticket.id} from '{docs[0]['heading']}'",
        handover="answer → main", target_type="ticket", target_id=ticket.id)


def escalate_overdue(db: Session, tenant_id: int | None = None) -> int:
    stmt = select(Ticket).where(Ticket.status.in_(["open", "in_progress"]), Ticket.escalated.is_(False), Ticket.sla_due < now())
    if tenant_id:
        stmt = stmt.where(Ticket.tenant_id == tenant_id)
    n = 0
    for t in db.scalars(stmt).all():
        t.escalated, t.priority = True, "high"
        dept = db.get(Department, t.department_id) if t.department_id else None
        head = db.get(User, dept.head_user_id) if dept and dept.head_user_id else None
        log(db, t.tenant_id, "SLA agent", "Escalated late request", f"#{t.id} '{t.subject[:60]}' is past its due time → {head.name if head else 'head'}",
            handover="sla → main → head", target_type="ticket", target_id=t.id)
        if head:
            send([head], f"Late request #{t.id}: {t.subject[:60]}", ["This request is past its due time. Please check it."], f"/helpdesk/{t.id}")
        n += 1
    return n
