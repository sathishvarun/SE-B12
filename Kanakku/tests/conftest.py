import os
import shutil
import tempfile
import time

import pytest

TMP = tempfile.mkdtemp(prefix="kk_test_")
os.environ.update({"DATA_DIR": TMP, "KANAKKU_LLM": "fake", "APP_ENV": "test", "ADMIN_EMAIL": "admin@kanakku.local",
                   "ADMIN_PASSWORD": "Test-Admin-Pass-2026", "OPENAI_API_KEY": "", "SECRET_KEY": "x" * 40,
                   "GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""})

from fastapi.testclient import TestClient  # noqa: E402

from app import db, main, security  # noqa: E402

ADMIN = ("admin@kanakku.local", "Test-Admin-Pass-2026")


@pytest.fixture(scope="session")
def app_started():
    with TestClient(main.app) as c:
        yield c
    shutil.rmtree(TMP, ignore_errors=True)


@pytest.fixture(autouse=True)
def _fresh_limits():
    security.reset_rate_limits()
    yield


class Browser:
    """A signed-in browser with its own cookies and CSRF token."""

    def __init__(self):
        self.c = TestClient(main.app)
        self.c.get("/signin")
        self.csrf = self.c.cookies.get("kk_csrf")

    def post(self, url, json=None, **kw):
        return self.c.post(url, json=json if json is not None else {}, headers={"X-CSRF-Token": self.csrf}, **kw)

    def delete(self, url):
        return self.c.delete(url, headers={"X-CSRF-Token": self.csrf})

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def refresh_csrf(self):
        r = self.c.get("/api/me")
        if r.status_code == 200:
            self.csrf = r.json()["csrf"]
        return r


_n = [0]


def new_user(app_started, name="Ravi Kumar", pw="Thenkasi-77-sun"):
    _n[0] += 1
    b = Browser()
    email = f"user{_n[0]}_{int(time.time()*1000)}@shopmail.in"
    r = b.post("/api/auth/signup", {"name": name, "email": email, "password": pw, "consent": True, "business": "Lakshmi Traders"})
    assert r.status_code == 200, r.text
    b.refresh_csrf()
    b.email = email
    return b


def admin_browser(app_started):
    b = Browser()
    r = b.post("/api/auth/login", {"email": ADMIN[0], "password": ADMIN[1]})
    assert r.status_code == 200, r.text
    b.refresh_csrf()
    return b


def upload_sample(b, name="sri_murugan_stores_sales.csv"):
    raw = open(os.path.join(os.path.dirname(__file__), "..", "samples", name), "rb").read()
    r = b.c.post("/api/files", files={"file": (name, raw, "text/csv")}, headers={"X-CSRF-Token": b.csrf})
    assert r.status_code == 200, r.text
    return r.json()


def wait_run(b, rid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = b.get(f"/api/runs/{rid}").json()
        if r["status"] in ("done", "failed"):
            return r
        time.sleep(0.3)
    raise AssertionError("run did not finish")
