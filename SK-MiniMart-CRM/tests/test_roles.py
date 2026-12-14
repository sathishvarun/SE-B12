"""Who does what: the CEO sees the business picture, HR runs people and leave, IT runs the system, teams approve their own work."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Department, Product, PurchaseRequest, Tenant, User
from conftest import login, page_token

CEO = ("owner@skminimart.com", "OwnerPass2026")


def _uid(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first().id


def _sk():
    with SessionLocal() as db:
        return db.scalars(select(Tenant).where(Tenant.slug == "sk-mini-mart")).first().id


def test_ceo_overview_is_business_only(started):
    ceo = login(*CEO)
    html = ceo.get("/").text
    for words in ("Hot leads", "Warm leads", "Cold leads", "Marketing qualified (MQL)", "Sales qualified (SQL)", "Revenue", "Costs",
                  "Who runs each department", "Sakthivel M", "Krishnaveni R", "Hema N", "Going well", "Needs attention", "Stock needed"):
        assert words in html, words
    # The CEO can view every department, but logins/roles stay with HR and system settings with IT
    for path in ("/leads", "/contacts", "/finance", "/payroll", "/people/employees", "/inventory", "/marketing/journeys"):
        assert ceo.get(path).status_code == 200, path
    for path in ("/setup", "/setup/users", "/setup/departments", "/approvals"):
        assert ceo.get(path).status_code == 403, path
    assert "Logins &amp; roles" not in html


def test_finance_family_cfo_accounts_head_cwo(started):
    cfo, acc, cwo = login("meenakshi.cfo@skminimart.com"), login("revathi.accounts@skminimart.com"), login("lavanya.cwo@skminimart.com")
    for c in (cfo, acc):  # all money: books, payroll and stock
        for path in ("/finance", "/payroll", "/inventory"):
            assert c.get(path).status_code == 200, path
    assert login("bala.accounts@skminimart.com").get("/payroll").status_code == 403  # juniors keep to the books
    assert login("mohan.r@skminimart.com").get("/payroll").status_code == 200       # the payroll team runs salaries
    assert login("mohan.r@skminimart.com").get("/finance").status_code == 403
    for path in ("/people/employees", "/payroll", "/contracts"):  # the CWO looks after the workforce
        assert cwo.get(path).status_code == 200, path
    assert cwo.get("/finance").status_code == 403


def test_ceo_department_view_shows_head_and_sizes_not_names(started):
    ceo = login(*CEO)
    with SessionLocal() as db:
        sales = db.scalars(select(Department).where(Department.tenant_id == _sk(), Department.kind == "sales")).first()
    html = ceo.get(f"/insights/{sales.id}").text
    assert "Sakthivel M" in html and "Team size by level" in html and "Kavin R" not in html
    head = login("sakthivel.sales@skminimart.com")
    assert "Kavin R" in head.get(f"/insights/{sales.id}").text


def test_hr_decides_roles_with_limits(started):
    kavin, priya = _uid("kavin.r@skminimart.com"), _uid("priya.a@skminimart.com")
    junior_hr = login("ramya.d@skminimart.com")
    tok = page_token(junior_hr, "/setup/users")
    # an HR executive can move people between junior, senior and assistant…
    assert junior_hr.post(f"/setup/users/{priya}", data={"csrf": tok, "role": "member"}).status_code == 303
    # …but can't make a department head, and can't change their own role
    assert junior_hr.post(f"/setup/users/{kavin}", data={"csrf": tok, "role": "dept_head"}).status_code == 403
    assert junior_hr.post(f"/setup/users/{_uid('ramya.d@skminimart.com')}", data={"csrf": tok, "role": "cxo"}).status_code == 403
    # nobody in HR can touch the CEO's login
    assert junior_hr.post(f"/setup/users/{_uid('owner@skminimart.com')}", data={"csrf": tok, "action": "toggle"}).status_code == 403
    hr_head = login("hema.hr@skminimart.com")
    tok = page_token(hr_head, "/setup/users")
    assert hr_head.post(f"/setup/users/{priya}", data={"csrf": tok, "role": "assistant"}).status_code == 303
    with SessionLocal() as db:
        assert db.get(User, priya).role == "assistant"
    # Sales people can't open the logins page at all
    assert login("sakthivel.sales@skminimart.com").get("/setup/users").status_code == 403


def test_it_admin_runs_the_system_only(it_admin):
    assert it_admin.get("/setup").status_code == 200
    assert it_admin.get("/setup/integrations").status_code == 200
    assert it_admin.get("/agents").status_code == 200
    for path in ("/setup/users", "/leads", "/contacts", "/payroll", "/finance", "/insights", "/people/employees"):
        assert it_admin.get(path).status_code == 403, path


def test_big_purchase_goes_to_cfo_not_ceo(started):
    with SessionLocal() as db:
        p = db.scalars(select(Product).where(Product.tenant_id == _sk())).first()
        pr = PurchaseRequest(tenant_id=_sk(), product_id=p.id, qty=500, est_cost=240000, reason="Festival stock",
                             raised_by=_uid("naveen.g@skminimart.com"))
        db.add(pr)
        db.commit()
        pid = pr.id
    ceo = login(*CEO)
    assert ceo.post(f"/inventory/purchases/{pid}", data={"csrf": page_token(ceo), "decision": "approve"}).status_code == 403
    head = login("selvam.procurement@skminimart.com")
    assert head.post(f"/inventory/purchases/{pid}", data={"csrf": page_token(head, "/inventory"), "decision": "approve"}).status_code == 403
    cfo = login("meenakshi.cfo@skminimart.com")
    assert "Festival stock" in cfo.get("/approvals").text
    assert cfo.post(f"/inventory/purchases/{pid}", data={"csrf": page_token(cfo, "/approvals"), "decision": "approve"}).status_code == 303
