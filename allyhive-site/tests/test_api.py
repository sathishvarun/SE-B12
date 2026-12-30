"""Forms backend: saving, checks, spam and flood protection, alerts, admin page. Email/WhatsApp are faked (nothing real is sent)."""
import base64
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    from api.hashpw import make
    monkeypatch.setenv("ENV_FILE", str(tmp_path / "none.env"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SITE_URL", "https://allyhive.in")
    monkeypatch.setenv("ADMIN_USER", "owner")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", make("correct horse battery"))
    monkeypatch.setenv("SMTP_HOST", "smtp.test"); monkeypatch.setenv("SMTP_USER", "u@test.in"); monkeypatch.setenv("SMTP_PASSWORD", "x")
    monkeypatch.setenv("MAIL_FROM", "AllyHive <hello@allyhive.in>"); monkeypatch.setenv("NOTIFY_EMAIL", "owner@test.in")
    import api
    for m in ("main", "notify", "admin", "security"):                 # fresh copies, so settings and counters start clean
        sys.modules.pop("api." + m, None)
        if hasattr(api, m):
            delattr(api, m)
    main = importlib.import_module("api.main")
    notify = importlib.import_module("api.notify")
    sent = {"mail": [], "wa": []}
    monkeypatch.setattr(notify, "_smtp_send", lambda to, subject, h, t, reply_to="", attach=None, sender="": (sent.setdefault("from", []).append(sender), sent["mail"].append((to, subject, h)), sent.setdefault("files", []).append(attach)) and True)
    monkeypatch.setattr(notify, "owner_whatsapp", lambda lead: sent["wa"].append(notify.whatsapp_text(lead)) or True)
    main._hits.clear()
    checks = importlib.import_module("api.checks")
    monkeypatch.setattr(checks, "domain_accepts_mail", lambda d: d != "no-such-domain-xyz.in")
    from fastapi.testclient import TestClient
    return TestClient(main.app), main, sent


GOOD = {"kind": "demo", "first_name": "Priya", "last_name": "Raman", "email": "priya.raman@gmail.com", "phone": "94432 18765",
        "country": "IN", "state": "Tamil Nadu", "district": "Coimbatore", "area": "Chinnavedampatti", "phone_country": "IN", "interest": ["AI chatbots", "Custom CRM & ERP"], "message": "We answer 100 WhatsApp enquiries a day.",
        "consent": True, "page": "/", "website": "", "elapsed_ms": 9000}
H = {"Origin": "https://allyhive.in", "Content-Type": "application/json"}


def post(c, data, headers=H):
    import json
    return c.post("/api/leads", content=json.dumps(data), headers=headers)


def sign_in(c, u="owner", p="correct horse battery", code=""):
    """Signs in through the real sign-in page; the client keeps the session cookie."""
    return c.post("/admin/login", data={"username": u, "password": p, "code": code}, follow_redirects=False)


def csrf(c):
    import re as _re
    return _re.search(r'name="token" value="([^"]+)"', c.get("/admin/").text).group(1)


def test_demo_saved_and_owner_alerted_by_email_and_whatsapp(env):
    c, main, sent = env
    r = post(c, GOOD)
    assert r.status_code == 200 and r.json()["ref"] == "AH-00001"
    row = dict(main.db().execute("SELECT * FROM leads").fetchone())
    assert row["first_name"] == "Priya" and row["phone"] == "+919443218765" and row["interest"] == "AI chatbots, Custom CRM & ERP"
    assert row["email_sent"] == 1 and row["whatsapp_sent"] == 1 and row["confirmation_sent"] == 1
    to = [m[0] for m in sent["mail"]]
    assert "owner@test.in" in to and "priya.raman@gmail.com" in to             # alert to owner + thank-you to visitor
    owner = next(m for m in sent["mail"] if m[0] == "owner@test.in")
    assert "Priya Raman" in owner[1] and "Coimbatore" in owner[1] and "AH-00001" in owner[1]
    visitor = next(m for m in sent["mail"] if m[0] == "priya.raman@gmail.com")[2]
    assert "Hi Priya" in visitor and "Thank you so much" in visitor and "Team AllyHive" in visitor and "max-width:560px" in visitor
    assert "New demo request" in sent["wa"][0] and "+919443218765" in sent["wa"][0] and "wa.me/919443218765" in sent["wa"][0]


@pytest.mark.parametrize("change,msg", [
    ({"first_name": ""}, "first name"), ({"email": "not-an-email"}, "email"), ({"phone": "12345"}, "10-digit"),
    ({"district": ""}, "district"), ({"state": "Atlantis"}, "state"), ({"country": "XX"}, "country"), ({"area": ""}, "area"),
    ({"district": "Ernakulam"}, "district"), ({"interest": []}, "interested"),
    ({"interest": ["Hacking"]}, "list"), ({"consent": False}, "tick"), ({"first_name": "<script>alert(1)</script>"}, "letters only"),
    ({"kind": "admin"}, "Unknown"), ({"message": "x" * 1600}, "check"),
])
def test_bad_input_refused_with_a_clear_message(env, change, msg):
    c, main, sent = env
    r = post(c, {**GOOD, **change})
    assert r.status_code == 422 and msg.lower() in r.json()["error"].lower()
    assert main.db().execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0 and not sent["mail"]


def test_contact_and_feedback_forms(env):
    c, main, sent = env
    assert post(c, {**GOOD, "kind": "contact", "message": "Hi"}).status_code == 422          # contact needs a real message
    assert post(c, {**GOOD, "kind": "contact"}).status_code == 200
    fb = {"kind": "feedback", "rating": 5, "message": "Great demo", "elapsed_ms": 5000, "consent": False}
    assert post(c, fb).status_code == 200                                                  # anonymous feedback is fine
    assert post(c, {**fb, "rating": 9}).status_code == 422
    assert post(c, {"kind": "feedback", "elapsed_ms": 5000}).status_code == 422             # empty feedback refused
    assert post(c, {**fb, "email": "a@b.in"}).status_code == 422                            # email given -> consent needed
    kinds = [r[0] for r in main.db().execute("SELECT kind FROM leads ORDER BY id")]
    assert kinds == ["contact", "feedback"]


def test_bots_get_a_fake_ok_and_nothing_is_saved(env):
    c, main, sent = env
    assert post(c, {**GOOD, "website": "http://spam.example"}).json()["ok"] is True      # honeypot filled
    assert post(c, {**GOOD, "elapsed_ms": 300}).json()["ok"] is True                     # too fast for a person
    assert main.db().execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0 and not sent["mail"]


def test_other_websites_cannot_post_and_json_only(env):
    c, main, _ = env
    assert post(c, GOOD, {**H, "Origin": "https://evil.example"}).status_code == 403
    assert post(c, GOOD, {"Content-Type": "application/json"}).status_code == 403
    assert c.post("/api/leads", data={"x": "1"}, headers={"Origin": "https://allyhive.in"}).status_code == 415
    assert post(c, {**GOOD, "message": "x" * 20000}).status_code == 413


def test_flood_limit(env):
    c, main, _ = env
    codes = [post(c, GOOD).status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[5] == 429 and "WhatsApp" in post(c, GOOD).json()["error"]


def test_one_failing_channel_does_not_stop_the_rest(env, monkeypatch):
    c, main, sent = env
    notify = sys.modules["api.notify"]
    monkeypatch.setattr(notify, "owner_whatsapp", lambda lead: (_ for _ in ()).throw(OSError("down")))
    assert post(c, GOOD).status_code == 200
    row = dict(main.db().execute("SELECT * FROM leads").fetchone())
    assert row["whatsapp_sent"] == 0 and row["email_sent"] == 1


def test_html_in_messages_is_escaped_in_emails(env):
    c, main, sent = env
    post(c, {**GOOD, "message": "<img src=x onerror=alert(1)> hello"})
    owner = next(m for m in sent["mail"] if m[0] == "owner@test.in")[2]
    assert "<img src=x" not in owner and "&lt;img src=x" in owner


def test_admin_needs_the_right_password_and_locks_out(env):
    c, main, _ = env
    r = c.get("/admin/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/admin/login"       # not signed in: sent to the sign-in page
    assert c.get("/admin/export.csv", follow_redirects=False).status_code == 303
    page = c.get("/admin/login")
    assert page.status_code == 200 and "noindex" in page.text and "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert sign_in(c, p="wrong").status_code == 401
    assert sign_in(c, u="admin").status_code == 401
    post(c, GOOD)
    r = sign_in(c)
    assert r.status_code == 303 and r.headers["location"] == "/admin/"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/admin" in cookie
    home = c.get("/admin/")
    assert home.status_code == 200 and "Priya" in home.text and "Demo requests" in home.text and "Sign out" in home.text
    assert "no-store" in home.headers["cache-control"]
    c.cookies.clear()
    for _ in range(8):
        sign_in(c, p="nope")
    assert sign_in(c).status_code == 429                                          # locked for 15 minutes, even with the right password


def test_two_step_code_required_and_never_reusable(env, monkeypatch):
    c, main, _ = env
    sec = sys.modules["api.security"]
    secret = sec.new_totp_secret()
    monkeypatch.setenv("ADMIN_TOTP_SECRET", secret)
    assert "6-digit code" in c.get("/admin/login").text
    assert sign_in(c).status_code == 401                                          # password alone is not enough
    assert sign_in(c, code="000000").status_code == 401
    code = sec.totp_now(secret)
    assert sign_in(c, code=code).status_code == 303
    c.cookies.clear()
    assert sign_in(c, code=code).status_code == 401                               # the same code can't be used twice
    import base64, hmac as _h, hashlib, struct, time as _t                       # cross-check against RFC 6238 test vector
    assert sec.totp_now(base64.b32encode(b"12345678901234567890").decode(), 59 // 30) == "287082"


def test_admin_session_csrf_logout_and_timeout(env, monkeypatch):
    c, main, _ = env
    sign_in(c)
    tok = csrf(c)
    assert c.post("/admin/lead/1", data={"action": "delete", "token": "bad"}).status_code == 403          # forged request
    assert c.post("/admin/lead/1", data={"action": "delete", "token": tok}, headers={"Origin": "https://evil.example"}).status_code == 403
    other = c.get("/admin/", headers={"User-Agent": "stolen-cookie-browser"}, follow_redirects=False)
    assert other.status_code == 303                                               # a copied cookie in another browser doesn't work
    r = c.post("/admin/logout", data={"token": tok}, follow_redirects=False)
    assert r.status_code == 303 and c.get("/admin/", follow_redirects=False).status_code == 303
    monkeypatch.setenv("SESSION_MINUTES", "0")
    sign_in(c)
    import time as _t
    _t.sleep(0.05)
    assert c.get("/admin/", follow_redirects=False).status_code == 303           # idle session expired


def test_admin_hidden_from_other_addresses(env, monkeypatch):
    c, main, _ = env
    monkeypatch.setenv("ADMIN_ALLOWED_IPS", "203.0.113.7")
    assert c.get("/admin/login").status_code == 404
    assert c.get("/admin/login", headers={"X-Real-IP": "203.0.113.7"}).status_code == 200


def test_admin_export_status_delete_and_activity_log(env):
    c, main, _ = env
    post(c, {**GOOD, "message": "=HYPERLINK(\"http://evil\")"})
    sign_in(c, p="wrong")
    sign_in(c)
    csv_ = c.get("/admin/export.csv")
    assert csv_.status_code == 200 and "Priya" in csv_.text and "'=HYPERLINK" in csv_.text   # no Excel formula injection
    tok = csrf(c)
    r = c.post("/admin/lead/1", data={"action": "save", "status": "contacted", "token": tok}, follow_redirects=False)
    assert r.status_code == 303 and main.db().execute("SELECT status FROM leads").fetchone()[0] == "contacted"
    c.post("/admin/lead/1", data={"action": "delete", "token": tok})
    assert main.db().execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 0
    log = [r[0] for r in main.db().execute("SELECT action FROM admin_log ORDER BY id")]
    assert log == ["sign-in failed", "signed in", "exported CSV", "changed status", "deleted enquiry"]
    assert "Recent admin activity" in c.get("/admin/").text


def test_duplicate_send_is_one_enquiry_and_one_alert(env):
    c, main, sent = env
    a, b = post(c, GOOD).json(), post(c, GOOD).json()
    assert a["ref"] == b["ref"] and main.db().execute("SELECT COUNT(*) FROM leads").fetchone()[0] == 1
    assert len([m for m in sent["mail"] if m[0] == "owner@test.in"]) == 1


def test_invisible_direction_characters_are_removed(env):
    c, main, _ = env
    post(c, {**GOOD, "message": "Pay \u202eUSD 001\u202c now\u200b please"})
    assert main.db().execute("SELECT message FROM leads").fetchone()[0] == "Pay USD 001 now please"


def test_lists_match_the_website():
    import content as C
    from api.lists import COUNTRIES, IN_DISTRICTS, SERVICES, STATES
    assert SERVICES[:-1] == [s["name"] for s in C.SERVICES] and SERVICES[-1] == "Not sure yet"
    assert len(COUNTRIES) > 230 and COUNTRIES["IN"]["d"] == "91" and COUNTRIES["AE"]["d"] == "971"
    assert len(IN_DISTRICTS["Tamil Nadu"]) == 38 and sum(len(v) for v in IN_DISTRICTS.values()) > 750 and set(IN_DISTRICTS) == set(STATES["IN"])
    assert "Dubai" in STATES["AE"] and "SG" not in STATES


def test_python39_compatible_syntax():
    import ast
    for f in (ROOT / "api").glob("*.py"):
        ast.parse(f.read_text(), feature_version=(3, 9))


@pytest.mark.parametrize("email,msg", [
    ("priya@gmial.com", "did you mean priya@gmail.com"), ("priya@gmail.con", "did you mean"), ("a@mailinator.com", "temporary"),
    ("x@yopmail.com", "temporary"), ("test@test.com", "real email"), ("test@gmail.com", "real email"), ("a..b@gmail.com", "valid email"),
    (".a@gmail.com", "valid email"), ("a@gmail", "valid email"), ("a b@gmail.com", "valid email"), ("priya@no-such-domain-xyz.in", "couldn't find"),
])
def test_wrong_or_fake_emails_are_refused(env, email, msg):
    c, main, sent = env
    r = post(c, {**GOOD, "email": email})
    assert r.status_code == 422 and r.json()["field"] == "email" and msg in r.json()["error"].lower(), r.json()


@pytest.mark.parametrize("phone,msg", [
    ("12345", "10-digit"), ("5876543210", "start with 6, 7, 8 or 9"), ("9999999999", "real mobile"), ("9876543210", "real mobile"),
    ("9898989898", "real mobile"), ("98765432101", "10-digit"), ("abcdefghij", "digits only"), ("+1 555 0100", "doesn't look right"),
])
def test_wrong_or_fake_phone_numbers_are_refused(env, phone, msg):
    c, main, sent = env
    r = post(c, {**GOOD, "phone": phone})
    assert r.status_code == 422 and r.json()["field"] == "phone" and msg in r.json()["error"], r.json()


@pytest.mark.parametrize("phone", ["9443218765", "+91 94432 18765", "094432 18765", "91-94432-18765", "(944) 321 8765"])
def test_real_indian_numbers_in_any_format_are_saved_the_same_way(env, phone):
    c, main, _ = env
    assert post(c, {**GOOD, "phone": phone}).status_code == 200
    assert main.db().execute("SELECT phone FROM leads").fetchone()[0] == "+919443218765"


def test_outside_india_number_with_country_code(env):
    c, main, sent = env
    uae = {**GOOD, "country": "AE", "state": "Dubai", "district": "Dubai", "area": "Al Barsha", "phone_country": "AE", "phone": "50 123 4567"}
    assert post(c, {**uae, "phone": "04 123 4567"}).json()["field"] == "phone"            # landline refused: we need a mobile
    assert post(c, {**uae, "state": "Kerala"}).json()["field"] == "state"
    assert post(c, {**uae, "district": ""}).json()["field"] == "district"                 # city needed
    assert post(c, uae).status_code == 200
    assert post(c, {**uae, "state": "Other / not listed", "phone": "+971 55 765 4321"}).status_code == 200
    assert post(c, {**GOOD, "country": "SG", "state": "", "district": "Singapore", "area": "Orchard", "phone_country": "SG", "phone": "8123 4567"}).status_code == 200
    rows = [dict(r) for r in main.db().execute("SELECT * FROM leads ORDER BY id")]
    assert rows[0]["phone"] == "+971501234567" and rows[0]["country"] == "AE" and rows[0]["area"] == "Al Barsha"
    wa = sent["wa"][0]
    assert "Al Barsha, Dubai, Dubai, United Arab Emirates" in wa


@pytest.mark.parametrize("name,ok", [("Priya", True), ("சதீஷ்", True), ("Mary-Ann", True), ("D'Souza", True), ("P", False),
                                     ("Priya123", False), ("test", False), ("<b>", False)])
def test_names(env, name, ok):
    c, main, _ = env
    assert (post(c, {**GOOD, "first_name": name}).status_code == 200) is ok


def test_tamil_nadu_district_must_be_from_the_list(env):
    c, main, _ = env
    assert post(c, {**GOOD, "district": "Gotham"}).status_code == 422


def test_confirm_email_link(env):
    c, main, sent = env
    post(c, GOOD)
    visitor = next(m for m in sent["mail"] if m[0] == "priya.raman@gmail.com")[2]
    import re as _re
    link = _re.search(r'href="https://allyhive.in(/api/verify/1/[0-9a-f]{32})"', visitor).group(1)
    assert "Confirm my email" in visitor
    assert c.get("/api/verify/1/" + "0" * 32).status_code == 400                       # a guessed link does nothing
    assert main.db().execute("SELECT email_verified FROM leads").fetchone()[0] == 0
    r = c.get(link)
    assert r.status_code == 200 and "Email confirmed" in r.text and "Priya" in r.text
    assert main.db().execute("SELECT email_verified FROM leads").fetchone()[0] == 1
    sign_in(c)
    assert "confirmed by the visitor" in c.get("/admin/").text


def test_morning_reminder_lists_only_enquiries_still_waiting(env, monkeypatch):
    c, main, sent = env
    notify = sys.modules["api.notify"]
    calls = []
    monkeypatch.setattr(notify.urllib.request, "urlopen", lambda req, timeout=20: calls.append(req.full_url) or None)
    assert notify.send_digest() == 0                                  # nothing waiting: no email at all
    post(c, GOOD)
    post(c, {**GOOD, "first_name": "Karthik", "email": "karthik.s@gmail.com", "phone": "9443118765"})
    post(c, {"kind": "feedback", "rating": 5, "message": "Great", "elapsed_ms": 5000})
    with closing_db(main) as con:
        con.execute("UPDATE leads SET created_at='2026-12-01T10:00:00+05:30'")
        con.execute("UPDATE leads SET status='contacted' WHERE first_name='Karthik'")
    sent["mail"].clear()
    assert notify.send_digest() == 1                                  # Karthik was contacted, feedback is not an enquiry
    subject, html = sent["mail"][-1][1], sent["mail"][-1][2]
    assert "1 enquir" in subject and "Priya" in html and "Karthik" not in html
    assert not any("callmebot" in u for u in calls)                   # WhatsApp alerts now come from the CRM


def closing_db(main):
    import contextlib
    @contextlib.contextmanager
    def cm():
        con = main.db()
        try:
            with con:
                yield con
        finally:
            con.close()
    return cm()


def test_nginx_lets_through_every_form_the_app_accepts():
    """Every address the app takes a POST on must be allowed by nginx's method filter (and nothing else)."""
    import re
    from pathlib import Path
    conf = (Path(__file__).resolve().parent.parent / "nginx.conf").read_text()
    block = conf[conf.index("map \"$request_method:$uri\""):]
    block = block[:block.index("}")]
    allowed = re.findall(r'"POST:([^"]+)"|~\^POST:(\S+?)\$?\s+1;', block)
    pats = [re.compile("^" + (lit and re.escape(lit) or rx.rstrip("$")) + "$") for lit, rx in allowed]
    sys.modules.pop("api.main", None)
    import api.main as m
    def walk(routes, prefix=""):
        for r in routes:
            inner = getattr(r, "original_router", None) or (r if hasattr(r, "routes") and not hasattr(r, "methods") else None)
            if inner is not None and inner is not r or (inner is r and hasattr(r, "routes")):
                yield from walk(inner.routes, prefix + (getattr(getattr(r, "include_context", None), "prefix", "") or getattr(inner, "prefix", "") or ""))
            elif "POST" in (getattr(r, "methods", None) or set()):
                yield prefix + r.path
    posts = set(walk(m.app.routes))
    assert any(p.startswith("/admin") for p in posts), f"admin routes not found: {posts}"
    assert posts, "no POST routes found"
    for path in posts:
        sample = re.sub(r"\{[^}]+\}", "7", path)
        assert any(p.match(sample) for p in pats), f"nginx blocks POST {path}"


# ---------------- anonymous action counts (/api/event)
def ev(c, name, path="/", origin="https://allyhive.in"):
    import json
    return c.post("/api/event", content=json.dumps({"e": name, "p": path}), headers={"Origin": origin, "Content-Type": "application/json"})


def counts(main):
    return {(r["name"], r["path"]): r["count"] for r in main.db().execute("SELECT name, path, count FROM events")}


def test_events_count_only_known_actions_and_store_nothing_personal(env):
    c, main, _ = env
    assert ev(c, "whatsapp", "/pricing/").status_code == 204
    ev(c, "whatsapp", "/pricing/"); ev(c, "roi_used", "/roi-calculator/")
    assert ev(c, "drop table", "/").status_code == 204                     # unknown action: ignored, same answer
    ev(c, "view", "/<script>alert(1)</script>")                            # odd path: stored as /other
    ev(c, "form_sent", "/")                                                # only the server counts real forms
    ev(c, "view", "/", origin="https://evil.example")                      # other websites can't add counts
    got = counts(main)
    assert got == {("whatsapp", "/pricing/"): 2, ("roi_used", "/roi-calculator/"): 1, ("view", "/other"): 1}
    cols = [r[1] for r in main.db().execute("PRAGMA table_info(events)")]
    assert cols == ["day", "name", "path", "count"]                        # no IP, no ID, no cookie, no user agent
    assert c.post("/api/event", content="x" * 500, headers=H).status_code == 204


def test_event_flood_is_capped(env):
    c, main, _ = env
    for _ in range(main.EV_LIMIT + 30):
        ev(c, "view", "/")
    assert counts(main)[("view", "/")] == main.EV_LIMIT


def test_sent_form_is_counted_and_shown_to_admin(env):
    c, main, _ = env
    post(c, GOOD)
    ev(c, "whatsapp", "/services/ai-chatbots/")
    assert counts(main)[("form_sent", "/")] == 1
    sign_in(c)
    page = c.get("/admin/").text
    assert "Website activity, last 30 days" in page and "Demo and contact forms sent" in page and "WhatsApp button presses" in page
    assert "/services/ai-chatbots/ (1)" in page


def test_every_button_is_counted_by_its_label_and_shown_to_admin(env):
    c, main, _ = env
    ev(c, "btn_pick_a_time_for_your_free_demo", "/"); ev(c, "btn_pick_a_time_for_your_free_demo", "/")
    ev(c, "book_click", "/contact/")
    ev(c, "btn_Bad-Name!", "/"); ev(c, "btn_" + "x" * 60, "/"); ev(c, "btn_", "/")   # junk names are ignored
    got = counts(main)
    assert got[("btn_pick_a_time_for_your_free_demo", "/")] == 2 and got[("book_click", "/contact/")] == 1
    assert not any(n.startswith("btn_") and n != "btn_pick_a_time_for_your_free_demo" for n, _ in got)
    sign_in(c)
    page = c.get("/admin/").text
    assert "Button: \u201cpick a time for your free demo\u201d" in page and "Book-a-demo (calendar) button presses" in page


def test_button_names_per_day_are_capped(env, monkeypatch):
    c, main, _ = env
    monkeypatch.setattr(main, "BTN_MAX_NAMES", 3)
    for i in range(6):
        ev(c, f"btn_b{i}", "/")
    ev(c, "btn_b0", "/")                                                   # a name already counted today still counts
    names = {n for n, _ in counts(main) if n.startswith("btn_")}
    assert names == {"btn_b0", "btn_b1", "btn_b2"} and counts(main)[("btn_b0", "/")] == 2


def test_lead_source_saved_shown_filtered_and_in_alerts(env):
    c, main, sent = env
    post(c, {**GOOD, "source": "instagram"})
    post(c, {**GOOD, "email": "arun.k@gmail.com", "phone": "98430 12345", "source": "<script>"})   # junk becomes "other"
    post(c, {**GOOD, "email": "meena.s@gmail.com", "phone": "98430 54321"})                       # no source = direct
    got = [r[0] for r in main.db().execute("SELECT source FROM leads ORDER BY id")]
    assert got == ["instagram", "other", "direct"]
    assert any("Came from" in m[2] and "Instagram" in m[2] for m in sent["mail"] if m[0] == "owner@test.in")
    assert any("Came from: Instagram" in w for w in sent["wa"])
    sign_in(c)
    page = c.get("/admin/").text
    assert "Where enquiries came from" in page and "From Instagram" in page and "<script>" not in page
    only = c.get("/admin/?source=instagram").text
    assert "priya.raman@gmail.com" in only and "arun.k@gmail.com" not in only
    assert "source" in c.get("/admin/export.csv?source=instagram").text.splitlines()[0]


def test_visit_source_counted_as_event(env):
    c, main, _ = env
    import json
    for e_ in ("from_facebook", "from_linkedin", "from_nowhere"):
        c.post("/api/event", content=json.dumps({"e": e_, "p": "/"}), headers=H)
    names = {r[0] for r in main.db().execute("SELECT name FROM events")}
    assert {"from_facebook", "from_linkedin"} <= names and "from_nowhere" not in names


def test_ai_assistant_and_directory_sources(env):
    c, main, _ = env
    for i, src in enumerate(("chatgpt", "gemini", "claude", "perplexity", "justdial")):
        post(c, {**GOOD, "email": f"p{i}.k@gmail.com", "phone": f"9843{i}12345", "source": src})
    got = [r[0] for r in main.db().execute("SELECT source FROM leads ORDER BY id")]
    assert got == ["chatgpt", "gemini", "claude", "perplexity", "justdial"]


def test_utm_tags_saved_cleaned_and_signed_to_crm(env, monkeypatch):
    c, main, sent = env
    r = post(c, {**GOOD, "source": "google", "utm_source": "Google", "utm_medium": "cpc", "utm_campaign": "AI Launch 2027",
                 "utm_term": "ai automation", "utm_content": "banner_01<script>"})
    assert r.status_code == 200
    row = main.db().execute("SELECT utm_source, utm_medium, utm_campaign, utm_term, utm_content FROM leads ORDER BY id DESC").fetchone()
    assert tuple(row) == ("google", "cpc", "ai_launch_2027", "ai_automation", "banner_01script")
    import hashlib, hmac, json
    import api.notify as notify
    seen = {}

    class R:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_open(req, timeout=20):
        seen["sig"], seen["body"] = req.headers.get("X-allyhive-signature"), req.data
        return R()
    monkeypatch.setenv("WEBHOOK_URL", "https://crm.example.in/webhooks/intake/allyhive")
    monkeypatch.setenv("WEBHOOK_SECRET", "s3cret")
    monkeypatch.setattr(notify.urllib.request, "urlopen", fake_open)
    lead = dict(main.db().execute("SELECT * FROM leads ORDER BY id DESC").fetchone())
    assert notify.webhook(lead)
    assert seen["sig"] == "sha256=" + hmac.new(b"s3cret", seen["body"], hashlib.sha256).hexdigest()
    assert json.loads(seen["body"])["utm_campaign"] == "ai_launch_2027"


def test_hidden_form_id_saved_and_sent(env):
    c, main, sent = env
    assert post(c, {**GOOD, "form_id": "ah_frm_002"}).status_code == 200
    assert main.db().execute("SELECT form_id FROM leads ORDER BY id DESC").fetchone()[0] == "AH_FRM_002"
    # a made-up form id is dropped; the form type then decides it
    assert post(c, {**GOOD, "email": "other@gmail.com", "form_id": "<x>"}).status_code == 200
    row = main.db().execute("SELECT kind, form_id FROM leads ORDER BY id DESC").fetchone()
    assert row[1] == {"demo": "AH_FRM_002", "contact": "AH_FRM_001", "feedback": "AH_FRM_003"}[row[0]]
    import api.notify as notify
    lead = dict(main.db().execute("SELECT * FROM leads ORDER BY id DESC").fetchone())
    assert ("Form", notify._form_label(row[1])) in notify.summary_lines(lead)


def test_ask_uses_claude_from_site_text_only(env, monkeypatch):
    c, main, sent = env
    import json as _j
    import api.ask as ask
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = c.post("/api/ask", json={"q": "How much does a WhatsApp chatbot cost?"}, headers=H)
    assert r.status_code == 200 and r.json()["answer"] is None   # not set up: the browser answers with its own search
    seen = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return _j.dumps({"content": [{"type": "text", "text": "A WhatsApp chatbot is quoted after a free demo."}]}).encode()

    def fake_open(req, timeout=20):
        seen["body"] = _j.loads(req.data)
        seen["key"] = req.headers.get("X-api-key")
        return R()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(ask.urllib.request, "urlopen", fake_open)
    r = c.post("/api/ask", json={"q": "How much does a WhatsApp chatbot cost?"}, headers=H)
    assert r.status_code == 200 and "free demo" in r.json()["answer"]
    msg = seen["body"]["messages"][0]["content"]
    assert "Website passages" in msg and "<question>How much does a WhatsApp chatbot cost?</question>" in msg
    assert seen["body"]["model"].startswith("claude-") and seen["key"] == "test-key"
    assert any(s["u"] in ("/pricing/", "/faq/") for s in r.json()["sources"])
    assert c.post("/api/ask", json={"q": "<b>x</b>"}, headers=H).status_code == 422
    assert c.post("/api/ask", json={"q": "hi"}, headers={"Origin": "https://evil.example", "Content-Type": "application/json"}).status_code == 403


def test_ask_with_own_server_model(env, monkeypatch):
    c, main, sent = env
    import json as _j
    import api.ask as ask

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return _j.dumps({"response": "Yes, we work across Tamil Nadu."}).encode()
    seen = {}

    def fake_open(req, timeout=25):
        seen["url"] = req.full_url
        return R()
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-not-be-used")
    monkeypatch.setattr(ask.urllib.request, "urlopen", fake_open)
    r = c.post("/api/ask", json={"q": "Do you work outside Coimbatore?"}, headers=H)
    assert r.json()["answer"].startswith("Yes") and seen["url"] == "http://ollama:11434/api/generate"


def test_free_guide_form(env):
    c, main, sent = env
    g = {"kind": "guide", "first_name": "Priya", "email": "priya.raman@gmail.com", "consent": True, "elapsed_ms": 5000,
         "message": "Requested free guide: AI readiness checklist for small businesses", "form_id": "AH_FRM_004"}
    assert post(c, {**g, "email": ""}).status_code == 422                 # email is required for a guide
    assert post(c, {**g, "first_name": ""}).status_code == 422            # so is a first name
    assert post(c, {**g, "consent": False}).status_code == 422
    assert post(c, g).status_code == 200                                  # no phone or place needed
    row = main.db().execute("SELECT kind, form_id FROM leads ORDER BY id DESC LIMIT 1").fetchone()
    assert tuple(row) == ("guide", "AH_FRM_004")
