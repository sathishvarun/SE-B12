from conftest import ADMIN, Browser, admin_browser, new_user


def test_pages_load_with_security_headers(app_started):
    c = Browser()
    for p in ["/", "/signin", "/privacy", "/terms", "/security", "/healthz"]:
        r = c.get(p)
        assert r.status_code == 200, p
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["x-content-type-options"] == "nosniff"


def test_app_page_requires_login(app_started):
    r = Browser().get("/app", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/signin"


def test_signup_rules(app_started):
    b = Browser()
    base = {"name": "Meena", "email": "meena@shopmail.in", "password": "Coimbatore-2026x", "consent": True}
    assert b.post("/api/auth/signup", {**base, "consent": False}).status_code == 400
    assert b.post("/api/auth/signup", {**base, "email": "bad"}).status_code == 400
    for weak in ["short1", "password123", "abcdefghijkl", "meena-is-great-7"]:
        r = b.post("/api/auth/signup", {**base, "password": weak})
        assert r.status_code == 400, weak
    assert b.post("/api/auth/signup", base).status_code == 200
    # duplicate email
    assert Browser().post("/api/auth/signup", base).status_code == 400


def test_csrf_required(app_started):
    b = new_user(app_started)
    r = b.c.post("/api/account/profile", json={"name": "X Y"})  # no token
    assert r.status_code == 403
    r = b.c.post("/api/account/profile", json={"name": "X Y"}, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403


def test_login_same_error_and_lockout(app_started):
    b = new_user(app_started)
    email = b.email
    x = Browser()
    r1 = x.post("/api/auth/login", {"email": "nobody@shopmail.in", "password": "Whatever-123"})
    r2 = x.post("/api/auth/login", {"email": email, "password": "Wrong-pass-123"})
    assert r1.status_code == r2.status_code == 400 and r1.json() == r2.json()
    for _ in range(4):
        x.post("/api/auth/login", {"email": email, "password": "Wrong-pass-123"})
    r = x.post("/api/auth/login", {"email": email, "password": "Thenkasi-77-sun"})
    assert r.status_code == 429  # locked even with the right password


def test_password_not_in_html(app_started):
    html = Browser().get("/signin").text
    assert 'type="password"' in html and "value=" not in html.split('id="inPw"')[1].split(">")[0]


def test_change_password_and_logout_everywhere(app_started):
    b = new_user(app_started)
    other = Browser()
    assert other.post("/api/auth/login", {"email": b.email, "password": "Thenkasi-77-sun"}).status_code == 200
    assert b.post("/api/auth/change-password", {"current": "nope-nope-1", "new": "Palani-hills-88"}).status_code == 400
    assert b.post("/api/auth/change-password", {"current": "Thenkasi-77-sun", "new": "Palani-hills-88"}).status_code == 200
    assert other.get("/api/me").status_code == 401   # other device signed out
    b.refresh_csrf()
    assert b.get("/api/me").status_code == 200
    assert b.post("/api/auth/logout-all").status_code == 200
    assert b.get("/api/me").status_code == 401


def test_session_cookie_is_httponly(app_started):
    b = Browser()
    r = b.post("/api/auth/login", {"email": ADMIN[0], "password": ADMIN[1]})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc


def test_demo_login(app_started):
    b = Browser()
    assert b.post("/api/auth/demo").status_code == 200
    me = b.refresh_csrf().json()
    assert me["demo"] and me["role"] == "user"
    assert len(b.get("/api/files").json()) == 1
    assert b.post("/api/auth/change-password", {"current": "x", "new": "Another-pass-99"}).status_code == 400


def test_google_off_redirects(app_started):
    r = Browser().get("/auth/google", follow_redirects=False)
    assert r.headers["location"] == "/signin?err=google_off"


def test_google_callback_rejects_bad_state(app_started):
    r = Browser().get("/auth/google/callback?code=x&state=forged", follow_redirects=False)
    assert "err=google" in r.headers["location"]


def test_production_guard():
    from app import config
    probs = config.production_problems()
    assert any("https" in p for p in probs)
