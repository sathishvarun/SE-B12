"""Deal agent: turns sales-ready leads into opportunities and guards discounts."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Contact, Lead, Opportunity, Tenant, User
from .base import alert, log, tenant_setting

NAME = "Deal agent"
STAGE_PROB = {"qualify": 20, "proposal": 50, "negotiation": 70, "won": 100, "lost": 0}


def open_opportunity(db: Session, tenant: Tenant, lead: Lead, amount: float | None = None) -> Opportunity:
    existing = db.scalars(select(Opportunity).where(Opportunity.lead_id == lead.id)).first()
    if existing:
        return existing
    contact = db.get(Contact, lead.contact_id)
    opp = Opportunity(tenant_id=tenant.id, lead_id=lead.id, contact_id=contact.id, account_id=contact.account_id,
                      name=f"{contact.account.name if contact.account else contact.full_name} — {lead.interest or 'new order'}"[:160],
                      amount=amount if amount is not None else (lead.budget or 0), owner_id=lead.owner_id, stage="qualify",
                      probability=STAGE_PROB["qualify"])
    db.add(opp)
    lead.stage = "opportunity"
    db.flush()
    log(db, tenant.id, NAME, "Opened opportunity", f"{opp.name} · ₹{opp.amount:,.0f}", handover="deal → main",
        target_type="opportunity", target_id=opp.id)
    return opp


def request_discount(db: Session, tenant: Tenant, opp: Opportunity, pct: float, by: User | None) -> str:
    limit = float(tenant_setting(tenant, "discount_limit", 10))
    if pct <= limit:
        opp.discount_pct = pct
        log(db, tenant.id, NAME, "Discount applied", f"{pct:.0f}% on {opp.name} (within the {limit:.0f}% limit).",
            handover="deal → main", target_type="opportunity", target_id=opp.id)
        return "applied"
    log(db, tenant.id, NAME, "Discount needs approval",
        f"{pct:.0f}% asked on {opp.name} (₹{opp.amount:,.0f}). Limit is {limit:.0f}%.",
        handover="deal → main → owner", target_type="opportunity", target_id=opp.id, status="needs_approval",
        payload={"kind": "discount", "pct": pct, "by": by.id if by else None})
    alert(db, tenant.id, f"Approval needed: {pct:.0f}% discount", [f"{opp.name} is asking for {pct:.0f}% off. Your limit is {limit:.0f}%."],
          f"/opportunities/{opp.id}")
    return "needs_approval"
