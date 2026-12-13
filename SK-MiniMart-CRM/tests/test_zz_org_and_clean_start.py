"""Org chart reporting line, then (last, because it empties the database) removing the sample data and setting up from scratch."""
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Contact, Department, Invoice, Tenant, User
from conftest import login, page_token

CEO = ("owner@skminimart.com", "OwnerPass2026")


def _uid(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first().id


def test_org_chart_shows_full_reporting_line(started):
    kavin = login("kavin.r@skminimart.com")
    html = kavin.get("/people").text.split('class="chain"')[1].split("Whole company")[0]
    # Kavin → Arun (team lead) → Sakthivel (Sales head) → Prakash (COO) → Sathish (CEO), in that order from the top
    order = [html.find(n) for n in ("Sathish", "Prakash V", "Sakthivel M", "Arun K", "Kavin R")]
    assert all(i > 0 for i in order) and order == sorted(order)
    assert "reports to <b>Arun K</b>" in html
    arun = kavin.get(f"/people?id={_uid('arun.k@skminimart.com')}").text
    assert "Reports to Arun (2)" in arun and "Kavin R" in arun.split("Reports to Arun")[1]
    found = kavin.get("/people?q=payroll").text
    assert "Saranya V" in found


def test_clear_sample_data_then_ceo_sets_up_hr(started):
    ceo = login(*CEO)
    tok = page_token(ceo, "/platform")
    assert "Remove the sample data" in ceo.get("/platform").text
    assert "Type CLEAR" in ceo.post("/platform/clear-sample-data", data={"csrf": tok, "confirm": "yes"}, follow_redirects=True).text
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Contact)) > 0  # nothing removed without CLEAR
    # Only the platform owner can do it
    assert login("hema.hr@skminimart.com").post("/platform/clear-sample-data", data={"csrf": tok, "confirm": "CLEAR"}).status_code == 403
    assert ceo.post("/platform/clear-sample-data", data={"csrf": tok, "confirm": "CLEAR"}).status_code == 303
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Tenant)) == 1
        assert [u.email for u in db.scalars(select(User))] == ["owner@skminimart.com"]
        assert db.scalar(select(func.count()).select_from(Department)) == 10
        assert db.scalar(select(func.count()).select_from(Contact)) == 0 and db.scalar(select(func.count()).select_from(Invoice)) == 0
        hr = db.scalars(select(Department).where(Department.kind == "hr")).first().id
    ceo = login(*CEO)  # same password still works
    home = ceo.get("/").text
    assert "Logins &amp; roles" in home and ceo.get("/setup/users").status_code == 200  # setup mode: no HR team yet
    tok = page_token(ceo, "/setup/users")
    r = ceo.post("/setup/users", data={"csrf": tok, "name": "Hema N", "email": "hema.new@skminimart.com", "role": "dept_head",
                                       "department_id": str(hr), "job_title": "HR Manager"})
    assert r.status_code == 303
    with SessionLocal() as db:
        assert db.scalars(select(User).where(User.email == "hema.new@skminimart.com")).first().role == "dept_head"
    # Now that HR exists, people admin leaves the CEO's login
    assert ceo.get("/setup/users").status_code == 403
    assert ceo.get("/setup").status_code == 200  # still no System admin, so the CEO keeps System for now
