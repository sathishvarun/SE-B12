"""Strict department menus, helpdesk routing and privacy, bank changes, purchases, legal, insights."""
import re

from sqlalchemy import select

from app.db import SessionLocal
from app.models import ChangeRequest, EmployeeProfile, Product, PurchaseRequest, Ticket, User
from conftest import login, page_token

MENUS = ["Sales", "Marketing", "Finance", "Payroll", "Legal", "Inventory", "System", "Customers", "People", "Agents", "Departments"]


def menus(client) -> set[str]:
    html = client.get("/").text
    nav = html.split('id="mainnav"')[1].split("</nav>")[0]
    return {m for m in MENUS if re.search(rf">{m}<", nav)}


def test_each_department_sees_only_its_menus(started):
    expect = {
        "bala.accounts@skminimart.com": {"Finance"},
        "keerthana.s@skminimart.com": {"Marketing", "Customers", "Agents"},
        "mohan.r@skminimart.com": {"Payroll"},
        "harish.b@skminimart.com": {"Legal"},
        "naveen.g@skminimart.com": {"Inventory"},
        "swetha.l@skminimart.com": {"Customers"},
        "kavin.r@skminimart.com": {"Sales", "Customers", "Agents"},
        "rahul.s@skminimart.com": set(),
        "ramya.d@skminimart.com": {"People"},
        "vignesh.it@skminimart.com": {"System", "Agents"},
    }
    for email, want in expect.items():
        assert menus(login(email)) == want, email
    # The CEO can open every department (no System menu: that stays with IT)
    ceo_menus = menus(login("owner@skminimart.com", "OwnerPass2026"))
    assert {"Customers", "Sales", "Marketing", "Finance", "Payroll", "Inventory", "Legal"} <= ceo_menus and "System" not in ceo_menus


def test_salary_request_goes_to_payroll_and_stays_private(started):
    rep = login("kavin.r@skminimart.com")
    tok = page_token(rep, "/helpdesk")
    r = rep.post("/helpdesk", data={"csrf": tok, "category": "Other", "subject": "Salary not credited for December",
                                    "body": "My salary was not credited yet."})
    tid = int(r.headers["location"].rsplit("/", 1)[1])
    with SessionLocal() as db:
        t = db.get(Ticket, tid)
        assert t.dept_kind == "payroll" and t.confidential and t.priority == "high"
        assert db.get(User, t.assigned_to).department.kind == "payroll"
    assert login("mohan.r@skminimart.com").get(f"/helpdesk/{tid}").status_code == 200
    assert login("rahul.s@skminimart.com").get(f"/helpdesk/{tid}").status_code == 404
    assert login("sneha.j@skminimart.com").get(f"/helpdesk/{tid}").status_code == 404
    assert rep.get(f"/helpdesk/{tid}").status_code == 200


def test_bank_change_needs_payroll_and_is_encrypted(started):
    rep = login("sneha.j@skminimart.com")
    tok = page_token(rep, "/me/profile")
    rep.post("/me/profile", data={"csrf": tok, "action": "bank", "bank_name": "Canara", "account": "123456789012", "bank_ifsc": "CNRB0001234"})
    with SessionLocal() as db:
        cr = db.scalars(select(ChangeRequest).where(ChangeRequest.status == "pending").order_by(ChangeRequest.id.desc())).first()
        assert "123456789012" not in cr.payload_enc and "••••9012" in cr.summary
    hr = login("hema.hr@skminimart.com")
    assert hr.post(f"/approvals/change/{cr.id}", data={"csrf": page_token(hr), "decision": "approve"}).status_code == 403
    pay = login("saranya.payroll@skminimart.com")
    pay.post(f"/approvals/change/{cr.id}", data={"csrf": page_token(pay, "/approvals"), "decision": "approve"})
    sneha = login("sneha.j@skminimart.com")
    with SessionLocal() as db:
        prof = db.scalars(select(EmployeeProfile).where(EmployeeProfile.user_id == db.scalars(select(User).where(User.email == "sneha.j@skminimart.com")).first().id)).first()
        assert prof.bank_name == "Canara" and "123456789012" not in prof.bank_account_enc
        uid = prof.user_id
    assert "123456789012" in pay.get(f"/people/employees/{uid}").text
    assert "123456789012" not in hr.get(f"/people/employees/{uid}").text and "9012" in hr.get(f"/people/employees/{uid}").text
    assert "••••" in sneha.get("/me/profile").text
    assert login("kavin.r@skminimart.com").get(f"/people/employees/{uid}").status_code == 403


def test_stock_agent_and_purchase_limits(started):
    with SessionLocal() as db:
        oil = db.scalars(select(Product).where(Product.name == "Groundnut oil 15 L")).first()
        pr = db.scalars(select(PurchaseRequest).where(PurchaseRequest.product_id == oil.id)).first()
        assert pr and pr.by_agent == "Stock agent" and pr.status == "pending"
        before = oil.stock
    junior = login("naveen.g@skminimart.com")
    assert junior.post(f"/inventory/purchases/{pr.id}", data={"csrf": page_token(junior, "/inventory"), "decision": "approve"}).status_code == 403
    head = login("selvam.procurement@skminimart.com")
    allowed = pr.est_cost <= 50000
    r = head.post(f"/inventory/purchases/{pr.id}", data={"csrf": page_token(head, "/inventory"), "decision": "approve"})
    if not allowed:
        assert r.status_code == 403
        cfo = login("meenakshi.cfo@skminimart.com")
        cfo.post(f"/inventory/purchases/{pr.id}", data={"csrf": page_token(cfo, "/approvals"), "decision": "approve"})
    head.post(f"/inventory/purchases/{pr.id}", data={"csrf": page_token(head, "/inventory"), "decision": "received"})
    with SessionLocal() as db:
        assert db.get(PurchaseRequest, pr.id).status == "received"
        assert db.get(Product, oil.id).stock == before + pr.qty


def test_legal_and_insights_access(started):
    assert login("harish.b@skminimart.com").get("/contracts").status_code == 200
    assert login("kavin.r@skminimart.com").get("/contracts").status_code == 403
    ceo = login("owner@skminimart.com", "OwnerPass2026")
    assert "Going well" in ceo.get("/").text and "Needs attention" in ceo.get("/").text
    assert "Procurement" in ceo.get("/insights").text
    head = login("sakthivel.sales@skminimart.com")
    r = head.get("/insights")
    assert r.status_code == 303  # straight to their own department
    assert "Open pipeline" in head.get(r.headers["location"]).text
    assert login("kavin.r@skminimart.com").get("/insights").status_code == 403
    cfo = login("meenakshi.cfo@skminimart.com")
    ins = cfo.get("/insights").text
    assert "Payroll" in ins and "Marketing" not in ins.split('id="main"')[1]
