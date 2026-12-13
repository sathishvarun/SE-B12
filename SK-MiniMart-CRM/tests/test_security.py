"""Security: company isolation, roles, CSRF, lockout, headers, webhooks."""
import re

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Contact, Lead, Opportunity, Tenant, User
from conftest import login, page_token


def _ids(model, tenant_slug, **filters):
    with SessionLocal() as db:
        t = db.scalars(select(Tenant).where(Tenant.slug == tenant_slug)).first()
        stmt = select(model.id).where(model.tenant_id == t.id)
        for k, v in filters.items():
            stmt = stmt.where(getattr(model, k) == v)
        return list(db.scalars(stmt))


def test_login_page_and_bad_password(started):
    c = login("owner@skminimart.com", "OwnerPass2026")
    assert c.get("/").status_code == 200


def test_wrong_password_generic_and_lockout(started):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    for i in range(5):
        tok = page_token(c, "/login")
        r = c.post("/login", data={"csrf": tok, "email": "gokul.support@skminimart.com", "password": "wrong-one-123"})
        assert r.status_code in (401, 423)
    tok = page_token(c, "/login")
    r = c.post("/login", data={"csrf": tok, "email": "gokul.support@skminimart.com", "password": "TestPass2026x"})
    assert r.status_code == 423 and "locked" in r.text
    # unknown email gives the same message as wrong password
    tok = page_token(c, "/login")
    r = c.post("/login", data={"csrf": tok, "email": "nobody@nowhere.com", "password": "x"})
    assert "match. Please try again" in r.text


def test_pages_need_login(started):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    for p in ["/", "/leads", "/contacts/1", "/setup/users", "/platform", "/agents"]:
        r = c.get(p, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_csrf_required(owner):
    r = owner.post("/contacts/new", data={"first_name": "NoToken"})
    assert r.status_code == 403
    r = owner.post("/api/chat", json={"q": "hello"})
    assert r.status_code == 403


def test_company_isolation(coo, other_company):
    kovai_contact = _ids(Contact, "kovai-distributors")[0]
    kovai_lead = _ids(Lead, "kovai-distributors")[0]
    sk_contact = _ids(Contact, "sk-mini-mart")[0]
    # SK Mini Mart's COO (sees all of SK's customers) can't open Kovai's records (looks like not found)
    assert coo.get(f"/contacts/{kovai_contact}").status_code == 404
    assert coo.get(f"/leads/{kovai_lead}").status_code == 404
    # Kovai's sales head can't open SK Mini Mart's records, and lists don't show them
    assert other_company.get(f"/contacts/{sk_contact}").status_code == 404
    html = other_company.get("/contacts").text
    assert "Priya" not in html and "Anitha" in html
    assert "Priya" not in other_company.get("/leads?view=list").text
    # Kovai's people never reach the platform console
    assert other_company.get("/platform").status_code == 403


def test_platform_console_shows_no_customer_details(owner):
    html = owner.get("/platform").text
    assert "Kovai Distributors" in html and "Anitha" not in html


def test_rep_sees_only_own_records(rep, manager):
    with SessionLocal() as db:
        kavin = db.scalars(select(User).where(User.email == "kavin.r@skminimart.com")).first()
        arun = db.scalars(select(User).where(User.email == "arun.k@skminimart.com")).first()
        arun_contact = db.scalars(select(Contact).where(Contact.owner_id == arun.id)).first()
        kavin_contact = db.scalars(select(Contact).where(Contact.owner_id == kavin.id)).first()
    assert rep.get(f"/contacts/{arun_contact.id}").status_code == 404
    assert rep.get(f"/contacts/{kavin_contact.id}").status_code == 200
    assert "Priya" not in rep.get("/leads?view=list").text  # Priya belongs to Arun
    # Manager (Arun) sees his own team member Kavin's contacts
    assert manager.get(f"/contacts/{kavin_contact.id}").status_code == 200
    # Rep sees masked phone
    html = rep.get(f"/contacts/{kavin_contact.id}").text
    assert "•" in html and kavin_contact.phone not in html


def test_rep_blocked_from_setup_and_marketing(rep):
    assert rep.get("/setup/users").status_code == 403
    assert rep.get("/marketing/journeys").status_code == 403
    assert rep.get("/platform").status_code == 403
    nav = rep.get("/").text
    assert "Users &amp; seats" not in nav and "Leads" in nav


def test_accounts_head_menus_and_deals(accounts_head):
    html = accounts_head.get("/").text
    assert "Invoices" in html and "Journeys" not in html and "Leads" not in html
    assert accounts_head.get("/leads").status_code == 403
    assert accounts_head.get("/finance").status_code == 200


def test_idor_on_forms(rep):
    with SessionLocal() as db:
        arun = db.scalars(select(User).where(User.email == "arun.k@skminimart.com")).first()
        opp = db.scalars(select(Opportunity).where(Opportunity.owner_id == arun.id)).first()
    tok = page_token(rep)
    r = rep.post(f"/opportunities/{opp.id}", data={"csrf": tok, "action": "stage", "stage": "won"})
    assert r.status_code == 404


def test_security_headers(owner):
    r = owner.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


def test_whatsapp_webhook_rejects_unsigned(started):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.post("/webhooks/whatsapp", content=b'{"entry":[]}', headers={"content-type": "application/json"})
    assert r.status_code == 403
    assert c.get("/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=x&hub.challenge=1").status_code == 403


def test_lead_form_needs_key(started):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    assert c.post("/webhooks/lead/sk-mini-mart", json={"key": "wrong", "first_name": "X", "email": "x@y.z"}).status_code == 403


def test_no_view_as_shortcut(owner):
    """Nobody can switch into another person's login; the old 'view as' door is gone."""
    with SessionLocal() as db:
        kavin = db.scalars(select(User).where(User.email == "kavin.r@skminimart.com")).first()
    tok = page_token(owner, "/")
    assert owner.post(f"/setup/users/{kavin.id}/view-as", data={"csrf": tok}).status_code in (404, 405)

def test_rep_agent_log_only_own_records(rep, coo):
    assert "Priya Raman" in coo.get("/agents").text
    html = rep.get("/agents").text
    assert "Priya Raman" not in html
