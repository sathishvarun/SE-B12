"""Sales side: Home, Leads, Contacts, Accounts, Opportunities, Products, Activities, Inbox, Voice desk, Reports."""
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..agents import deal_agent, meeting_agent, orchestrator, reachout_agent
from ..agents.base import log
from ..db import get_db
from ..models import (Account, Activity, AgentEvent, Contact, LeaveRequest, Lead, Message, Opportunity, Product, Tenant, User, now)
from ..services import notify
from ..security import (audit, can_edit, current_user, dept_kind, get_scoped, modules_for, need_module, scoped, scoped_events,
                        visible_owner_ids)
from ..services.calendar import IST, MODES
from ..web import back, read_form, render

router = APIRouter()
LEAD_STAGES = ["new", "nurturing", "mql", "sql", "opportunity", "won", "lost"]
STAGE_LABEL = {"new": "New", "nurturing": "Nurturing", "mql": "MQL · warm", "sql": "SQL · hot", "opportunity": "Opportunity",
               "won": "Won", "lost": "Lost"}
OPP_STAGES = ["qualify", "proposal", "negotiation", "won", "lost"]


def _team(db: Session, user: User) -> list[User]:
    ids = visible_owner_ids(db, user)
    stmt = select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True)).order_by(User.name)
    if ids is not None:
        stmt = stmt.where(User.id.in_(ids))
    return list(db.scalars(stmt))


def _owner_choice(db: Session, user: User, raw: str | None) -> int:
    """Only allow assigning to someone this user can see; otherwise assign to themselves."""
    try:
        wanted = int(raw or 0)
    except ValueError:
        wanted = 0
    return wanted if wanted in {u.id for u in _team(db, user)} else user.id


def _need_edit(user: User):
    if not can_edit(user):
        raise HTTPException(403, "Your role is read only.")


# ------------------------------------------------------------------ Home
@router.get("/")
def home(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if "exec" in modules_for(user):
        from .insights import ceo_overview
        hour = (now() + IST).hour
        from .erp_extra import current_announcements
        fb = None
        if user.is_platform_owner:
            from ..models import Feedback
            fb = {"all": db.scalar(select(func.count()).select_from(Feedback)) or 0,
                  "new": db.scalar(select(func.count()).select_from(Feedback).where(Feedback.status == "new")) or 0}
        return render(request, "insights/overview.html", fb=fb, greet="Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening",
                      notices=current_announcements(db, user.tenant_id), **ceo_overview(db, user))
    leads = scoped(db, Lead, user).subquery()
    by_stage = dict(db.execute(select(leads.c.stage, func.count()).group_by(leads.c.stage)).all())
    opps = scoped(db, Opportunity, user).subquery()
    pipeline = db.scalar(select(func.coalesce(func.sum(opps.c.amount), 0)).where(opps.c.stage.notin_(["won", "lost"])))
    open_opps = db.scalar(select(func.count()).select_from(opps).where(opps.c.stage.notin_(["won", "lost"])))
    month_start = now().replace(day=1, hour=0, minute=0, second=0)
    won_month = db.scalar(select(func.coalesce(func.sum(opps.c.amount), 0)).where(opps.c.stage == "won"))
    today = now() - timedelta(hours=24)
    customers_total = db.scalar(select(func.count()).select_from(scoped(db, Contact, user).subquery()))
    new_contacts = db.scalar(select(func.count()).select_from(scoped(db, Contact, user).where(Contact.created_at >= today).subquery()))
    ids = visible_owner_ids(db, user)
    mstmt = select(Activity).where(Activity.tenant_id == user.tenant_id, Activity.kind == "meeting", Activity.status == "open",
                                   Activity.due_at >= now()).order_by(Activity.due_at).limit(6)
    if ids is not None:
        mstmt = mstmt.where(Activity.owner_id.in_(ids))
    meetings = list(db.scalars(mstmt))
    events = list(db.scalars(scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id, AgentEvent.agent != "Main agent"))
                             .order_by(AgentEvent.created_at.desc()).limit(8)))
    needs = list(db.scalars(scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id, AgentEvent.status == "needs_approval"))
                            .order_by(AgentEvent.created_at.desc()).limit(5))) if user.role in ("cxo", "dept_head") else []
    hot = list(db.scalars(scoped(db, Lead, user).where(Lead.stage.in_(["sql", "mql"])).order_by(Lead.score.desc()).limit(6)))
    from .people import _can_decide
    pending = db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "pending")).all()
    leave_waiting = sum(1 for lr in pending if _can_decide(db, user, lr))
    today = now()
    away = list(db.scalars(select(LeaveRequest).where(LeaveRequest.tenant_id == user.tenant_id, LeaveRequest.status == "approved",
                                                      LeaveRequest.start_date <= today, LeaveRequest.end_date >= today - timedelta(days=1))))
    hour = (now() + IST).hour
    greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    funnel = [(STAGE_LABEL[s], by_stage.get(s, 0)) for s in LEAD_STAGES]
    my_target = None
    if "targets" in modules_for(user):
        from ..models import SalesTarget
        from .sales_extra import achieved
        month = (now() + IST).strftime("%Y-%m")
        t = db.scalars(select(SalesTarget).where(SalesTarget.tenant_id == user.tenant_id, SalesTarget.user_id == user.id, SalesTarget.month == month)).first()
        if t and t.amount:
            got = achieved(db, user.tenant_id, [user.id], month).get(user.id, 0)
            my_target = {"t": t.amount, "g": got, "pct": round(got / t.amount * 100)}
    from ..models import Attendance, Task
    from .erp_extra import _today, current_announcements
    my_tasks = list(db.scalars(select(Task).where(Task.tenant_id == user.tenant_id, Task.owner_id == user.id, Task.status == "open")
                               .order_by(Task.due_on.is_(None), Task.due_on).limit(5)))
    checked_in = db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.user_id == user.id,
                                                     Attendance.day == _today())).first()
    return render(request, "home.html", greet=greet, my_target=my_target, my_tasks=my_tasks, checked_in=checked_in,
                  notices=current_announcements(db, user.tenant_id), now_utc=now(), by_stage=by_stage, pipeline=pipeline, open_opps=open_opps, won_month=won_month,
                  new_contacts=new_contacts, customers_total=customers_total, meetings=meetings, events=events, needs=needs, hot=hot, funnel=funnel,
                  leave_waiting=leave_waiting, away=away,
                  funnel_max=max([n for _, n in funnel] + [1]), month_start=month_start, kind=dept_kind(user))


# ------------------------------------------------------------------ Leads
@router.get("/leads")
def leads_page(request: Request, q: str = "", view: str = "board", stage: str = "", db: Session = Depends(get_db),
               user: User = Depends(current_user)):
    need_module(user, "leads")
    stmt = scoped(db, Lead, user).join(Contact, Contact.id == Lead.contact_id).where(Contact.deleted_at.is_(None))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Contact.first_name.ilike(like), Contact.last_name.ilike(like), Contact.city.ilike(like),
                              Contact.business_type.ilike(like)))
    if stage in LEAD_STAGES:
        stmt = stmt.where(Lead.stage == stage)
    leads = list(db.scalars(stmt.order_by(Lead.score.desc())))
    columns = [(s, STAGE_LABEL[s], [l for l in leads if l.stage == s]) for s in ["new", "nurturing", "mql", "sql", "opportunity"]]
    owners = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    return render(request, "sales/leads.html", leads=leads, columns=columns, q=q, view=view, stage=stage, owners=owners,
                  stages=LEAD_STAGES, labels=STAGE_LABEL, can_drag=can_edit(user))


@router.get("/leads/{lead_id}")
def lead_detail(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "leads")
    lead = get_scoped(db, Lead, lead_id, user)
    return back(f"/contacts/{lead.contact_id}")


@router.post("/leads/{lead_id}/stage")
async def lead_stage(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    lead = get_scoped(db, Lead, lead_id, user)
    if f.get("stage") in LEAD_STAGES:
        old = lead.stage
        lead.stage = f["stage"]
        lead.stage_locked = f.get("lock") == "on"
        log(db, user.tenant_id, "Person", "Stage changed by hand", f"{user.name}: {old.upper()} → {lead.stage.upper()}"
            + (" (locked)" if lead.stage_locked else ""), target_type="lead", target_id=lead.id)
        db.commit()
    return back(f"/contacts/{lead.contact_id}", request, "Stage updated.")


@router.post("/api/leads/{lead_id}/stage")
async def lead_stage_drag(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Drag a card on the lead board to another column. Same checks as the form: CSRF, edit rights, own records only."""
    from .api import _check_header_csrf, _json
    _check_header_csrf(request)
    need_module(user, "leads")
    _need_edit(user)
    data = await _json(request)
    stage = str(data.get("stage", ""))
    if stage not in LEAD_STAGES:
        raise HTTPException(400, "Unknown stage.")
    lead = get_scoped(db, Lead, lead_id, user)
    old = lead.stage
    if old != stage:
        lead.stage, lead.stage_locked = stage, True  # a person moved it, so agents won't move it back
        log(db, user.tenant_id, "Person", "Stage changed by hand", f"{user.name}: {old.upper()} → {stage.upper()} (dragged on board, locked)",
            target_type="lead", target_id=lead.id)
        db.commit()
    return {"ok": True, "stage": stage, "label": STAGE_LABEL.get(stage, stage)}


@router.post("/leads/{lead_id}/convert")
async def lead_convert(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    lead = get_scoped(db, Lead, lead_id, user)
    try:
        amount = float(f.get("amount") or lead.budget or 0)
    except ValueError:
        amount = lead.budget or 0
    db.close()
    opp_id = orchestrator.convert_to_opportunity(lead.id, amount)
    return back(f"/opportunities/{opp_id}", request, "Opportunity created by the Deal agent.")


@router.post("/leads/{lead_id}/meeting")
async def lead_meeting(lead_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    lead = get_scoped(db, Lead, lead_id, user)
    tenant = db.get(Tenant, user.tenant_id)
    when = None
    if f.get("when"):
        try:
            when = datetime.fromisoformat(f["when"]) - IST
        except ValueError:
            return back(f"/contacts/{lead.contact_id}", request, "Please pick a valid date and time.", "error")
    mode = f.get("mode") if f.get("mode") in MODES else "Google Meet"
    meeting_agent.book(db, tenant, lead, mode=mode, when_utc=when, by_user=user)
    db.commit()
    return back(f"/contacts/{lead.contact_id}", request, "Meeting booked and invite sent.")


@router.post("/leads/{lead_id}/call")
async def lead_call(lead_id: int, request: Request, background: BackgroundTasks, db: Session = Depends(get_db),
                    user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    lead = get_scoped(db, Lead, lead_id, user)
    act = Activity(tenant_id=user.tenant_id, kind="call", subject=f"Call with {lead.contact.full_name}", contact_id=lead.contact_id,
                   lead_id=lead.id, body=f.get("notes", "")[:20000], status="done", owner_id=user.id,
                   duration_min=int(f.get("minutes") or 0) if (f.get("minutes") or "0").isdigit() else 0)
    db.add(act)
    db.commit()
    background.add_task(orchestrator.on_call_completed, act.id)
    return back(f"/contacts/{lead.contact_id}", request, "Call saved. The Voice agent is writing the summary.")


# ------------------------------------------------------------------ Contacts
@router.get("/contacts")
def contacts_page(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "contacts")
    stmt = scoped(db, Contact, user)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Contact.first_name.ilike(like), Contact.last_name.ilike(like), Contact.city.ilike(like), Contact.email.ilike(like)))
    contacts = list(db.scalars(stmt.order_by(Contact.created_at.desc()).limit(300)))
    leads = {l.contact_id: l for l in db.scalars(select(Lead).where(Lead.tenant_id == user.tenant_id))}
    return render(request, "sales/contacts.html", contacts=contacts, leads=leads, q=q, labels=STAGE_LABEL)


@router.get("/contacts/new")
def contact_new_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "contacts")
    _need_edit(user)
    return render(request, "sales/contact_form.html", accounts=list(db.scalars(scoped(db, Account, user).order_by(Account.name))),
                  team=_team(db, user))


@router.post("/contacts/new")
async def contact_new(request: Request, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "contacts")
    _need_edit(user)
    if not f.get("first_name"):
        return back("/contacts/new", request, "First name is needed.", "error")
    account_id = None
    if f.get("account_id"):
        account_id = get_scoped(db, Account, int(f["account_id"]), user).id
    elif f.get("new_account"):
        a = Account(tenant_id=user.tenant_id, name=f["new_account"][:160], city=f.get("city", "")[:80], owner_id=user.id)
        db.add(a); db.flush(); account_id = a.id
    c = Contact(tenant_id=user.tenant_id, account_id=account_id, first_name=f["first_name"][:80], last_name=f.get("last_name", "")[:80],
                title=f.get("title", "")[:80], email=f.get("email", "").lower()[:160], phone=f.get("phone", "")[:30],
                city=f.get("city", "")[:80], business_type=f.get("business_type", "")[:80], language="ta" if f.get("language") == "ta" else "en",
                source=f.get("source", "manual")[:40], owner_id=_owner_choice(db, user, f.get("owner_id")),
                consent_email=f.get("consent_email") == "on", consent_whatsapp=f.get("consent_whatsapp") == "on",
                consent_note=(f"Recorded by {user.name} on {now():%d %b %Y}" if f.get("consent_email") or f.get("consent_whatsapp") else ""))
    db.add(c)
    db.flush()
    try:
        budget = float(f.get("budget") or 0)
    except ValueError:
        budget = 0
    db.add(Lead(tenant_id=user.tenant_id, contact_id=c.id, owner_id=c.owner_id, budget=budget, interest=f.get("interest", "")[:240], signals=[]))
    audit(db, request, user, "contact_created", c.full_name)
    db.commit()
    notify.new_customer(db, user, "customer", c.full_name + (f" ({f['new_account']})" if f.get("new_account") else ""), f"/contacts/{c.id}")
    background.add_task(orchestrator.on_contact_created, c.id)
    return back(f"/contacts/{c.id}", request, "Contact added. The Lead agent is scoring it now.")


@router.get("/contacts/{cid:int}")
def contact_detail(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "contacts")
    c = get_scoped(db, Contact, cid, user)
    lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
    msgs = list(db.scalars(select(Message).where(Message.contact_id == c.id).order_by(Message.created_at.desc()).limit(50)))
    acts = list(db.scalars(select(Activity).where(Activity.contact_id == c.id).order_by(Activity.created_at.desc()).limit(50)))
    events = list(db.scalars(select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id, or_(
        (AgentEvent.target_type == "contact") & (AgentEvent.target_id == c.id),
        (AgentEvent.target_type == "lead") & (AgentEvent.target_id == (lead.id if lead else -1)))).order_by(AgentEvent.created_at.desc()).limit(40)))
    timeline = sorted(
        [("message", m.created_at, m) for m in msgs] + [("activity", a.created_at, a) for a in acts] + [("agent", e.created_at, e) for e in events],
        key=lambda x: x[1], reverse=True)
    owner = db.get(User, c.owner_id) if c.owner_id else None
    opp = db.scalars(select(Opportunity).where(Opportunity.lead_id == lead.id)).first() if lead else None
    audit(db, request, user, "contact_viewed", c.full_name)
    db.commit()
    return render(request, "sales/contact.html", c=c, lead=lead, timeline=timeline, owner=owner, opp=opp, stages=LEAD_STAGES,
                  labels=STAGE_LABEL, modes=MODES, team=_team(db, user))


@router.post("/contacts/{cid}/send")
async def contact_send(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    c = get_scoped(db, Contact, cid, user)
    channel = "whatsapp" if f.get("channel") == "whatsapp" else "email"
    if not f.get("body"):
        return back(f"/contacts/{cid}", request, "Write a message first.", "error")
    tenant = db.get(Tenant, user.tenant_id)
    msg = reachout_agent.deliver(db, tenant, c, channel, f.get("subject") or f"From {tenant.name}", f["body"][:4000], user_id=user.id)
    db.commit()
    text = {"sent": "Sent.", "outbox": "Saved in the mail outbox (mail server not set up yet).",
            "not_connected": "Saved, but WhatsApp isn't connected yet, so it was not delivered.",
            "blocked_no_consent": "Not sent: this person hasn't agreed to receive messages on this channel.",
            "failed": "Couldn't send. Check the address and mail settings."}[msg.status]
    return back(f"/contacts/{cid}", request, text, "ok" if msg.status in ("sent", "outbox") else "error")


@router.post("/contacts/{cid}/edit")
async def contact_edit(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    c = get_scoped(db, Contact, cid, user)
    for field in ("first_name", "last_name", "title", "email", "city", "business_type"):
        if field in f and (field != "first_name" or f[field]):
            setattr(c, field, f[field][:160])
    if f.get("phone") and "•" not in f["phone"]:
        c.phone = f["phone"][:30]
    c.language = "ta" if f.get("language") == "ta" else "en"
    ce, cw = f.get("consent_email") == "on", f.get("consent_whatsapp") == "on"
    if (ce, cw) != (c.consent_email, c.consent_whatsapp):
        c.consent_note = f"Changed by {user.name} on {now():%d %b %Y}"
        audit(db, request, user, "consent_changed", f"{c.full_name}: email={ce}, whatsapp={cw}")
    c.consent_email, c.consent_whatsapp = ce, cw
    if user.role in ("owner", "admin", "dept_head", "manager") and f.get("owner_id"):
        c.owner_id = _owner_choice(db, user, f.get("owner_id"))
        lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
        if lead:
            lead.owner_id = c.owner_id
    db.commit()
    return back(f"/contacts/{cid}", request, "Saved.")


@router.post("/contacts/{cid}/agents")
async def contact_agents(cid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    c = get_scoped(db, Contact, cid, user)
    c.agent_paused = f.get("pause") == "1"
    log(db, user.tenant_id, "Person", "Agents paused for contact" if c.agent_paused else "Agents resumed for contact",
        f"{user.name} for {c.full_name}", target_type="contact", target_id=c.id)
    db.commit()
    return back(f"/contacts/{cid}", request, "Agents paused for this contact." if c.agent_paused else "Agents resumed.")


# ------------------------------------------------------------------ Accounts
@router.get("/accounts")
def accounts_page(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "accounts")
    stmt = scoped(db, Account, user)
    if q:
        stmt = stmt.where(Account.name.ilike(f"%{q}%"))
    accounts = list(db.scalars(stmt.order_by(Account.name)))
    return render(request, "sales/accounts.html", accounts=accounts, q=q, team=_team(db, user))


@router.post("/accounts/new")
async def account_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "accounts")
    _need_edit(user)
    if not f.get("name"):
        return back("/accounts", request, "Account name is needed.", "error")
    a = Account(tenant_id=user.tenant_id, name=f["name"][:160], industry=f.get("industry", "")[:80], city=f.get("city", "")[:80],
                phone=f.get("phone", "")[:30], gst_number=f.get("gst_number", "")[:20], owner_id=_owner_choice(db, user, f.get("owner_id")))
    db.add(a)
    db.commit()
    notify.new_customer(db, user, "account", a.name, f"/accounts/{a.id}")
    return back(f"/accounts/{a.id}", request, "Account added. Your manager and the Sales head have been told.")


@router.get("/accounts/{aid}")
def account_detail(aid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "accounts")
    a = get_scoped(db, Account, aid, user)
    contacts = list(db.scalars(scoped(db, Contact, user).where(Contact.account_id == a.id)))
    opps = list(db.scalars(scoped(db, Opportunity, user).where(Opportunity.account_id == a.id)))
    from ..models import Invoice
    from .sales_extra import CUSTOMER_TYPES, STATES, credit_used
    invoices = list(db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.account_id == a.id).order_by(Invoice.issued_on.desc()).limit(8)))
    used = credit_used(db, a.id)
    money_ok = user.role in ("dept_head", "cxo") and (dept_kind(user) in ("sales", "accounts") or user.role == "cxo")
    return render(request, "sales/account.html", a=a, contacts=contacts, opps=opps, invoices=invoices, used=used, types=CUSTOMER_TYPES,
                  states=STATES, money_ok=money_ok, billed=sum(i.total for i in invoices if i.status != "cancelled"))


# ------------------------------------------------------------------ Opportunities
@router.get("/opportunities")
def opps_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "opportunities")
    opps = list(db.scalars(scoped(db, Opportunity, user).order_by(Opportunity.created_at.desc())))
    cols = [(s, [o for o in opps if o.stage == s]) for s in OPP_STAGES]
    totals = {s: sum(o.amount for o in items) for s, items in cols}
    weighted = sum(o.amount * o.probability / 100 for o in opps if o.stage not in ("won", "lost"))
    return render(request, "sales/opportunities.html", cols=cols, totals=totals, weighted=weighted)


@router.get("/opportunities/{oid}")
def opp_detail(oid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "opportunities")
    o = get_scoped(db, Opportunity, oid, user)
    owner = db.get(User, o.owner_id) if o.owner_id else None
    events = list(db.scalars(select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id, AgentEvent.target_type == "opportunity",
                                                      AgentEvent.target_id == o.id).order_by(AgentEvent.created_at.desc())))
    products = list(db.scalars(select(Product).where(Product.tenant_id == user.tenant_id, Product.active.is_(True))))
    tenant = db.get(Tenant, user.tenant_id)
    from ..models import Quote
    quotes = list(db.scalars(select(Quote).where(Quote.tenant_id == user.tenant_id, Quote.opportunity_id == o.id).order_by(Quote.created_at.desc())))
    return render(request, "sales/opportunity.html", o=o, owner=owner, events=events, stages=OPP_STAGES, products=products, quotes=quotes,
                  limit=(tenant.settings or {}).get("discount_limit", 10), is_accounts=dept_kind(user) == "accounts")


@router.post("/opportunities/{oid}")
async def opp_update(oid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _need_edit(user)
    o = get_scoped(db, Opportunity, oid, user)
    tenant = db.get(Tenant, user.tenant_id)
    action = f.get("action")
    if action == "stage" and f.get("stage") in OPP_STAGES:
        just_won = f["stage"] == "won" and o.stage != "won"
        o.stage = f["stage"]
        if just_won:
            o.won_on = now()
        o.probability = deal_agent.STAGE_PROB[o.stage]
        if o.lead_id and o.stage in ("won", "lost"):
            lead = db.get(Lead, o.lead_id)
            lead.stage = o.stage
        try:
            o.amount = float(f.get("amount") or o.amount)
        except ValueError:
            pass
        log(db, user.tenant_id, "Person", "Opportunity updated", f"{user.name}: {o.name} → {o.stage}", target_type="opportunity", target_id=o.id)
        msg = "Saved."
        if just_won:
            db.commit()
            notify.sale_won(db, user, o.name, o.amount * (1 - o.discount_pct / 100), f"/opportunities/{o.id}")
            msg = "Deal won! Your manager, the Sales head and Accounts have been told."
    elif action == "discount":
        try:
            pct = max(0.0, min(90.0, float(f.get("pct") or 0)))
        except ValueError:
            return back(f"/opportunities/{oid}", request, "Discount must be a number.", "error")
        result = deal_agent.request_discount(db, tenant, o, pct, user)
        msg = "Discount applied." if result == "applied" else "Above the limit, so the owner has been asked to approve."
    elif action == "invoice" and dept_kind(user) == "accounts":
        if f.get("invoice_status") in ("not_billed", "invoiced", "paid"):
            o.invoice_status = f["invoice_status"]
            audit(db, request, user, "invoice_status", f"{o.name}: {o.invoice_status}")
        msg = "Billing status saved."
    else:
        msg = "Nothing changed."
    db.commit()
    return back(f"/opportunities/{oid}", request, msg)


# ------------------------------------------------------------------ Products
@router.get("/products")
def products_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not ({"products", "prices", "inventory"} & modules_for(user)):
        raise HTTPException(403, "Your role doesn't include this area. Ask your company owner for access.")
    products = list(db.scalars(select(Product).where(Product.tenant_id == user.tenant_id).order_by(Product.name)))
    can_manage = user.role in ("owner", "admin") or (user.role in ("dept_head", "cxo") and bool({"prices", "inventory"} & modules_for(user)))
    return render(request, "sales/products.html", products=products, can_manage=can_manage)


@router.post("/products")
async def products_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    if not (user.role in ("owner", "admin") or (user.role in ("dept_head", "cxo") and bool({"prices", "inventory"} & modules_for(user)))):
        raise HTTPException(403, "Only the CEO, Finance head or Procurement head can change prices.")
    try:
        price = float(f.get("price") or 0)
    except ValueError:
        return back("/products", request, "Price must be a number.", "error")
    if f.get("id"):
        p = db.scalars(select(Product).where(Product.tenant_id == user.tenant_id, Product.id == int(f["id"]))).first()
        if not p:
            raise HTTPException(404, "Not found.")
        p.price, p.active = price, f.get("active") == "on"
    elif f.get("name"):
        db.add(Product(tenant_id=user.tenant_id, name=f["name"][:160], unit=f.get("unit", "unit")[:30], price=price))
    audit(db, request, user, "price_changed", f.get("name") or f.get("id", ""))
    db.commit()
    return back("/products", request, "Saved.")


# ------------------------------------------------------------------ Activities
@router.get("/activities")
def activities_page(request: Request, show: str = "upcoming", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "activities")
    stmt = scoped(db, Activity, user)
    if show == "upcoming":
        stmt = stmt.where(Activity.status == "open").order_by(Activity.due_at)
    else:
        stmt = stmt.order_by(Activity.created_at.desc())
    acts = list(db.scalars(stmt.limit(200)))
    return render(request, "sales/activities.html", acts=acts, show=show)


@router.post("/activities/{aid}/done")
async def activity_done(aid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    _need_edit(user)
    a = get_scoped(db, Activity, aid, user)
    a.status = "done"
    db.commit()
    return back("/activities", request, "Marked done.")


# ------------------------------------------------------------------ Inbox
@router.get("/inbox")
def inbox(request: Request, channel: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "inbox")
    contacts = scoped(db, Contact, user).with_only_columns(Contact.id)
    stmt = select(Message).where(Message.tenant_id == user.tenant_id, Message.contact_id.in_(contacts))
    if channel in ("email", "whatsapp"):
        stmt = stmt.where(Message.channel == channel)
    msgs = list(db.scalars(stmt.order_by(Message.created_at.desc()).limit(200)))
    my_contacts = list(db.scalars(scoped(db, Contact, user).order_by(Contact.first_name).limit(300)))
    return render(request, "sales/inbox.html", msgs=msgs, channel=channel, my_contacts=my_contacts)


@router.post("/inbox/incoming")
async def inbox_incoming(request: Request, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Records a message a customer sent (e.g. typed in from the phone, or for testing the agents)."""
    f = await read_form(request)
    _need_edit(user)
    c = get_scoped(db, Contact, int(f.get("contact_id") or 0), user)
    if not f.get("body"):
        return back("/inbox", request, "Type the customer's message.", "error")
    m = Message(tenant_id=user.tenant_id, channel="whatsapp" if f.get("channel") == "whatsapp" else "email", direction="in",
                contact_id=c.id, subject=f.get("subject", "")[:200], body=f["body"][:4000], status="received", by_user_id=user.id)
    db.add(m)
    db.commit()
    background.add_task(orchestrator.on_inbound_message, m.id)
    return back(f"/contacts/{c.id}", request, "Message added. The Main agent is handling it.")


# ------------------------------------------------------------------ Voice desk
@router.get("/voice")
def voice_page(request: Request, lead: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "voice")
    leads = list(db.scalars(scoped(db, Lead, user).where(Lead.stage.notin_(["won", "lost"])).order_by(Lead.score.desc()).limit(100)))
    return render(request, "sales/voice.html", leads=leads, chosen=lead)


# ------------------------------------------------------------------ Reports
@router.get("/reports")
def reports(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "reports")
    leads = scoped(db, Lead, user).subquery()
    by_stage = dict(db.execute(select(leads.c.stage, func.count()).group_by(leads.c.stage)).all())
    opps = scoped(db, Opportunity, user).subquery()
    opp_stage = db.execute(select(opps.c.stage, func.count(), func.coalesce(func.sum(opps.c.amount), 0)).group_by(opps.c.stage)).all()
    by_owner = db.execute(select(User.name, func.count(leads.c.id)).join(leads, leads.c.owner_id == User.id).group_by(User.name)).all()
    contacts = scoped(db, Contact, user).subquery()
    by_source = db.execute(select(contacts.c.source, func.count()).group_by(contacts.c.source)).all()
    ev = scoped_events(db, user, select(AgentEvent).where(AgentEvent.tenant_id == user.tenant_id)).subquery()
    by_agent = db.execute(select(ev.c.agent, func.count()).group_by(ev.c.agent)).all()
    msg_status = db.execute(select(Message.channel, Message.status, func.count()).where(Message.tenant_id == user.tenant_id,
                            Message.direction == "out", Message.contact_id.in_(select(contacts.c.id))).group_by(Message.channel, Message.status)).all()
    billing = db.execute(select(opps.c.invoice_status, func.count(), func.coalesce(func.sum(opps.c.amount), 0))
                         .where(opps.c.stage == "won").group_by(opps.c.invoice_status)).all()
    return render(request, "sales/reports.html", by_stage=by_stage, stages=LEAD_STAGES, labels=STAGE_LABEL, opp_stage=opp_stage,
                  by_owner=by_owner, by_source=by_source, by_agent=by_agent, msg_status=msg_status, billing=billing,
                  max_stage=max(list(by_stage.values()) + [1]))


# ------------------------------------------------------------------ Search (only what you may see)
@router.get("/search")
def search(request: Request, q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = q.strip()[:80]
    results = {"contacts": [], "accounts": [], "opportunities": [], "people": []}
    if len(q) >= 2:
        like = f"%{q}%"
        mods = modules_for(user)
        if "contacts" in mods or "leads" in mods:
            results["contacts"] = list(db.scalars(scoped(db, Contact, user).where(or_(Contact.first_name.ilike(like), Contact.last_name.ilike(like),
                                                                                       Contact.city.ilike(like))).limit(15)))
        if "accounts" in mods:
            results["accounts"] = list(db.scalars(scoped(db, Account, user).where(Account.name.ilike(like)).limit(15)))
        if "opportunities" in mods:
            results["opportunities"] = list(db.scalars(scoped(db, Opportunity, user).where(Opportunity.name.ilike(like)).limit(15)))
        results["people"] = list(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True),
                                                               or_(User.name.ilike(like), User.job_title.ilike(like))).limit(10)))
    return render(request, "search.html", q=q, results=results, total=sum(len(v) for v in results.values()))


# ------------------------------------------------------------------ Data quality (Contact management team)
@router.get("/contacts/quality")
def data_quality(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "data_quality")
    contacts = list(db.scalars(scoped(db, Contact, user)))
    by_phone, by_email = {}, {}
    for c in contacts:
        if c.phone:
            by_phone.setdefault(c.phone[-10:], []).append(c)
        if c.email:
            by_email.setdefault(c.email.lower(), []).append(c)
    dups = [g for g in list(by_phone.values()) + list(by_email.values()) if len(g) > 1]
    no_consent = [c for c in contacts if not c.consent_email and not c.consent_whatsapp]
    gaps = [c for c in contacts if not c.city or not c.business_type or not (c.phone or c.email)]
    missing = {c.id: ", ".join(x for x, ok in (("city", c.city), ("business", c.business_type), ("phone/email", c.phone or c.email)) if not ok) for c in gaps}
    return render(request, "sales/quality.html", dups=dups, no_consent=no_consent, gaps=gaps, missing=missing, total=len(contacts))
