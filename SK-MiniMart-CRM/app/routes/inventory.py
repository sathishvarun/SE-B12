"""Inventory: stock levels, stock in/out, purchase requests with approvals."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import stock_agent
from ..agents.base import log
from ..db import get_db
from ..models import Expense, Product, PurchaseRequest, StockMove, User
from ..security import audit, can_edit, current_user, modules_for, need_module
from ..services.notify import send
from ..web import back, read_form, render
from .helpdesk import PURCHASE_LIMIT_HEAD, _can_approve_purchase

router = APIRouter(prefix="/inventory")


@router.get("")
def stock(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "inventory")
    items = list(db.scalars(select(Product).where(Product.tenant_id == user.tenant_id).order_by(Product.name)))
    low = [p for p in items if p.reorder_level and p.stock <= p.reorder_level]
    value = sum(p.stock * (p.cost or 0) for p in items)
    return render(request, "inventory/stock.html", items=items, low=low, value=value, suggested={p.id: stock_agent.suggested_qty(p) for p in low})


@router.post("")
async def stock_move(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "inventory")
    if not can_edit(user):
        raise HTTPException(403, "Your role is read only.")
    p = db.scalars(select(Product).where(Product.tenant_id == user.tenant_id, Product.id == int(f.get("product_id") or 0))).first()
    if not p:
        raise HTTPException(404, "Not found.")
    if f.get("action") == "levels":
        try:
            p.reorder_level, p.monthly_need, p.cost = float(f.get("reorder_level") or 0), float(f.get("monthly_need") or 0), float(f.get("cost") or 0)
        except ValueError:
            return back("/inventory", request, "Numbers only, please.", "error")
        db.commit()
        return back("/inventory", request, f"Levels saved for {p.name}.")
    try:
        qty = float(f.get("qty") or 0)
    except ValueError:
        return back("/inventory", request, "Quantity must be a number.", "error")
    if f.get("direction") == "out":
        qty = -abs(qty)
    if not qty or p.stock + qty < 0:
        return back("/inventory", request, "That would make stock negative.", "error")
    p.stock += qty
    db.add(StockMove(tenant_id=user.tenant_id, product_id=p.id, qty=qty, reason=f.get("reason", "")[:200], by_user=user.id))
    db.flush()
    stock_agent.check(db, user.tenant_id)
    db.commit()
    return back("/inventory", request, f"{p.name}: stock now {p.stock:g} {p.unit}.")


@router.post("/check")
async def run_check(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    need_module(user, "inventory")
    n = stock_agent.check(db, user.tenant_id)
    db.commit()
    return back("/inventory/purchases", request, f"Stock agent raised {n} purchase request(s)." if n else "Stock agent: nothing needs ordering right now.")


@router.get("/purchases")
def purchases(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "inventory")
    items = list(db.scalars(select(PurchaseRequest).where(PurchaseRequest.tenant_id == user.tenant_id).order_by(PurchaseRequest.created_at.desc())))
    products = list(db.scalars(select(Product).where(Product.tenant_id == user.tenant_id, Product.active.is_(True)).order_by(Product.name)))
    names = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    from ..models import Supplier
    sups = list(db.scalars(select(Supplier).where(Supplier.tenant_id == user.tenant_id, Supplier.active.is_(True)).order_by(Supplier.name)))
    return render(request, "inventory/purchases.html", items=items, products=products, names=names, limit=PURCHASE_LIMIT_HEAD, suppliers=sups,
                  can_decide={pr.id: _can_approve_purchase(db, user, pr) for pr in items})


@router.post("/purchases")
async def purchase_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "inventory")
    p = db.scalars(select(Product).where(Product.tenant_id == user.tenant_id, Product.id == int(f.get("product_id") or 0))).first()
    try:
        qty, cost = float(f.get("qty") or 0), float(f.get("est_cost") or 0)
    except ValueError:
        return back("/inventory/purchases", request, "Numbers only, please.", "error")
    if not p or qty <= 0:
        return back("/inventory/purchases", request, "Pick an item and quantity.", "error")
    pr = PurchaseRequest(tenant_id=user.tenant_id, product_id=p.id, qty=qty, vendor=f.get("vendor", "")[:160], est_cost=cost or qty * (p.cost or 0),
                         reason=f.get("reason", "")[:300], raised_by=user.id)
    db.add(pr)
    db.commit()
    return back("/inventory/purchases", request, "Purchase request sent for approval.")


@router.post("/purchases/{pid}")
async def purchase_decide(pid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    pr = db.scalars(select(PurchaseRequest).where(PurchaseRequest.tenant_id == user.tenant_id, PurchaseRequest.id == pid)).first()
    if not pr:
        raise HTTPException(404, "Not found.")
    d = f.get("decision")
    if d in ("approve", "reject"):
        if pr.status != "pending" or not _can_approve_purchase(db, user, pr):
            raise HTTPException(403, f"Only the Procurement head (up to ₹{PURCHASE_LIMIT_HEAD:,}) or the CFO can approve this.")
        pr.status, pr.decided_by = ("approved" if d == "approve" else "rejected"), user.id
        audit(db, request, user, f"purchase_{pr.status}", f"{pr.product.name} × {pr.qty:g} ₹{pr.est_cost:,.0f}")
        log(db, user.tenant_id, "Person", f"Purchase {pr.status}", f"{pr.product.name} × {pr.qty:g} by {user.name}", target_type="purchase", target_id=pr.id)
    elif d == "received" and pr.status in ("approved", "ordered") and "inventory" in modules_for(user):
        pr.status = "received"
        pr.product.stock += pr.qty
        db.add(StockMove(tenant_id=user.tenant_id, product_id=pr.product_id, qty=pr.qty, reason=f"Purchase #{pr.id} received", by_user=user.id))
        # Finance sees the cost straight away
        db.add(Expense(tenant_id=user.tenant_id, category="Purchase / stock", vendor=pr.vendor, description=f"{pr.product.name} × {pr.qty:g} (purchase #{pr.id})",
                       amount=pr.est_cost, gst_rate=0, gst_amount=0, created_by=user.id))
        audit(db, request, user, "purchase_received", f"#{pr.id}")
    else:
        raise HTTPException(403, "Not allowed.")
    db.commit()
    dest = "/inventory/purchases" if "inventory" in modules_for(user) else "/approvals"
    return back(dest, request, f"Purchase {pr.status}.")
