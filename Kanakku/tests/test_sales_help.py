"""Contact sales, Quick help (guide + AI fallback + message the admin), email alerts and admin sample data."""
from conftest import Browser, admin_browser, new_user


def test_contact_info_public(app_started):
    c = Browser().get("/api/contact").json()
    assert c["phone"].startswith("+91") and "@" in c["email"] and c["whatsapp"].isdigit()


def test_sales_lead_from_website_and_admin(app_started):
    v = Browser()
    assert v.post("/api/sales", {"name": "K"}).status_code == 400
    assert v.post("/api/sales", {"name": "Karthik", "phone": "abc"}).status_code == 400
    r = v.post("/api/sales", {"name": "Karthik R", "phone": "+91 98430 11223", "business": "<b>Stores</b>", "message": "Demo please"})
    assert r.status_code == 200 and r.json()["phone"]
    adm = admin_browser(app_started)
    leads = adm.get("/api/admin/leads").json()
    lead = [l for l in leads if l["phone"] == "+91 98430 11223"][0]
    assert "<" not in lead["business"]
    assert adm.post(f"/api/admin/leads/{lead['id']}", {"status": "won"}).status_code == 200
    assert adm.post(f"/api/admin/leads/{lead['id']}", {"status": "bogus"}).status_code == 400
    assert adm.get("/api/admin/leads.xlsx").content[:2] == b"PK"
    u = new_user(app_started)
    assert u.get("/api/admin/leads").status_code == 403


def test_sales_rate_limited(app_started):
    v = Browser()
    codes = [v.post("/api/sales", {"name": "Spam Bot", "phone": "+91 90000 00000"}).status_code for _ in range(7)]
    assert codes.count(200) == 5 and codes[-1] == 429


def test_quick_help_guide_ai_and_handover(app_started):
    u = new_user(app_started)
    r = u.post("/api/help", {"message": "how do I download my phonepe statement"}).json()
    assert "PhonePe" in r["answer"]
    r = Browser().post("/api/help", {"message": "விலை எவ்வளவு?"}).json()
    assert "95001" in r["answer"]
    r = u.post("/api/help", {"message": "zzqq unknown thing"}).json()
    assert r["team"]              # nothing found → suggest the agent team, not the admin
    assert u.post("/api/help/handover", {"message": "Please call me", "contact": "+91 98765 43210"}).json()["ok"]


def test_email_alerts_sent_when_configured(app_started, monkeypatch):
    from app import config, mailer
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=0): sent.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context=None): pass
        def login(self, u, p): sent.append(("login", u))
        def send_message(self, m): sent.append(("msg", m["To"], m["Subject"], m["Reply-To"]))

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    for k, v in {"SMTP_HOST": "smtp.gmail.com", "SMTP_USER": "info@skminimart.com", "SMTP_PASSWORD": "app-pass",
                 "ADMIN_NOTIFY_EMAIL": "info@skminimart.com"}.items():
        monkeypatch.setattr(config, k, v)
    assert mailer.send("Test", "Test", [("a", "b")], wait=True)
    assert ("msg", "info@skminimart.com", "Test", None) in sent
    adm = admin_browser(app_started)
    assert adm.post("/api/admin/test-email").json()["to"] == "info@skminimart.com"
    import time
    Browser().post("/api/sales", {"name": "Lead Mail", "email": "lead@shop.in"})
    time.sleep(0.5)
    assert any(x[0] == "msg" and "Lead Mail" in x[2] and x[3] == "lead@shop.in" for x in sent)


def test_test_email_needs_setup(app_started):
    assert admin_browser(app_started).post("/api/admin/test-email").status_code == 400


def test_admin_sample_data_load_and_remove(app_started):
    adm = admin_browser(app_started)
    assert adm.post("/api/admin/samples", {"action": "load"}).status_code == 200
    assert not adm.get("/api/money/summary").json()["empty"]
    assert len(adm.get("/api/files").json()) == 1
    assert any(l["sample"] for l in adm.get("/api/admin/leads").json())
    assert adm.post("/api/admin/samples", {"action": "remove"}).status_code == 200
    assert adm.get("/api/money/summary").json()["empty"]
    assert not any(l["sample"] for l in adm.get("/api/admin/leads").json())
    adm.post("/api/admin/samples", {"action": "load"})
