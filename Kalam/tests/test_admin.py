"""Admin: Dashboard, Users, All reports, Settings."""
import re

from conftest import ADMIN, GOOD_PW, admin_client, new_client, post, signup


def test_admin_lands_on_dashboard(app_started):
    c = new_client(app_started)
    r = post(c, "/login", {"email": ADMIN[0], "password": ADMIN[1]})
    assert r.headers["location"] == "/admin"
    assert "Dashboard" in c.get("/admin").text


def test_demo_user_is_seeded(app_started):
    c = new_client(app_started)
    r = post(c, "/login", {"email": "demo@kalam.test", "password": "Demo-Kovai-Arena-31"})
    assert r.headers["location"] == "/app"
    assert "Sample" in c.get("/app/reports").text
    assert c.get("/admin").status_code == 404


def test_all_pages_render(app_started):
    c = admin_client(app_started)
    for url in ["/admin", "/admin/users", "/admin/users/1", "/admin/reports", "/admin/reports?status=failed",
                "/admin/settings", "/app/new", "/app/reports", "/app/profile"]:
        r = c.get(url)
        assert r.status_code == 200, (url, r.text[:300])


def test_settings_and_pause(app_started, fast_runs):
    a = admin_client(app_started)
    r = post(a, "/admin/settings", {"daily_limit": "3", "model": "claude-sonnet-5-5", "max_searches_per_run": "40",
                                   "kill_switch": "1", "signup_open": "1", "maintenance_message": "Back at 6 pm"})
    assert r.headers["location"].endswith("saved")
    u, _, _ = signup(app_started)
    r = post(u, "/app/new", {"idea": "Paused idea here", "city": "Chennai"})
    assert r.status_code == 503 and "Back at 6 pm" in r.text
    post(a, "/admin/settings", {"daily_limit": "3", "model": "claude-sonnet-5-5", "max_searches_per_run": "40",
                                "signup_open": "1", "maintenance_message": ""})
    assert post(u, "/app/new", {"idea": "Running idea again", "city": "Chennai"}).status_code == 303
    assert post(a, "/admin/settings", {"model": "gpt-4; DROP TABLE", "daily_limit": "3"}).headers["location"].endswith("bad_model")


def test_block_unblock_reset_limit(app_started):
    from sqlalchemy import select

    from app.db import SessionLocal, User

    a = admin_client(app_started)
    u, email, _ = signup(app_started)
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == email))
    post(a, f"/admin/users/{uid}/action", {"action": "block"})
    assert u.get("/app/new", follow_redirects=False).status_code == 303
    u2 = new_client(app_started)
    post(u2, "/login", {"email": email, "password": GOOD_PW})
    assert u2.get("/app/new", follow_redirects=False).headers["location"] == "/paused"
    post(a, f"/admin/users/{uid}/action", {"action": "unblock"})
    assert u2.get("/app/new").status_code == 200
    r = post(a, f"/admin/users/{uid}/action", {"action": "reset_password"})
    temp = re.search(r'id="tmp">([^<]+)<', r.text).group(1)
    assert post(new_client(app_started), "/login", {"email": email, "password": temp}).status_code == 303
    post(a, f"/admin/users/{uid}/action", {"action": "set_limit", "daily_limit": "1"})
    with SessionLocal() as db:
        assert db.get(User, uid).daily_limit == 1
    assert post(a, f"/admin/users/{uid}/action", {"action": "nonsense"}).status_code == 400


def test_backup_and_messages(app_started):
    from app.services import maintenance

    a = admin_client(app_started)
    assert post(a, "/admin/settings/backup").status_code == 303
    assert maintenance.list_backups()
    post(new_client(app_started), "/contact", {"name": "Meena", "email": "meena@example.com",
                                               "message": "Is Hosur supported?", "topic": "question"})
    page = a.get("/admin").text
    assert "Is Hosur supported?" in page
    mid = re.search(r"/admin/messages/(\d+)/read", page).group(1)
    assert post(a, f"/admin/messages/{mid}/read").status_code == 303


def test_changing_admin_email_moves_the_login(monkeypatch):
    from sqlalchemy import select

    from app import main
    from app.config import config
    from app.db import User, db_session

    monkeypatch.setattr(config, "ADMIN_EMAIL", "boss@kalam.test")
    main.seed_admin()
    with db_session() as db:
        admins = db.scalars(select(User).where(User.role == "admin", User.name == "Kalam Admin")).all()
        assert [a.email for a in admins] == ["boss@kalam.test"]
    monkeypatch.setattr(config, "ADMIN_EMAIL", "admin@kalam.test")
    main.seed_admin()
