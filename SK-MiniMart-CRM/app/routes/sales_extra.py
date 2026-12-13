"""More for Sales and Contact management: customer details and credit, quotations, monthly targets, contact import from CSV."""
import csv
import io
from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..agents import orchestrator
from ..agents.base import log
from ..db import get_db
from ..models import Account, Contact, Invoice, Lead, Opportunity, Product, Quote, SalesTarget, Tenant, User, now
from ..security import audit, can_edit, current_user, dept_kind, get_scoped, modules_for, need_module, scoped, team_ids
from ..services.calendar import IST
from ..services.mailer import render_email, send_email
from ..services.payroll import GST_RATES, financial_year, invoice_totals
from ..web import back, read_form, render

router = APIRouter()
CUSTOMER_TYPES = ["Hotel", "Restaurant", "Retail shop", "Supermarket", "Caterer", "Office canteen", "Hostel / mess", "Hospital", "School / college", "Other"]
STATES = ["Tamil Nadu", "Kerala", "Karnataka", "Andhra Pradesh", "Telangana", "Puducherry", "Maharashtra", "Delhi", "Other"]


def _edit(user: User):
    if not can_edit(user):
        raise HTTPException(403, "Your role is read only.")


def _company_state(t: Tenant) -> str:
    return (t.settings or {}).get("state", "Tamil Nadu")


def credit_used(db: Session, account_id: int) -> float:
    rows = db.scalars(select(Invoice).where(Invoice.account_id == account_id, Invoice.status == "issued"))
    return round(sum(i.balance for i in rows), 2)


# ------------------------------------------------------------------ Customer details
@router.post("/accounts/{aid}/edit")
async def account_edit(aid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "accounts")
    _edit(user)
    a = get_scoped(db, Account, aid, user)
    for key, size in (("industry", 80), ("city", 80), ("phone", 30), ("address", 300), ("pincode", 10), ("website", 160)):
        if key in f:
            setattr(a, key, f[key].strip()[:size])
    if f.get("customer_type") in CUSTOMER_TYPES:
        a.customer_type = f["customer_type"]
    if f.get("state") in STATES:
        a.state = f["state"]
    if "gst_number" in f:
        gst = f["gst_number"].strip().upper()
        if gst and len(gst) != 15:
            return back(f"/accounts/{aid}", request, "A GSTIN has 15 characters, for example 33ABCDE1234F1Z5.", "error")
        a.gst_number = gst
    # Credit limit and payment terms are money decisions: Sales head, Finance head or a CXO only.
    money_ok = user.role in ("dept_head", "cxo") and (dept_kind(user) in ("sales", "accounts") or user.role == "cxo")
    if money_ok:
        try:
            if f.get("credit_limit") not in (None, ""):
                a.credit_limit = max(0.0, float(f["credit_limit"]))
            if f.get("payment_terms") not in (None, ""):
                a.payment_terms = max(0, min(120, int(f["payment_terms"])))
        except ValueError:
            return back(f"/accounts/{aid}", request, "Credit limit and payment days must be numbers.", "error")
    audit(db, request, user, "account_edited", a.name)
    db.commit()
    return back(f"/accounts/{aid}", request, "Customer details saved.")


# ------------------------------------------------------------------ Quotations
def _quote_number(db: Session, tenant_id: int) -> str:
    fy = financial_year(now() + IST)
    count = db.scalar(select(func.count()).select_from(Quote).where(Quote.tenant_id == tenant_id, Quote.number.like(f"Q/{fy}/%")))
    return f"Q/{fy}/{count + 1:04d}"


@router.get("/quotes")
def quotes_page(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "quotes")
    quotes = list(db.scalars(scoped(db, Quote, user).order_by(Quote.created_at.desc())))
    return render(request, "sales/quotes.html", quotes=quotes)


@router.post("/opportunities/{oid}/quote")
async def quote_new(oid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "quotes")
    _edit(user)
    o = get_scoped(db, Opportunity, oid, user)
    t = db.get(Tenant, user.tenant_id)
    lines = []
    for i in range(1, 6):
        pid = f.get(f"product{i}")
        if not pid:
            continue
        p = db.scalars(select(Product).where(Product.tenant_id == t.id, Product.id == int(pid))).first()
        if not p:
            continue
        try:
            qty = float(f.get(f"qty{i}") or 1)
            gst = float(f.get(f"gst{i}") or 5)
        except ValueError:
            return back(f"/opportunities/{oid}", request, f"Line {i}: quantity must be a number.", "error")
        if qty <= 0 or gst not in GST_RATES:
            return back(f"/opportunities/{oid}", request, f"Line {i}: check the quantity and GST rate.", "error")
        rate = round(p.price * (1 - (o.discount_pct or 0) / 100), 2)
        lines.append({"desc": f"{p.name} ({p.unit})", "qty": qty, "rate": rate, "gst": gst, "product_id": p.id})
    if not lines:
        return back(f"/opportunities/{oid}", request, "Pick at least one product for the quote.", "error")
    state = o.account.state if o.account else _company_state(t)
    totals = invoice_totals(lines, (state or "").lower() == _company_state(t).lower())
    q = Quote(tenant_id=t.id, number=_quote_number(db, t.id), opportunity_id=o.id, account_id=o.account_id,
              customer_name=o.account.name if o.account else (o.contact.full_name if o.contact else o.name), items=lines,
              valid_until=now() + timedelta(days=int(f.get("valid_days") or 15)), note=f.get("note", "")[:300],
              owner_id=o.owner_id or user.id, **totals)
    db.add(q)
    if o.stage in ("qualify",):
        o.stage = "proposal"
    db.flush()
    log(db, t.id, "Person", "Quote made", f"{user.name}: {q.number} for {q.customer_name}, ₹{q.total:,.0f}", target_type="opportunity", target_id=o.id)
    db.commit()
    return back(f"/quotes/{q.id}", request, f"Quote {q.number} is ready. Check it, then send it to the customer.")


def _quote(db: Session, qid: int, user: User) -> Quote:
    need_module(user, "quotes")
    return get_scoped(db, Quote, qid, user)


@router.get("/quotes/{qid}")
def quote_view(qid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = _quote(db, qid, user)
    contact = None
    if q.account_id:
        contact = db.scalars(select(Contact).where(Contact.account_id == q.account_id, Contact.email != "", Contact.deleted_at.is_(None))).first()
    return render(request, "sales/quote.html", q=q, t=db.get(Tenant, user.tenant_id), contact=contact)


@router.post("/quotes/{qid}")
async def quote_action(qid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    _edit(user)
    q = _quote(db, qid, user)
    action = f.get("action")
    o = db.get(Opportunity, q.opportunity_id) if q.opportunity_id else None
    if action == "send":
        c = db.scalars(select(Contact).where(Contact.account_id == q.account_id, Contact.email != "", Contact.deleted_at.is_(None))).first() \
            if q.account_id else None
        if not c:
            return back(f"/quotes/{qid}", request, "No email address for this customer yet. Add one on the contact first.", "error")
        t = db.get(Tenant, user.tenant_id)
        html = render_email("invoice", c.first_name,
                            [f"Thank you for your interest. Here is our quotation {q.number} for {q.customer_name}.",
                             "Prices include the discount we agreed. Reply to this mail to confirm and we'll arrange delivery."],
                            details=[("Quote", q.number), ("Before GST", f"₹{q.taxable:,.2f}"), ("Total with GST", f"₹{q.total:,.2f}"),
                                     ("Valid until", q.valid_until.strftime("%d %b %Y") if q.valid_until else "—")]
                            + [(it["desc"], f"{it['qty']:g} × ₹{it['rate']:,.2f}") for it in q.items[:5]],
                            sign_off_team=f"{user.name}, {t.name}")
        send_email(c.email, f"Quotation {q.number} from {t.name}", html, reply_to=user.email)
        q.status = "sent"
        if o and o.stage in ("qualify", "proposal"):
            o.stage = "proposal"
        msg = f"Quote sent to {c.full_name} ({c.email})."
    elif action in ("accepted", "rejected") and q.status in ("draft", "sent"):
        q.status = action
        if o and action == "accepted":
            o.amount = q.taxable
            o.discount_pct = 0
            if o.stage not in ("won", "lost"):
                o.stage = "negotiation"
        msg = ("Marked accepted. Mark the deal won when the order is confirmed; Finance can bill this quote straight away."
               if action == "accepted" else "Marked rejected.")
    else:
        msg = "Nothing changed."
    audit(db, request, user, f"quote_{action}", q.number)
    db.commit()
    return back(f"/quotes/{qid}", request, msg)


# ------------------------------------------------------------------ Sales targets
def _month(m: str | None) -> str:
    cur = (now() + IST).strftime("%Y-%m")
    if not m or len(m) != 7 or m[4] != "-":
        return cur
    return m


def achieved(db: Session, tenant_id: int, user_ids: list[int], month: str) -> dict[int, float]:
    y, mo = int(month[:4]), int(month[5:])
    from datetime import datetime
    start = datetime(y, mo, 1) - IST
    end = (datetime(y + (mo == 12), mo % 12 + 1, 1)) - IST
    rows = db.execute(select(Opportunity.owner_id, func.sum(Opportunity.amount * (1 - Opportunity.discount_pct / 100)))
                      .where(Opportunity.tenant_id == tenant_id, Opportunity.stage == "won", Opportunity.owner_id.in_(user_ids or [-1]),
                             Opportunity.won_on >= start, Opportunity.won_on < end).group_by(Opportunity.owner_id)).all()
    return {uid: round(v or 0, 2) for uid, v in rows}


def _sales_people(db: Session, user: User) -> list[User]:
    if user.role == "cxo" or (user.role == "dept_head" and dept_kind(user) == "sales"):
        stmt = select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True), User.department.has(kind="sales"))
    else:
        stmt = select(User).where(User.id.in_(team_ids(db, user) or {user.id}))
    return [u for u in db.scalars(stmt.order_by(User.name)) if u.role not in ("owner", "cxo", "dept_head")]


@router.get("/targets")
def targets_page(request: Request, month: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    need_module(user, "targets")
    month = _month(month)
    people = _sales_people(db, user)
    tg = {t.user_id: t.amount for t in db.scalars(select(SalesTarget).where(SalesTarget.tenant_id == user.tenant_id, SalesTarget.month == month,
                                                                          SalesTarget.user_id.in_([p.id for p in people] or [-1])))}
    got = achieved(db, user.tenant_id, [p.id for p in people], month)
    rows = [{"u": p, "target": tg.get(p.id, 0), "got": got.get(p.id, 0),
             "pct": round(got.get(p.id, 0) / tg[p.id] * 100) if tg.get(p.id) else None} for p in people]
    total_t, total_g = sum(r["target"] for r in rows), sum(r["got"] for r in rows)
    can_set = user.role in ("dept_head", "manager", "cxo")
    y, m = int(month[:4]), int(month[5:])
    prev = f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"
    nxt = f"{y + (m == 12)}-{m % 12 + 1:02d}"
    return render(request, "sales/targets.html", rows=rows, month=month, total_t=total_t, total_g=total_g, can_set=can_set, prev=prev, nxt=nxt,
                  month_label=__import__("datetime").datetime(y, m, 1).strftime("%B %Y"))


@router.post("/targets")
async def targets_save(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    f = await read_form(request)
    need_module(user, "targets")
    if user.role not in ("dept_head", "manager", "cxo"):
        raise HTTPException(403, "Targets are set by the Sales head or your team lead.")
    month = _month(f.get("month"))
    allowed = {p.id for p in _sales_people(db, user)} - {user.id}
    changed = 0
    for key, val in f.items():
        if not key.startswith("t_"):
            continue
        uid = int(key[2:])
        if uid not in allowed:
            raise HTTPException(403, "You can only set targets for your own team.")
        try:
            amt = max(0.0, float(val or 0))
        except ValueError:
            return back(f"/targets?month={month}", request, "Targets must be numbers.", "error")
        row = db.scalars(select(SalesTarget).where(SalesTarget.tenant_id == user.tenant_id, SalesTarget.user_id == uid, SalesTarget.month == month)).first()
        if not row:
            row = SalesTarget(tenant_id=user.tenant_id, user_id=uid, month=month)
            db.add(row)
        row.amount, row.set_by = amt, user.id
        changed += 1
    audit(db, request, user, "targets_set", f"{month}: {changed} people")
    db.commit()
    return back(f"/targets?month={month}", request, "Targets saved.")


# ------------------------------------------------------------------ Import contacts
IMPORT_MAX_ROWS = 2000
COLUMNS = {"first_name": ["first_name", "first name", "name", "firstname"], "last_name": ["last_name", "last name", "surname", "lastname"],
           "email": ["email", "email address", "e-mail"], "phone": ["phone", "mobile", "phone number", "whatsapp"],
           "city": ["city", "town"], "company": ["company", "business", "account", "shop"], "business_type": ["business_type", "type", "business type"],
           "consent_email": ["consent_email", "email ok", "email consent"], "consent_whatsapp": ["consent_whatsapp", "whatsapp ok", "whatsapp consent"],
           "language": ["language", "lang"]}


def _can_import(user: User) -> bool:
    return "import_contacts" in modules_for(user) and can_edit(user)


def _norm_phone(p: str) -> str:
    digits = "".join(ch for ch in p if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


def _yes(v: str) -> bool:
    return (v or "").strip().lower() in ("yes", "y", "true", "1", "ok", "ஆம்")


@router.get("/contacts/import")
def import_page(request: Request, user: User = Depends(current_user)):
    if not _can_import(user):
        raise HTTPException(403, "Importing is done by the Contact management team or a team lead.")
    return render(request, "sales/import.html", result=None)


@router.post("/contacts/import")
async def import_run(request: Request, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not _can_import(user):
        raise HTTPException(403, "Importing is done by the Contact management team or a team lead.")
    form = await request.form()
    from ..security import check_csrf
    check_csrf(request, form.get("csrf"))
    up = form.get("file")
    if not up or not hasattr(up, "read"):
        return back("/contacts/import", request, "Choose a CSV file first.", "error")
    raw = await up.read()
    if len(raw) > 2_000_000:
        return back("/contacts/import", request, "That file is over 2 MB. Split it into smaller files.", "error")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return back("/contacts/import", request, "The file has no header row.", "error")
    heads = {h.strip().lower(): h for h in reader.fieldnames if h}
    pick = {k: next((heads[a] for a in aliases if a in heads), None) for k, aliases in COLUMNS.items()}
    if not pick["first_name"] or not (pick["email"] or pick["phone"]):
        return back("/contacts/import", request, "The file needs a name column and an email or phone column.", "error")
    existing = db.execute(select(Contact.email, Contact.phone).where(Contact.tenant_id == user.tenant_id, Contact.deleted_at.is_(None))).all()
    emails = {e.lower() for e, _ in existing if e}
    phones = {_norm_phone(p) for _, p in existing if p}
    accounts = {a.name.lower(): a for a in db.scalars(select(Account).where(Account.tenant_id == user.tenant_id))}
    added, dupes, bad, new_ids = 0, [], [], []
    for n, row in enumerate(reader, start=2):
        if n - 1 > IMPORT_MAX_ROWS:
            bad.append(f"Stopped after {IMPORT_MAX_ROWS} rows.")
            break
        get = lambda k: (row.get(pick[k]) or "").strip() if pick[k] else ""  # noqa: E731
        name = get("first_name")
        email, phone = get("email").lower(), get("phone")
        if not name or not (email or phone):
            bad.append(f"Row {n}: name and email or phone needed.")
            continue
        if email and ("@" not in email or "." not in email.split("@")[-1]):
            bad.append(f"Row {n}: '{email}' is not an email address.")
            continue
        if (email and email in emails) or (phone and _norm_phone(phone) in phones):
            dupes.append(f"Row {n}: {name} ({email or phone}) is already in the CRM.")
            continue
        first, last = (name.split(" ", 1) + [""])[:2] if not pick["last_name"] else (name, get("last_name"))
        acc_id = None
        if get("company"):
            a = accounts.get(get("company").lower())
            if not a:
                a = Account(tenant_id=user.tenant_id, name=get("company")[:160], city=get("city")[:80], owner_id=user.id)
                db.add(a)
                db.flush()
                accounts[a.name.lower()] = a
            acc_id = a.id
        c = Contact(tenant_id=user.tenant_id, account_id=acc_id, first_name=first[:80], last_name=last[:80], email=email[:160], phone=phone[:30],
                    city=get("city")[:80], business_type=get("business_type")[:80], language="ta" if get("language").lower() in ("ta", "tamil") else "en",
                    source="import", owner_id=user.id, consent_email=_yes(get("consent_email")), consent_whatsapp=_yes(get("consent_whatsapp")),
                    consent_note=f"Imported by {user.name} on {now():%d %b %Y} (consent as given in the file)")
        db.add(c)
        db.flush()
        db.add(Lead(tenant_id=user.tenant_id, contact_id=c.id, owner_id=user.id, signals=[]))
        emails.add(email) if email else None
        phones.add(_norm_phone(phone)) if phone else None
        new_ids.append(c.id)
        added += 1
    audit(db, request, user, "contacts_imported", f"{added} added, {len(dupes)} duplicates, {len(bad)} problems")
    db.commit()
    for cid in new_ids[:300]:
        background.add_task(orchestrator.on_contact_created, cid)
    return render(request, "sales/import.html", result={"added": added, "dupes": dupes[:50], "bad": bad[:50],
                                                        "dupes_n": len(dupes), "bad_n": len(bad)})
