"""Service: Cases (questions Quick help couldn't answer, plus support requests)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Case, Department, User
from ..security import audit, current_user, need_module
from ..services.mailer import render_email, send_email
from ..web import back, read_form, render

router = APIRouter(prefix="/cases")


def _case_stmt(user: User):
    stmt = select(Case).where(Case.tenant_id == user.tenant_id)
    if user.role != "cxo":
        # Heads see their department's cases; everyone sees cases they raised or are assigned
        stmt = stmt.where(or_(Case.assigned_to == user.id, Case.from_user_id == user.id,
                              Case.department_id == (user.department_id if user.role == "dept_head" else -1)))
    return stmt


@router.get("")
def cases(request: Request, status: str = "open", db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = _case_stmt(user)
    if status in ("open", "answered", "closed"):
        stmt = stmt.where(Case.status == status)
    items = list(db.scalars(stmt.order_by(Case.created_at.desc()).limit(200)))
    depts = {d.id: d.name for d in db.scalars(select(Department).where(Department.tenant_id == user.tenant_id))}
    people = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    return render(request, "service/cases.html", items=items, status=status, depts=depts, people=people)


@router.get("/{cid}")
def case_view(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.scalars(_case_stmt(user).where(Case.id == cid)).first()
    if not c:
        raise HTTPException(404, "Not found.")
    depts = list(db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)))
    return render(request, "service/case.html", c=c, depts=depts, asker=db.get(User, c.from_user_id) if c.from_user_id else None,
                  assignee=db.get(User, c.assigned_to) if c.assigned_to else None)


@router.post("/{cid}")
async def case_reply(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    c = db.scalars(_case_stmt(user).where(Case.id == cid)).first()
    if not c:
        raise HTTPException(404, "Not found.")
    if f.get("action") == "move" and f.get("department_id"):
        d = db.scalars(select(Department).where(Department.tenant_id == user.tenant_id, Department.id == int(f["department_id"]))).first()
        if d:
            c.department_id, c.assigned_to = d.id, d.head_user_id
            audit(db, request, user, "case_moved", f"#{c.id} → {d.name}")
            db.commit()
        return back(f"/cases/{cid}", request, "Case moved.")
    if not f.get("answer"):
        return back(f"/cases/{cid}", request, "Write an answer first.", "error")
    c.answer, c.status = f["answer"][:8000], ("closed" if f.get("close") == "on" else "answered")
    audit(db, request, user, "case_answered", f"#{c.id}")
    db.commit()
    if c.from_email:
        send_email(c.from_email, f"Answer to your question #{c.id}",
                   render_email("case", "there", [f"You asked: \"{c.body[:300]}\"", f"Answer from {user.name}:", c.answer],
                                button=("Open SK Mini Mart CRM", settings.BASE_URL)))
    return back(f"/cases/{cid}", request, "Answer sent.")
