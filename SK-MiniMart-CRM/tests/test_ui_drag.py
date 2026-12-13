"""Lead board drag & drop: same safety rules as the normal stage form."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Lead, User
from conftest import login, page_token, real_tid


def _lead_of(email):
    with SessionLocal() as db:
        u = db.scalars(select(User).where(User.email == email)).first()
        return db.scalars(select(Lead).where(Lead.owner_id == u.id, Lead.tenant_id == real_tid())).first()


def test_drag_lead_to_new_stage(started):
    k = login("kavin.r@skminimart.com")
    lead = _lead_of("kavin.r@skminimart.com")
    html = k.get("/leads").text
    assert 'data-drag="1"' in html and f'data-lead="{lead.id}"' in html
    tok = page_token(k, "/leads")
    target = "opportunity" if lead.stage != "opportunity" else "mql"
    r = k.post(f"/api/leads/{lead.id}/stage", json={"stage": target}, headers={"X-CSRF-Token": tok})
    assert r.status_code == 200 and r.json()["stage"] == target
    with SessionLocal() as db:
        l = db.get(Lead, lead.id)
        assert l.stage == target and l.stage_locked
    assert k.post(f"/api/leads/{lead.id}/stage", json={"stage": "boss"}, headers={"X-CSRF-Token": tok}).status_code == 400
    assert k.post(f"/api/leads/{lead.id}/stage", json={"stage": "mql"}, headers={"X-CSRF-Token": "bad"}).status_code == 403


def test_cannot_drag_someone_elses_lead(started):
    other = _lead_of("kavin.r@skminimart.com")
    s = login("priyanka.m@skminimart.com")
    tok = page_token(s, "/leads")
    assert s.post(f"/api/leads/{other.id}/stage", json={"stage": "won"}, headers={"X-CSRF-Token": tok}).status_code == 404
    with SessionLocal() as db:
        assert db.get(Lead, other.id).stage != "won"
