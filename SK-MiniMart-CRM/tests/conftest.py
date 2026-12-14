import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp()
os.environ.update(TESTING="1", DATABASE_URL=os.getenv("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db"), OWNER_PASSWORD="OwnerPass2026", SEED_DEMO="true",
                  OWNER_EMAIL="owner@skminimart.com", AI_ENABLED="false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402

PW = "TestPass2026x"


@pytest.fixture(scope="session")
def started():
    with TestClient(app) as c:
        with SessionLocal() as db:
            for u in db.scalars(select(User)):
                if u.email != "owner@skminimart.com":
                    u.password_hash = hash_password(PW)
            db.commit()
        yield c


def token(client) -> str:
    r = client.get("/login")
    m = re.search(r'name="csrf" content="([^"]+)"', r.text)
    return m.group(1)


def page_token(client, path="/") -> str:
    r = client.get(path)
    return re.search(r'name="csrf" content="([^"]+)"', r.text).group(1)


def login(email: str, password: str = PW):
    c = TestClient(app, follow_redirects=False)
    t = token(c)
    r = c.post("/login", data={"csrf": t, "email": email, "password": password, "next": "/"})
    assert r.status_code == 303, f"login failed for {email}: {r.status_code}"
    return c


@pytest.fixture
def owner(started):
    return login("owner@skminimart.com", "OwnerPass2026")


@pytest.fixture
def rep(started):
    return login("kavin.r@skminimart.com")


@pytest.fixture
def manager(started):
    return login("arun.k@skminimart.com")


@pytest.fixture
def accounts_head(started):
    return login("revathi.accounts@skminimart.com")


@pytest.fixture
def other_company(started):
    return login("ganesh.sales@kovaidist.example")  # Kovai's sales head


@pytest.fixture
def coo(started):
    """A hands-on department head for customer work. (The real COO only sees dashboards now, like the CEO.)"""
    return login("sakthivel.sales@skminimart.com")


@pytest.fixture
def marketing_head(started):
    return login("krishnaveni.marketing@skminimart.com")


@pytest.fixture
def real_coo(started):
    return login("prakash.coo@skminimart.com")


@pytest.fixture
def sales_head(started):
    return login("sakthivel.sales@skminimart.com")


@pytest.fixture
def hr_head(started):
    return login("hema.hr@skminimart.com")


@pytest.fixture
def it_admin(started):
    return login("vignesh.it@skminimart.com")


def real_tid() -> int:
    """The sample company's id (tests look records up by name; the demo company has copies of the same names)."""
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        return db.scalars(select(User).where(User.email == "owner@skminimart.com")).first().tenant_id
