"""SK Mini Mart platform console: the companies that use the CRM. Shows counts only, never their customers' data."""
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_system_db as get_db
from ..models import Contact, Lead, Opportunity, Tenant, User
from ..routes.auth import send_set_password_mail
from ..security import audit, current_user, seats_used
from ..seed import add_user, make_company
from ..web import back, read_form, render

router = APIRouter(prefix="/platform")


def _platform(user: User):
    if not user.is_platform_owner:
        raise HTTPException(403, "Only the SK Mini Mart platform owner can open this.")


@router.get("")
def companies(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _platform(user)
    rows = []
    for t in db.scalars(select(Tenant).order_by(Tenant.created_at)):
        def count(model):
            return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == t.id))
        rows.append({"t": t, "used": seats_used(db, t.id), "contacts": count(Contact), "leads": count(Lead), "opps": count(Opportunity),
                     "owner": db.scalars(select(User).where(User.tenant_id == t.id, User.role == "owner")).first()})
    from ..cleanup import is_demo
    return render(request, "platform/companies.html", rows=rows, demo=is_demo(db))


@router.post("/clear-sample-data")
async def clear_sample(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Remove every sample record and start for real. Keeps the company, its departments and this CEO login."""
    f = await read_form(request)
    _platform(user)
    from ..cleanup import backup_sqlite, clear_sample_data, is_demo
    if not is_demo(db):
        return back("/platform", request, "There is no sample data left to remove.")
    if f.get("confirm", "").strip().upper() != "CLEAR":
        return back("/platform", request, 'Type CLEAR to confirm. Nothing was removed.', "error")
    backup = backup_sqlite()
    clear_sample_data(db)
    db.commit()
    audit(db, request, user, "sample_data_cleared", f"backup: {backup}" if backup else "")
    db.commit()
    return back("/", request, "Sample data removed. Start by adding your HR head in People › Logins & roles.")


@router.post("")
async def company_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _platform(user)
    name, email = f.get("name", "").strip(), f.get("owner_email", "").lower()
    if not name or "@" not in email or not f.get("owner_name"):
        return back("/platform", request, "Company name, owner name and owner email are needed.", "error")
    slug = re.sub(r"[^a-z0-9]+", "-", (f.get("slug") or name).lower()).strip("-")[:60] or secrets.token_hex(4)
    if db.scalars(select(Tenant).where(Tenant.slug == slug)).first():
        return back("/platform", request, "That company code is taken. Pick another.", "error")
    if db.scalars(select(User).where(User.email == email)).first():
        return back("/platform", request, "That owner email already has a login.", "error")
    try:
        seats = max(1, min(500, int(f.get("seats") or 10)))
    except ValueError:
        seats = 10
    t, _ = make_company(db, name[:160], slug, seats, f.get("city", "")[:80], f.get("gst", "")[:20], domain=email.rsplit("@", 1)[-1])
    owner = add_user(db, t, f["owner_name"][:120], email, "owner", title="CEO")
    audit(db, request, user, "company_created", f"{name} ({slug}), {seats} seats", tenant_id=t.id)
    db.commit()
    status = send_set_password_mail(owner, "welcome", t)
    return back("/platform", request, f"{name} created. Company code: {slug}. Owner welcome mail: {status}.")


@router.post("/{tid}")
async def company_update(tid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _platform(user)
    t = db.get(Tenant, tid)
    if not t:
        raise HTTPException(404, "Not found.")
    if f.get("seats"):
        try:
            seats = int(f["seats"])
        except ValueError:
            return back("/platform", request, "Seats must be a number.", "error")
        if seats < seats_used(db, t.id):
            return back("/platform", request, f"{t.name} already uses {seats_used(db, t.id)} seats. Ask them to deactivate people first.", "error")
        t.seat_limit = seats
    if f.get("status") in ("active", "suspended"):
        if t.id == user.tenant_id and f["status"] == "suspended":
            return back("/platform", request, "You can't suspend your own company.", "error")
        t.status = f["status"]
    audit(db, request, user, "company_changed", f"{t.name}: seats={t.seat_limit}, status={t.status}", tenant_id=t.id)
    db.commit()
    return back("/platform", request, f"{t.name} updated.")
