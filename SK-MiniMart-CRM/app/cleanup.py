"""Remove the sample (demo) data so a company can start using the CRM for real.

Kept: the company itself, its 10 departments (without heads) and the CEO's login (same email and password).
Removed: every sample person, customer, lead, deal, quote, invoice, payment, payslip, leave, ticket, contract,
product, purchase, agent log line, the second demo company — everything else.
A copy of the SQLite database is saved in data/backup-<time>/ first. After this the demo is never added again.
"""
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from .config import DATA_DIR, settings
from .models import Base, Department, Tenant, User

KEEP = {"feedback", "tenants", "departments", "users"}
LIVE_MARKER = DATA_DIR / "live-mode"
CLEAR_MARKER = DATA_DIR / "clear-sample-data"
LOAD_MARKER = DATA_DIR / "load-sample-data"


def is_demo(db: Session) -> bool:
    return any("demo_version" in (t.settings or {}) for t in db.scalars(select(Tenant)))


def backup_sqlite() -> Path | None:
    url = settings.DATABASE_URL
    if settings.TESTING:
        return None
    if not url.startswith("sqlite:///"):
        return None
    path = Path(url.replace("sqlite:///", "", 1))
    if not path.exists():
        return None
    dest = DATA_DIR / f"backup-{datetime.now():%Y%m%d-%H%M%S}-before-clearing"
    dest.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        f = Path(str(path) + suffix)
        if f.exists():
            shutil.copy2(f, dest / f.name)
    return dest


def clear_sample_data(db: Session) -> dict:
    """Returns what was kept. Caller commits."""
    owner = db.scalars(select(User).where(User.is_platform_owner.is_(True)).order_by(User.id)).first() \
        or db.scalars(select(User).where(User.role == "owner").order_by(User.id)).first()
    if not owner:
        raise RuntimeError("No CEO login found, nothing cleared.")
    keep_tenant = owner.tenant_id
    for table in reversed(Base.metadata.sorted_tables):
        if table.name not in KEEP:
            db.execute(delete(table))
    db.execute(update(Department).values(head_user_id=None))
    db.execute(update(User).values(manager_id=None))
    db.execute(delete(User).where(User.id != owner.id))
    db.execute(delete(Department).where(Department.tenant_id != keep_tenant))
    db.execute(delete(Tenant).where(Tenant.id != keep_tenant))
    t = db.get(Tenant, keep_tenant)
    cfg = dict(t.settings or {})
    cfg.pop("demo_version", None)
    cfg["live"] = True
    t.settings = cfg
    t.agents_paused = False
    owner.manager_id = None
    if settings.TESTING:
        return {"company": t.name, "ceo": owner.email}
    try:
        LIVE_MARKER.write_text("Sample data was cleared. The demo will not be added again.\n")
    except OSError:
        pass
    return {"company": t.name, "ceo": owner.email}


_KEEP_LOGIN: dict | None = None


def clear_on_start_if_asked() -> str | None:
    """Runs before the database is opened. If data/clear-sample-data exists and the database is SQLite:
    keep the CEO's email and password, move the whole old database to a backup folder, and let the app build
    a clean company. (No column-by-column upgrade of old demo data is needed, because none of it is kept.)"""
    global _KEEP_LOGIN
    moved_to = None
    loading = LOAD_MARKER.exists()
    if settings.TESTING or not (CLEAR_MARKER.exists() or loading):
        return None
    url = settings.DATABASE_URL
    path = Path(url.replace("sqlite:///", "", 1)) if url.startswith("sqlite:///") else None
    if path is None:
        return None  # PostgreSQL: use the "Remove sample data" button in the platform console instead
    if path.exists():
        import json
        import sqlite3
        con = sqlite3.connect(path)
        try:
            row = con.execute("SELECT name, email, password_hash FROM users WHERE is_platform_owner = 1 ORDER BY id LIMIT 1").fetchone()
            cfg = con.execute("SELECT settings FROM tenants ORDER BY id LIMIT 1").fetchone()
        except sqlite3.Error:
            row, cfg = None, None
        finally:
            con.close()
        if cfg and not loading and "live" in json.loads(cfg[0] or "{}"):
            CLEAR_MARKER.unlink(missing_ok=True)
            LIVE_MARKER.write_text("Sample data was cleared. The demo will not be added again.\n")
            return None
        if row:
            _KEEP_LOGIN = {"name": row[0], "email": row[1], "password_hash": row[2]}
        dest = DATA_DIR / f"backup-{datetime.now():%Y%m%d-%H%M%S}-{'before-sample-data' if loading else 'sample-data'}"
        dest.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal", "-shm"):
            f = Path(str(path) + suffix)
            if f.exists():
                shutil.move(str(f), dest / f.name)
        moved_to = dest
        for old in ("demo-logins.txt",):
            if (DATA_DIR / old).exists():
                shutil.move(str(DATA_DIR / old), dest / old)
    CLEAR_MARKER.unlink(missing_ok=True)
    if loading:
        LIVE_MARKER.unlink(missing_ok=True)
        LOAD_MARKER.unlink(missing_ok=True)
        return ("Loading the sample company: sample people, customers and records in every area. Your CEO login stays the same."
                + (f" Your previous data is kept in {moved_to}." if moved_to else ""))
    LIVE_MARKER.write_text("Sample data was cleared. The demo will not be added again.\n")
    return ("Sample data cleared: starting with a clean company (your departments and CEO login only)."
            + (f" The old data is kept in {moved_to}." if moved_to else ""))


def restore_ceo_login() -> None:
    """After a clean start, give the CEO back the same email and password they used before."""
    global _KEEP_LOGIN
    if not _KEEP_LOGIN:
        return
    from .db import session_scope
    with session_scope() as db:
        owner = db.scalars(select(User).where(User.is_platform_owner.is_(True)).order_by(User.id)).first()
        if owner:
            owner.password_hash = _KEEP_LOGIN["password_hash"]
            owner.email = _KEEP_LOGIN["email"]
            owner.name = _KEEP_LOGIN["name"] or owner.name
    (DATA_DIR / "owner-login.txt").unlink(missing_ok=True)
    _KEEP_LOGIN = None
