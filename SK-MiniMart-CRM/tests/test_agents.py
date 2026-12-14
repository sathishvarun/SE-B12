"""Agents: scoring, welcome mail, replies, meeting booking, discount approvals, upset customers, journeys."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Activity, AgentEvent, Contact, Lead, Message, Opportunity, User
from conftest import page_token


def _contact(name):
    with SessionLocal() as db:
        return db.scalars(select(Contact).where(Contact.first_name == name)).first()


def test_new_contact_flow(coo):
    tok = page_token(coo, "/contacts/new")
    r = coo.post("/contacts/new", data={"csrf": tok, "first_name": "Vasanth", "last_name": "K", "email": "vasanth@example.com",
                                          "phone": "+919876500001", "city": "Coimbatore", "business_type": "Hotel", "budget": "60000",
                                          "consent_email": "on", "consent_whatsapp": "on", "interest": "Monthly rice"})
    assert r.status_code == 303
    c = _contact("Vasanth")
    with SessionLocal() as db:
        lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
        assert lead.score == 40 and lead.stage == "nurturing"  # fit only: type +10, city +10, budget +20
        welcome = db.scalars(select(Message).where(Message.contact_id == c.id, Message.direction == "out")).first()
        assert welcome and welcome.status == "outbox"
        actions = [e.action for e in db.scalars(select(AgentEvent).where(AgentEvent.target_id.in_([c.id, lead.id])))]
        assert "New contact" in actions and "Lead created" in actions


def test_inbound_price_message_rescores_replies_and_books_meeting(coo):
    c = _contact("Vasanth")
    tok = page_token(coo, "/inbox")
    coo.post("/inbox/incoming", data={"csrf": tok, "contact_id": c.id, "channel": "whatsapp",
                                        "body": "What is the price for 200 kg rice monthly? We order every month"})
    with SessionLocal() as db:
        lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
        assert lead.score >= 75 and lead.stage == "sql"  # +20 price, +12 bulk, +12 WhatsApp reply
        reply = db.scalars(select(Message).where(Message.contact_id == c.id, Message.direction == "out", Message.channel == "whatsapp")).first()
        assert reply and "price list" in reply.body.lower() and reply.status == "not_connected"
        meeting = db.scalars(select(Activity).where(Activity.lead_id == lead.id, Activity.kind == "meeting")).first()
        assert meeting and meeting.by_agent == "Meeting agent"
        handovers = [e.handover for e in db.scalars(select(AgentEvent).where(AgentEvent.target_id == lead.id))]
        assert "main → meeting" in handovers and "lead → main" in handovers


def test_tamil_reply(coo):
    c = _contact("Karthik")
    tok = page_token(coo, "/inbox")
    coo.post("/inbox/incoming", data={"csrf": tok, "contact_id": c.id, "channel": "whatsapp", "body": "பருப்பு விலை எவ்வளவு?"})
    with SessionLocal() as db:
        out = db.scalars(select(Message).where(Message.contact_id == c.id, Message.direction == "out").order_by(Message.id.desc())).first()
        assert "விலைப்பட்டியல" in out.body


def test_no_consent_blocks_message(coo):
    tok = page_token(coo, "/contacts/new")
    coo.post("/contacts/new", data={"csrf": tok, "first_name": "Nocon", "phone": "+919876500009", "email": "nocon@example.com"})
    c = _contact("Nocon")
    tok = page_token(coo, f"/contacts/{c.id}")
    r = coo.post(f"/contacts/{c.id}/send", data={"csrf": tok, "channel": "whatsapp", "body": "Hello"}, follow_redirects=True)
    assert "agreed to receive" in r.text


def test_upset_customer_pauses_agents(coo):
    c = _contact("Meena")
    tok = page_token(coo, "/inbox")
    coo.post("/inbox/incoming", data={"csrf": tok, "contact_id": c.id, "channel": "whatsapp", "body": "Worst service, I will file a complaint"})
    with SessionLocal() as db:
        c2 = db.get(Contact, c.id)
        assert c2.agent_paused
        ev = db.scalars(select(AgentEvent).where(AgentEvent.status == "needs_approval", AgentEvent.target_id == c.id)).first()
        assert ev
        replies = db.scalars(select(Message).where(Message.contact_id == c.id, Message.direction == "out")).all()
        assert all("complaint" not in m.body for m in replies)
    assert "Needs you" in coo.get("/").text


def test_discount_over_limit_needs_owner(coo, rep):
    with SessionLocal() as db:
        kavin = db.scalars(select(User).where(User.email == "kavin.r@skminimart.com")).first()
        opp = db.scalars(select(Opportunity).where(Opportunity.owner_id == kavin.id)).first()
    tok = page_token(rep, f"/opportunities/{opp.id}")
    rep.post(f"/opportunities/{opp.id}", data={"csrf": tok, "action": "discount", "pct": "15"})
    with SessionLocal() as db:
        assert db.get(Opportunity, opp.id).discount_pct == 0
        ev = db.scalars(select(AgentEvent).where(AgentEvent.status == "needs_approval", AgentEvent.target_id == opp.id)).first()
    tok = page_token(coo, "/agents")
    coo.post(f"/agents/approvals/{ev.id}", data={"csrf": tok, "decision": "approve"})
    with SessionLocal() as db:
        assert db.get(Opportunity, opp.id).discount_pct == 15
    # within limit applies at once
    tok = page_token(rep, f"/opportunities/{opp.id}")
    rep.post(f"/opportunities/{opp.id}", data={"csrf": tok, "action": "discount", "pct": "5"})
    with SessionLocal() as db:
        assert db.get(Opportunity, opp.id).discount_pct == 5


def test_convert_lead_to_opportunity(coo):
    c = _contact("Fathima")
    with SessionLocal() as db:
        lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
    tok = page_token(coo, f"/contacts/{c.id}")
    r = coo.post(f"/leads/{lead.id}/convert", data={"csrf": tok, "amount": "25000"})
    assert r.status_code == 303 and "/opportunities/" in r.headers["location"]
    with SessionLocal() as db:
        assert db.get(Lead, lead.id).stage == "opportunity"


def test_call_summary_rescores(coo):
    c = _contact("Suresh")
    with SessionLocal() as db:
        lead = db.scalars(select(Lead).where(Lead.contact_id == c.id)).first()
        before = lead.score
    tok = page_token(coo, f"/contacts/{c.id}")
    coo.post(f"/leads/{lead.id}/call", data={"csrf": tok, "notes": "Customer: what is the rate for oil?\nMe: will send", "minutes": "4"})
    with SessionLocal() as db:
        assert db.get(Lead, lead.id).score > before
        act = db.scalars(select(Activity).where(Activity.lead_id == lead.id, Activity.kind == "call")).first()
        assert "Summary" in act.body


def test_journey_start_and_send(marketing_head):
    coo = marketing_head
    tok = page_token(coo, "/marketing/journeys")
    coo.post("/marketing/journeys/1/start", data={"csrf": tok})
    tok = page_token(coo, "/marketing/journeys")
    r = coo.post("/marketing/journeys/1/run", data={"csrf": tok}, follow_redirects=True)
    assert "Sent" in r.text
    with SessionLocal() as db:
        assert db.scalars(select(Message).where(Message.by_agent == "Journey agent")).first()


def test_pause_all_agents(coo, it_admin):
    tok = page_token(it_admin, "/agents")
    it_admin.post("/agents/pause", data={"csrf": tok, "pause": "1"})
    tok = page_token(coo, "/contacts/new")
    coo.post("/contacts/new", data={"csrf": tok, "first_name": "Paused", "email": "paused@example.com", "consent_email": "on"})
    c = _contact("Paused")
    with SessionLocal() as db:
        assert not db.scalars(select(Message).where(Message.contact_id == c.id)).first()
    tok = page_token(it_admin, "/agents")
    it_admin.post("/agents/pause", data={"csrf": tok, "pause": "0"})
