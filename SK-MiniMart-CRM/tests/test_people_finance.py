"""Hierarchy, leave, payroll privacy, invoices/GST, notifications, top menu and search."""
from types import SimpleNamespace

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Invoice, LeaveRequest, Payslip, User
from app.services.mailer import OUTBOX
from app.services.payroll import invoice_totals, payslip
from conftest import login, page_token


def _user(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first()


def test_payroll_maths():
    s = SimpleNamespace(basic=20000, hra=8000, special=2000, other=0, pf=True, esi=True, professional_tax=208, monthly_tds=0)
    r = payslip(s, 30, 0)
    assert r["gross"] == 30000 and r["deductions"]["PF (employee 12%)"] == 1800  # capped at 15,000 basic
    assert "ESI (0.75%)" not in r["deductions"]  # gross above 21,000
    low = SimpleNamespace(basic=11000, hra=4400, special=1600, other=0, pf=True, esi=True, professional_tax=0, monthly_tds=0)
    r = payslip(low, 30, 3)  # 3 days loss of pay
    assert r["gross"] == round(17000 * 27 / 30, 2) and r["deductions"]["ESI (0.75%)"] == 115


def test_gst_split():
    same = invoice_totals([{"qty": 2, "rate": 1000, "gst": 18}], True)
    assert same == {"taxable": 2000, "cgst": 180, "sgst": 180, "igst": 0.0, "total": 2360}
    other = invoice_totals([{"qty": 1, "rate": 1000, "gst": 5}], False)
    assert other["igst"] == 50 and other["cgst"] == 0


def test_junior_cannot_see_payroll_or_others_payslips(started):
    cfo = login("saranya.payroll@skminimart.com")  # the Payroll team runs salaries; the CFO only sees dashboards
    tok = page_token(cfo, "/payroll")
    r = cfo.post("/payroll/run", data={"csrf": tok, "month": "2026-11"})
    assert r.status_code == 303
    run_id = int(r.headers["location"].rsplit("/", 1)[1])
    tok = page_token(cfo, f"/payroll/{run_id}")
    cfo.post(f"/payroll/{run_id}/finalise", data={"csrf": tok})
    kavin, arun = _user("kavin.r@skminimart.com"), _user("arun.k@skminimart.com")
    with SessionLocal() as db:
        arun_slip = db.scalars(select(Payslip).where(Payslip.user_id == arun.id, Payslip.run_id == run_id)).first()
        kavin_slip = db.scalars(select(Payslip).where(Payslip.user_id == kavin.id, Payslip.run_id == run_id)).first()
    rep = login("kavin.r@skminimart.com")
    assert rep.get("/payroll").status_code == 403
    assert rep.get(f"/people/payslips/{arun_slip.id}").status_code == 404
    assert rep.get(f"/people/payslips/{kavin_slip.id}").status_code == 200
    assert "2026-11" in rep.get("/people/payslips").text
    assert login("saranya.payroll@skminimart.com").get("/payroll").status_code == 200
    assert login("meenakshi.cfo@skminimart.com").get("/payroll").status_code == 403
    assert login("owner@skminimart.com", "OwnerPass2026").get("/payroll").status_code == 403  # CEO sees totals, not salaries


def test_leave_goes_to_hr_and_back(started):
    before = set(OUTBOX.glob("*.html"))
    rep = login("kavin.r@skminimart.com")
    tok = page_token(rep, "/people/leave")
    r = rep.post("/people/leave", data={"csrf": tok, "kind": "Casual leave", "start": "2027-01-05", "end": "2027-01-06", "reason": "Pongal trip"},
                 follow_redirects=True)
    assert "Hema N" in r.text
    with SessionLocal() as db:
        lr = db.scalars(select(LeaveRequest).where(LeaveRequest.reason == "Pongal trip")).first()
        assert lr.days == 2 and lr.approver_id == _user("hema.hr@skminimart.com").id
    new = [f.read_text(encoding="utf-8").split("\n", 1)[0] for f in set(OUTBOX.glob("*.html")) - before]
    assert any("arun.k@skminimart.com" in h for h in new)  # the team lead is told, but doesn't decide
    for email in ("bala.accounts@skminimart.com", "arun.k@skminimart.com", "sakthivel.sales@skminimart.com"):
        c = login(email)
        assert c.post(f"/people/leave/{lr.id}", data={"csrf": page_token(c, "/people/leave"), "decision": "approve"}).status_code == 403, email
    ceo = login("owner@skminimart.com", "OwnerPass2026")
    assert ceo.get("/people/leave").status_code == 403 and "Pongal trip" not in ceo.get("/approvals").text
    hr = login("ramya.d@skminimart.com")
    assert "Pongal trip" in hr.get("/people/leave").text
    tok = page_token(hr, "/people/leave")
    hr.post(f"/people/leave/{lr.id}", data={"csrf": tok, "decision": "approve", "note": "Enjoy"})
    with SessionLocal() as db:
        assert db.get(LeaveRequest, lr.id).status == "approved"


def test_invoice_flow_and_finance_access(started):
    acc = login("revathi.accounts@skminimart.com")
    tok = page_token(acc, "/finance/invoices")
    r = acc.post("/finance/invoices", data={"csrf": tok, "customer_name": "Raman Textiles", "customer_state": "Tamil Nadu",
                                            "desc1": "Grocery kits", "qty1": "10", "rate1": "1450", "gst1": "5"})
    assert r.status_code == 303
    with SessionLocal() as db:
        inv = db.scalars(select(Invoice).where(Invoice.customer_name == "Raman Textiles").order_by(Invoice.id.desc())).first()
        assert inv.number.startswith("SMM/") or "/" in inv.number
        assert inv.cgst == inv.sgst == 362.5 and inv.total == 15225
    tok = page_token(acc, "/finance/invoices")
    r = acc.post("/finance/invoices", data={"csrf": tok, "customer_name": "X", "desc1": "Y", "rate1": "100", "gst1": "12"}, follow_redirects=True)
    assert "GST must be one of" in r.text  # 12% slab no longer exists
    assert login("kavin.r@skminimart.com").get("/finance").status_code == 403
    assert login("hema.hr@skminimart.com").get("/finance/invoices").status_code == 403


def test_new_account_tells_lead_and_sales_head(started):
    before = set(OUTBOX.glob("*.html"))
    rep = login("kavin.r@skminimart.com")
    tok = page_token(rep, "/accounts")
    rep.post("/accounts/new", data={"csrf": tok, "name": "Annai Stores"})
    new = [f.read_text(encoding="utf-8").split("\n", 1)[0] for f in set(OUTBOX.glob("*.html")) - before]
    assert any("arun.k@skminimart.com" in h and "Annai Stores" in h for h in new)
    assert any("sakthivel.sales@skminimart.com" in h for h in new)


def test_top_menu_and_scoped_search(started):
    ceo = login("owner@skminimart.com", "OwnerPass2026")
    html = ceo.get("/").text
    assert 'class="topbar"' in html and "Hot leads" in html and "Who runs each department" in html and "Sakthivel M" in html
    assert "Priya Raman" not in ceo.get("/search?q=priya").text  # customer details stay with the teams
    rep = login("kavin.r@skminimart.com")
    assert "Priya Raman" not in rep.get("/search?q=priya").text
    assert "Finance" not in rep.get("/").text.split("Your apps")[1]


def test_cxo_sees_dashboards_not_work_menus(started):
    coo = login("prakash.coo@skminimart.com")
    home = coo.get("/").text
    assert "Who runs each department" in home  # the company overview dashboard
    for path in ("/leads", "/contacts", "/setup/users", "/payroll", "/finance"):
        assert coo.get(path).status_code == 403, path
    assert coo.get("/insights").status_code == 200 and "Org chart" in coo.get("/people").text
    # The people who do the work have every menu of their department
    head, lead = login("sakthivel.sales@skminimart.com"), login("arun.k@skminimart.com")
    assert "Priya Raman" in head.get("/leads?view=list").text
    for c in (head, lead):
        for path in ("/leads", "/contacts", "/opportunities", "/quotes"):
            assert c.get(path).status_code == 200, path
