"""Tasks, attendance, notice board, expense claims, assets, suppliers & purchase orders, and the Tally/CA export."""
from datetime import timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Asset, Attendance, Expense, ExpenseClaim, Product, PurchaseRequest, Supplier, Task, User, now
from app.services.mailer import OUTBOX
from conftest import login, page_token, real_tid


def _uid(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first().id


def _new_mail(before):
    return [f.read_text(encoding="utf-8").split("\n", 1)[0] for f in set(OUTBOX.glob("*.html")) - before]


def test_tasks_only_down_the_line(started):
    kavin, sakthivel = _uid("kavin.r@skminimart.com"), _uid("sakthivel.sales@skminimart.com")
    arun = login("arun.k@skminimart.com")
    before = set(OUTBOX.glob("*.html"))
    arun.post("/tasks", data={"csrf": page_token(arun, "/tasks"), "title": "Send Pongal offer to Raman", "owner_id": str(kavin), "priority": "high"})
    assert any("kavin.r@skminimart.com" in h for h in _new_mail(before))
    k = login("kavin.r@skminimart.com")
    assert "Send Pongal offer to Raman" in k.get("/tasks").text and "Send Pongal offer to Raman" in k.get("/").text
    assert k.post("/tasks", data={"csrf": page_token(k, "/tasks"), "title": "Boss task", "owner_id": str(sakthivel)}).status_code == 403
    with SessionLocal() as db:
        tid = db.scalars(select(Task).where(Task.title == "Send Pongal offer to Raman")).first().id
    k.post(f"/tasks/{tid}", data={"csrf": page_token(k, "/tasks"), "action": "done"})
    with SessionLocal() as db:
        assert db.get(Task, tid).status == "done"
    assert login("priyanka.m@skminimart.com").post(f"/tasks/{tid}", data={"csrf": page_token(k, "/tasks"), "action": "reopen"}).status_code in (403, 404)


def test_attendance_and_register(started):
    k = login("kavin.r@skminimart.com")
    tok = page_token(k, "/attendance")
    k.post("/attendance", data={"csrf": tok, "action": "in", "mode": "Field visit", "note": "Erode"})
    assert "already checked in" in k.post("/attendance", data={"csrf": tok, "action": "in"}, follow_redirects=True).text
    k.post("/attendance", data={"csrf": tok, "action": "out"})
    with SessionLocal() as db:
        a = db.scalars(select(Attendance).where(Attendance.user_id == _uid("kavin.r@skminimart.com"))).first()
        assert a.check_in and a.check_out and a.mode == "Field visit"
    assert k.get("/people/attendance").status_code == 403
    html = login("ramya.d@skminimart.com").get("/people/attendance").text
    assert "Kavin R" in html and "working days" in html


def test_expense_claim_manager_then_finance(started):
    k = login("kavin.r@skminimart.com")
    k.post("/claims", data={"csrf": page_token(k, "/claims"), "category": "Courier", "amount": "350", "description": "Samples to Salem"})
    with SessionLocal() as db:
        c = db.scalars(select(ExpenseClaim).where(ExpenseClaim.description == "Samples to Salem")).first()
        assert c.approver_id == _uid("arun.k@skminimart.com") and c.status == "pending"
        cid = c.id
    other = login("sneha.j@skminimart.com")
    assert other.post(f"/claims/{cid}", data={"csrf": page_token(other, "/"), "action": "approve"}).status_code == 403
    arun = login("arun.k@skminimart.com")
    assert "Samples to Salem" in arun.get("/approvals").text
    arun.post(f"/claims/{cid}", data={"csrf": page_token(arun, "/approvals"), "action": "approve"})
    assert k.post(f"/claims/{cid}", data={"csrf": page_token(k, "/claims"), "action": "pay"}).status_code == 404  # can't pay yourself
    fin = login("bala.accounts@skminimart.com")
    assert "Samples to Salem" in fin.get("/finance/claims").text
    fin.post(f"/claims/{cid}", data={"csrf": page_token(fin, "/finance/claims"), "action": "pay", "paid_ref": "UTR77"})
    with SessionLocal() as db:
        assert db.get(ExpenseClaim, cid).status == "paid"
        assert db.scalars(select(Expense).where(Expense.category == "Staff reimbursements", Expense.amount == 350)).first()


def test_assets_by_it_shown_on_profile(started):
    kavin = _uid("kavin.r@skminimart.com")
    assert login("kavin.r@skminimart.com").get("/assets").status_code == 403
    it = login("rahul.s@skminimart.com")
    tok = page_token(it, "/assets")
    it.post("/assets", data={"csrf": tok, "name": "HP LaserJet M126", "kind": "Printer", "cost": "14000", "tag": "AST-PRN1"})
    with SessionLocal() as db:
        aid = db.scalars(select(Asset).where(Asset.tag == "AST-PRN1")).first().id
    it.post("/assets", data={"csrf": tok, "id": str(aid), "assigned_to": str(kavin), "status": "in_store"})
    with SessionLocal() as db:
        assert db.get(Asset, aid).status == "in_use"
    assert "HP LaserJet M126" in login("kavin.r@skminimart.com").get("/me/profile").text


def test_purchase_order_to_supplier_and_receive(started):
    with SessionLocal() as db:
        p = db.scalars(select(Product).where(Product.tenant_id == real_tid(), Product.name == "Ponni rice 25 kg")).first()
        sup = db.scalars(select(Supplier).where(Supplier.tenant_id == real_tid(), Supplier.name == "Kovai Wholesale Traders")).first()
        pr = PurchaseRequest(tenant_id=p.tenant_id, product_id=p.id, qty=10, est_cost=20000, status="approved", raised_by=_uid("naveen.g@skminimart.com"))
        db.add(pr)
        db.commit()
        pid, sid, stock0 = pr.id, sup.id, p.stock
    naveen = login("naveen.g@skminimart.com")
    before = set(OUTBOX.glob("*.html"))
    tok = page_token(naveen, "/inventory/purchases")
    assert "Give the agreed rate" in naveen.post(f"/inventory/purchases/{pid}/order", data={"csrf": tok, "supplier_id": str(sid), "rate": "0"},
                                                follow_redirects=True).text
    naveen.post(f"/inventory/purchases/{pid}/order", data={"csrf": tok, "supplier_id": str(sid), "rate": "2050"})
    assert any("orders@kovaiwholesale.example" in h for h in _new_mail(before))
    with SessionLocal() as db:
        pr = db.get(PurchaseRequest, pid)
        assert pr.status == "ordered" and pr.po_number.startswith("PO/") and pr.est_cost == 20500
    naveen.post(f"/inventory/purchases/{pid}", data={"csrf": tok, "decision": "received"})
    with SessionLocal() as db:
        assert db.get(PurchaseRequest, pid).status == "received"
        assert db.scalars(select(Product).where(Product.tenant_id == real_tid(), Product.name == "Ponni rice 25 kg")).first().stock == stock0 + 10
    assert login("kavin.r@skminimart.com").get("/inventory/suppliers").status_code == 403


def test_export_and_notice_board(started):
    fin = login("bala.accounts@skminimart.com")
    month = (now() + timedelta(hours=5, minutes=30)).strftime("%Y-%m")
    r = fin.get(f"/finance/export/sales.csv?month={month}")
    assert r.status_code == 200 and r.text.startswith("Voucher type,Date,Invoice no") and "text/csv" in r.headers["content-type"]
    assert login("kavin.r@skminimart.com").get(f"/finance/export/sales.csv?month={month}").status_code == 403
    k = login("kavin.r@skminimart.com")
    assert k.post("/announcements", data={"csrf": page_token(k, "/announcements"), "title": "Hi"}).status_code == 403
    hr = login("hema.hr@skminimart.com")
    hr.post("/announcements", data={"csrf": page_token(hr, "/announcements"), "title": "Godown stock count on Saturday", "body": "All hands."})
    assert "Godown stock count on Saturday" in k.get("/").text
    assert "Godown stock count on Saturday" in login("owner@skminimart.com", "OwnerPass2026").get("/").text
