"""Agent control room, run log and approvals."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agents.base import log
from ..db import get_db
from ..models import AgentEvent, Contact, Opportunity, Tenant, User
from ..security import audit, current_user, dept_kind, modules_for, overseen_kinds, scoped_events
from ..services import llm, whatsapp
from ..config import settings
from ..web import back, read_form, render

router = APIRouter(prefix="/agents")

TEAM = [
    ("Lead agent", "Turns contacts into leads, checks duplicates, scores them and sets MQL / SQL.", ["Duplicate checker", "Scorer", "Stage setter"]),
    ("Reach-out agent", "Writes and sends email and WhatsApp replies in the contact's language.", ["Writer", "Sender", "Consent checker"]),
    ("Meeting agent", "Finds a free slot for the lead owner, sends the invite, reminds both sides.", ["Slot finder", "Invite sender", "Reminder"]),
    ("Voice agent", "Helps on calls (speech to text, reply, text to speech) and writes the summary.", ["Listener", "Reply brain", "Summary writer"]),
    ("Deal agent", "Opens opportunities and guards discounts above the company limit.", ["Opportunity opener", "Discount guard"]),
    ("Journey agent", "Sends Marketing journey steps on the right day to consented contacts.", ["Step scheduler", "Sender"]),
    ("Router agent", "Sends every helpdesk request to the right team and the least-busy person in it.", ["Topic reader", "Team picker", "Due-time setter"]),
    ("Answer agent", "Replies at once from the help pages while the team looks at a request.", ["Help search", "Reply writer"]),
    ("SLA agent", "Escalates requests that pass their due time to the team head.", ["Clock watcher", "Escalator"]),
    ("Stock agent", "Raises a purchase request for approval when an item drops to its reorder level.", ["Stock watcher", "Order sizer"]),
]


@router.get("")
def control_room(request: Request, agent: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    mods = modules_for(user)
    if "agents" not in mods and "agents_view" not in mods:
        raise HTTPException(403, "Your role doesn't include the agent area.")
    tenant = db.get(Tenant, user.tenant_id)
    base = scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id))
    sub = base.subquery()
    counts = dict(db.execute(select(sub.c.agent, func.count()).group_by(sub.c.agent)).all())
    stmt = base
    if agent:
        stmt = stmt.where(AgentEvent.agent == agent)
    events = list(db.scalars(stmt.order_by(AgentEvent.created_at.desc(), AgentEvent.id.desc()).limit(150)))
    pending = list(db.scalars(scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id,
                              AgentEvent.status == "needs_approval")).order_by(AgentEvent.created_at.desc())))
    return render(request, "agents/control.html", tenant=tenant, team=TEAM, counts=counts, events=events, pending=pending, agent=agent,
                  ai=llm.status(), wa=whatsapp.connected(), mail=bool(settings.SMTP_HOST), can_manage=user.role in ("owner", "admin"),
                  can_decide=user.role in ("cxo", "dept_head"))


@router.post("/pause")
async def pause(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    if user.role not in ("owner", "admin"):
        raise HTTPException(403, "Only the Owner or Admin can pause all agents.")
    tenant = db.get(Tenant, user.tenant_id)
    tenant.agents_paused = f.get("pause") == "1"
    log(db, tenant.id, "Main agent", "All agents paused" if tenant.agents_paused else "All agents resumed", f"By {user.name}")
    audit(db, request, user, "agents_paused" if tenant.agents_paused else "agents_resumed")
    db.commit()
    return back("/agents", request, "All agents paused." if tenant.agents_paused else "Agents are running again.")


@router.post("/approvals/{eid}")
async def decide(eid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    if user.role not in ("cxo", "dept_head"):
        raise HTTPException(403, "Only a department head or CXO can decide.")
    ev = db.scalars(scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id, AgentEvent.id == eid,
                                             AgentEvent.status == "needs_approval"))).first()
    if not ev:
        raise HTTPException(404, "Not found.")
    approve = f.get("decision") == "approve"
    kind = (ev.payload or {}).get("kind")
    tenant = db.get(Tenant, user.tenant_id)
    if kind == "discount":
        if approve and not ((user.role == "dept_head" and dept_kind(user) == "sales") or
                            (user.role == "cxo" and "sales" in overseen_kinds(user))):
            raise HTTPException(403, "Only the Sales head or the COO can approve discounts above the limit.")
        opp = db.scalars(select(Opportunity).where(Opportunity.tenant_id == tenant.id, Opportunity.id == ev.target_id)).first()
        if opp and approve:
            opp.discount_pct = float(ev.payload.get("pct", 0))
        text = f"{'Approved' if approve else 'Rejected'} {ev.payload.get('pct', 0):.0f}% discount on {opp.name if opp else 'deal'}"
    elif kind == "upset":
        contact = db.scalars(select(Contact).where(Contact.tenant_id == tenant.id, Contact.id == ev.target_id)).first()
        if contact and approve:
            contact.agent_paused = False
        text = f"Upset customer {'handled; agents resumed' if approve else 'handled; agents stay paused'} for {contact.full_name if contact else 'contact'}"
    else:
        text = "Decision recorded"
    ev.status = "approved" if approve else "rejected"
    ev.decided_by = user.id
    log(db, tenant.id, "Person", text, f"By {user.name}", target_type=ev.target_type, target_id=ev.target_id)
    audit(db, request, user, "approval", text)
    db.commit()
    dest = f.get("back", "/agents")
    dest = dest if dest.startswith("/") and not dest.startswith("//") else "/agents"
    return back(dest, request, text + ".")
