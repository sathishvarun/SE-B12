"""My money: imports from PhonePe, Google Pay, Paytm and bank statements, duplicates, numbers, agents, privacy."""
import io
import os
import time

from conftest import Browser, admin_browser, new_user, wait_run

SAMPLES = os.path.join(os.path.dirname(__file__), "..", "samples")


def imp(b, name, password=""):
    raw = open(os.path.join(SAMPLES, name), "rb").read()
    r = b.c.post("/api/money/import", files={"file": (name, raw, "application/octet-stream")},
                 data={"password": password}, headers={"X-CSRF-Token": b.csrf})
    assert r.status_code == 200, r.text
    return r.json()


def test_phonepe_gpay_paytm_bank_and_duplicates(app_started):
    b = new_user(app_started)
    p = imp(b, "phonepe_statement_sample.pdf")
    assert p["ok"] and p["source"] == "PhonePe" and p["added"] == 105
    g = imp(b, "gpay_statement_sample.pdf")
    assert g["ok"] and g["source"] == "Google Pay" and g["added"] == 104
    k = imp(b, "bank_statement_sample.csv")
    assert k["ok"] and k["source"] == "Bank" and k["dupes"] == 60 and k["added"] == 2   # UPI rows matched by ref
    t = imp(b, "paytm_statement_sample.xlsx")
    assert t["ok"] and t["source"] == "Paytm" and t["added"] == 25
    again = imp(b, "phonepe_statement_sample.pdf")
    assert again["added"] == 0 and again["dupes"] == 105
    agents = [s["agent"] for s in p["steps"]]
    assert agents[0] == "Money Manager" and "Importer" in agents and "Categoriser" in agents
    s = b.get("/api/money/summary?month=2026-11").json()
    assert s["month"] == "2026-11" and s["spent"] > 0 and s["received"] >= 62000
    cats = {r["category"] for r in s["by_category"]}
    assert {"Food delivery", "EMI and loans", "Rent", "Fuel"} <= cats
    assert any(a["kind"] == "unusual" for a in s["alerts"])          # November food spike
    payees = {r["payee"] for r in s["recurring"]}
    assert {"NETFLIX", "BAJAJ FINANCE EMI", "HOUSE OWNER RENT"} <= payees
    txs = b.get("/api/money/transactions?search=ATM").json()
    assert txs and txs[0]["category"] == "Cash withdrawal"
    assert any(r["category"] == "Salary" for r in b.get("/api/money/transactions?direction=credit").json())


def test_numbers_are_exact(app_started):
    b = new_user(app_started)
    imp(b, "phonepe_statement_sample.pdf")
    imp(b, "gpay_statement_sample.pdf")
    import csv
    rows = list(csv.reader(open(os.path.join(SAMPLES, "bank_statement_sample.csv"))))
    s = b.get("/api/money/summary?month=2026-09").json()
    txs = b.get("/api/money/transactions?month=2026-09&direction=debit").json()
    assert abs(sum(t["amount"] for t in txs) - s["spent"]) < 0.01
    assert abs(sum(r["amount"] for r in s["by_category"]) - s["spent"]) < 0.01


def test_edit_category_remember_and_budget_alert(app_started):
    b = new_user(app_started)
    imp(b, "paytm_statement_sample.xlsx")
    tx = b.get("/api/money/transactions").json()[0]
    r = b.post(f"/api/money/transactions/{tx['id']}", {"category": "Eating out", "tag": "business", "remember": True}).json()
    assert r["changed"] == 25
    assert all(t["category"] == "Eating out" and t["tag"] == "business" for t in b.get("/api/money/transactions").json())
    assert b.post(f"/api/money/transactions/{tx['id']}", {"category": "Nonsense"}).status_code == 400
    assert b.post("/api/money/budgets", {"category": "Eating out", "limit": 500}).status_code == 200
    s = b.get("/api/money/summary").json()
    assert s["business_spent"] > 0
    assert any(a["kind"] == "budget" and "Eating out" in a["text"] for a in s["alerts"])


def test_bad_files_and_password_pdf(app_started):
    b = new_user(app_started)
    def up(name, raw, pw=""):
        return b.c.post("/api/money/import", files={"file": (name, raw, "application/pdf")}, data={"password": pw},
                        headers={"X-CSRF-Token": b.csrf}).json()
    assert not up("x.pdf", b"not a pdf")["ok"]
    assert not up("x.exe", b"MZ")["ok"]
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter()
    for pg in PdfReader(os.path.join(SAMPLES, "phonepe_statement_sample.pdf")).pages:
        w.add_page(pg)
    w.encrypt("1234abcd")
    buf = io.BytesIO(); w.write(buf)
    assert "password" in up("locked.pdf", buf.getvalue())["error"].lower()
    assert "wrong" in up("locked.pdf", buf.getvalue(), "nope")["error"].lower()
    ok = up("locked.pdf", buf.getvalue(), "1234abcd")
    assert ok["ok"] and ok["added"] == 105
    adm = admin_browser(app_started)
    assert adm.get("/api/admin/money").json()["failed_30d"] >= 3


def test_money_privacy_between_users_and_admin(app_started):
    a = new_user(app_started)
    imp(a, "phonepe_statement_sample.pdf")
    tx = a.get("/api/money/transactions").json()[0]
    b = new_user(app_started, name="Selvi Raj")
    assert b.get("/api/money/transactions").json() == []
    assert b.post(f"/api/money/transactions/{tx['id']}", {"category": "Other"}).status_code == 404
    assert b.delete(f"/api/money/transactions/{tx['id']}").status_code == 404
    rid = a.post("/api/money/ask", {"question": "How much did I spend on Swiggy?"}).json()["id"]
    assert wait_run(a, rid)["status"] == "done"
    assert b.get(f"/api/runs/{rid}").status_code == 404
    adm = admin_browser(app_started)
    run = [r for r in adm.get("/api/admin/runs").json() if r["id"] == rid][0]
    assert run["question"] == "Private money question"
    assert all(s["text"] == "(hidden for privacy)" for s in run["steps"])
    assert tx["id"] not in {t["id"] for t in adm.get("/api/money/transactions").json()}  # admin can't see users' money
    assert "Swiggy" not in adm.get("/api/admin/money").text


def test_money_report_team(app_started):
    b = new_user(app_started)
    imp(b, "phonepe_statement_sample.pdf")
    rid = b.post("/api/money/insights", {"month": "2026-11"}).json()["id"]
    r = wait_run(b, rid)
    assert r["status"] == "done" and r["kind"] == "money_report"
    agents = [s["agent"] for s in r["steps"]]
    order = [a for a in agents if a != "Money Manager"]
    assert order == ["Expense Tracker", "Income Tracker", "Cash Book Keeper", "Credit Collector", "Loan Tracker", "Savings Optimiser"]
    for x, y in zip(agents, agents[1:]):
        assert "Money Manager" in (x, y)   # every handover goes through the main agent
    assert r["answer"]["save"] and r["answer"]["chart"]["labels"]
    assert b.post(f"/api/runs/{rid}/rerun").status_code == 200


def test_people_names_not_sent_to_ai():
    from app import money, money_agents
    unknown = [(1, {"counterparty": "Ravi Kumar"}), (2, {"counterparty": "KUMARAN TEXTILES PVT LTD"}),
               (3, {"counterparty": "9876543210@ybl"})]
    names = sorted({t["counterparty"] for _, t in unknown if not money.looks_like_person(t["counterparty"])})
    assert "Ravi Kumar" not in names and "KUMARAN TEXTILES PVT LTD" in names
    assert money_agents.mask("9876543210@ybl") == "[upi-id]"


def test_delete_import_and_all(app_started):
    b = new_user(app_started)
    r = imp(b, "paytm_statement_sample.xlsx")
    s = b.get("/api/money/summary").json()
    iid = s["imports"][0]["id"]
    assert b.delete(f"/api/money/imports/{iid}").status_code == 200
    assert b.get("/api/money/transactions").json() == []
    imp(b, "paytm_statement_sample.xlsx")
    b.post("/api/money/budgets", {"category": "Groceries", "limit": 4000})
    assert b.post("/api/money/delete-all", {"confirm": "no"}).status_code == 400
    assert b.post("/api/money/delete-all", {"confirm": "DELETE"}).status_code == 200
    assert b.get("/api/money/summary").json()["empty"]


def test_admin_can_switch_money_off(app_started):
    adm = admin_browser(app_started)
    u = new_user(app_started)
    adm.post("/api/admin/settings", {"money_enabled": 0})
    assert u.get("/api/money/summary").status_code == 403
    assert u.get("/api/me").json()["money_enabled"] is False
    adm.post("/api/admin/settings", {"money_enabled": 1})
    assert u.get("/api/money/summary").status_code == 200
    assert adm.post("/api/admin/settings", {"money_enabled": 5}).status_code == 400


def test_excel_export_and_demo_has_money(app_started):
    d = Browser()
    d.post("/api/auth/demo"); d.refresh_csrf()
    s = d.get("/api/money/summary").json()
    assert not s["empty"] and len(s["months"]) == 3
    x = d.get("/api/money/export.xlsx?month=2026-11")
    assert x.status_code == 200 and x.content[:2] == b"PK"
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(x.content))
    assert {"Summary", "Transactions", "Recurring"} <= set(wb.sheetnames)


def test_account_export_and_delete_include_money(app_started):
    b = new_user(app_started)
    imp(b, "paytm_statement_sample.xlsx")
    assert "money_transactions" in b.get("/api/account/export").text
    assert b.post("/api/account/delete", {"confirm": "DELETE"}).status_code == 200
    from app import db
    assert db.one("SELECT COUNT(*) n FROM transactions t LEFT JOIN users u ON u.id=t.user_id WHERE u.id IS NULL")["n"] == 0


def test_admin_source_switches(app_started):
    adm = admin_browser(app_started)
    m = adm.get("/api/admin/money").json()
    assert [x["name"] for x in m["sources"]][:4] == ["PhonePe", "Google Pay", "Paytm", "Bank"]
    u = new_user(app_started)
    assert adm.post("/api/admin/money/source", {"key": "money_src_phonepe", "enabled": False}).status_code == 200
    r = imp(u, "phonepe_statement_sample.pdf")
    assert not r["ok"] and "switched off" in r["error"]
    assert imp(u, "gpay_statement_sample.pdf")["ok"]
    assert u.get("/api/me").json()["money_sources"]["phonepe"] is False
    adm.post("/api/admin/money/source", {"key": "money_src_phonepe", "enabled": True})
    assert imp(u, "phonepe_statement_sample.pdf")["ok"]
    assert u.post("/api/admin/money/source", {"key": "money_src_bank", "enabled": False}).status_code == 403
    assert adm.post("/api/admin/money/source", {"key": "max_retries", "enabled": False}).status_code == 400


def test_pages_bust_browser_cache(app_started):
    html = Browser().get("/signin").text
    assert "/static/css/kanakku.css?v=" in html and "/static/js/signin.js?v=" in html
