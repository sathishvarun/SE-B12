"""Sign-up, sign-in, lockout, CSRF, recovery codes, sessions."""
from conftest import GOOD_PW, new_client, post, signup


def test_signup_shows_recovery_code_and_sample(app_started):
    c, email, code = signup(app_started)
    assert len(code) == 19
    assert c.get("/app", follow_redirects=False).headers["location"] == "/app/new"
    r = c.get("/app/reports")
    assert r.status_code == 200 and "Sample" in r.text and "Healthy millet meal boxes" in r.text


def test_signup_rejects_weak_and_common_passwords(app_started):
    c = new_client(app_started)
    for pw in ["short", "password123", "Welcome@123"]:
        r = post(c, "/signup", {"name": "A B", "email": "weak@example.com", "password": pw, "agree": "1"})
        assert r.status_code == 400
    r = post(c, "/signup", {"name": "A B", "email": "bad-email", "password": GOOD_PW, "agree": "1"})
    assert r.status_code == 400


def test_signup_needs_terms_and_blocks_duplicates_and_bots(app_started):
    c, email, _ = signup(app_started)
    c2 = new_client(app_started)
    assert post(c2, "/signup", {"name": "X Y", "email": "noterms@example.com", "password": GOOD_PW}).status_code == 400
    assert post(c2, "/signup", {"name": "X Y", "email": email, "password": GOOD_PW, "agree": "1"}).status_code == 400
    r = post(c2, "/signup", {"name": "Bot", "email": "bot@example.com", "password": GOOD_PW, "agree": "1",
                             "website": "http://spam"})
    assert r.status_code == 400


def test_csrf_is_required(app_started):
    c = new_client(app_started)
    r = c.post("/login", data={"email": "x@example.com", "password": "y"}, follow_redirects=False)
    assert r.status_code == 403
    r = c.post("/login", data={"email": "x@example.com", "password": "y", "csrf": "forged"}, follow_redirects=False)
    assert r.status_code == 403


def test_login_wrong_then_lockout(app_started):
    _, email, _ = signup(app_started)
    c = new_client(app_started)
    for _ in range(5):
        assert post(c, "/login", {"email": email, "password": "Wrong-Password-1"}).status_code == 401
    r = post(c, "/login", {"email": email, "password": GOOD_PW})
    assert r.status_code == 423  # locked even with the right password


def test_login_and_logout(app_started):
    _, email, _ = signup(app_started)
    c = new_client(app_started)
    r = post(c, "/login", {"email": email, "password": GOOD_PW, "next": "//evil.com"})
    assert r.status_code == 303 and r.headers["location"] == "/app"  # open redirect blocked
    assert c.get("/app").status_code == 200
    post(c, "/logout")
    r = c.get("/app/new", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_forgot_password_with_recovery_code(app_started):
    _, email, code = signup(app_started)
    c = new_client(app_started)
    assert post(c, "/forgot", {"email": email, "code": "AAAA-BBBB-CCCC-DDDD", "password": "New-Arena-Pass-91"}).status_code == 400
    r = post(c, "/forgot", {"email": email, "code": code.lower(), "password": "New-Arena-Pass-91"})
    assert r.status_code == 200 and "recCode" in r.text
    # old code no longer works, new password does
    assert post(c, "/forgot", {"email": email, "code": code, "password": "Other-Arena-Pass-92"}).status_code == 400
    c2 = new_client(app_started)
    assert post(c2, "/login", {"email": email, "password": "New-Arena-Pass-91"}).status_code == 303


def test_anonymous_is_sent_to_login(app_started):
    c = new_client(app_started)
    for url in ["/app/new", "/app/reports", "/app/profile", "/admin"]:
        r = c.get(url, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/login"), url
    assert c.get("/api/runs/abc/events").status_code == 401


def test_password_change_signs_out_other_devices(app_started):
    c1, email, _ = signup(app_started)
    c2 = new_client(app_started)
    post(c2, "/login", {"email": email, "password": GOOD_PW})
    assert c2.get("/app/new").status_code == 200
    r = post(c1, "/app/profile/password", {"current": GOOD_PW, "new": "Fresh-Saffron-Key-55"})
    assert r.headers["location"].endswith("password_changed")
    assert c2.get("/app/new", follow_redirects=False).headers["location"].startswith("/login")
    assert c1.get("/app/new").status_code == 200


def test_security_headers(app_started):
    c = new_client(app_started)
    r = c.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    r = c.get("/login")
    assert "kalam_csrf" in c.cookies
