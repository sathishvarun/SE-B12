"""End-to-end API flow: admin → invite → lead → automation → convert → stages → won/lost → reports."""
import os
import tempfile

os.environ.update(DB_PATH=os.path.join(tempfile.mkdtemp(), "t.db"), ADMIN_EMAIL="owner@test.local",
                  ADMIN_PASSWORD="test-pass-123", ADMIN_NAME="Owner", DISABLE_SCHEDULER="1",
                  ANTHROPIC_API_KEY="", GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="",
                  WHATSAPP_TOKEN="", TELEGRAM_BOT_TOKEN="", SECRET_KEY="test-secret")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        r = client.post("/api/login", json={"email": "owner@test.local", "password": "test-pass-123"})
        assert r.status_code == 200
        yield client


def test_login_rejects_wrong_password():
    with TestClient(app) as anon:
        assert anon.post("/api/login", json={"email": "owner@test.local", "password": "nope"}).status_code == 401
        assert anon.get("/api/leads").status_code == 401
        assert anon.get("/app", follow_redirects=False).status_code in (302, 307)


def test_me(c):
    me = c.get("/api/me").json()
    assert me["user"]["role"] == "admin" and me["status"]["ai_model"] == "claude-opus-5-5"


def test_invite_and_accept(c):
    r = c.post("/api/admin/users", json={"name": "Divya V", "email": "divya@test.local", "role": "user"}).json()
    assert r["invite_link"] and r["emailed"] is False  # Gmail not connected → link shown to admin
    token = r["invite_link"].rsplit("/", 1)[1]
    with TestClient(app) as new:
        assert new.get(f"/api/invite/{token}").json()["email"] == "divya@test.local"
        assert new.post(f"/api/invite/{token}", json={"password": "short"}).status_code == 400
        assert new.post(f"/api/invite/{token}", json={"password": "long-enough-pw"}).status_code == 200
        assert new.get("/api/me").json()["user"]["role"] == "user"
        assert new.get("/api/admin/users").status_code == 403  # normal user can't reach admin
        assert new.post(f"/api/invite/{token}", json={"password": "long-enough-pw"}).status_code == 404


def test_full_sales_flow(c):
    c.put("/api/admin/settings", json={"followup_days": "0"})
    lid = c.post("/api/leads", json={"first_name": "Ravi", "last_name": "Chandran", "company": "Ravi Constructions",
                                     "email": "ravi@example.org", "phone": "9876543210", "source": "Website",
                                     "notes": "Office interiors 2400 sq ft"}).json()["id"]
    rec = c.get(f"/api/leads/{lid}").json()
    assert rec["record"]["score"] > 0 and rec["record"]["rating"] in ("Hot", "Warm", "Cold")
    types = {(a["type"], a["status"]) for a in rec["activities"]}
    assert ("email", "not_sent") in types and ("task", "open") in types  # welcome logged, follow-up task created

    run = c.post("/api/admin/followups/run").json()
    assert run["checked"] >= 1 and run["not_sent"] >= 1
    assert c.get(f"/api/leads/{lid}").json()["record"]["followups_sent"] == 1

    assert c.patch(f"/api/leads/{lid}", json={"status": "Qualified"}).status_code == 200
    assert c.patch(f"/api/leads/{lid}", json={"status": "Converted"}).status_code == 400
    conv = c.post(f"/api/leads/{lid}/convert", json={"amount": "620000", "opportunity_name": "Ravi - Office"}).json()
    assert conv["account_id"] and conv["contact_id"] and conv["opportunity_id"]
    oid = conv["opportunity_id"]
    assert c.get(f"/api/leads/{lid}").json()["record"]["status"] == "Converted"

    acc = c.get(f"/api/accounts/{conv['account_id']}").json()
    assert len(acc["related"]["contacts"]) == 1 and len(acc["related"]["opportunities"]) == 1
    assert any(a["related_type"] == "lead" for a in c.get(f"/api/contacts/{conv['contact_id']}").json()["activities"])

    assert c.patch(f"/api/opportunities/{oid}", json={"stage": "Negotiation"}).status_code == 200
    assert c.get(f"/api/opportunities/{oid}").json()["record"]["probability"] == 75
    assert c.patch(f"/api/opportunities/{oid}", json={"stage": "Closed Won"}).status_code == 400

    before = c.get("/api/reports/fy").json()
    assert c.post(f"/api/opportunities/{oid}/close", json={"won": True}).status_code == 200
    after = c.get("/api/reports/fy").json()
    assert after["won"] == before["won"] + 1 and after["revenue"] == before["revenue"] + 620000

    o2 = c.post("/api/opportunities", json={"name": "Lost one", "account_id": conv["account_id"], "amount": 100000}).json()["id"]
    assert c.post(f"/api/opportunities/{o2}/close", json={"won": False}).status_code == 400
    assert c.post(f"/api/opportunities/{o2}/close", json={"won": False, "reason": "Price too high"}).status_code == 200
    rep = c.get("/api/reports/fy").json()
    assert rep["lost"] == after["lost"] + 1 and ["Price too high", 1] in rep["reasons"]

    c.post("/api/expenses/add", json={"date": rep["expenses"][0]["date"] if rep["expenses"] else
                                      f"{rep['fy']}-05-01", "amount": "20000", "category": "Marketing"})
    assert c.get("/api/reports/fy").json()["profit"] == rep["profit"] - 20000


def test_activities_and_channels_without_keys(c):
    lid = c.post("/api/leads", json={"last_name": "Meena", "email": "m@example.org", "phone": "9000000000"}).json()["id"]
    for typ in ("whatsapp", "telegram"):
        r = c.post("/api/activities", json={"type": typ, "related_type": "lead", "related_id": lid, "body": "Hello"}).json()
        assert r["status"] == "not_sent" and "not set up" in r["detail"]
    r = c.post("/api/activities", json={"type": "meeting", "related_type": "lead", "related_id": lid,
                                        "due_at": "2030-01-10T11:00"}).json()
    assert r["status"] == "scheduled"
    note = c.post("/api/activities", json={"type": "note", "related_type": "lead", "related_id": lid,
                                           "body": "Customer is very disappointed with the delay"}).json()
    t = c.post("/api/activities", json={"type": "task", "related_type": "lead", "related_id": lid,
                                        "subject": "Send brochure", "due_at": "2030-01-01T10:00"}).json()
    assert c.patch(f"/api/activities/{t['id']}", json={"status": "done"}).status_code == 200
    assert any(a["sentiment"] == "negative" for a in c.get(f"/api/leads/{lid}").json()["activities"]), note
    assert c.post("/api/ai/ask", json={"question": "hi"}).status_code == 400  # no key → clear message


def test_search_home_demo(c):
    assert c.post("/api/admin/demo").status_code == 200
    assert any(r["obj"] == "accounts" for r in c.get("/api/search/all?q=Ravi").json())
    h = c.get("/api/home/summary").json()
    assert h["pipeline"] > 0 and isinstance(h["tasks"], list)
    assert c.delete("/api/admin/demo").status_code == 200
    assert not [a for a in c.get("/api/accounts").json() if a.get("demo")]


def test_tenant_isolation(c):
    from app import db
    other = db.insert("companies", {"name": "Other Co", "created_at": db.now()})
    acc = db.insert("accounts", {"company_id": other, "name": "Secret Account", "created_at": db.now()})
    assert c.get(f"/api/accounts/{acc}").status_code == 404
    assert c.patch(f"/api/accounts/{acc}", json={"name": "x"}).status_code == 404
    assert all(a["name"] != "Secret Account" for a in c.get("/api/accounts").json())


def test_edit_cannot_undo_close_or_convert(c):
    lid = c.post("/api/leads", json={"last_name": "Guard", "company": "Guard Co"}).json()["id"]
    oid = c.post(f"/api/leads/{lid}/convert", json={"amount": "50000"}).json()["opportunity_id"]
    assert c.patch(f"/api/leads/{lid}", json={"status": "", "notes": "typo fixed"}).status_code == 200
    lead = c.get(f"/api/leads/{lid}").json()["record"]
    assert lead["status"] == "Converted" and lead["notes"] == "typo fixed"
    c.post(f"/api/opportunities/{oid}/close", json={"won": True})
    rev = c.get("/api/reports/fy").json()["revenue"]
    assert c.patch(f"/api/opportunities/{oid}", json={"name": "Renamed", "stage": "Prospecting"}).status_code == 200
    opp = c.get(f"/api/opportunities/{oid}").json()["record"]
    assert opp["stage"] == "Closed Won" and opp["name"] == "Renamed"
    assert c.get("/api/reports/fy").json()["revenue"] == rev


def test_ai_paths_parse_claude_replies(monkeypatch):
    """Runs the real-key code path with a fake Claude client."""
    from types import SimpleNamespace
    from app import ai, config

    replies = []

    class Fake:
        class messages:
            @staticmethod
            def create(**kw):
                assert kw["model"] == config.AI_MODEL and kw["max_tokens"] > 0 and kw["system"]
                return SimpleNamespace(content=[SimpleNamespace(type="text", text=replies.pop(0))])

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(ai, "_client", Fake)
    replies.append('Here you go: {"subject": "Hi Ravi", "body": "Thanks for asking."}')
    assert ai.welcome_email("Co", "Me", {"first_name": "Ravi"}) == ("Hi Ravi", "Thanks for asking.", True)
    replies.append('{"score": 82, "rating": "Hot"}')
    assert ai.score_lead({"company": "X"}) == (82, "Hot")
    replies.append('{"summary": "Wants office.", "action_items": ["Send quote", ""], "sentiment": "positive", '
                   '"interested": true, "amount": 600000}')
    n = ai.meeting_notes("long transcript text here", {})
    assert n["interested"] and n["action_items"] == ["Send quote"] and n["sentiment"] == "positive"
    replies.append("not json at all")
    assert ai.welcome_email("Co", "Me", {"first_name": "Ravi"})[2] is False  # falls back to template
