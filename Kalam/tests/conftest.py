"""Test setup: a throw-away database, simulation mode and fake AI, so tests never
call Claude or SerpApi and never touch your real data."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_TMP = tempfile.mkdtemp(prefix="kalam-test-")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_TMP}/test.db",
    "SECRET_KEY": "test-secret-key-that-is-long-enough-1234567890",
    "ADMIN_EMAIL": "admin@kalam.test",
    "ADMIN_PASSWORD": "Arena-Saffron-Test-77",
    "DEMO_USER_EMAIL": "demo@kalam.test",
    "DEMO_USER_PASSWORD": "Demo-Kovai-Arena-31",
    "KALAM_SCHEDULER": "false",
    "KALAM_SIMULATE": "true",
    "ANTHROPIC_API_KEY": "",
    "SERPAPI_API_KEY": "",
    "COOKIE_SECURE": "false",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import config  # noqa: E402

config.BACKUP_DIR = Path(_TMP) / "backups"

from app.main import app  # noqa: E402
from app.security import limiter  # noqa: E402

ADMIN = ("admin@kalam.test", "Arena-Saffron-Test-77")
GOOD_PW = "Kovai-Millet-Lunch-42"


@pytest.fixture(autouse=True)
def _reset_limits():
    limiter.reset()
    yield


@pytest.fixture(scope="session")
def app_started():
    with TestClient(app) as c:
        yield c


def new_client(app_started) -> TestClient:
    c = TestClient(app)
    c.get("/login")  # receive the CSRF cookie
    return c


def csrf(c: TestClient) -> str:
    return c.cookies.get("kalam_csrf")


def post(c: TestClient, url: str, data: dict | None = None, **kw):
    data = dict(data or {})
    data.setdefault("csrf", csrf(c))
    return c.post(url, data=data, follow_redirects=kw.pop("follow_redirects", False), **kw)


_counter = [0]


def signup(app_started, name="Priya Raman", email=None, password=GOOD_PW):
    _counter[0] += 1
    email = email or f"user{_counter[0]}@example.com"
    c = new_client(app_started)
    r = post(c, "/signup", {"name": name, "email": email, "password": password, "agree": "1"})
    assert r.status_code == 200, r.text[:500]
    code = re.search(r'id="recCode">([A-Z0-9-]+)<', r.text).group(1)
    return c, email, code


def admin_client(app_started) -> TestClient:
    c = new_client(app_started)
    r = post(c, "/login", {"email": ADMIN[0], "password": ADMIN[1]})
    assert r.status_code == 303 and r.headers["location"] == "/admin", r.text[:300]
    return c


@pytest.fixture
def fast_runs(monkeypatch):
    """Run research synchronously, instantly, with the simulation script."""
    from app.crew import runner

    monkeypatch.setattr(runner, "submit", lambda run_id: runner.execute(run_id))
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    yield
