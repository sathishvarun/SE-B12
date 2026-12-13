"""Quotations → invoice → payments, collections reminders, sales targets, customer credit details and contact import."""
from datetime import timedelta

from sqlalchemy import select

from app.agents import collections_agent
from app.db import SessionLocal
from app.models import Account, Contact, Invoice, Opportunity, Product, Quote, SalesTarget, User, now
from app.services.mailer import OUTBOX
from conftest import login, page_token, real_tid

CEO = ("owner@skminimart.com", "OwnerPass2026")


def _uid(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first().id


def _new_mail(before):
    return [f.read_text(encoding="utf-8").split("\n", 1)[0] for f in set(OUTBOX.glob("*.html")) - before]


def test_quote_to_invoice_to_payment(started):
    with SessionLocal() as db:
        o = db.scalars(select(Opportunity).where(Opportunity.tenant_id == real_tid(), Opportunity.name == "Hotel Annam — monthly rice and oil")).first()
        rice = db.scalars(select(Product).where(Product.tenant_id == real_tid(), Product.name == "Ponni rice 25 kg")).first()
        oid, pid, disc = o.id, rice.id, o.discount_pct or 0
    rep = login("kavin.r@skminimart.com")
    tok = page_token(rep, f"/opportunities/{oid}")
    r = rep.post(f"/opportunities/{oid}/quote", data={"csrf": tok, "product1": pid, "qty1": "10", "gst1": "5", "valid_days": "10"})
    assert r.status_code == 303
    with SessionLocal() as db:
        q = db.scalars(select(Quote).where(Quote.opportunity_id == oid).order_by(Quote.id.desc())).first()
        assert q.status == "draft" and q.taxable == round(10 * round(rice.price * (1 - disc / 100), 2), 2) and q.cgst == q.sgst
        qid = q.id
    before = set(OUTBOX.glob("*.html"))
    rep.post(f"/quotes/{qid}", data={"csrf": page_token(rep, f"/quotes/{qid}"), "action": "send"})
    assert any("ramesh@hotelannam.example" in h for h in _new_mail(before))
    rep.post(f"/quotes/{qid}", data={"csrf": page_token(rep, f"/quotes/{qid}"), "action": "accepted"})
    # Another rep's team can't see this quote
    assert login("priyanka.m@skminimart.com").get(f"/quotes/{qid}").status_code == 404
    # Sales can't bill; Finance can, in one click, using the customer's payment days
    assert rep.post(f"/finance/quotes/{qid}/bill", data={"csrf": tok}).status_code == 403
    fin = login("bala.accounts@skminimart.com")
    assert "Accepted quotes to bill" in fin.get("/finance").text
    assert fin.post(f"/finance/quotes/{qid}/bill", data={"csrf": page_token(fin, "/finance")}).status_code == 303
    with SessionLocal() as db:
        inv = db.scalars(select(Invoice).where(Invoice.quote_id == qid)).first()
        acc = db.get(Account, inv.account_id)
        assert db.get(Quote, qid).status == "billed" and inv.total == db.get(Quote, qid).total
        assert abs((inv.due_on - inv.issued_on).days - acc.payment_terms) <= 1
        iid, total = inv.id, inv.total
    tok = page_token(fin, f"/finance/invoices/{iid}")
    # non-cash payments need a reference; can't pay more than the balance
    assert "reference" in fin.post(f"/finance/invoices/{iid}/payment", data={"csrf": tok, "amount": "100", "mode": "UPI"},
                                   follow_redirects=True).text
    assert "between" in fin.post(f"/finance/invoices/{iid}/payment", data={"csrf": tok, "amount": str(total + 50), "mode": "Cash"},
                                 follow_redirects=True).text
    fin.post(f"/finance/invoices/{iid}/payment", data={"csrf": tok, "amount": "1000", "mode": "UPI", "reference": "UTR123"})
    with SessionLocal() as db:
        inv = db.get(Invoice, iid)
        assert inv.status == "issued" and inv.balance == round(total - 1000, 2)
    fin.post(f"/finance/invoices/{iid}/payment", data={"csrf": tok, "amount": f"{total - 1000:.2f}", "mode": "NEFT/RTGS", "reference": "UTR456"})
    with SessionLocal() as db:
        assert db.get(Invoice, iid).status == "paid" and db.get(Invoice, iid).balance == 0


def test_collections_agent_reminds_weekly_then_asks_for_a_call(started):
    with SessionLocal() as db:
        acc = db.scalars(select(Account).where(Account.tenant_id == real_tid(), Account.name == "Hotel Annam")).first()
        inv = Invoice(tenant_id=acc.tenant_id, number="TEST/LATE/1", account_id=acc.id, customer_name=acc.name, items=[], taxable=10000,
                      cgst=250, sgst=250, total=10500, status="issued", issued_on=now() - timedelta(days=40), due_on=now() - timedelta(days=25))
        db.add(inv)
        db.commit()
        iid = inv.id
    before = set(OUTBOX.glob("*.html"))
    with SessionLocal() as db:
        collections_agent.check(db, None)
        db.commit()
        collections_agent.check(db, None)  # same week: no second mail
        db.commit()
        assert db.get(Invoice, iid).reminders_sent == 1
    mails = _new_mail(before)
    assert sum("ramesh@hotelannam.example" in h and "TEST/LATE/1" in h for h in mails) == 1
    with SessionLocal() as db:
        inv = db.get(Invoice, iid)
        inv.reminders_sent, inv.last_reminder_at = 2, now() - timedelta(days=8)
        db.commit()
        before = set(OUTBOX.glob("*.html"))
        collections_agent.check(db, None)
        db.commit()
    mails = _new_mail(before)
    assert any("kavin.r@skminimart.com" in h and "Please call" in h for h in mails)  # the salesperson is asked to call
    fin = login("bala.accounts@skminimart.com")
    assert "TEST/LATE/1" in fin.get("/finance/collections").text
    assert login("kavin.r@skminimart.com").get("/finance/collections").status_code == 403


def test_targets_set_by_head_shown_to_rep_and_ceo(started):
    month = (now() + timedelta(hours=5, minutes=30)).strftime("%Y-%m")
    kavin, arun = _uid("kavin.r@skminimart.com"), _uid("arun.k@skminimart.com")
    rep = login("kavin.r@skminimart.com")
    assert rep.post("/targets", data={"csrf": page_token(rep, "/targets"), "month": month, f"t_{kavin}": "9999999"}).status_code == 403
    head = login("sakthivel.sales@skminimart.com")
    assert head.post("/targets", data={"csrf": page_token(head, "/targets"), "month": month, f"t_{kavin}": "144000"}).status_code == 303
    with SessionLocal() as db:
        assert db.scalars(select(SalesTarget).where(SalesTarget.user_id == kavin, SalesTarget.month == month)).first().amount == 144000
    # A team lead can only set targets for their own team (Arun can't set his own)
    lead = login("arun.k@skminimart.com")
    assert lead.post("/targets", data={"csrf": page_token(lead, "/targets"), "month": month, f"t_{arun}": "1"}).status_code == 403
    assert "Your target this month" in rep.get("/").text
    assert "Sales target this month" in login(*CEO).get("/").text
    # Finance and HR don't get targets
    assert login("bala.accounts@skminimart.com").get("/targets").status_code == 403


def test_credit_limit_only_by_heads(started):
    with SessionLocal() as db:
        aid = db.scalars(select(Account).where(Account.tenant_id == real_tid(), Account.name == "Hotel Annam")).first().id
    rep = login("kavin.r@skminimart.com")
    tok = page_token(rep, f"/accounts/{aid}")
    rep.post(f"/accounts/{aid}/edit", data={"csrf": tok, "credit_limit": "9999999", "customer_type": "Hotel", "pincode": "638001"})
    with SessionLocal() as db:
        a = db.get(Account, aid)
        assert a.credit_limit != 9999999 and a.pincode == "638001"
    assert "GSTIN has 15" in rep.post(f"/accounts/{aid}/edit", data={"csrf": tok, "gst_number": "33ABC"}, follow_redirects=True).text
    head = login("sakthivel.sales@skminimart.com")
    head.post(f"/accounts/{aid}/edit", data={"csrf": page_token(head, f"/accounts/{aid}"), "credit_limit": "200000", "payment_terms": "21"})
    with SessionLocal() as db:
        a = db.get(Account, aid)
        assert a.credit_limit == 200000 and a.payment_terms == 21


def test_import_contacts_skips_duplicates(started):
    csv_text = ("first_name,last_name,email,phone,city,company,consent_email\n"
                "Malar,V,malar@newshop.example,9876500011,Tiruppur,Malar Stores,yes\n"
                "Ramesh,G,ramesh@hotelannam.example,,Erode,,yes\n"          # already in the CRM
                "NoContact,,,,Salem,,no\n"                                  # no email or phone
                "Bad,,not-an-email,,Salem,,no\n")
    assert login("kavin.r@skminimart.com").get("/contacts/import").status_code == 403
    anand = login("anand.p@skminimart.com")
    tok = page_token(anand, "/contacts/import")
    r = anand.post("/contacts/import", data={"csrf": tok}, files={"file": ("list.csv", csv_text.encode(), "text/csv")})
    assert r.status_code == 200 and "already in the CRM" in r.text
    with SessionLocal() as db:
        c = db.scalars(select(Contact).where(Contact.email == "malar@newshop.example")).first()
        assert c and c.consent_email and c.source == "import" and c.account.name == "Malar Stores"
        assert db.scalars(select(Contact).where(Contact.first_name == "NoContact")).first() is None
        tid = db.scalars(select(User).where(User.email == "anand.p@skminimart.com")).first().tenant_id
        assert len(list(db.scalars(select(Contact).where(Contact.tenant_id == tid, Contact.email == "ramesh@hotelannam.example")))) == 1
    # Uploading again adds nobody
    r = anand.post("/contacts/import", data={"csrf": page_token(anand, "/contacts/import")},
                   files={"file": ("list.csv", csv_text.encode(), "text/csv")})
    assert '<div class="label">Added</div><div class="num">0</div>' in r.text
