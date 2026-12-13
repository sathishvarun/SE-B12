"""Legal: contracts register with expiry reminders."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Contract, User, now
from ..security import audit, can_edit, current_user, need_module
from ..web import back, read_form, render

router = APIRouter(prefix="/contracts")
KINDS = ["Customer", "Vendor", "Employment", "NDA", "Lease", "Other"]
STATUSES = ["draft", "review", "signed", "expired"]


@router.get("")
def contracts(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "legal")
    items = list(db.scalars(select(Contract).where(Contract.tenant_id == user.tenant_id).order_by(Contract.end_date)))
    soon = [c for c in items if c.status == "signed" and c.end_date and now() <= c.end_date <= now() + timedelta(days=45)]
    names = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    return render(request, "legal/contracts.html", items=items, soon=soon, kinds=KINDS, statuses=STATUSES, names=names,
                  signed_value=sum(c.value for c in items if c.status == "signed"))


@router.post("")
async def contract_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "legal")
    if not can_edit(user):
        raise HTTPException(403, "Your role is read only.")
    if f.get("id"):
        c = db.scalars(select(Contract).where(Contract.tenant_id == user.tenant_id, Contract.id == int(f["id"]))).first()
        if not c:
            raise HTTPException(404, "Not found.")
        if f.get("status") in STATUSES:
            c.status = f["status"]
        audit(db, request, user, "contract_status", f"{c.title}: {c.status}")
    else:
        if not f.get("title") or not f.get("party"):
            return back("/contracts", request, "Title and the other party are needed.", "error")
        try:
            start = datetime.fromisoformat(f["start"]) if f.get("start") else None
            end = datetime.fromisoformat(f["end"]) if f.get("end") else None
            value = float(f.get("value") or 0)
        except ValueError:
            return back("/contracts", request, "Dates and value must be valid.", "error")
        c = Contract(tenant_id=user.tenant_id, title=f["title"][:200], party=f["party"][:160], kind=f.get("kind") if f.get("kind") in KINDS else "Other",
                     value=value, start_date=start, end_date=end, status="draft", owner_id=user.id, notes=f.get("notes", "")[:4000])
        db.add(c)
        audit(db, request, user, "contract_added", c.title)
    db.commit()
    return back("/contracts", request, "Saved.")
