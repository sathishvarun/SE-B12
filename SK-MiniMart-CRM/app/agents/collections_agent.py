"""Collections agent: politely reminds customers about overdue invoices and tells the team when a customer keeps not paying.

Rules: one reminder a week at most, four reminders in all. After the third, the salesperson who owns the
account and the Finance head are told so a person can call. Paused customers and paused companies are skipped.
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Account, Contact, Invoice, Tenant, User, now
from ..services.mailer import render_email, send_email
from ..services.notify import dept_head, send
from .base import log

NAME = "Collections agent"
GAP_DAYS = 7
MAX_REMINDERS = 4


def _contact_for(db: Session, inv: Invoice) -> Contact | None:
    if not inv.account_id:
        return None
    return db.scalars(select(Contact).where(Contact.tenant_id == inv.tenant_id, Contact.account_id == inv.account_id,
                                            Contact.email != "", Contact.deleted_at.is_(None))
                      .order_by(Contact.id)).first()


def remind(db: Session, inv: Invoice, by: str = NAME) -> str:
    """Send one reminder for this invoice. Returns 'sent', 'no_email' or 'paused'."""
    tenant = db.get(Tenant, inv.tenant_id)
    c = _contact_for(db, inv)
    if not c:
        return "no_email"
    if c.agent_paused and by == NAME:
        return "paused"
    days = max(0, (now() - inv.due_on).days) if inv.due_on else 0
    tamil = c.language == "ta"
    paras = ([f"இன்வாய்ஸ் {inv.number} க்கான ₹{inv.balance:,.2f} இன்னும் வரவில்லை. ஏற்கனவே செலுத்தியிருந்தால், இந்த மெயிலை விட்டுவிடுங்கள்."]
             if tamil else
             [f"This is a gentle reminder that ₹{inv.balance:,.2f} on invoice {inv.number} is still open"
              + (f", {days} day(s) after the due date." if days else "."),
              "If you have already paid, please ignore this mail, or reply with the payment reference so we can match it."])
    html = render_email("invoice", c.first_name, paras,
                        details=[("Invoice", inv.number), ("Amount due", f"₹{inv.balance:,.2f}"),
                                 ("Due date", inv.due_on.strftime("%d %b %Y") if inv.due_on else "—")],
                        sign_off_team=f"Accounts team, {tenant.name}")
    send_email(c.email, f"Payment reminder: invoice {inv.number}", html)
    inv.last_reminder_at = now()
    inv.reminders_sent = (inv.reminders_sent or 0) + 1
    log(db, inv.tenant_id, by if by != NAME else NAME, "Sent payment reminder",
        f"{inv.number} to {c.full_name}: ₹{inv.balance:,.0f} open (reminder {inv.reminders_sent}).", target_type="invoice", target_id=inv.id)
    if inv.reminders_sent == 3:
        acc = db.get(Account, inv.account_id)
        owner = db.get(User, acc.owner_id) if acc and acc.owner_id else None
        send([owner, dept_head(db, inv.tenant_id, "accounts")], f"Please call {inv.customer_name} about {inv.number}",
             [f"{inv.customer_name} has had 3 reminders and ₹{inv.balance:,.0f} is still open.", "A phone call usually works better now."],
             f"/finance/invoices/{inv.id}", kind="alert")
    return "sent"


def check(db: Session, tenant_id: int | None = None) -> int:
    cutoff = now() - timedelta(days=GAP_DAYS)
    stmt = select(Invoice).where(Invoice.status == "issued", Invoice.due_on < now(), Invoice.reminders_sent < MAX_REMINDERS)
    if tenant_id:
        stmt = stmt.where(Invoice.tenant_id == tenant_id)
    sent = 0
    for inv in db.scalars(stmt).all():
        if inv.balance <= 0 or (inv.last_reminder_at and inv.last_reminder_at > cutoff):
            continue
        if db.get(Tenant, inv.tenant_id).agents_paused:
            continue
        if remind(db, inv) == "sent":
            sent += 1
    return sent
