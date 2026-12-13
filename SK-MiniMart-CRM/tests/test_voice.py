"""Voice assistant: what people say in Tamil or English becomes a checked form, and only 'Yes' saves it — with the same role rules."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Activity, Attendance, Contact, ExpenseClaim, LeaveRequest, Task, Ticket, User
from conftest import login, page_token


def _uid(email):
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == email)).first().id


def _hdr(c):
    return {"X-CSRF-Token": page_token(c, "/")}


def _understand(c, text):
    r = c.post("/api/voice/understand", json={"text": text}, headers=_hdr(c))
    assert r.status_code == 200, r.text
    return r.json()


def _do(c, plan, **changes):
    fields = {**plan["fields"], **changes}
    return c.post("/api/voice/do", json={"intent": plan["intent"], "fields": fields, "text": plan["text"]}, headers=_hdr(c))


def test_voice_needs_login_and_csrf(started):
    from fastapi.testclient import TestClient
    from app.main import app
    anon = TestClient(app)
    assert anon.post("/api/voice/understand", json={"text": "check in"}).status_code == 403
    k = login("kavin.r@skminimart.com")
    assert k.post("/api/voice/do", json={"intent": "checkin", "fields": {}}, headers={"X-CSRF-Token": "wrong"}).status_code == 403


def test_understand_changes_nothing_and_tamil_task_for_self(started):
    k = login("kavin.r@skminimart.com")
    me = _uid("kavin.r@skminimart.com")
    with SessionLocal() as db:
        before = len(list(db.scalars(select(Task).where(Task.owner_id == me))))
    plan = _understand(k, "நாளைக்கு ரமேஷுக்கு கால் பண்ணணும்")
    assert plan["intent"] == "task" and plan["lang"] == "ta" and plan["fields"]["owner_id"] == me
    with SessionLocal() as db:
        assert len(list(db.scalars(select(Task).where(Task.owner_id == me)))) == before  # nothing saved yet
    r = _do(k, plan)
    assert r.status_code == 200 and "சேமிக்கப்பட்டது" in r.json()["say"]
    with SessionLocal() as db:
        assert len(list(db.scalars(select(Task).where(Task.owner_id == me)))) == before + 1


def test_head_gives_task_by_voice_but_not_upwards(started):
    arun = login("arun.k@skminimart.com")
    kavin = _uid("kavin.r@skminimart.com")
    plan = _understand(arun, "Kavin deliver rice to Anand Stores tomorrow urgent")
    assert plan["intent"] == "task" and plan["fields"]["owner_id"] == kavin and plan["fields"]["priority"] == "high"
    assert _do(arun, plan).status_code == 200
    with SessionLocal() as db:
        assert db.scalars(select(Task).where(Task.owner_id == kavin, Task.title.like("%rice%"))).first()
    k = login("kavin.r@skminimart.com")
    boss = _uid("sakthivel.sales@skminimart.com")
    plan = _understand(k, "call supplier")
    r = _do(k, plan, owner_id=boss)  # tampered: try to give work to the head
    assert r.status_code == 400 and "report to you" in r.json()["error"]


def test_checkin_checkout_by_voice(started):
    s = login("sneha.j@skminimart.com")
    me = _uid("sneha.j@skminimart.com")
    with SessionLocal() as db:
        for a in db.scalars(select(Attendance).where(Attendance.user_id == me)):
            db.delete(a)
        db.commit()
    plan = _understand(s, "வந்துட்டேன்")
    assert plan["intent"] == "checkin"
    assert _do(s, plan).status_code == 200
    assert "already" in _do(s, plan).json()["say"].lower() or "ஏற்கனவே" in _do(s, plan).json()["say"]
    plan = _understand(s, "leaving now, going home")
    assert plan["intent"] == "checkout" and _do(s, plan).status_code == 200


def test_leave_goes_to_hr(started):
    k = login("kavin.r@skminimart.com")
    plan = _understand(k, "நாளை லீவு வேணும், காய்ச்சல்")
    assert plan["intent"] == "leave" and plan["fields"]["kind"] == "Sick leave"
    r = _do(k, plan)
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        lr = db.scalars(select(LeaveRequest).where(LeaveRequest.user_id == _uid("kavin.r@skminimart.com")).order_by(LeaveRequest.id.desc())).first()
        assert lr.status == "pending" and "voice" in lr.reason and db.get(User, lr.approver_id).department.kind == "hr"


def test_expense_claim_and_limits(started):
    k = login("kavin.r@skminimart.com")
    plan = _understand(k, "Petrol 250 rupees customer visit")
    assert plan["intent"] == "claim" and plan["fields"]["amount"] == 250 and plan["fields"]["category"] == "Travel & fuel"
    assert _do(k, plan).status_code == 200
    assert _do(k, plan, amount="999999").status_code == 400
    with SessionLocal() as db:
        assert db.scalars(select(ExpenseClaim).where(ExpenseClaim.amount == 250, ExpenseClaim.description.like("%voice%"))).first()


def test_new_lead_and_note_by_voice(started):
    k = login("kavin.r@skminimart.com")
    plan = _understand(k, "New customer Murugan Selvam phone 98765 43210 from Tiruppur")
    assert plan["intent"] == "lead" and plan["fields"]["name"] == "Murugan Selvam" and plan["fields"]["phone"] == "+919876543210"
    r = _do(k, plan)
    assert r.status_code == 200
    with SessionLocal() as db:
        c = db.scalars(select(Contact).where(Contact.first_name == "Murugan", Contact.source == "voice")).first()
        assert c and c.city == "Tiruppur"
    plan = _understand(k, "Spoke to Murugan, he wants 20 bags next week")
    assert plan["intent"] == "note" and plan["fields"]["contact"].startswith("Murugan")
    assert _do(k, plan).status_code == 200
    with SessionLocal() as db:
        assert db.scalars(select(Activity).where(Activity.contact_id == c.id, Activity.subject.like("Voice note%"))).first()
    # someone in another team cannot write on this customer even with a forged id
    s = login("sneha.j@skminimart.com")
    assert _do(s, {"intent": "note", "fields": {"contact_id": c.id, "text": "x"}, "text": "x"}).status_code == 400


def test_helpdesk_by_voice(started):
    k = login("kavin.r@skminimart.com")
    plan = _understand(k, "சம்பளம் வரல இந்த மாதம்")
    assert plan["intent"] == "helpdesk"
    r = _do(k, plan)
    assert r.status_code == 200 and "/helpdesk/" in r.json()["url"]
    with SessionLocal() as db:
        t = db.scalars(select(Ticket).order_by(Ticket.id.desc())).first()
        assert t.department_id is not None


def test_voice_button_on_pages(started):
    k = login("kavin.r@skminimart.com")
    html = k.get("/").text
    assert 'id="voice-btn"' in html and "Voice assistant" in html
