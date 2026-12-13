"""Lead agent: duplicate check, explainable score, stage (new → nurturing → MQL → SQL)."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Contact, Lead, Tenant
from ..services.scoring import score_lead, stage_for
from .base import log, tenant_setting

NAME = "Lead agent"


def find_duplicate(db: Session, contact: Contact) -> Contact | None:
    conds = []
    if contact.email:
        conds.append(Contact.email == contact.email)
    if contact.phone:
        conds.append(Contact.phone == contact.phone)
    if not conds:
        return None
    return db.scalars(select(Contact).where(Contact.tenant_id == contact.tenant_id, Contact.id != contact.id,
                                            Contact.deleted_at.is_(None), or_(*conds))).first()


def ensure_lead(db: Session, contact: Contact, fresh: bool = False) -> Lead:
    """fresh=True: the contact was just added (the lead row may already exist from the form) — run the new-lead checks."""
    lead = db.scalars(select(Lead).where(Lead.contact_id == contact.id)).first()
    if lead and not fresh:
        return lead
    if not lead:
        lead = Lead(tenant_id=contact.tenant_id, contact_id=contact.id, owner_id=contact.owner_id, stage="new", signals=[])
        db.add(lead)
        db.flush()
    dup = find_duplicate(db, contact)
    if dup:
        log(db, contact.tenant_id, NAME, "Possible duplicate",
            f"{contact.full_name} has the same phone or email as {dup.full_name} (#{dup.id}). Kept both; please merge if same person.",
            handover="lead → main", target_type="lead", target_id=lead.id)
    else:
        log(db, contact.tenant_id, NAME, "Lead created", f"{contact.full_name} — no duplicate found.",
            handover="lead → main", target_type="lead", target_id=lead.id)
    return lead


def rescore(db: Session, tenant: Tenant, lead: Lead, new_signals: list[str] | None = None) -> tuple[str, str]:
    signals = list(lead.signals or [])
    for s in new_signals or []:
        if s not in signals:
            signals.append(s)
    lead.signals = signals
    contact = db.get(Contact, lead.contact_id)
    old_stage, old_score = lead.stage, lead.score
    lead.score, lead.score_reasons = score_lead(contact, lead, signals)
    if not lead.stage_locked:
        lead.stage = stage_for(lead.score, lead.stage, tenant_setting(tenant, "mql_score", 50), tenant_setting(tenant, "sql_score", 75))
    if lead.score != old_score or lead.stage != old_stage:
        log(db, tenant.id, NAME, "Scored lead",
            f"{contact.full_name}: {old_score} → {lead.score}, stage {old_stage.upper()} → {lead.stage.upper()}. " + "; ".join(lead.score_reasons),
            handover="lead → main", target_type="lead", target_id=lead.id)
    return old_stage, lead.stage
