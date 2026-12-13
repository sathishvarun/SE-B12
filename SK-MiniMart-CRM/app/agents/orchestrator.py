"""Main agent: every event comes here first. It decides which sub agent acts, one at a time, and logs each handover."""
from sqlalchemy import select

from ..db import session_scope
from ..models import Activity, Contact, Journey, Lead, Message, Tenant
from ..services.scoring import is_negative, signals_from_text
from . import deal_agent, journey_agent, lead_agent, meeting_agent, reachout_agent, voice_agent
from .base import alert, log

NAME = "Main agent"


def _paused(tenant: Tenant, contact: Contact | None = None) -> bool:
    return tenant.agents_paused or tenant.status != "active" or bool(contact and contact.agent_paused)


def on_contact_created(contact_id: int) -> None:
    with session_scope() as db:
        contact = db.get(Contact, contact_id)
        if not contact:
            return
        tenant = db.get(Tenant, contact.tenant_id)
        log(db, tenant.id, NAME, "New contact", f"{contact.full_name} from {contact.source}. Sending to Lead agent.",
            handover="main → lead", target_type="contact", target_id=contact.id)
        lead = lead_agent.ensure_lead(db, contact, fresh=True)
        lead_agent.rescore(db, tenant, lead)
        if _paused(tenant, contact):
            log(db, tenant.id, NAME, "Agents paused", "Nothing sent.", target_type="contact", target_id=contact.id)
            return
        if contact.consent_email and contact.email:
            log(db, tenant.id, NAME, "Hand over", "Ask Reach-out agent to send the welcome mail.", handover="main → reach-out",
                target_type="contact", target_id=contact.id)
            subject, text = reachout_agent.intro_text(tenant, contact)
            msg = reachout_agent.deliver(db, tenant, contact, "email", subject, text)
            log(db, tenant.id, reachout_agent.NAME, "Sent welcome mail", f"To {contact.full_name}: {msg.status.replace('_', ' ')}.",
                handover="reach-out → main", target_type="contact", target_id=contact.id)
        for journey in db.scalars(select(Journey).where(Journey.tenant_id == tenant.id, Journey.status == "running",
                                                        Journey.auto_enroll_new.is_(True))):
            if journey_agent.enroll(db, journey, contact):
                log(db, tenant.id, NAME, "Added to journey", f"{contact.full_name} → {journey.name}", handover="main → journey",
                    target_type="contact", target_id=contact.id)
        _after_stage_change(db, tenant, lead)


def on_inbound_message(message_id: int) -> None:
    with session_scope() as db:
        msg = db.get(Message, message_id)
        contact = db.get(Contact, msg.contact_id) if msg and msg.contact_id else None
        if not msg or not contact:
            return
        tenant = db.get(Tenant, msg.tenant_id)
        log(db, tenant.id, NAME, f"New {'WhatsApp' if msg.channel == 'whatsapp' else 'email'} message", f"From {contact.full_name}: \"{msg.body[:140]}\"",
            handover="main → lead", target_type="contact", target_id=contact.id)
        lead = lead_agent.ensure_lead(db, contact)
        if is_negative(msg.body):
            contact.agent_paused = True
            log(db, tenant.id, NAME, "Upset customer — paused", f"{contact.full_name} sounds upset. Agents stopped for this contact; a person must reply.",
                target_type="contact", target_id=contact.id, status="needs_approval", payload={"kind": "upset", "message_id": msg.id})
            alert(db, tenant.id, f"Please reply yourself: {contact.full_name} is upset",
                  [f"Message: \"{msg.body[:300]}\"", "The agents have stopped messaging this contact until you resume them."],
                  f"/contacts/{contact.id}", dept_kind="support")
            return
        sig = signals_from_text(msg.body) + [f"{msg.channel}_reply"]
        lead_agent.rescore(db, tenant, lead, sig)
        if _paused(tenant, contact):
            return
        log(db, tenant.id, NAME, "Hand over", "Ask Reach-out agent to reply.", handover="main → reach-out",
            target_type="contact", target_id=contact.id)
        reachout_agent.reply_to_inbound(db, tenant, contact, lead, msg)
        _after_stage_change(db, tenant, lead)


def on_call_completed(activity_id: int) -> None:
    with session_scope() as db:
        act = db.get(Activity, activity_id)
        if not act or not act.lead_id:
            return
        tenant = db.get(Tenant, act.tenant_id)
        lead = db.get(Lead, act.lead_id)
        log(db, tenant.id, NAME, "Call finished", "Ask Voice agent for the summary.", handover="main → voice",
            target_type="lead", target_id=lead.id)
        summary, signals = voice_agent.summarize(act.body)
        act.body = act.body + "\n\n— Summary —\n" + summary
        log(db, tenant.id, voice_agent.NAME, "Call summary", summary[:400], handover="voice → main", target_type="lead", target_id=lead.id)
        lead_agent.rescore(db, tenant, lead, signals)
        _after_stage_change(db, tenant, lead)


def _after_stage_change(db, tenant: Tenant, lead: Lead) -> None:
    """When a lead becomes sales-ready, book a meeting automatically (once)."""
    contact = db.get(Contact, lead.contact_id)
    if lead.stage == "sql" and not _paused(tenant, contact) and not meeting_agent.already_booked(db, lead):
        log(db, tenant.id, NAME, "Lead is sales-ready", f"{contact.full_name} reached {lead.score}. Ask Meeting agent to book a call.",
            handover="main → meeting", target_type="lead", target_id=lead.id)
        mode = (tenant.settings or {}).get("default_meeting_mode", "Google Meet")
        meeting_agent.book(db, tenant, lead, mode=mode)


def convert_to_opportunity(lead_id: int, amount: float | None = None) -> int | None:
    with session_scope() as db:
        lead = db.get(Lead, lead_id)
        tenant = db.get(Tenant, lead.tenant_id)
        log(db, tenant.id, NAME, "Convert lead", "Ask Deal agent to open an opportunity.", handover="main → deal",
            target_type="lead", target_id=lead.id)
        return deal_agent.open_opportunity(db, tenant, lead, amount).id


def run_journeys() -> int:
    with session_scope() as db:
        return journey_agent.run_due(db)
