"""Marketing (Salesforce Marketing Cloud style): Segments, Templates (Content Builder), Journeys (Journey Builder)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agents import journey_agent
from ..db import get_db
from ..models import Journey, JourneyEnrollment, Segment, Template, User
from ..security import audit, can_edit, current_user, need_module
from ..web import back, read_form, render

router = APIRouter(prefix="/marketing")


def _own(db: Session, model, rid: int, user: User):
    obj = db.scalars(select(model).where(model.tenant_id == user.tenant_id, model.id == rid)).first()
    if not obj:
        raise HTTPException(404, "Not found.")
    return obj


def _edit_check(user: User):
    if not can_edit(user):
        raise HTTPException(403, "Your role is read only.")


@router.get("/segments")
def segments(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "segments")
    segs = list(db.scalars(select(Segment).where(Segment.tenant_id == user.tenant_id)))
    sizes = {s.id: len(journey_agent.segment_contacts(db, s)) for s in segs}
    return render(request, "marketing/segments.html", segs=segs, sizes=sizes)


@router.post("/segments")
async def segment_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "segments")
    _edit_check(user)
    if not f.get("name"):
        return back("/marketing/segments", request, "Give the segment a name.", "error")
    rules = {k: f[k] for k in ("city", "language", "business_type", "stage") if f.get(k)}
    if (f.get("min_score") or "").isdigit():
        rules["min_score"] = int(f["min_score"])
    db.add(Segment(tenant_id=user.tenant_id, name=f["name"][:120], rules=rules))
    db.commit()
    return back("/marketing/segments", request, "Segment saved.")


@router.get("/segments/{sid}")
def segment_view(sid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "segments")
    seg = _own(db, Segment, sid, user)
    return render(request, "marketing/segment.html", seg=seg, contacts=journey_agent.segment_contacts(db, seg))


@router.get("/templates")
def templates_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "templates")
    tpls = list(db.scalars(select(Template).where(Template.tenant_id == user.tenant_id).order_by(Template.name)))
    return render(request, "marketing/templates.html", tpls=tpls)


@router.post("/templates")
async def template_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "templates")
    _edit_check(user)
    if not f.get("name") or not f.get("body"):
        return back("/marketing/templates", request, "Name and message are needed.", "error")
    t = _own(db, Template, int(f["id"]), user) if f.get("id") else Template(tenant_id=user.tenant_id)
    t.name, t.channel = f["name"][:120], ("whatsapp" if f.get("channel") == "whatsapp" else "email")
    t.language, t.subject, t.body = ("ta" if f.get("language") == "ta" else "en"), f.get("subject", "")[:200], f["body"][:8000]
    db.add(t)
    db.commit()
    return back("/marketing/templates", request, "Template saved.")


@router.get("/journeys")
def journeys(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "journeys")
    js = list(db.scalars(select(Journey).where(Journey.tenant_id == user.tenant_id).order_by(Journey.created_at.desc())))
    counts = dict(db.execute(select(JourneyEnrollment.journey_id, func.count()).where(JourneyEnrollment.tenant_id == user.tenant_id)
                             .group_by(JourneyEnrollment.journey_id)).all())
    done = dict(db.execute(select(JourneyEnrollment.journey_id, func.count()).where(JourneyEnrollment.tenant_id == user.tenant_id,
                                                                                    JourneyEnrollment.done.is_(True)).group_by(JourneyEnrollment.journey_id)).all())
    segs = list(db.scalars(select(Segment).where(Segment.tenant_id == user.tenant_id)))
    tpls = list(db.scalars(select(Template).where(Template.tenant_id == user.tenant_id)))
    return render(request, "marketing/journeys.html", js=js, counts=counts, done=done, segs=segs, tpls=tpls,
                  tpl_names={t.id: t.name for t in tpls}, seg_names={s.id: s.name for s in segs})


@router.post("/journeys")
async def journey_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "journeys")
    _edit_check(user)
    steps = []
    for i in range(1, 6):
        tid, day = f.get(f"t{i}"), f.get(f"d{i}")
        if tid and (day or "").isdigit():
            tpl = _own(db, Template, int(tid), user)
            steps.append({"day": int(day), "channel": tpl.channel, "template_id": tpl.id})
    if not f.get("name") or not steps:
        return back("/marketing/journeys", request, "Give a name and at least one step.", "error")
    steps.sort(key=lambda s: s["day"])
    seg_id = _own(db, Segment, int(f["segment_id"]), user).id if f.get("segment_id") else None
    db.add(Journey(tenant_id=user.tenant_id, name=f["name"][:120], segment_id=seg_id, steps=steps, auto_enroll_new=f.get("auto") == "on"))
    db.commit()
    return back("/marketing/journeys", request, "Journey saved as draft. Press Start when ready.")


@router.post("/journeys/{jid}/{action}")
async def journey_action(jid: int, action: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    need_module(user, "journeys")
    _edit_check(user)
    j = _own(db, Journey, jid, user)
    if action == "start":
        n = journey_agent.start(db, j)
        msg = f"Journey started. {n} contacts enrolled."
    elif action == "stop":
        j.status = "stopped"
        msg = "Journey stopped."
    elif action == "run":
        n = journey_agent.run_due(db, user.tenant_id)
        msg = f"Sent {n} due messages now."
    else:
        raise HTTPException(404, "Not found.")
    audit(db, request, user, f"journey_{action}", j.name)
    db.commit()
    return back("/marketing/journeys", request, msg)
