"""Quick help scoping, case routing, seats, access requests, privacy erase."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import AccessRequest, Case, Contact, Department, Tenant, User
from conftest import login, page_token


def ask(client, q, page="/"):
    tok = page_token(client, "/")
    return client.post("/api/chat", json={"q": q, "page": page}, headers={"X-CSRF-Token": tok}).json()


def test_chat_answers_from_help(owner):
    d = ask(owner, "How does lead scoring work?")
    assert "score" in d["answer"].lower() and d["sources"]


def test_chat_record_for_owner_but_not_for_rep(owner, rep):
    d = ask(owner, "What is the status of Priya?")
    assert "Priya Raman" in d["answer"]
    d2 = ask(rep, "What is the status of Priya?")
    assert "Priya Raman" not in d2["answer"]


def test_chat_uses_open_page_only_if_allowed(owner, rep):
    with SessionLocal() as db:
        priya = db.scalars(select(Contact).where(Contact.first_name == "Priya")).first()
    assert "Priya Raman" in ask(owner, "tell me about this lead", f"/contacts/{priya.id}")["answer"]
    assert "Priya Raman" not in ask(rep, "tell me about this lead", f"/contacts/{priya.id}")["answer"]


def test_chat_other_company_never_leaks(other_company):
    d = ask(other_company, "status of Priya Raman textiles")
    assert "Priya Raman" not in d["answer"]


def test_chat_tamil(owner):
    d = ask(owner, "லீட் மதிப்பெண் எப்படி?")
    assert d["lang"] == "ta" and any("஀" <= ch <= "௿" for ch in d["answer"])


def test_chat_unknown_question_becomes_helpdesk_request_for_finance(rep):
    from app.models import Ticket
    d = ask(rep, "Why was GST invoice 4471 for zzqq printed twice?")
    assert d["ticket_id"] and "helpdesk request" in d["answer"]
    with SessionLocal() as db:
        t = db.get(Ticket, d["ticket_id"])
        assert t.dept_kind == "accounts" and t.assigned_to
        assert db.get(User, t.assigned_to).department.kind == "accounts"


def test_public_chat_asks_email_then_opens_case(started):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = page_token(c, "/login")
    d = c.post("/api/chat", json={"q": "Do you deliver to Ooty on Sundays xyzq?"}, headers={"X-CSRF-Token": tok}).json()
    assert d.get("need_email")
    d = c.post("/api/chat", json={"q": "Do you deliver to Ooty on Sundays xyzq?", "email": "v@example.com"}, headers={"X-CSRF-Token": tok}).json()
    assert d["case_id"]
    d = c.post("/api/chat", json={"q": "How do I get access?"}, headers={"X-CSRF-Token": tok}).json()
    assert "Request access" in d["answer"]
    # public visitors never see customer records
    d = c.post("/api/chat", json={"q": "Priya Raman status", "email": "v@example.com"}, headers={"X-CSRF-Token": tok}).json()
    assert "Purchase" not in d["answer"] and "SQL" not in d["answer"]


def test_personal_gmail_refused(hr_head):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = page_token(c, "/request-access")
    r = c.post("/request-access", data={"csrf": tok, "company_code": "sk-mini-mart", "name": "Outsider", "email": "someone@gmail.com"})
    assert "company email" in r.text
    tok = page_token(hr_head, "/setup/users")
    r = hr_head.post("/setup/users", data={"csrf": tok, "name": "G", "email": "g@gmail.com", "role": "member"}, follow_redirects=True)
    assert "Use a company email" in r.text


def test_seat_limit(hr_head):
    with SessionLocal() as db:
        t = db.scalars(select(Tenant).where(Tenant.slug == "sk-mini-mart")).first()
        used = db.scalar(select(__import__("sqlalchemy").func.count()).select_from(User).where(User.tenant_id == t.id, User.active.is_(True)))
        original = t.seat_limit
        t.seat_limit = used
        db.commit()
    tok = page_token(hr_head, "/setup/users")
    r = hr_head.post("/setup/users", data={"csrf": tok, "name": "Extra", "email": "extra@skminimart.com", "role": "member"}, follow_redirects=True)
    assert "seats are in use" in r.text
    with SessionLocal() as db:
        t = db.scalars(select(Tenant).where(Tenant.slug == "sk-mini-mart")).first()
        t.seat_limit = original
        db.commit()


def test_access_request_and_approval(hr_head):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = page_token(c, "/request-access")
    c.post("/request-access", data={"csrf": tok, "company_code": "sk-mini-mart", "name": "Ravi New", "email": "ravi.new@skminimart.com", "role": "member"})
    with SessionLocal() as db:
        req = db.scalars(select(AccessRequest).where(AccessRequest.email == "ravi.new@skminimart.com")).first()
        sales = db.scalars(select(Department).where(Department.kind == "sales", Department.tenant_id == req.tenant_id)).first()
    tok = page_token(hr_head, "/setup/requests")
    hr_head.post(f"/setup/requests/{req.id}", data={"csrf": tok, "decision": "approve", "role": "member", "department_id": sales.id})
    with SessionLocal() as db:
        u = db.scalars(select(User).where(User.email == "ravi.new@skminimart.com")).first()
        assert u and u.role == "member" and u.department_id == sales.id


def test_only_contacts_head_can_erase_and_it_anonymises(started, manager):
    with SessionLocal() as db:
        c = db.scalars(select(Contact).where(Contact.first_name == "Lakshmi")).first()
    assert manager.post(f"/setup/privacy/{c.id}/erase", data={"csrf": page_token(manager), "confirm": "ERASE"}).status_code == 403
    anand = login("anand.p@skminimart.com")
    swetha = login("swetha.l@skminimart.com")  # contact team junior: can see the page, can't erase
    assert swetha.post(f"/setup/privacy/{c.id}/erase", data={"csrf": page_token(swetha, "/setup/privacy"), "confirm": "ERASE"}).status_code == 403
    tok = page_token(anand, "/setup/privacy")
    anand.post(f"/setup/privacy/{c.id}/erase", data={"csrf": tok, "confirm": "ERASE"})
    with SessionLocal() as db:
        c2 = db.get(Contact, c.id)
        assert c2.deleted_at and c2.email == "" and c2.first_name == "Erased"


def test_password_reset_link_is_single_use(started):
    from app.security import make_reset_token, read_reset_token, hash_password
    with SessionLocal() as db:
        u = db.scalars(select(User).where(User.email == "krishnaveni.marketing@skminimart.com")).first()
        tok = make_reset_token(u)
        assert read_reset_token(db, tok)
        u.password_hash = hash_password("ChangedPass2026")
        db.commit()
        assert read_reset_token(db, tok) is None
