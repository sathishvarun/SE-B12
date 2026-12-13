"""Reach-out agent: writes and sends email / WhatsApp, only to people who said yes (consent)."""
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Contact, Lead, Message, Tenant
from ..services import llm, whatsapp
from ..services.mailer import render_email, send_email
from ..services.scoring import is_tamil
from .base import log

NAME = "Reach-out agent"


def deliver(db: Session, tenant: Tenant, contact: Contact, channel: str, subject: str, text: str,
            agent: str = NAME, user_id: int | None = None) -> Message:
    """Send one message, record it on the contact's timeline. Blocks if no consent."""
    consent = contact.consent_email if channel == "email" else contact.consent_whatsapp
    address = contact.email if channel == "email" else contact.phone
    msg = Message(tenant_id=tenant.id, channel=channel, direction="out", contact_id=contact.id, to_address=address,
                  subject=subject, body=text, by_agent=agent if not user_id else "", by_user_id=user_id)
    if not address:
        msg.status = "failed"
    elif not consent:
        msg.status = "blocked_no_consent"
    elif channel == "email":
        paras = [p for p in text.split("\n\n") if p.strip()]
        html_body = render_email("followup", contact.first_name, paras, sign_off_team=f"Team {tenant.name}")
        msg.status = send_email(address, subject, html_body, from_addr=settings.MAIL_SALES_FROM, from_name=tenant.name)
    else:
        msg.status = whatsapp.send_text(address, text)
    db.add(msg)
    db.flush()
    return msg


def intro_text(tenant: Tenant, contact: Contact) -> tuple[str, str]:
    if contact.language == "ta":
        return (f"{tenant.name} — வணக்கம்",
                f"வணக்கம் {contact.first_name},\n\n{tenant.name}-ஐ தொடர்பு கொண்டதற்கு நன்றி. "
                "உங்களுக்கு என்ன பொருட்கள், எவ்வளவு அளவு தேவை என்று சொன்னால், சரியான விலைப்பட்டியலை அனுப்புகிறோம்.\n\n"
                "இந்த மெயிலுக்கே பதில் அனுப்பலாம், அல்லது WhatsApp-ல் பேசலாம்.")
    return (f"Thanks for reaching {tenant.name}",
            f"Thanks for getting in touch with {tenant.name}. Tell us what you need and roughly how much, "
            "and we'll send the right price list.\n\nYou can reply to this mail, or message us on WhatsApp if that's easier.")


def compose_reply(tenant: Tenant, contact: Contact, lead: Lead | None, inbound: str) -> str:
    tamil = is_tamil(inbound) or contact.language == "ta"
    ai = llm.generate(
        f"Write a short, warm WhatsApp/email reply (max 70 words) from the sales team of {tenant.name}, a business in Tamil Nadu. "
        f"Reply in {'Tamil' if tamil else 'English'}. If they asked about price, say the team will send a price list today. "
        "If they want to meet or talk, say we can fix a short call. Do not promise discounts or delivery dates. "
        "Do not invent product names or prices.",
        data=f"Customer name: {contact.first_name}\nTheir message: {inbound}",
    )
    if ai:
        return ai
    t = inbound.lower()
    if tamil:
        if any(w in t for w in ("விலை", "ரேட்", "எவ்வளவு", "quotation", "rate")):
            return f"வணக்கம் {contact.first_name}, நன்றி! இன்றே விலைப்பட்டியலை அனுப்புகிறோம். அளவு (எத்தனை யூனிட்) சொன்னால் சரியான விலை தர முடியும்."
        return f"வணக்கம் {contact.first_name}, உங்கள் மெசேஜ் கிடைத்தது. எங்கள் குழு விரைவில் உங்களைத் தொடர்பு கொள்ளும். நன்றி!"
    if any(w in t for w in ("price", "rate", "quote", "quotation", "cost", "how much")):
        return f"Hi {contact.first_name}, thanks! We'll send the price list today. If you tell us the quantity you need, we can give you an exact quote."
    if any(w in t for w in ("meet", "call", "talk", "visit")):
        return f"Hi {contact.first_name}, happy to talk. We'll send you a time for a short call shortly."
    return f"Hi {contact.first_name}, thanks for your message. Someone from our team will get back to you soon."


def reply_to_inbound(db: Session, tenant: Tenant, contact: Contact, lead: Lead | None, inbound: Message) -> Message:
    text = compose_reply(tenant, contact, lead, inbound.body)
    out = deliver(db, tenant, contact, inbound.channel, f"Re: {inbound.subject or tenant.name}", text)
    log(db, tenant.id, NAME, f"Replied on {'WhatsApp' if inbound.channel == 'whatsapp' else 'email'}",
        f"To {contact.full_name}: \"{text[:160]}\" — status: {out.status.replace('_', ' ')}",
        handover="reach-out → main", target_type="contact", target_id=contact.id)
    return out
