"""Meeting agent: picks a free slot for the lead owner, sends the invite (.ics) and a WhatsApp reminder."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Activity, Contact, Lead, Message, Tenant, User, now
from ..services import calendar
from ..services.mailer import render_email, send_email
from .base import log

NAME = "Meeting agent"


def already_booked(db: Session, lead: Lead) -> Activity | None:
    return db.scalars(select(Activity).where(Activity.lead_id == lead.id, Activity.kind == "meeting",
                                             Activity.status == "open", Activity.due_at > now())).first()


def book(db: Session, tenant: Tenant, lead: Lead, mode: str = "Google Meet", when_utc: datetime | None = None,
         by_user: User | None = None) -> Activity:
    contact = db.get(Contact, lead.contact_id)
    owner = db.get(User, lead.owner_id) if lead.owner_id else None
    busy = list(db.scalars(select(Activity.due_at).where(Activity.tenant_id == tenant.id, Activity.kind == "meeting",
                                                         Activity.owner_id == lead.owner_id, Activity.status == "open",
                                                         Activity.due_at.is_not(None))))
    start = when_utc or calendar.next_free_slot(busy, now())
    subject = f"{tenant.name} × {contact.full_name} — quick call"
    location = {"In person": "At your place / our office", "Phone call": "We will call your mobile"}.get(mode, f"{mode} link will be shared")
    act = Activity(tenant_id=tenant.id, kind="meeting", subject=subject, contact_id=contact.id, lead_id=lead.id,
                   due_at=start, duration_min=30, mode=mode, owner_id=lead.owner_id,
                   by_agent="" if by_user else NAME,
                   body=f"Booked {'by ' + by_user.name if by_user else 'automatically because the lead became sales-ready'}.")
    db.add(act)
    db.flush()

    when_text = calendar.fmt_ist(start)
    organizer = owner.email if owner else settings.MAIL_SALES_FROM
    ics = calendar.ics_invite(subject, start, 30, settings.MAIL_SALES_FROM, contact.email or organizer, location,
                              f"Short call with {owner.name if owner else tenant.name} about your requirement.")
    status = "failed"
    if contact.email and contact.consent_email:
        html_body = render_email("meeting", contact.first_name,
                                 [f"We've set up a short call with you. If the time doesn't suit, just reply and we'll move it."],
                                 details=[("When", when_text + " (India time)"), ("How", mode), ("With", owner.name if owner else tenant.name)],
                                 sign_off_team=f"Team {tenant.name}")
        status = send_email(contact.email, f"Call fixed: {when_text}", html_body, from_addr=settings.MAIL_SALES_FROM,
                            from_name=tenant.name, attachments=[("invite.ics", ics, "text/calendar")])
        db.add(Message(tenant_id=tenant.id, channel="email", direction="out", contact_id=contact.id, to_address=contact.email,
                       subject=f"Call fixed: {when_text}", body=f"Meeting invite · {mode} · {when_text}", status=status, by_agent=NAME))
    if owner:
        send_email(owner.email, f"New meeting: {contact.full_name}, {when_text}",
                   render_email("meeting", owner.name.split()[0], [f"The Meeting agent booked a {mode} with {contact.full_name}."],
                                details=[("When", when_text), ("Lead score", str(lead.score))],
                                button=("Open lead", f"{settings.BASE_URL}/leads/{lead.id}")),
                   attachments=[("invite.ics", ics, "text/calendar")])
    log(db, tenant.id, NAME, "Booked meeting", f"{mode} with {contact.full_name} on {when_text}. Invite: {status.replace('_', ' ')}.",
        handover="meeting → main", target_type="lead", target_id=lead.id)
    return act
