"""Chat assistant: answers from the user's own books (RAG), hides people's names from the AI, never goes to the admin."""
from conftest import Browser, admin_browser, new_user


def demo():
    d = Browser()
    d.post("/api/auth/demo"); d.refresh_csrf()
    return d


def test_spend_question_answered_from_own_books(app_started):
    d = demo()
    r = d.post("/api/help", {"message": "How much did I spend in 2026-11?"}).json()
    assert "My money" in r["sources"] and "₹" in r["answer"] and "2026-11" in r["answer"]
    r = d.post("/api/help", {"message": "இந்த மாதம் எவ்வளவு செலவு?"}).json()
    assert "₹" in r["answer"]


def test_books_questions(app_started):
    d = demo()
    assert "Credit book" in d.post("/api/help", {"message": "who owes me money"}).json()["sources"]
    assert "Loans" in d.post("/api/help", {"message": "how much EMI do I pay every month"}).json()["sources"]
    assert "Petty cash" in d.post("/api/help", {"message": "cash in hand today"}).json()["sources"]
    assert "Chits" in d.post("/api/help", {"message": "how much is left to pay in my chit"}).json()["sources"]


def test_no_auto_admin_message(app_started):
    adm = admin_browser(app_started)
    before = len(adm.get("/api/admin/help").json())
    d = demo()
    for q in ["how much did I spend", "zzqq nothing", "who owes me"]:
        d.post("/api/help", {"message": q})
    assert len(adm.get("/api/admin/help").json()) == before


def test_people_names_hidden_from_ai(app_started):
    from app import assistant, db
    uid = db.one("SELECT id FROM users WHERE email='demo@kanakku.local'")["id"]
    names = assistant.ensure_kb(uid)
    chunks = " ".join(r["text"] for r in db.q("SELECT text FROM kb_chunks WHERE user_id=?", (uid,)))
    assert "Ravi Kumar" not in chunks and "Person-" in chunks
    assert names.show(names.map["Ravi Kumar"] + " owes") == "Ravi Kumar owes"


def test_users_only_see_their_own_knowledge(app_started):
    u = new_user(app_started)
    r = u.post("/api/help", {"message": "who owes me money"}).json()
    assert "Ravi" not in r["answer"] and "Lakshmi" not in r["answer"]


def test_signed_out_visitors_get_guide_only(app_started):
    r = Browser().post("/api/help", {"message": "how do I import my phonepe statement"}).json()
    assert r["sources"] == ["Kanakku guide"] and "PhonePe" in r["answer"]
