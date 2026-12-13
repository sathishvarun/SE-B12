"""Insights: the CEO's company view and a dashboard per department (drill-down)."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (Activity, Case, Contact, Contract, Department, Expense, Invoice, Journey, Lead, LeaveRequest, Message,
                      Opportunity, PayrollRun, Payslip, Product, PurchaseRequest, Tenant, Ticket, User, now)
from ..security import ROLE_RANK, current_user, dept_kind, need_module, overseen_kinds
from ..services.calendar import IST
from ..web import back, inr as _inr, inr_short, render

router = APIRouter(prefix="/insights")


def _allowed_kinds(user: User) -> set[str] | None:
    if user.role == "owner":
        return None
    if user.role == "cxo":
        return overseen_kinds(user)
    return {dept_kind(user)} - {None}


def _months(n=6):
    today = now() + IST
    out, y, m = [], today.year, today.month
    for _ in range(n):
        out.append(f"{y}-{m:02d}")
        m -= 1
        if not m:
            y, m = y - 1, 12
    return list(reversed(out))


def company_numbers(db: Session, tid: int) -> dict:
    months = _months()
    rev, cost = defaultdict(float), defaultdict(float)
    for i in db.scalars(select(Invoice).where(Invoice.tenant_id == tid, Invoice.status != "cancelled")):
        rev[(i.issued_on + IST).strftime("%Y-%m")] += i.taxable
    for e in db.scalars(select(Expense).where(Expense.tenant_id == tid)):
        cost[(e.spent_on + IST).strftime("%Y-%m")] += e.amount
    for r in db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == tid, PayrollRun.status == "final")):
        cost[r.month] += r.totals.get("gross", 0) + r.totals.get("employer", 0)
    won = db.scalar(select(func.coalesce(func.sum(Opportunity.amount), 0)).where(Opportunity.tenant_id == tid, Opportunity.stage == "won"))
    lost = db.scalar(select(func.count()).select_from(Opportunity).where(Opportunity.tenant_id == tid, Opportunity.stage == "lost"))
    won_n = db.scalar(select(func.count()).select_from(Opportunity).where(Opportunity.tenant_id == tid, Opportunity.stage == "won"))
    pipeline = db.scalar(select(func.coalesce(func.sum(Opportunity.amount), 0)).where(Opportunity.tenant_id == tid,
                                                                                      Opportunity.stage.notin_(["won", "lost"])))
    total_rev, total_cost = sum(rev[m] for m in months), sum(cost[m] for m in months)
    from datetime import datetime as _dt
    series = [{"m": _dt.strptime(m, "%Y-%m").strftime("%b %Y"), "rev": rev[m], "cost": cost[m]} for m in months]
    top = max([1] + [max(x["rev"], x["cost"]) for x in series])
    for x in series:
        x["rw"], x["cw"] = round(x["rev"] / top * 100), round(x["cost"] / top * 100)
    return {"revenue": total_rev, "costs": total_cost, "profit": total_rev - total_cost, "series": series, "won": won, "pipeline": pipeline,
            "win_rate": round(won_n / (won_n + lost) * 100) if (won_n + lost) else None,
            "headcount": db.scalar(select(func.count()).select_from(User).where(User.tenant_id == tid, User.active.is_(True)))}


def dept_numbers(db: Session, d: Department) -> list[tuple[str, str]]:
    tid, k = d.tenant_id, d.kind
    members = [u.id for u in db.scalars(select(User).where(User.tenant_id == tid, User.department_id == d.id, User.active.is_(True)))]
    inr = _inr
    out = [("People", str(len(members)))]
    last = db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == tid, PayrollRun.status == "final").order_by(PayrollRun.month.desc())).first()
    if last:
        cost = db.scalar(select(func.coalesce(func.sum(Payslip.gross), 0)).where(Payslip.run_id == last.id, Payslip.user_id.in_(members or [-1])))
        out.append((f"Salary cost ({last.month})", inr(cost)))
    open_t = db.scalar(select(func.count()).select_from(Ticket).where(Ticket.tenant_id == tid, Ticket.dept_kind == k, Ticket.status != "resolved"))
    out.append(("Open helpdesk requests", str(open_t)))
    q = lambda stmt: db.scalar(stmt) or 0  # noqa: E731
    if k == "sales":
        out += [("Open pipeline", inr(q(select(func.sum(Opportunity.amount)).where(Opportunity.tenant_id == tid, Opportunity.stage.notin_(["won", "lost"]))))),
                ("Won so far", inr(q(select(func.sum(Opportunity.amount)).where(Opportunity.tenant_id == tid, Opportunity.stage == "won")))),
                ("Ready-to-buy leads (SQL)", str(q(select(func.count()).select_from(Lead).where(Lead.tenant_id == tid, Lead.stage == "sql")))),
                ("Meetings booked", str(q(select(func.count()).select_from(Activity).where(Activity.tenant_id == tid, Activity.kind == "meeting", Activity.status == "open"))))]
    elif k == "marketing":
        out += [("New contacts (30 days)", str(q(select(func.count()).select_from(Contact).where(Contact.tenant_id == tid, Contact.created_at >= now() - timedelta(days=30))))),
                ("Journeys running", str(q(select(func.count()).select_from(Journey).where(Journey.tenant_id == tid, Journey.status == "running")))),
                ("Messages sent (30 days)", str(q(select(func.count()).select_from(Message).where(Message.tenant_id == tid, Message.direction == "out", Message.created_at >= now() - timedelta(days=30)))))]
    elif k == "support":
        out += [("Open customer cases", str(q(select(func.count()).select_from(Case).where(Case.tenant_id == tid, Case.status == "open"))))]
    elif k == "contacts":
        total = q(select(func.count()).select_from(Contact).where(Contact.tenant_id == tid, Contact.deleted_at.is_(None)))
        nocon = q(select(func.count()).select_from(Contact).where(Contact.tenant_id == tid, Contact.deleted_at.is_(None), Contact.consent_email.is_(False), Contact.consent_whatsapp.is_(False)))
        out += [("Contacts", str(total)), ("Without any consent", str(nocon))]
    elif k == "accounts":
        out += [("Billed (all time)", inr(q(select(func.sum(Invoice.total)).where(Invoice.tenant_id == tid, Invoice.status != "cancelled")))),
                ("Waiting to be paid", inr(q(select(func.sum(Invoice.total)).where(Invoice.tenant_id == tid, Invoice.status == "issued")))),
                ("Won deals not invoiced", str(q(select(func.count()).select_from(Opportunity).where(Opportunity.tenant_id == tid, Opportunity.stage == "won", Opportunity.invoice_status == "not_billed"))))]
    elif k == "payroll":
        out += [("Last payroll (gross)", inr(last.totals.get("gross", 0)) if last else "—"), ("People paid", str(last.totals.get("people", 0)) if last else "—")]
    elif k == "hr":
        out += [("Leave requests waiting", str(q(select(func.count()).select_from(LeaveRequest).where(LeaveRequest.tenant_id == tid, LeaveRequest.status == "pending")))),
                ("Company headcount", str(q(select(func.count()).select_from(User).where(User.tenant_id == tid, User.active.is_(True)))))]
    elif k == "legal":
        out += [("Signed contracts", str(q(select(func.count()).select_from(Contract).where(Contract.tenant_id == tid, Contract.status == "signed")))),
                ("Ending within 45 days", str(q(select(func.count()).select_from(Contract).where(Contract.tenant_id == tid, Contract.status == "signed", Contract.end_date <= now() + timedelta(days=45), Contract.end_date >= now()))))]
    elif k == "procurement":
        prods = list(db.scalars(select(Product).where(Product.tenant_id == tid, Product.active.is_(True))))
        out += [("Items running low", str(sum(1 for p in prods if p.reorder_level and p.stock <= p.reorder_level))),
                ("Stock value (cost)", inr(sum(p.stock * (p.cost or 0) for p in prods))),
                ("Purchases waiting", str(q(select(func.count()).select_from(PurchaseRequest).where(PurchaseRequest.tenant_id == tid, PurchaseRequest.status == "pending"))))]
    return out


def strengths_and_risks(db: Session, tid: int, n: dict) -> tuple[list[str], list[str]]:
    good, bad = [], []
    if n["profit"] > 0:
        good.append(f"Profitable over the last 6 months: {inr_short(n['profit'])} after salaries and expenses.")
    elif n["revenue"] or n["costs"]:
        bad.append(f"Costs are higher than billed revenue over 6 months ({inr_short(-n['profit'])} short). Raise invoices for won deals and check spending.")
    if n["win_rate"] is not None:
        (good if n["win_rate"] >= 30 else bad).append(f"Win rate on closed deals is {n['win_rate']}%.")
    if n["pipeline"]:
        good.append(f"{inr_short(n['pipeline'])} of deals are in progress.")
    overdue = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.tenant_id == tid, Invoice.status == "issued", Invoice.due_on < now()))
    if overdue:
        bad.append(f"{overdue} invoice(s) are past their due date.")
    unbilled = db.scalar(select(func.count()).select_from(Opportunity).where(Opportunity.tenant_id == tid, Opportunity.stage == "won", Opportunity.invoice_status == "not_billed"))
    if unbilled:
        bad.append(f"{unbilled} won deal(s) haven't been invoiced yet.")
    low = sum(1 for p in db.scalars(select(Product).where(Product.tenant_id == tid, Product.active.is_(True))) if p.reorder_level and p.stock <= p.reorder_level)
    if low:
        bad.append(f"{low} stock item(s) are at or below reorder level.")
    else:
        good.append("All stock items are above their reorder level.")
    late = db.scalar(select(func.count()).select_from(Ticket).where(Ticket.tenant_id == tid, Ticket.escalated.is_(True), Ticket.status != "resolved"))
    if late:
        bad.append(f"{late} internal request(s) missed their due time.")
    ending = db.scalar(select(func.count()).select_from(Contract).where(Contract.tenant_id == tid, Contract.status == "signed", Contract.end_date <= now() + timedelta(days=45), Contract.end_date >= now()))
    if ending:
        bad.append(f"{ending} signed contract(s) end within 45 days.")
    sql = db.scalar(select(func.count()).select_from(Lead).where(Lead.tenant_id == tid, Lead.stage == "sql"))
    if sql:
        good.append(f"{sql} customer(s) are ready to buy right now.")
    return good, bad


GENERIC = {"People", "Open helpdesk requests"}


def ceo_overview(db: Session, user: User) -> dict:
    """Everything the CEO looks at: money, leads by temperature, deals, departments and their heads, strengths and risks."""
    tid = user.tenant_id
    tenant = db.get(Tenant, tid)
    n = company_numbers(db, tid)
    good, bad = strengths_and_risks(db, tid, n)
    cfg = tenant.settings or {}
    mql_at, sql_at = cfg.get("mql_score", 50), cfg.get("sql_score", 75)
    open_leads = list(db.scalars(select(Lead).where(Lead.tenant_id == tid, Lead.stage.in_(["new", "nurturing", "mql", "sql"]))))
    temp = {"hot": sum(1 for x in open_leads if x.score >= sql_at),
            "warm": sum(1 for x in open_leads if mql_at <= x.score < sql_at),
            "cold": sum(1 for x in open_leads if x.score < mql_at)}
    stages = dict(db.execute(select(Lead.stage, func.count()).where(Lead.tenant_id == tid).group_by(Lead.stage)).all())
    deals = dict(db.execute(select(Opportunity.stage, func.count()).where(Opportunity.tenant_id == tid).group_by(Opportunity.stage)).all())
    open_deals = sum(v for k, v in deals.items() if k not in ("won", "lost"))
    funnel = [("All leads", sum(stages.values())), ("Marketing qualified (MQL)", stages.get("mql", 0)),
              ("Sales qualified (SQL)", stages.get("sql", 0)), ("Deals open", open_deals), ("Deals won", deals.get("won", 0))]
    fmax = max([c for _, c in funnel] + [1])
    funnel = [{"label": a, "n": c, "w": round(c / fmax * 100)} for a, c in funnel]
    this_m = n["series"][-1]
    waiting = sum(i.balance for i in db.scalars(select(Invoice).where(Invoice.tenant_id == tid, Invoice.status == "issued")))
    from ..models import Quote, SalesTarget
    from .sales_extra import achieved
    month = (now() + IST).strftime("%Y-%m")
    targets = {t.user_id: t.amount for t in db.scalars(select(SalesTarget).where(SalesTarget.tenant_id == tid, SalesTarget.month == month))}
    got = achieved(db, tid, list(targets), month)
    target = {"t": sum(targets.values()), "g": sum(got.values())}
    target["pct"] = round(target["g"] / target["t"] * 100) if target["t"] else None
    quotes_open = db.scalar(select(func.coalesce(func.sum(Quote.taxable), 0)).where(Quote.tenant_id == tid, Quote.status.in_(["sent", "accepted"])))
    overdue = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.tenant_id == tid, Invoice.status == "issued", Invoice.due_on < now()))
    sellers = db.execute(select(User.name, func.sum(Opportunity.amount)).join(User, User.id == Opportunity.owner_id)
                         .where(Opportunity.tenant_id == tid, Opportunity.stage == "won").group_by(User.name)
                         .order_by(func.sum(Opportunity.amount).desc()).limit(5)).all()
    low = [p for p in db.scalars(select(Product).where(Product.tenant_id == tid, Product.active.is_(True)).order_by(Product.name))
           if p.reorder_level and p.stock <= p.reorder_level]
    rows = []
    for d in db.scalars(select(Department).where(Department.tenant_id == tid).order_by(Department.id)):
        nums = dept_numbers(db, d)
        key = next(((k, v) for k, v in nums if k not in GENERIC and not k.startswith("Salary cost")), None)
        late = db.scalar(select(func.count()).select_from(Ticket).where(Ticket.tenant_id == tid, Ticket.dept_kind == d.kind,
                                                                       Ticket.escalated.is_(True), Ticket.status != "resolved"))
        rows.append({"d": d, "head": db.get(User, d.head_user_id) if d.head_user_id else None, "people": nums[0][1], "key": key, "late": late})
    cxos = list(db.scalars(select(User).where(User.tenant_id == tid, User.role == "cxo", User.active.is_(True)).order_by(User.id)))
    from ..config import settings as _cfg
    from ..security import setup_gaps
    gaps = setup_gaps(user)
    heads_set = sum(1 for r in rows if r["head"])
    getting_started = None
    if gaps or heads_set < len(rows):
        getting_started = [
            ("Add your People & HR head", "Your HR head adds everyone else and decides who is head, senior, junior or assistant.",
             "people_admin" not in gaps, "/setup/users"),
            ("Add your IT / system admin", "Looks after mail, WhatsApp, agents and the company rules.", "setup" not in gaps, "/setup/users"),
            ("Department heads", f"{heads_set} of {len(rows)} departments have a head. HR sets these in Departments & heads.",
             heads_set == len(rows), "/setup/departments"),
            ("Mail for welcome emails", "So new people get their set-password email (see .env: SMTP).", bool(_cfg.SMTP_HOST), "/setup/integrations"),
        ]
    return {"n": n, "good": good, "bad": bad, "temp": temp, "funnel": funnel, "open_deals": open_deals, "this_m": this_m,
            "waiting": waiting, "overdue": overdue, "sellers": sellers, "low": low, "rows": rows, "cxos": cxos,
            "mql_at": mql_at, "sql_at": sql_at, "won_n": deals.get("won", 0), "getting_started": getting_started, "target": target, "quotes_open": quotes_open}


@router.get("")
def company(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "insights")
    kinds = _allowed_kinds(user)
    depts = [d for d in db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)) if kinds is None or d.kind in kinds]
    if user.role == "dept_head" and len(depts) == 1:
        return back(f"/insights/{depts[0].id}")
    n = company_numbers(db, user.tenant_id)
    good, bad = strengths_and_risks(db, user.tenant_id, n)
    heads = {d.id: db.get(User, d.head_user_id) if d.head_user_id else None for d in depts}
    cards = [{"d": d, "head": heads[d.id], "nums": dept_numbers(db, d)[:4]} for d in depts]
    return render(request, "insights/company.html", n=n, good=good, bad=bad, cards=cards, full=False)  # money lives on the CEO overview


@router.get("/{did}")
def department(did: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "insights")
    d = db.scalars(select(Department).where(Department.tenant_id == user.tenant_id, Department.id == did)).first()
    kinds = _allowed_kinds(user)
    if not d or (kinds is not None and d.kind not in kinds):
        raise HTTPException(404, "Not found.")
    team = sorted(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.department_id == d.id, User.active.is_(True))),
                  key=lambda u: (ROLE_RANK.get(u.role, 9), u.name))
    tickets = list(db.scalars(select(Ticket).where(Ticket.tenant_id == user.tenant_id, Ticket.dept_kind == d.kind, Ticket.status != "resolved")
                              .order_by(Ticket.sla_due).limit(10)))
    levels = {}
    for u in team:
        levels[ROLE_RANK.get(u.role, 9), u.role] = levels.get((ROLE_RANK.get(u.role, 9), u.role), 0) + 1
    return render(request, "insights/department.html", d=d, nums=dept_numbers(db, d), team=team, tickets=tickets,
                  summary_only=user.role == "owner", levels=[(r, c) for (_, r), c in sorted(levels.items())],
                  head=db.get(User, d.head_user_id) if d.head_user_id else None)
