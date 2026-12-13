"""Finance: invoices with GST, expenses, GST and payroll tax summary. For the CEO and the Accounts & finance team."""
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Account, Contact, Expense, Invoice, Opportunity, Payment, PayrollRun, Quote, Tenant, User, now
from ..security import audit, can_edit, current_user, need_module
from ..services.calendar import IST
from ..services.payroll import GST_RATES, financial_year, invoice_totals
from ..web import back, read_form, render

router = APIRouter(prefix="/finance")
EXPENSE_CATEGORIES = ["Purchase / stock", "Rent", "Electricity", "Transport & fuel", "Salaries (outside payroll)", "Software",
                      "Marketing", "Office supplies", "Repairs", "Professional fees", "Other"]


def _fin(user: User, write: bool = False):
    need_module(user, "finance")
    if write and not can_edit(user):
        raise HTTPException(403, "Your role is read only.")


def _company_state(t: Tenant) -> str:
    return (t.settings or {}).get("state", "Tamil Nadu")


def _next_number(db: Session, t: Tenant) -> str:
    fy = financial_year(now() + IST)
    prefix = (t.settings or {}).get("invoice_prefix") or "".join(w[0] for w in t.name.split()[:3]).upper()
    count = db.scalar(select(func.count()).select_from(Invoice).where(Invoice.tenant_id == t.id, Invoice.number.like(f"{prefix}/{fy}/%")))
    return f"{prefix}/{fy}/{count + 1:04d}"


@router.get("")
def overview(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    month_start = (now() + IST).replace(day=1, hour=0, minute=0, second=0, microsecond=0) - IST
    inv = list(db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.status != "cancelled")))
    exp = list(db.scalars(select(Expense).where(Expense.tenant_id == user.tenant_id)))
    m_inv = [i for i in inv if i.issued_on >= month_start]
    m_exp = [e for e in exp if e.spent_on >= month_start]
    kpi = {
        "billed": sum(i.total for i in m_inv),
        "collected": db.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.tenant_id == user.tenant_id,
                                                                                       Payment.received_on >= month_start)),
        "outstanding": sum(i.balance for i in inv),
        "spent": sum(e.amount + e.gst_amount for e in m_exp),
        "gst_out": sum(i.cgst + i.sgst + i.igst for i in m_inv), "gst_in": sum(e.gst_amount for e in m_exp),
    }
    kpi["gst_net"] = kpi["gst_out"] - kpi["gst_in"]
    overdue = [i for i in inv if i.status == "issued" and i.due_on and i.due_on < now()]
    to_bill = list(db.scalars(select(Opportunity).where(Opportunity.tenant_id == user.tenant_id, Opportunity.stage == "won",
                                                        Opportunity.invoice_status == "not_billed")))
    quotes = list(db.scalars(select(Quote).where(Quote.tenant_id == user.tenant_id, Quote.status == "accepted").order_by(Quote.created_at)))
    return render(request, "finance/overview.html", kpi=kpi, overdue=overdue, to_bill=to_bill, quotes=quotes, recent=sorted(inv, key=lambda i: i.issued_on, reverse=True)[:8])


@router.get("/invoices")
def invoices(request: Request, opp: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    items = list(db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id).order_by(Invoice.issued_on.desc())))
    prefill = None
    if opp:
        o = db.scalars(select(Opportunity).where(Opportunity.tenant_id == user.tenant_id, Opportunity.id == opp)).first()
        if o:
            prefill = {"opp": o, "name": o.account.name if o.account else (o.contact.full_name if o.contact else o.name),
                       "gstin": o.account.gst_number if o.account else "", "amount": round(o.amount * (1 - o.discount_pct / 100), 2)}
    accounts = list(db.scalars(select(Account).where(Account.tenant_id == user.tenant_id).order_by(Account.name)))
    return render(request, "finance/invoices.html", items=items, prefill=prefill, rates=GST_RATES, accounts=accounts,
                  state=_company_state(db.get(Tenant, user.tenant_id)))


@router.post("/invoices")
async def invoice_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _fin(user, write=True)
    t = db.get(Tenant, user.tenant_id)
    lines = []
    for i in range(1, 6):
        desc = f.get(f"desc{i}", "")
        if not desc:
            continue
        try:
            qty, rate, gst = float(f.get(f"qty{i}") or 1), float(f.get(f"rate{i}") or 0), float(f.get(f"gst{i}") or 18)
        except ValueError:
            return back("/finance/invoices", request, f"Line {i}: quantity, rate and GST must be numbers.", "error")
        if gst not in GST_RATES:
            return back("/finance/invoices", request, f"Line {i}: GST must be one of {', '.join(f'{r:g}%' for r in GST_RATES)}.", "error")
        lines.append({"desc": desc[:200], "qty": qty, "rate": rate, "gst": gst})
    if not f.get("customer_name") or not lines:
        return back("/finance/invoices", request, "Customer name and at least one line are needed.", "error")
    state = f.get("customer_state") or _company_state(t)
    totals = invoice_totals(lines, state.strip().lower() == _company_state(t).lower())
    opp_id = None
    if f.get("opportunity_id"):
        o = db.scalars(select(Opportunity).where(Opportunity.tenant_id == t.id, Opportunity.id == int(f["opportunity_id"]))).first()
        if o:
            opp_id = o.id
            o.invoice_status = "invoiced"
    acc = db.scalars(select(Account).where(Account.tenant_id == t.id, Account.name == f["customer_name"])).first()
    inv = Invoice(tenant_id=t.id, number=_next_number(db, t), opportunity_id=opp_id, account_id=acc.id if acc else None,
                  customer_name=f["customer_name"][:160],
                  customer_gstin=f.get("customer_gstin", "")[:20].upper(), customer_state=state[:60], items=lines,
                  due_on=now() + timedelta(days=int(f.get("due_days") or 15)), created_by=user.id, **totals)
    db.add(inv)
    audit(db, request, user, "invoice_created", f"{inv.number} ₹{inv.total:,.2f}")
    db.commit()
    return back(f"/finance/invoices/{inv.id}", request, f"Invoice {inv.number} created.")


@router.get("/invoices/{iid}")
def invoice_view(iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    inv = db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.id == iid)).first()
    if not inv:
        raise HTTPException(404, "Not found.")
    payments = list(db.scalars(select(Payment).where(Payment.invoice_id == inv.id).order_by(Payment.received_on)))
    return render(request, "finance/invoice.html", inv=inv, t=db.get(Tenant, user.tenant_id), payments=payments, modes=PAY_MODES)


@router.post("/invoices/{iid}")
async def invoice_status(iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _fin(user, write=True)
    inv = db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.id == iid)).first()
    if not inv or f.get("status") not in ("paid", "cancelled", "issued"):
        raise HTTPException(404, "Not found.")
    inv.status = f["status"]
    if inv.status == "paid" and inv.balance == 0 and (inv.amount_paid or 0) < inv.total:
        db.add(Payment(tenant_id=inv.tenant_id, invoice_id=inv.id, amount=round(inv.total - (inv.amount_paid or 0), 2), mode="Not recorded",
                       reference="Marked paid", recorded_by=user.id))
        inv.amount_paid = inv.total
    if inv.opportunity_id:
        o = db.get(Opportunity, inv.opportunity_id)
        o.invoice_status = {"paid": "paid", "issued": "invoiced", "cancelled": "not_billed"}[inv.status]
    audit(db, request, user, f"invoice_{inv.status}", inv.number)
    db.commit()
    return back(f"/finance/invoices/{iid}", request, f"Invoice marked {inv.status}.")


PAY_MODES = ["UPI", "NEFT/RTGS", "Cheque", "Cash", "Card"]


@router.post("/invoices/{iid}/payment")
async def invoice_payment(iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _fin(user, write=True)
    inv = db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.id == iid)).first()
    if not inv or inv.status != "issued":
        raise HTTPException(404, "Not found.")
    try:
        amt = round(float(f.get("amount") or 0), 2)
    except ValueError:
        return back(f"/finance/invoices/{iid}", request, "Amount must be a number.", "error")
    if amt <= 0 or amt > inv.balance + 0.01:
        return back(f"/finance/invoices/{iid}", request, f"Amount must be between ₹1 and the balance ₹{inv.balance:,.2f}.", "error")
    if f.get("mode") not in PAY_MODES:
        return back(f"/finance/invoices/{iid}", request, "Choose how it was paid.", "error")
    if f.get("mode") != "Cash" and not f.get("reference"):
        return back(f"/finance/invoices/{iid}", request, "Add the UTR, cheque number or card reference so it can be matched with the bank.", "error")
    db.add(Payment(tenant_id=inv.tenant_id, invoice_id=inv.id, amount=amt, mode=f["mode"], reference=f.get("reference", "")[:60], recorded_by=user.id))
    inv.amount_paid = round((inv.amount_paid or 0) + amt, 2)
    if inv.amount_paid >= inv.total - 0.01:
        inv.status = "paid"
        if inv.opportunity_id:
            db.get(Opportunity, inv.opportunity_id).invoice_status = "paid"
    audit(db, request, user, "payment_recorded", f"{inv.number} ₹{amt:,.2f} {f['mode']}")
    db.commit()
    return back(f"/finance/invoices/{iid}", request, "Fully paid. Thank you!" if inv.status == "paid" else f"Payment saved. ₹{inv.balance:,.2f} still open.")


@router.post("/invoices/{iid}/remind")
async def invoice_remind(iid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _fin(user, write=True)
    from ..agents import collections_agent
    inv = db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.id == iid)).first()
    if not inv or inv.balance <= 0:
        raise HTTPException(404, "Not found.")
    result = collections_agent.remind(db, inv, by=user.name)
    db.commit()
    nxt = "/finance/collections" if f.get("next") == "collections" else f"/finance/invoices/{iid}"
    return back(nxt, request, "Reminder sent." if result == "sent" else "No email address for this customer. Add one on their contact.",
                "ok" if result == "sent" else "error")


@router.get("/collections")
def collections(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    open_inv = [i for i in db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.status == "issued")
                                      .order_by(Invoice.due_on)) if i.balance > 0]
    buckets = {"Not due yet": 0.0, "1–30 days late": 0.0, "31–60 days late": 0.0, "61–90 days late": 0.0, "Over 90 days late": 0.0}
    rows = []
    for i in open_inv:
        late = (now() - i.due_on).days if i.due_on else 0
        key = ("Not due yet" if late <= 0 else "1–30 days late" if late <= 30 else "31–60 days late" if late <= 60
               else "61–90 days late" if late <= 90 else "Over 90 days late")
        buckets[key] += i.balance
        rows.append({"i": i, "late": late})
    total = sum(buckets.values())
    bars = [{"k": k, "v": v, "w": round(v / total * 100) if total else 0} for k, v in buckets.items()]
    return render(request, "finance/collections.html", rows=rows, bars=bars, total=total)


@router.post("/quotes/{qid}/bill")
async def bill_quote(qid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    await read_form(request)
    _fin(user, write=True)
    t = db.get(Tenant, user.tenant_id)
    q = db.scalars(select(Quote).where(Quote.tenant_id == t.id, Quote.id == qid)).first()
    if not q or q.status != "accepted":
        raise HTTPException(404, "Not found.")
    acc = db.get(Account, q.account_id) if q.account_id else None
    state = (acc.state if acc else None) or _company_state(t)
    lines = [{"desc": it["desc"], "qty": it["qty"], "rate": it["rate"], "gst": it["gst"]} for it in q.items]
    totals = invoice_totals(lines, state.lower() == _company_state(t).lower())
    inv = Invoice(tenant_id=t.id, number=_next_number(db, t), opportunity_id=q.opportunity_id, account_id=q.account_id, quote_id=q.id,
                  customer_name=q.customer_name, customer_gstin=acc.gst_number if acc else "", customer_state=state, items=lines,
                  due_on=now() + timedelta(days=acc.payment_terms if acc else 15), created_by=user.id, **totals)
    db.add(inv)
    q.status = "billed"
    if q.opportunity_id:
        db.get(Opportunity, q.opportunity_id).invoice_status = "invoiced"
    audit(db, request, user, "invoice_created", f"{inv.number} from quote {q.number}")
    db.commit()
    return back(f"/finance/invoices/{inv.id}", request, f"Invoice {inv.number} made from quote {q.number}.")


@router.get("/expenses")
def expenses(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    items = list(db.scalars(select(Expense).where(Expense.tenant_id == user.tenant_id).order_by(Expense.spent_on.desc()).limit(300)))
    names = {u.id: u.name for u in db.scalars(select(User).where(User.tenant_id == user.tenant_id))}
    return render(request, "finance/expenses.html", items=items, cats=EXPENSE_CATEGORIES, rates=GST_RATES, names=names)


@router.post("/expenses")
async def expense_new(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _fin(user, write=True)
    try:
        amount, rate = float(f.get("amount") or 0), float(f.get("gst_rate") or 0)
        spent = datetime.fromisoformat(f.get("spent_on")) - IST if f.get("spent_on") else now()
    except ValueError:
        return back("/finance/expenses", request, "Amount and date must be valid.", "error")
    if amount <= 0 or rate not in GST_RATES:
        return back("/finance/expenses", request, "Enter an amount and a valid GST rate.", "error")
    db.add(Expense(tenant_id=user.tenant_id, spent_on=spent, category=f.get("category") if f.get("category") in EXPENSE_CATEGORIES else "Other",
                   vendor=f.get("vendor", "")[:160], vendor_gstin=f.get("vendor_gstin", "")[:20].upper(), description=f.get("description", "")[:300],
                   amount=amount, gst_rate=rate, gst_amount=round(amount * rate / 100, 2), created_by=user.id))
    audit(db, request, user, "expense_added", f"₹{amount:,.2f} {f.get('category')}")
    db.commit()
    return back("/finance/expenses", request, "Expense saved.")


@router.get("/tax")
def tax(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _fin(user)
    months = defaultdict(lambda: {"sales": 0.0, "gst_out": 0.0, "purchases": 0.0, "gst_in": 0.0})
    for i in db.scalars(select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.status != "cancelled")):
        m = (i.issued_on + IST).strftime("%Y-%m")
        months[m]["sales"] += i.taxable
        months[m]["gst_out"] += i.cgst + i.sgst + i.igst
    for e in db.scalars(select(Expense).where(Expense.tenant_id == user.tenant_id)):
        m = (e.spent_on + IST).strftime("%Y-%m")
        months[m]["purchases"] += e.amount
        months[m]["gst_in"] += e.gst_amount
    rows = [{"month": m, **v, "net": v["gst_out"] - v["gst_in"]} for m, v in sorted(months.items(), reverse=True)][:12]
    runs = list(db.scalars(select(PayrollRun).where(PayrollRun.tenant_id == user.tenant_id, PayrollRun.status == "final")
                           .order_by(PayrollRun.month.desc()).limit(12)))
    return render(request, "finance/tax.html", rows=rows, runs=runs)
