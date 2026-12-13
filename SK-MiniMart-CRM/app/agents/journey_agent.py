"""Journey agent (Marketing Cloud 'Journey Builder' style): sends each step on its day, to consented contacts only."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Contact, Journey, JourneyEnrollment, Lead, Segment, Template, Tenant, now
from .base import log
from .reachout_agent import deliver

NAME = "Journey agent"


def segment_contacts(db: Session, segment: Segment) -> list[Contact]:
    rules = segment.rules or {}
    stmt = select(Contact).where(Contact.tenant_id == segment.tenant_id, Contact.deleted_at.is_(None))
    if rules.get("city"):
        stmt = stmt.where(Contact.city.ilike(rules["city"]))
    if rules.get("language"):
        stmt = stmt.where(Contact.language == rules["language"])
    if rules.get("business_type"):
        stmt = stmt.where(Contact.business_type.ilike(f"%{rules['business_type']}%"))
    contacts = list(db.scalars(stmt))
    if rules.get("stage") or rules.get("min_score"):
        leads = {l.contact_id: l for l in db.scalars(select(Lead).where(Lead.tenant_id == segment.tenant_id))}
        out = []
        for c in contacts:
            lead = leads.get(c.id)
            if not lead:
                continue
            if rules.get("stage") and lead.stage != rules["stage"]:
                continue
            if rules.get("min_score") and lead.score < int(rules["min_score"]):
                continue
            out.append(c)
        contacts = out
    return contacts


def enroll(db: Session, journey: Journey, contact: Contact) -> bool:
    exists = db.scalars(select(JourneyEnrollment).where(JourneyEnrollment.journey_id == journey.id,
                                                        JourneyEnrollment.contact_id == contact.id)).first()
    if exists:
        return False
    first_day = (journey.steps or [{"day": 0}])[0].get("day", 0)
    db.add(JourneyEnrollment(tenant_id=journey.tenant_id, journey_id=journey.id, contact_id=contact.id,
                             step_index=0, next_at=now() + timedelta(days=first_day)))
    return True


def start(db: Session, journey: Journey) -> int:
    journey.status = "running"
    count = 0
    if journey.segment_id:
        seg = db.get(Segment, journey.segment_id)
        for c in segment_contacts(db, seg):
            count += enroll(db, journey, c)
    log(db, journey.tenant_id, NAME, "Journey started", f"{journey.name}: {count} contacts enrolled.", handover="journey → main",
        target_type="journey", target_id=journey.id)
    return count


def run_due(db: Session, tenant_id: int | None = None) -> int:
    stmt = select(JourneyEnrollment).where(JourneyEnrollment.done.is_(False), JourneyEnrollment.next_at <= now())
    if tenant_id:
        stmt = stmt.where(JourneyEnrollment.tenant_id == tenant_id)
    sent = 0
    for en in db.scalars(stmt).all():
        journey = db.get(Journey, en.journey_id)
        tenant = db.get(Tenant, en.tenant_id)
        if journey.status != "running" or tenant.agents_paused or tenant.status != "active":
            continue
        contact = db.get(Contact, en.contact_id)
        steps = journey.steps or []
        if en.step_index >= len(steps) or not contact or contact.deleted_at or contact.agent_paused:
            en.done = True
            continue
        step = steps[en.step_index]
        tpl = db.get(Template, step.get("template_id")) if step.get("template_id") else None
        if tpl and tpl.tenant_id == tenant.id:
            body = tpl.body.replace("{first_name}", contact.first_name).replace("{company}", tenant.name)
            subject = tpl.subject.replace("{first_name}", contact.first_name).replace("{company}", tenant.name)
            msg = deliver(db, tenant, contact, step.get("channel", tpl.channel), subject, body, agent=NAME)
            sent += msg.status in ("sent", "outbox")
        en.step_index += 1
        if en.step_index >= len(steps):
            en.done = True
        else:
            gap = steps[en.step_index].get("day", 0) - step.get("day", 0)
            en.next_at = now() + timedelta(days=max(gap, 0))
    if sent and tenant_id:
        log(db, tenant_id, NAME, "Journey steps sent", f"{sent} messages sent.", handover="journey → main")
    return sent
