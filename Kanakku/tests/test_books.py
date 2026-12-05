"""Petty cash, credit book, loans/EMI maths, gold and hand loans, chits, bills, home screen, Ask over all books."""
from datetime import date, timedelta

from conftest import Browser, admin_browser, new_user, wait_run

T = date.today()
D = lambda n=0: (T - timedelta(days=n)).isoformat()


def test_emi_maths_matches_bank_formula():
    from app import books
    emi = books.emi_amount(500000, 11.0, 36)
    assert abs(emi - 16369.29) < 1          # standard reducing-balance EMI
    sch = books.schedule(500000, 11.0, 36, date(2026, 1, 1), emi)
    assert len(sch) == 36 and sch[-1]["balance"] == 0
    assert abs(sum(r["principal"] for r in sch) - 500000) < 1


def test_petty_cash_day_and_close(app_started):
    u = new_user(app_started)
    assert u.post("/api/books/cash", {"date": D(1), "kind": "in", "amount": 5000, "category": "Owner put in"}).status_code == 200
    u.post("/api/books/cash", {"date": D(), "kind": "in", "amount": 2300, "category": "Shop sales (cash)"})
    u.post("/api/books/cash", {"date": D(), "kind": "out", "amount": 150, "category": "Tea and snacks"})
    u.post("/api/books/cash", {"date": D(), "kind": "out", "amount": 2000, "category": "Owner took for home", "person": "Self"})
    assert u.post("/api/books/cash", {"date": D(), "kind": "out", "amount": 10, "category": "Shop sales (cash)"}).status_code == 400
    assert u.post("/api/books/cash", {"date": D(), "kind": "out", "amount": -5, "category": "Transport"}).status_code == 400
    c = u.get("/api/books/cash").json()
    assert c["opening"] == 5000 and c["in"] == 2300 and c["out"] == 2150 and c["closing"] == 5150
    assert c["cash_in_hand"] == 5150 and c["owner_took_home"] == 2000
    r = u.post("/api/books/cash/close", {"date": D(), "counted": 5100}).json()
    assert r["difference"] == -50
    eid = c["entries"][0]["id"]
    assert u.delete(f"/api/books/cash/{eid}").status_code == 400   # closed day is locked


def test_credit_book(app_started):
    u = new_user(app_started)
    pid = u.post("/api/books/credit/party", {"name": "Ravi Kumar", "kind": "customer", "phone": "+91 98400 12345"}).json()["id"]
    sid = u.post("/api/books/credit/party", {"name": "Ponni Rice wholesale", "kind": "supplier"}).json()["id"]
    u.post("/api/books/credit/entry", {"party_id": pid, "kind": "bill", "amount": 1850, "date": D(20), "due_date": D(5)})
    u.post("/api/books/credit/entry", {"party_id": pid, "kind": "payment", "amount": 850, "date": D(2)})
    u.post("/api/books/credit/entry", {"party_id": sid, "kind": "bill", "amount": 42000, "date": D(10), "due_date": D(-20)})
    c = u.get("/api/books/credit").json()
    assert c["owed_to_me"] == 1000 and c["i_owe"] == 42000
    assert [p["name"] for p in c["overdue"]] == ["Ravi Kumar"]
    other = new_user(app_started, name="Selvi Raj")
    assert other.post("/api/books/credit/entry", {"party_id": pid, "kind": "bill", "amount": 1, "date": D()}).status_code == 404
    assert other.get("/api/books/credit").json()["parties"] == []


def test_loans_emi_gold_hand_and_prepay(app_started):
    u = new_user(app_started)
    start = date(T.year - 1, T.month, 1).isoformat()
    assert u.post("/api/books/loans", {"kind": "business", "name": "Shop loan", "lender": "Canara Bank", "principal": 500000,
                                        "rate": 11, "tenure_months": 36, "start_date": start}).status_code == 200
    u.post("/api/books/loans", {"kind": "gold", "name": "Gold loan", "lender": "Muthoot", "principal": 100000, "rate": 12,
                                "start_date": D(365), "grams": 40})
    u.post("/api/books/loans", {"kind": "lent", "name": "Lent to Arun", "lender": "Arun", "principal": 20000, "rate": 1.5,
                                "rate_basis": "month", "start_date": D(60), "due_date": D(-30)})
    assert u.post("/api/books/loans", {"kind": "business", "principal": 1000, "rate": 500, "tenure_months": 12,
                                        "start_date": D()}).status_code == 400
    b = u.get("/api/books/loans").json()
    emi = next(l for l in b["loans"] if l["kind"] == "business")
    gold = next(l for l in b["loans"] if l["kind"] == "gold")
    lent = next(l for l in b["loans"] if l["kind"] == "lent")
    assert abs(emi["emi"] - 16369.29) < 1 and emi["emis_paid"] >= 11 and 0 < emi["outstanding"] < 500000
    assert abs(gold["interest_so_far"] - 12000) < 50          # 12% a year on ₹1 lakh for a year
    assert lent["interest_so_far"] > 0 and b["lent_out"] == lent["outstanding"]
    assert b["you_owe"] == round(emi["outstanding"] + gold["outstanding"], 2)
    p = u.get(f"/api/books/loans/{emi['id']}/prepay?amount=50000").json()
    assert p["ok"] and p["interest_saved"] > 0 and p["months_saved"] >= 1
    u.post(f"/api/books/loans/{emi['id']}/payment", {"amount": 50000, "date": D(), "kind": "prepay"})
    after = next(l for l in u.get("/api/books/loans").json()["loans"] if l["kind"] == "business")
    assert abs(after["outstanding"] - (emi["outstanding"] - 50000)) < 1
    assert len(u.get(f"/api/books/loans/{emi['id']}/schedule").json()) == 36
    assert u.get(f"/api/books/loans/{gold['id']}/schedule").status_code == 400


def test_chits_and_bills(app_started):
    u = new_user(app_started)
    u.post("/api/books/chits", {"name": "Vinayaga 1 lakh", "chit_value": 100000, "months": 20, "monthly_amount": 5000,
                                "start_date": date(T.year, T.month, 1).isoformat()})
    c = u.get("/api/books/chits").json()["chits"][0]
    assert c["remaining_to_pay"] == 100000 and c["behind"] == 1
    assert u.post(f"/api/books/chits/{c['id']}/payment", {"month_no": 1, "date": D(), "paid": 4600, "dividend": 400}).status_code == 200
    assert u.post(f"/api/books/chits/{c['id']}/payment", {"month_no": 1, "date": D(), "paid": 4600}).status_code == 400
    c = u.get("/api/books/chits").json()["chits"][0]
    assert c["months_paid"] == 1 and c["dividend"] == 400 and c["remaining_to_pay"] == 95000 and c["behind"] == 0
    u.post(f"/api/books/chits/{c['id']}/prize", {"month": 5, "amount": 82000})
    assert u.get("/api/books/chits").json()["chits"][0]["prize_taken"]
    u.post("/api/books/bills", {"name": "House rent", "category": "Rent", "amount": 9000, "repeat": "monthly", "next_due": D(-3)})
    b = u.get("/api/books/bills").json()["bills"][0]
    assert b["days_left"] == 3
    nxt = u.post(f"/api/books/bills/{b['id']}/paid").json()["next_due"]
    assert nxt > b["next_due"]
    assert u.post("/api/books/bills", {"name": "X", "category": "Nope", "amount": 1, "repeat": "monthly", "next_due": D()}).status_code == 400


def test_home_screen_and_demo_person(app_started):
    d = Browser()
    d.post("/api/auth/demo"); d.refresh_csrf()
    me = d.get("/api/me").json()
    assert me["name"] == "Murugan" and me["business"] == "Sri Murugan Stores"
    h = d.get("/api/home").json()
    assert h["cash_in_hand"] > 0 and h["owed_to_me"] > 0 and h["i_owe"] > 0 and h["monthly_emi"] > 0
    assert h["upcoming"] and any("Rent" in u["what"] or "rent" in u["what"] for u in h["upcoming"])
    assert any("owes" in a["text"] or "Supplier" in a["text"] for a in h["alerts"])
    kinds = {l["kind"] for l in d.get("/api/books/loans").json()["loans"]}
    assert {"business", "vehicle", "gold", "lent"} <= kinds
    assert d.get("/api/books/chits").json()["chits"][0]["months_paid"] == 7
    x = d.get("/api/books/pack.xlsx")
    from openpyxl import load_workbook
    import io
    wb = load_workbook(io.BytesIO(x.content))
    assert {"Summary", "Petty cash", "Credit book", "Loans", "Chits", "Bills", "Business UPI"} <= set(wb.sheetnames)


def test_ask_kanakku_over_all_books_and_report(app_started):
    d = Browser()
    d.post("/api/auth/demo"); d.refresh_csrf()
    rid = d.post("/api/money/ask", {"question": "How much interest have I paid on loans this year?"}).json()["id"]
    assert wait_run(d, rid)["status"] == "done"
    from app import db
    f = db.one("SELECT * FROM files WHERE kind='ledger' AND user_id=(SELECT id FROM users WHERE email='demo@kanakku.local')")
    cols = [c["name"] for c in __import__("json").loads(f["columns_json"])]
    assert cols[:3] == ["book", "date", "party"] and "interest_part" in cols
    rid = d.post("/api/money/insights", {"month": ""}).json()["id"]
    r = wait_run(d, rid)
    assert r["status"] == "done" and r["answer"]["cash"] and r["answer"]["loans"]


def test_admin_book_switches_and_privacy(app_started):
    adm = admin_browser(app_started)
    rows = adm.get("/api/admin/books").json()
    assert {r["key"] for r in rows} == {"book_cash", "book_credit", "book_loans", "book_chits", "book_bills"}
    u = new_user(app_started)
    adm.post("/api/admin/money/source", {"key": "book_chits", "enabled": False})
    assert u.get("/api/books/chits").status_code == 403
    assert u.get("/api/me").json()["books"]["chits"] is False
    adm.post("/api/admin/money/source", {"key": "book_chits", "enabled": True})
    assert u.get("/api/books/chits").status_code == 200
    assert new_user(app_started).get("/api/admin/books").status_code == 403


def test_delete_account_removes_books(app_started):
    u = new_user(app_started)
    u.post("/api/books/cash", {"date": D(), "kind": "in", "amount": 100, "category": "Owner put in"})
    u.post("/api/books/loans", {"kind": "personal", "principal": 10000, "rate": 12, "tenure_months": 12, "start_date": D()})
    assert "cash_book" in u.get("/api/account/export").text
    u.post("/api/account/delete", {"confirm": "DELETE"})
    from app import db
    for t in ("cash_entries", "loans"):
        assert db.one(f"SELECT COUNT(*) n FROM {t} x LEFT JOIN users us ON us.id=x.user_id WHERE us.id IS NULL")["n"] == 0
