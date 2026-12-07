import io, time
from datetime import date, timedelta
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from app import main, security, chains, analytics, config, agents, db
from app.redact import redact

SAMPLE = (config.DATA_DIR / "sample_petitions_week49.csv").read_bytes()
DEMO = ("demo.officer@kural.demo", "KuralDemo#2026")
ADMIN = ("admin@test-kural.local", "Admin-Test-Pass-2026")


@pytest.fixture(autouse=True)
def _limits():
    security.reset_limits()


def client(creds):
    c = TestClient(main.app)
    r = c.post("/api/auth/login", json={"email": creds[0], "password": creds[1]})
    assert r.status_code == 200, r.text
    return c


def ward_id(n):
    with db.tx() as con:
        return con.execute("SELECT id FROM wards WHERE number=?", (n,)).fetchone()[0]


def new_officer(ad, email, wards, level=1):
    r = ad.post("/api/admin/officers", json={"name": "Test Officer", "email": email, "level": level,
                                             "designation": "Ward Officer", "ward_ids": [ward_id(n) for n in wards]})
    assert r.status_code == 200, r.text
    return client((email, r.json()["temp_password"])), r.json()["id"]


# ---- master data, demo seed ------------------------------------------------------
def test_zones_and_wards_master():
    z = TestClient(main.app).get("/api/public/zones").json()["zones"]
    assert len(z) == 5 and sum(len(x["wards"]) for x in z) == 100
    west = next(x for x in z if x["name"] == "West")
    assert {w["number"] for w in west["wards"]} == {16, 17, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 71, 72, 73, 74, 75}


def test_demo_user_exists_and_is_scoped_to_west():
    c = client(DEMO)
    me = c.get("/api/me").json()["user"]
    assert me["is_demo"] and me["role"] == "officer" and len(me["wards"]) == 20
    items = c.get("/api/petitions?page=1").json()
    assert items["total"] > 50
    west = {w["id"] for w in me["wards"]}
    for p in items["items"]:
        assert p["ward_id"] in west
    assert c.post("/api/auth/change-password", json={"current": DEMO[1], "new": "Another-pass-123"}).status_code == 403


# ---- data + chain ------------------------------------------------------------------
def test_validation_drops_bad_rows():
    df, dropped, problems = analytics.read_csv(SAMPLE)
    assert problems == [] and dropped == 3 and len(df) == 276


def test_redaction_masks_numbers_only():
    t, n = redact("Call 98765 43210 or mail a.b@x.com, Aadhaar 2345 6789 0123. Ward 45 since 3 days")
    assert "[PHONE]" in t and "[EMAIL]" in t and "[AADHAAR]" in t and n == 3 and "Ward 45" in t


def test_ward_matcher_formats():
    wards = {45: 1045, 7: 1007}
    for raw in ["Ward 45", "ward-45", "W45", "வார்டு 45", "45", "Ward 45 Gandhipuram"]:
        assert agents.match_ward(raw, wards) == 1045, raw
    assert agents.match_ward("Gandhipuram", wards) is None


def test_demo_engine_accuracy():
    df, _, _ = analytics.read_csv(SAMPLE)
    tags, _, _ = chains.tag_many([{"text": redact(t)[0], "ward": w, "channel": c} for t, w, c in
                                  zip(df.petition_text, df.ward, df.channel)], demo=True)
    truth = pd.read_csv(config.DATA_DIR / "sample_truth.csv").set_index("petition_id")
    ok = sum(t.department == truth.loc[i, "department"] for t, i in zip(tags, df.petition_id))
    assert ok / len(df) >= 0.9


def test_live_chain_uses_openai_structured_output(monkeypatch):
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test-not-used")
    ch = chains.tag_chain()
    assert ch.first is chains.TAG_PROMPT
    assert "ChatOpenAI" in repr(ch) and "PetitionTag" in repr(ch)


def test_invalid_answer_retried_then_needs_review(monkeypatch):
    from langchain_core.runnables import RunnableLambda
    calls = {"n": 0}
    def flaky(inp):
        calls["n"] += 1
        if "BAD" in inp["text"]:
            return {"raw": None, "parsed": {"department": "parks"}, "parsing_error": "bad"}
        return chains.demo_tag(inp)
    monkeypatch.setattr(chains, "tag_chain", lambda: RunnableLambda(flaky))
    tags, _, _ = chains.tag_many([{"text": "BAD water", "ward": "W1", "channel": "x"},
                                  {"text": "garbage not cleared", "ward": "W1", "channel": "x"}])
    assert tags[0] is None and isinstance(tags[1], chains.PetitionTag)


# ---- agents --------------------------------------------------------------------------
def test_agent_hierarchy_and_handover_through_main():
    keys = {a[0]: a for a in agents.AGENTS}
    assert sum(1 for a in agents.AGENTS if a[3] is None) == 1
    subs = [a for a in agents.AGENTS if a[3] == "main"]
    assert len(subs) == 6 and all(sum(1 for c in agents.AGENTS if c[3] == s[0]) >= 3 for s in subs)
    c = client(DEMO)
    r = c.post("/api/petitions/counter", json={"text": "Live wire hanging near Raja Street, children play here",
                                               "ward_id": ward_id(45), "channel": "phone"}).json()
    assert r["petition"]["urgency"] == "critical"
    runs = c.get("/api/agents/runs").json()["runs"]
    run = next(x for x in runs if x["id"] == r["run_id"])
    subs_used = [s for s in run["steps"] if s["from"] == "main" and keys[s["to"]][3] == "main"]
    assert {s["to"] for s in subs_used} >= {"intake", "routing", "triage", "reply", "escalation", "insight"}
    for s in run["steps"]:  # a sub-agent only ever hands back to main or to its own children
        if keys.get(s["from"], (0, 0, 0, None))[3] == "main":
            assert s["to"] == "main" or keys[s["to"]][3] == s["from"]
    tree = c.get("/api/agents").json()
    assert len(tree["agents"]) == 26 and tree["runs"] >= 1


def test_urgency_safety_override():
    from langchain_core.runnables import RunnableLambda
    import unittest.mock as m
    def calm(inp):
        out = chains.demo_tag(inp); out["parsed"].urgency = "low"; return out
    with m.patch.object(chains, "tag_chain", lambda: RunnableLambda(calm)):
        res = agents.process([{"ext_id": "OVR-1", "date": date.today().isoformat(), "channel": "phone", "ward_raw": "Ward 2",
                               "petition_text": "Sewage entering into houses near Raja Street", "source": "counter"}], "counter", None)
    with db.tx() as con:
        p = con.execute("SELECT urgency, override_note FROM petitions WHERE id=?", (res["saved"][0],)).fetchone()
    assert p["urgency"] == "critical" and "critical" in p["override_note"]


def test_tone_checker_removes_promises_and_id_requests():
    t, changed = agents.clean_reply("We will fix it within 2 days. Please share your Aadhaar number. Thank you.")
    assert changed and "2 days" not in t and "Aadhaar" not in t and "Thank you" in t


def test_escalation_ladder():
    old = (date.today() - timedelta(days=20)).isoformat()
    res = agents.process([{"ext_id": "ESC-1", "date": old, "channel": "counter", "ward_raw": "Ward 3",
                           "petition_text": "Garbage not collected near Nehru Street", "source": "counter"}], "counter", None)
    agents.escalation_sweep()
    with db.tx() as con:
        p = con.execute("SELECT level FROM petitions WHERE id=?", (res["saved"][0],)).fetchone()
        ev = con.execute("SELECT action FROM petition_events WHERE petition_id=?", (res["saved"][0],)).fetchall()
    assert p["level"] == 3 and any("level 3" in e[0] for e in ev)


# ---- citizen portal ----------------------------------------------------------------
def test_citizen_lodge_track_feedback():
    c = TestClient(main.app)
    body = {"name": "Kavitha", "mobile": "9876512345", "ward_id": ward_id(37), "consent": True,
            "text": "Street vilakku eriyala near Bharathi Nagar, 4 naal aagudhu, full iruttu."}
    r = c.post("/api/public/grievances", json=body).json()
    assert r["ext_id"].startswith("KRL-") and r["due"]
    assert c.post("/api/public/track", json={"ext_id": r["ext_id"], "last4": "0000"}).status_code == 404
    t = c.post("/api/public/track", json={"ext_id": r["ext_id"], "last4": "2345"}).json()
    assert t["ward"] == "Ward 37" and t["department"] == "Streetlights" and "புகார்" in t["reply"]
    assert c.post("/api/public/feedback", json={"ext_id": r["ext_id"], "last4": "2345", "rating": 5}).status_code == 400
    # demo officer (West) can see it and resolve it
    o = client(DEMO)
    pid = o.get(f"/api/petitions?view=citizen&q={r['ext_id']}").json()["items"][0]["id"]
    assert o.patch(f"/api/petitions/{pid}", json={"status": "resolved"}).status_code == 400  # needs a note
    assert o.patch(f"/api/petitions/{pid}", json={"status": "resolved", "resolution_note": "Lights replaced"}).status_code == 200
    assert c.post("/api/public/feedback", json={"ext_id": r["ext_id"], "last4": "2345", "rating": 4}).status_code == 200
    assert c.post("/api/public/feedback", json={"ext_id": r["ext_id"], "last4": "2345", "rating": 4}).status_code == 400


def test_citizen_form_guards():
    c = TestClient(main.app)
    base = {"name": "Ravi", "mobile": "9876512345", "ward_id": ward_id(5), "consent": True, "text": "Water not coming for 3 days"}
    assert c.post("/api/public/grievances", json={**base, "mobile": "12345"}).status_code == 422
    assert c.post("/api/public/grievances", json={**base, "consent": False}).status_code == 400
    assert c.post("/api/public/grievances", json={**base, "website": "http://spam"}).status_code == 400
    assert c.post("/api/public/grievances", json={**base, "ward_id": 99999}).status_code == 400


# ---- officers, scope, admin ------------------------------------------------------------
def test_officer_cannot_reach_other_wards():
    ad = client(ADMIN)
    off, _ = new_officer(ad, "north@city.in", [1, 2])
    p_west = client(DEMO).get("/api/petitions").json()["items"][0]
    assert off.get(f"/api/petitions/{p_west['id']}").status_code == 404
    assert off.patch(f"/api/petitions/{p_west['id']}", json={"assigned_to": "x"}).status_code == 404
    assert off.get(f"/api/dashboard?ward_id={ward_id(45)}").status_code == 403
    assert off.post("/api/petitions/counter", json={"text": "Garbage everywhere", "ward_id": ward_id(45)}).status_code == 403
    assert off.post("/api/field-staff", json={"ward_id": ward_id(45), "name": "X Y", "department": "roads"}).status_code == 403
    for p in off.get("/api/petitions").json()["items"]:
        assert p["ward_id"] in (ward_id(1), ward_id(2))


def test_bulk_upload_skips_outside_wards_and_duplicates():
    ad = client(ADMIN)
    off, _ = new_officer(ad, "bulk@city.in", [45])
    csv = ("petition_id,date,channel,ward,petition_text\n"
           "UP-1,2026-12-01,whatsapp,Ward 45,Garbage not collected near Nehru Street for 3 days\n"
           "UP-2,2026-12-01,whatsapp,Ward 2,Streetlight not working near Raja Street\n"
           "CBE-49-0001,2026-12-01,email,Ward 45,duplicate id from the demo sample week\n").encode()
    r = off.post("/api/batches", files={"file": ("w.csv", csv, "text/csv")}).json()
    assert r["rows"] == 2 and r["dropped"] == 1
    for _ in range(100):
        b = off.get(f"/api/batches/{r['batch_id']}").json()
        if b["state"] != "processing":
            break
        time.sleep(0.05)
    assert b["state"] == "done" and b["outside"] == 1


def test_admin_only_routes_and_officer_management():
    o = client(DEMO)
    for path in ["/api/admin/overview", "/api/admin/wards", "/api/admin/officers", "/api/admin/activity",
                 "/api/admin/security", "/api/admin/officers.csv"]:
        assert o.get(path).status_code == 403
        assert TestClient(main.app).get(path).status_code == 401
    assert o.post("/api/admin/escalation-sweep").status_code == 403
    ad = client(ADMIN)
    ov = ad.get("/api/admin/overview").json()
    assert len(ov["zones"]) == 5 and ov["total"] > 200
    off, oid = new_officer(ad, "disable@city.in", [10])
    assert ad.patch(f"/api/admin/officers/{oid}", json={"active": False}).status_code == 200
    assert off.get("/api/me").status_code == 401
    assert ad.patch(f"/api/admin/wards/{ward_id(10)}", json={"area": "Town Hall"}).status_code == 200
    w = next(x for z in TestClient(main.app).get("/api/public/zones").json()["zones"] for x in z["wards"] if x["number"] == 10)
    assert w["area"] == "Town Hall"


def test_reports_and_export():
    c = client(DEMO)
    assert c.get("/api/reports/sla").json()["wards"]
    assert c.get("/api/reports/departments").json()["departments"]
    fb = c.get("/api/reports/feedback").json()
    assert fb["average"] is None or 1 <= fb["average"] <= 5
    r = c.get(f"/api/export.csv?ward_id={ward_id(45)}")
    df = pd.read_csv(io.BytesIO(r.content), encoding="utf-8-sig")
    assert r.content.startswith(b"\xef\xbb\xbf") and len(df) > 0 and set(df["ward"]) == {"Ward 45"}
    b = c.post(f"/api/brief?ward_id={ward_id(45)}").json()
    assert b["stats"]["scope"] == "Ward 45" and len(b["brief"]["action_items"]) == 3


def test_dashboard_counts_match_table():
    c = client(DEMO)
    d = c.get(f"/api/dashboard?ward_id={ward_id(45)}").json()
    assert d["total"] == c.get(f"/api/petitions?ward_id={ward_id(45)}").json()["total"]
    assert sum(x["count"] for x in d["departments"]) == d["tagged"]
    assert any(h["ward"] == "Ward 45" and h["department"] == "sewage_drainage" for h in d["hotspots"])


# ---- security ----------------------------------------------------------------------
def test_lockout_and_same_message():
    c = TestClient(main.app)
    ad = client(ADMIN)
    new_officer(ad, "lock@city.in", [11])
    m1 = c.post("/api/auth/login", json={"email": "nobody@city.in", "password": "x"}).json()["detail"]
    m2 = c.post("/api/auth/login", json={"email": "lock@city.in", "password": "wrong"}).json()["detail"]
    assert m1 == m2
    for _ in range(4):
        c.post("/api/auth/login", json={"email": "lock@city.in", "password": "wrong"})
    assert c.post("/api/auth/login", json={"email": "lock@city.in", "password": "x"}).status_code == 423


def test_cookie_flags_headers_and_no_password_echo():
    c = TestClient(main.app)
    r = c.post("/api/auth/login", json={"email": DEMO[0], "password": DEMO[1]})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=strict" in sc and DEMO[1] not in r.text
    h = c.get("/").headers
    assert "frame-ancestors 'none'" in h["content-security-policy"] and h["x-frame-options"] == "DENY"


def test_logout_everywhere_kills_old_cookie():
    ad = client(ADMIN)
    c, _ = new_officer(ad, "everywhere@city.in", [12])
    old = c.cookies.get(security.COOKIE)
    assert c.post("/api/auth/logout-all").status_code == 200
    c2 = TestClient(main.app)
    c2.cookies.set(security.COOKIE, old)
    assert c2.get("/api/me").status_code == 401


def test_frontend_escapes_output():
    js = (config.WEB_DIR / "assets" / "app.js").read_text()
    assert "function esc(" in js and 'style="' not in js.replace('style="${', "")


def test_production_guard(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "APP_URL", "https://kural.example")
    monkeypatch.setattr(config, "DEMO_SEED", True)
    with pytest.raises(SystemExit):
        config.check_production()


def test_one_click_demo_without_showing_password():
    c = TestClient(main.app)
    r = c.post("/api/auth/demo")
    assert r.status_code == 200 and r.json()["user"]["is_demo"]
    assert c.get("/api/me").json()["user"]["email"] == DEMO[0]
    assert c.get("/api/admin/overview").status_code == 403  # demo is never admin
    js = (config.WEB_DIR / "assets" / "app.js").read_text()
    assert DEMO[1] not in js and DEMO[0] not in js


def test_demo_login_off_in_real_deployments(monkeypatch):
    monkeypatch.setattr(config, "DEMO_SEED", False)
    assert TestClient(main.app).post("/api/auth/demo").status_code == 404


# ---- voice complaints, phone line, RAG help, tour ---------------------------------------
import os as _os
WEBM = b"\x1aE\xdf\xa3" + b"\x00" * 2000  # minimal WebM-looking bytes


def test_voice_complaint_with_browser_transcript_reaches_ward_team_and_admin():
    c = TestClient(main.app)
    r = c.post("/api/public/voice-grievance", data={"name": "Selvi", "mobile": "9876500011", "ward_id": ward_id(45),
               "town": "Gandhipuram", "lat": "11.0168", "lng": "76.9558", "lang": "ta", "consent": "true",
               "transcript": "Gandhipuram la saakadai overflow aagi veetukulla varuthu"},
               files={"audio": ("c.webm", WEBM, "audio/webm")})
    assert r.status_code == 200, r.text
    ext = r.json()["ext_id"]
    o = client(DEMO)
    item = o.get(f"/api/petitions?view=voice&q={ext}").json()["items"][0]
    assert item["town"] == "Gandhipuram" and item["lat"] == 11.0168 and item["channel"] == "voice"
    assert item["urgency"] == "critical" and item["contact"] == "9876500011"
    a = o.get(f"/api/petitions/{item['id']}/audio")
    assert a.status_code == 200 and a.content.startswith(b"\x1aE")
    ad = client(ADMIN)
    assert ad.get(f"/api/petitions?view=voice&q={ext}").json()["total"] == 1
    off, _ = new_officer(ad, "northvoice@city.in", [1])
    assert off.get(f"/api/petitions/{item['id']}/audio").status_code == 404  # other wards can't listen


def test_voice_without_transcript_needs_review_and_bad_audio_rejected():
    c = TestClient(main.app)
    base = {"name": "Ravi", "mobile": "9876500022", "ward_id": ward_id(37), "town": "Vadavalli", "consent": "true"}
    r = c.post("/api/public/voice-grievance", data=base, files={"audio": ("c.webm", WEBM, "audio/webm")}).json()
    with db.tx() as con:
        assert con.execute("SELECT status FROM petitions WHERE ext_id=?", (r["ext_id"],)).fetchone()[0] == "needs_review"
    bad = c.post("/api/public/voice-grievance", data=base, files={"audio": ("x.webm", b"<script>" * 300, "audio/webm")})
    assert bad.status_code == 400


def test_phone_line_webhook_needs_token_and_stores_caller():
    c = TestClient(main.app)
    data = {"From": "+919876500033", "Digits": "73", "CallerCity": "Coimbatore", "CallerState": "Tamil Nadu"}
    assert c.post("/api/voice/call", data=data, files={"audio": ("c.webm", WEBM, "audio/webm")}).status_code == 401
    _os.environ["VOICE_WEBHOOK_TOKEN"] = "test-token-123"
    r = c.post("/api/voice/call", data=data, files={"audio": ("c.webm", WEBM, "audio/webm")},
               headers={"X-Kural-Token": "test-token-123"})
    assert r.status_code == 200
    with db.tx() as con:
        p = con.execute("SELECT contact, town, source, ward_id FROM petitions WHERE ext_id=?", (r.json()["ext_id"],)).fetchone()
    assert p["contact"] == "9876500033" and "Coimbatore" in p["town"] and p["source"] == "phone" and p["ward_id"] == ward_id(73)


def test_quick_help_answers_from_site_and_refuses_the_rest():
    c = TestClient(main.app)
    a = c.post("/api/help", json={"q": "how long does a water complaint take?"}).json()
    assert a["found"] and "1 day" in a["answer"]
    a = c.post("/api/help", json={"q": "which zone is ward 45"}).json()
    assert a["found"] and "West" in a["answer"]
    a = c.post("/api/help", json={"q": "புகார் அளிப்பது எப்படி?", "lang": "ta"}).json()
    assert a["found"] and "புகார்" in a["answer"]
    for q in ["who won the cricket world cup", "bitcoin price today"]:
        a = c.post("/api/help", json={"q": q}).json()
        assert not a["found"] and "isn't available on this website" in a["answer"]
    a = c.post("/api/help", json={"q": "நாளைக்கு மழை வருமா?", "lang": "ta"}).json()
    assert not a["found"] and "இணையதளத்தில் இல்லை" in a["answer"]


def test_tour_videos_listed_per_language():
    v = TestClient(main.app).get("/api/public/tour").json()["videos"]
    assert {x["code"] for x in v} == {"en", "ta", "hi"} and all(x["src"].startswith("/assets/kural-tour-") for x in v)


def test_permissions_allow_microphone_and_location_on_own_site():
    pp = TestClient(main.app).get("/").headers["permissions-policy"]
    assert "microphone=(self)" in pp and "geolocation=(self)" in pp and "camera=(self)" in pp and "payment" not in pp


def _lodge(c, ward, text, mobile="9876511111", town="Ramnagar"):
    return c.post("/api/public/grievances", json={"name": "Ravi", "mobile": mobile, "ward_id": ward_id(ward),
                                                  "consent": True, "text": text, "town": town}).json()


def test_duplicate_reports_are_linked_and_close_together():
    c = TestClient(main.app)
    a = _lodge(c, 41, "Garbage not cleared near Ramnagar market for 5 days, bad smell everywhere", "9876511111")
    b = _lodge(c, 41, "Garbage not cleared near Ramnagar market, smell is very bad for 5 days", "9876522222")
    assert a["same_as"] is None and b["same_as"] == a["ext_id"] and b["others"] == 1
    other = _lodge(c, 41, "Streetlight not working at the school junction since Monday night", "9876533333")
    assert other["same_as"] is None  # different problem stays separate
    t = c.post("/api/public/track", json={"ext_id": a["ext_id"], "last4": "1111"}).json()
    assert t["me_too"] == 1
    tb = c.post("/api/public/track", json={"ext_id": b["ext_id"], "last4": "2222"}).json()
    assert tb["duplicate_of"] == a["ext_id"]
    o = client(DEMO)
    pid = o.get(f"/api/petitions?q={a['ext_id']}").json()["items"][0]["id"]
    d = o.get(f"/api/petitions/{pid}").json()
    assert [x["ext_id"] for x in d["same"]] == [b["ext_id"]]
    assert o.get("/api/petitions?view=duplicates").json()["total"] >= 1
    assert o.patch(f"/api/petitions/{pid}", json={"status": "resolved", "resolution_note": "Bins cleared"}).status_code == 200
    tb = c.post("/api/public/track", json={"ext_id": b["ext_id"], "last4": "2222"}).json()
    assert tb["status"] == "resolved" and tb["resolution_note"] == "Bins cleared"


def _jpeg_with_gps() -> bytes:
    import io
    from PIL import Image
    img = Image.new("RGB", (2400, 1200), (200, 90, 60))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # camera make
    exif[0x8825] = {1: "N", 2: (11.0, 1.0, 0.0)}  # GPS block
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_photos_before_after_strip_location_and_stay_private():
    import io
    from PIL import Image
    c = TestClient(main.app)
    r = _lodge(c, 40, "Drain overflowing on the main road near the bus stand, water on the road", "9876544444")
    files = {"photo": ("p.jpg", _jpeg_with_gps(), "image/jpeg")}
    assert c.post("/api/public/photo", data={"ext_id": r["ext_id"], "last4": "0000"}, files=files).status_code == 404
    assert c.post("/api/public/photo", data={"ext_id": r["ext_id"], "last4": "4444"},
                  files={"photo": ("x.jpg", b"not an image at all", "image/jpeg")}).status_code == 400
    assert c.post("/api/public/photo", data={"ext_id": r["ext_id"], "last4": "4444"}, files=files).status_code == 200
    assert c.post("/api/public/photo", data={"ext_id": r["ext_id"], "last4": "4444"}, files=files).status_code == 400  # once
    v = c.post("/api/public/photo-view", json={"ext_id": r["ext_id"], "last4": "4444", "kind": "before"})
    assert v.status_code == 200 and v.headers["content-type"] == "image/jpeg"
    img = Image.open(io.BytesIO(v.content))
    assert max(img.size) <= 1600 and not img.getexif()  # resized, no EXIF/GPS left
    assert c.post("/api/public/photo-view", json={"ext_id": r["ext_id"], "last4": "9999", "kind": "before"}).status_code == 404
    o = client(DEMO)
    pid = o.get(f"/api/petitions?q={r['ext_id']}").json()["items"][0]["id"]
    assert o.get(f"/api/petitions/{pid}/photo/before").status_code == 200
    assert o.post(f"/api/petitions/{pid}/photo", data={"kind": "after"}, files=files).status_code == 200
    assert c.post("/api/public/track", json={"ext_id": r["ext_id"], "last4": "4444"}).json()["has_after"] is True
    assert TestClient(main.app).get(f"/api/petitions/{pid}/photo/before").status_code == 401  # not signed in


def test_officer_cannot_see_photos_outside_their_wards():
    c = TestClient(main.app)
    r = _lodge(c, 2, "Big pothole on the main road near the temple, two wheelers falling", "9876555555")
    c.post("/api/public/photo", data={"ext_id": r["ext_id"], "last4": "5555"},
           files={"photo": ("p.jpg", _jpeg_with_gps(), "image/jpeg")})
    a = client(ADMIN)
    pid = a.get(f"/api/petitions?q={r['ext_id']}").json()["items"][0]["id"]
    assert client(DEMO).get(f"/api/petitions/{pid}/photo/before").status_code == 404  # ward 2 is not West zone


def test_public_ward_scorecard_has_no_personal_details():
    r = TestClient(main.app).get("/api/public/ward-scores").json()["wards"]
    assert r and all(0 <= w["score"] <= 100 for w in r)
    assert r == sorted(r, key=lambda w: -w["score"])
    assert not any(k in r[0] for k in ("petitioner", "contact", "text_redacted"))


def test_health_check_and_production_guard(monkeypatch):
    assert TestClient(main.app).get("/healthz").json() == {"ok": True}
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "APP_URL", "https://kural.example.com")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "a-long-admin-password")
    monkeypatch.setattr(config, "DEMO_SEED", True)
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.setenv("SHOWCASE", "0")
    with pytest.raises(SystemExit):
        config.check_production()
    monkeypatch.setenv("SHOWCASE", "1")
    config.check_production()  # public sample-data demo site is allowed on purpose
