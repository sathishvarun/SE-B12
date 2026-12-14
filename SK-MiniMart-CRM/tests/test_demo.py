"""Demo company for testers: one-click logins, locked shared logins, role guide, feedback form and inbox, reset."""
from sqlalchemy import func, select

from app import demo as D
from app.config import settings
from app.db import SessionLocal
from app.models import Contact, Feedback, Tenant, User
from app.seed import DEMO_SHARED_PASSWORD
from conftest import login, page_token


def _demo_on():
    settings.DEMO_COMPANY = True
    try:
        D.ensure_demo_company()
    finally:
        settings.DEMO_COMPANY = False


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def test_demo_company_is_separate_and_full(started):
    _demo_on()
    _demo_on()  # second call does nothing
    with SessionLocal() as db:
        ts = list(db.scalars(select(Tenant).where(Tenant.slug == "demo")))
        assert len(ts) == 1 and ts[0].settings["demo"]
        t = ts[0]
        users = list(db.scalars(select(User).where(User.tenant_id == t.id)))
        assert len(users) > 25 and all(u.email.endswith("@skdemo.example") for u in users)
        assert not any(u.is_platform_owner for u in users)
        assert db.scalar(select(func.count()).select_from(Contact).where(Contact.tenant_id == t.id)) >= 15
        real = db.scalars(select(User).where(User.email == "kavin.r@skminimart.com")).first()
        assert real and real.tenant_id != t.id  # the real sample company is untouched


def test_demo_page_lists_roles_and_password(started):
    _demo_on()
    html = _client().get("/demo").text
    for label in ("CEO / Owner", "CFO", "HR Manager", "IT System Admin", "Sales Executive"):
        assert label in html
    assert DEMO_SHARED_PASSWORD in html and "ceo@skdemo.example" in html
    for dept in ("Leadership", "Sales", "Marketing", "Customer support", "Finance &amp; accounts", "Payroll", "People &amp; HR",
                 "Procurement &amp; inventory", "Legal", "IT &amp; admin"):
        assert f'</i>{dept}</h2>' in html, dept  # every department, each with its own levels
    pos = [html.index(f'</i>{d}</h2>') for d in ("Leadership", "People &amp; HR", "Payroll", "Finance &amp; accounts", "Sales")]
    assert pos == sorted(pos)  # in hierarchy order
    assert "Sales Team Lead" in html and "Payroll Executive" in html and "Stores Executive" in html


def test_one_click_login_and_ceo_sees_overview_only(started):
    _demo_on()
    c = _client()
    tok = page_token(c, "/demo")
    r = c.post("/demo/login/ceo", data={"csrf": tok}, follow_redirects=True)
    assert r.status_code == 200 and "Demo company" in r.text and "Give feedback" in r.text
    assert c.get("/platform").status_code == 403  # demo CEO is never the platform owner
    assert c.post("/demo/login/nobody", data={"csrf": page_token(c, "/demo")}).status_code == 404
    assert _client().post("/demo/login/ceo", data={"csrf": "bad"}).status_code == 403


def test_typed_login_with_shared_password(started):
    _demo_on()
    c = login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD)
    assert "Demo company" in c.get("/").text


def test_shared_logins_are_locked(started):
    _demo_on()
    k = login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD)
    r = k.post("/me", data={"csrf": page_token(k, "/me"), "action": "password", "current": DEMO_SHARED_PASSWORD, "new": "Hacked@12345"},
               follow_redirects=True)
    assert "shared demo login" in r.text
    assert login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD).get("/").status_code == 200
    hr = login("hema.hr@skdemo.example", DEMO_SHARED_PASSWORD)
    with SessionLocal() as db:
        kid = db.scalars(select(User).where(User.email == "kavin.r@skdemo.example")).first().id
    r = hr.post(f"/setup/users/{kid}", data={"csrf": page_token(hr, "/setup/users"), "action": "toggle"}, follow_redirects=True)
    assert "shared demo login" in r.text
    with SessionLocal() as db:
        assert db.get(User, kid).active
    # wrong passwords never lock the shared login for the next tester
    for _ in range(7):
        _client().post("/login", data={"csrf": page_token(_client(), "/login"), "email": "arun.k@skdemo.example", "password": "wrong"})
    assert login("arun.k@skdemo.example", DEMO_SHARED_PASSWORD).get("/").status_code == 200


def test_feedback_from_tester_and_owner_inbox(started, owner):
    _demo_on()
    anon = _client()
    r = anon.post("/feedback", data={"csrf": page_token(anon, "/feedback"), "name": "", "overall": "5"}, follow_redirects=True)
    assert "your name" in r.text
    r = anon.post("/feedback", data={"csrf": page_token(anon, "/feedback"), "name": "Ravi", "overall": "4", "ease": "5", "looks": "3",
                                     "would_use": "yes", "voice": "worked", "liked": "Tamil voice is super", "problems": "Leave page slow",
                                     "tested_as": "CFO", "device": "Phone"}, follow_redirects=True)
    assert "Thank you" in r.text
    k = login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD)
    k.post("/feedback", data={"csrf": page_token(k, "/feedback"), "name": "Meena", "overall": "3"})
    with SessionLocal() as db:
        fb = db.scalars(select(Feedback).where(Feedback.name == "Meena")).first()
        assert fb.company.startswith("SK Mini Mart — Demo") and "Kavin" in fb.login_as
    assert k.get("/platform/feedback").status_code == 403
    inbox = owner.get("/platform/feedback").text
    assert "Tamil voice is super" in inbox and "Ravi" in inbox
    csv = owner.get("/platform/feedback.csv")
    assert csv.status_code == 200 and "Leave page slow" in csv.text


def test_reset_demo_keeps_feedback_and_real_company(started, owner):
    _demo_on()
    with SessionLocal() as db:
        before_fb = db.scalar(select(func.count()).select_from(Feedback))
        real_users = db.scalar(select(func.count()).select_from(User).where(User.email.like("%@skminimart.com")))
        old = db.scalars(select(Tenant).where(Tenant.slug == "demo")).first()
        n_contacts = db.scalar(select(func.count()).select_from(Contact).where(Contact.tenant_id == old.id))
        db.add(Feedback(name="Before reset", overall=5))
        gone = db.scalars(select(Contact).where(Contact.tenant_id == old.id)).first()
        gone.deleted_at = gone.created_at  # a tester "deleted" a customer
        db.commit()
        before_fb += 1
    r = owner.post("/platform/demo/reset", data={"csrf": page_token(owner, "/platform/feedback"), "confirm": "RESET"}, follow_redirects=True)
    assert "fresh again" in r.text
    with SessionLocal() as db:
        t = db.scalars(select(Tenant).where(Tenant.slug == "demo")).first()
        assert db.scalar(select(func.count()).select_from(Feedback)) == before_fb
        assert db.scalar(select(func.count()).select_from(Contact).where(Contact.tenant_id == t.id, Contact.deleted_at.is_(None))) == n_contacts
        assert db.scalar(select(func.count()).select_from(User).where(User.email.like("%@skminimart.com"))) == real_users
    assert login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD).get("/").status_code == 200


def test_excel_report_download_and_nightly(started, owner, tmp_path, monkeypatch):
    import io
    from datetime import datetime
    from openpyxl import load_workbook
    from app.services import feedback_report as FR
    _demo_on()
    anon = _client()
    anon.post("/feedback", data={"csrf": page_token(anon, "/feedback"), "name": "Excel Tester", "overall": "4", "tested_as": "CFO",
                                 "problems": "Payroll page needs a search box", "device": "Laptop", "would_use": "maybe"})
    r = owner.get("/platform/feedback.xlsx")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/vnd.openxmlformats")
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary", "All feedback", "Suggestions"]
    assert wb["Summary"]["B5"].value.startswith("=COUNTA(")
    names = [c.value for c in wb["All feedback"]["C"]]
    assert "Excel Tester" in names
    assert any("search box" in str(c.value) for c in wb["Suggestions"]["E"])
    k = login("kavin.r@skdemo.example", DEMO_SHARED_PASSWORD)
    assert k.get("/platform/feedback.xlsx").status_code == 403
    # nightly: nothing before 9 PM, one file at/after 9 PM, never twice
    monkeypatch.setattr(FR, "REPORT_DIR", tmp_path)
    with SessionLocal() as db:
        assert FR.nightly(db, datetime(2026, 12, 13, 20, 59)) is None
        p = FR.nightly(db, datetime(2026, 12, 13, 21, 0))
        assert p and p.name == "feedback-report-2026-12-13.xlsx" and p.stat().st_size > 3000
        assert FR.nightly(db, datetime(2026, 12, 13, 22, 30)) is None
    assert owner.get("/platform/reports/feedback-report-2026-12-13.xlsx").status_code == 200
    assert "2026-12-13" in owner.get("/platform/feedback").text
    assert owner.get("/platform/reports/..%2F..%2Fcrm.db").status_code == 404
    assert k.get("/platform/reports/feedback-report-2026-12-13.xlsx").status_code == 403
