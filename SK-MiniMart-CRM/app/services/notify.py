"""Automatic emails to the right people up the hierarchy."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Department, User
from .mailer import render_email, send_email


def dept_head(db: Session, tenant_id: int, kind: str) -> User | None:
    d = db.scalars(select(Department).where(Department.tenant_id == tenant_id, Department.kind == kind)).first()
    return db.get(User, d.head_user_id) if d and d.head_user_id else None


def manager_of(db: Session, user: User) -> User | None:
    return db.get(User, user.manager_id) if user.manager_id else None


def approver_for(db: Session, user: User) -> User | None:
    """Who approves this person's requests: their manager, else their department head, else the CEO."""
    m = manager_of(db, user)
    if m and m.active:
        return m
    if user.department and user.department.head_user_id and user.department.head_user_id != user.id:
        return db.get(User, user.department.head_user_id)
    return db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.role == "owner", User.id != user.id)).first()


def send(people: list[User | None], subject: str, lines: list[str], link: str, details=None, kind: str = "alert", exclude: int | None = None):
    seen = set()
    for p in people:
        if not p or not p.active or p.id in seen or p.id == exclude:
            continue
        seen.add(p.id)
        send_email(p.email, subject, render_email(kind, p.name.split()[0], lines, details=details,
                                                  button=("Open in SK Mini Mart CRM", settings.BASE_URL + link)))


def new_customer(db: Session, actor: User, what: str, name: str, link: str):
    """A rep added a new account or contact: their manager and the Sales head hear about it."""
    send([manager_of(db, actor), dept_head(db, actor.tenant_id, "sales")],
         f"New {what} added by {actor.name}: {name}",
         [f"{actor.name} added a new {what}, {name}. The agents have started on it."], link,
         details=[("Added by", actor.name), ("What", what.capitalize()), ("Name", name)], kind="invite", exclude=actor.id)


def sale_won(db: Session, actor: User, opp_name: str, amount: float, link: str):
    """A deal was won: it goes up to the manager and Sales head, and to Accounts to invoice."""
    send([manager_of(db, actor), dept_head(db, actor.tenant_id, "sales"), dept_head(db, actor.tenant_id, "accounts")],
         f"Deal won by {actor.name}: {opp_name}",
         [f"{actor.name} closed {opp_name}.", "Accounts: please raise the invoice from Finance › Invoices."], link,
         details=[("Amount", f"₹{amount:,.0f}"), ("Won by", actor.name)], kind="changed", exclude=actor.id)
