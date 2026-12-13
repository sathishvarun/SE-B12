"""Stock agent: watches stock levels and raises purchase requests for approval when an item runs low."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Product, PurchaseRequest, Tenant
from ..services.notify import dept_head, send
from .base import log

NAME = "Stock agent"


def suggested_qty(p: Product) -> float:
    return max(1.0, round((p.monthly_need or p.reorder_level) + p.reorder_level - p.stock))


def check(db: Session, tenant_id: int | None = None) -> int:
    stmt = select(Product).where(Product.active.is_(True), Product.reorder_level > 0, Product.stock <= Product.reorder_level)
    if tenant_id:
        stmt = stmt.where(Product.tenant_id == tenant_id)
    made = 0
    for p in db.scalars(stmt).all():
        tenant = db.get(Tenant, p.tenant_id)
        if tenant.agents_paused:
            continue
        open_pr = db.scalars(select(PurchaseRequest).where(PurchaseRequest.product_id == p.id,
                                                          PurchaseRequest.status.in_(["pending", "approved"]))).first()
        if open_pr:
            continue
        qty = suggested_qty(p)
        pr = PurchaseRequest(tenant_id=p.tenant_id, product_id=p.id, qty=qty, est_cost=round(qty * (p.cost or p.price * 0.8), 2),
                             reason=f"Stock {p.stock:g} is at or below the reorder level {p.reorder_level:g}; about {p.monthly_need:g} needed a month.",
                             by_agent=NAME)
        db.add(pr)
        db.flush()
        log(db, p.tenant_id, NAME, "Asked to buy stock", f"{p.name}: {qty:g} {p.unit} (≈ ₹{pr.est_cost:,.0f}) — waiting for approval.",
            handover="stock → main → procurement", target_type="purchase", target_id=pr.id)
        send([dept_head(db, p.tenant_id, "procurement")], f"Stock running low: {p.name}", [pr.reason, f"Suggested order: {qty:g} {p.unit}."],
             "/approvals", kind="alert")
        made += 1
    return made
