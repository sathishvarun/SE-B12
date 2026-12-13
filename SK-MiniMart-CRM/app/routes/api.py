"""JSON endpoints: Quick help chat, Voice desk turns, WhatsApp webhook, website lead form."""
import json
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import orchestrator, voice_agent
from ..config import settings
from ..db import get_db
from ..models import Activity, Contact, Lead, Message, Tenant, User
from ..security import audit, client_ip, get_scoped, optional_user, rate_limited
from ..services import voice_commands, whatsapp
from ..services.assistant import answer
from ..services.scoring import is_tamil

router = APIRouter()


async def _json(request: Request) -> dict:
    try:
        data = await request.json()
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(400, "Bad request.")
    return data if isinstance(data, dict) else {}


def _check_header_csrf(request: Request):
    tok = request.headers.get("x-csrf-token", "")
    if not request.session.get("csrf") or not secrets.compare_digest(request.session.get("csrf", ""), tok):
        raise HTTPException(403, "Please refresh the page and try again.")


@router.post("/api/chat")
async def chat(request: Request, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    _check_header_csrf(request)
    if rate_limited(f"chat:{user.id if user else client_ip(request)}", 30 if user else 10, 300):
        raise HTTPException(429, "Too many questions in a short time. Please wait a few minutes.")
    data = await _json(request)
    q = str(data.get("q", "")).strip()
    if not q:
        raise HTTPException(400, "Type a question.")
    if user:
        tenant = db.get(Tenant, user.tenant_id)
    else:
        tenant = db.scalars(select(Tenant).where(Tenant.slug == "sk-mini-mart")).first() or db.scalars(select(Tenant)).first()
    email = str(data.get("email", ""))[:160]
    result = answer(db, tenant, user, q, str(data.get("page", ""))[:200], email if "@" in email else "")
    db.commit()
    return result


@router.post("/api/voice/turn")
async def voice_turn(request: Request, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    _check_header_csrf(request)
    if not user:
        raise HTTPException(401, "Please sign in again.")
    data = await _json(request)
    lead = get_scoped(db, Lead, int(data.get("lead_id") or 0), user)
    tenant = db.get(Tenant, user.tenant_id)
    said = str(data.get("text", ""))[:1000]
    if not said:
        return {"reply": voice_agent.opening_line(tenant.name, lead.contact.first_name, data.get("lang") == "ta-IN")}
    return {"reply": voice_agent.reply_turn(tenant.name, lead.contact.first_name, said), "tamil": is_tamil(said)}


@router.post("/api/voice/save")
async def voice_save(request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                     user: User | None = Depends(optional_user)):
    _check_header_csrf(request)
    if not user or user.role == "viewer":
        raise HTTPException(403, "Not allowed.")
    data = await _json(request)
    lead = get_scoped(db, Lead, int(data.get("lead_id") or 0), user)
    transcript = str(data.get("transcript", ""))[:20000]
    if not transcript.strip():
        raise HTTPException(400, "Nothing was said.")
    act = Activity(tenant_id=user.tenant_id, kind="call", subject=f"Voice desk call with {lead.contact.full_name}", contact_id=lead.contact_id,
                   lead_id=lead.id, body=transcript, status="done", owner_id=user.id, by_agent="Voice agent",
                   duration_min=int(data.get("minutes") or 0))
    db.add(act)
    db.commit()
    background.add_task(orchestrator.on_call_completed, act.id)
    return {"ok": True, "url": f"/contacts/{lead.contact_id}"}


# ------------------------------------------------------------------ Voice assistant (speak instead of typing)
@router.post("/api/voice/understand")
async def voice_understand(request: Request, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    """Step 1: what the person said → a filled form to check. Changes nothing."""
    _check_header_csrf(request)
    if not user:
        raise HTTPException(401, "Please sign in again.")
    if rate_limited(f"voice:{user.id}", 40, 300):
        raise HTTPException(429, "Too many voice requests in a short time. Please wait a few minutes.")
    data = await _json(request)
    return voice_commands.understand(db, user, str(data.get("text", "")))


@router.post("/api/voice/do")
async def voice_do(request: Request, background: BackgroundTasks, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    """Step 2: the person checked the form and said yes. Every field is checked again with the normal role rules."""
    _check_header_csrf(request)
    if not user:
        raise HTTPException(401, "Please sign in again.")
    if rate_limited(f"voice-do:{user.id}", 20, 300):
        raise HTTPException(429, "Too many voice actions in a short time. Please wait a few minutes.")
    data = await _json(request)
    intent = str(data.get("intent", ""))
    fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    try:
        out = voice_commands.do(db, user, intent, fields, str(data.get("text", ""))[:600])
    except voice_commands.VoiceError as e:
        db.rollback()
        raise HTTPException(400, str(e))
    audit(db, request, user, f"voice_{intent}", str(data.get("text", ""))[:200])
    db.commit()
    if out.get("contact_id"):
        background.add_task(orchestrator.on_contact_created, out.pop("contact_id"))
    return {"ok": True, **out}


# ------------------------------------------------------------------ WhatsApp Cloud API webhook
@router.get("/webhooks/whatsapp")
def wa_verify(request: Request):
    p = request.query_params
    if settings.WHATSAPP_VERIFY_TOKEN and p.get("hub.mode") == "subscribe" and \
            secrets.compare_digest(p.get("hub.verify_token", ""), settings.WHATSAPP_VERIFY_TOKEN):
        return PlainTextResponse(p.get("hub.challenge", ""))
    raise HTTPException(403, "Forbidden")


@router.post("/webhooks/whatsapp")
async def wa_inbound(request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    raw = await request.body()
    if not whatsapp.valid_signature(raw, request.headers.get("x-hub-signature-256")):
        raise HTTPException(403, "Bad signature")
    tenant = db.scalars(select(Tenant).where(Tenant.slug == settings.WHATSAPP_TENANT_SLUG)).first()
    if not tenant:
        return {"ok": True}
    body = json.loads(raw or b"{}")
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            names = {c.get("wa_id"): c.get("profile", {}).get("name", "") for c in value.get("contacts", [])}
            for m in value.get("messages", []):
                if m.get("type") != "text":
                    continue
                wa_id = m.get("from", "")
                digits = wa_id[-10:]
                contact = db.scalars(select(Contact).where(Contact.tenant_id == tenant.id, Contact.deleted_at.is_(None),
                                                           Contact.phone.like(f"%{digits}"))).first()
                if not contact:
                    owner = _new_contact_owner(db, tenant.id)
                    full = (names.get(wa_id) or "WhatsApp contact").split(" ", 1)
                    # Writing to us first counts as consent to reply on WhatsApp
                    contact = Contact(tenant_id=tenant.id, first_name=full[0][:80], last_name=(full[1] if len(full) > 1 else "")[:80],
                                      phone="+" + wa_id, source="whatsapp", owner_id=owner.id if owner else None, consent_whatsapp=True,
                                      consent_note="Messaged us first on WhatsApp", language="ta" if is_tamil(m["text"]["body"]) else "en")
                    db.add(contact)
                    db.flush()
                    db.add(Lead(tenant_id=tenant.id, contact_id=contact.id, owner_id=contact.owner_id, signals=[]))
                msg = Message(tenant_id=tenant.id, channel="whatsapp", direction="in", contact_id=contact.id,
                              body=m["text"]["body"][:4000], status="received")
                db.add(msg)
                db.commit()
                background.add_task(orchestrator.on_inbound_message, msg.id)
    return {"ok": True}


# ------------------------------------------------------------------ Website lead form
@router.post("/webhooks/lead/{slug}")
async def website_lead(slug: str, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    if rate_limited(f"leadform:{client_ip(request)}", 10, 600):
        raise HTTPException(429, "Too many requests.")
    tenant = db.scalars(select(Tenant).where(Tenant.slug == slug, Tenant.status == "active")).first()
    data = await _json(request)
    key = (tenant.settings or {}).get("intake_key", "") if tenant else ""
    if not tenant or not key or not secrets.compare_digest(key, str(data.get("key", ""))):
        raise HTTPException(403, "Forbidden")
    first = str(data.get("first_name", "")).strip()[:80]
    if not first or ("@" not in str(data.get("email", "")) and not data.get("phone")):
        raise HTTPException(400, "Name and email or phone are needed.")
    owner = _new_contact_owner(db, tenant.id)
    c = Contact(tenant_id=tenant.id, first_name=first, last_name=str(data.get("last_name", ""))[:80], email=str(data.get("email", "")).lower()[:160],
                phone=str(data.get("phone", ""))[:30], city=str(data.get("city", ""))[:80], business_type=str(data.get("business_type", ""))[:80],
                source="website", owner_id=owner.id if owner else None, consent_email=bool(data.get("consent_email")),
                consent_whatsapp=bool(data.get("consent_whatsapp")), consent_note="Website form")
    db.add(c)
    db.flush()
    db.add(Lead(tenant_id=tenant.id, contact_id=c.id, owner_id=c.owner_id, interest=str(data.get("message", ""))[:240], signals=[]))
    db.commit()
    background.add_task(orchestrator.on_contact_created, c.id)
    return {"ok": True}


def _new_contact_owner(db, tenant_id: int):
    """New enquiries go to the Sales head (the CEO only if there's no Sales head yet)."""
    from ..security import department_head
    _, head = department_head(db, tenant_id, "sales")
    return head if head and head.active else db.scalars(select(User).where(User.tenant_id == tenant_id, User.role == "owner")).first()
