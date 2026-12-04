"""Background job: daily database backup (7 kept)."""
from __future__ import annotations

import sqlite3
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from ..config import config
from ..db import db_session, get_setting, set_setting

KEEP_BACKUPS = 7


def _sqlite_path() -> Path | None:
    url = config.DATABASE_URL
    if not url.startswith("sqlite:///"):
        return None
    return Path(url.replace("sqlite:///", "", 1))


def backup_now() -> Path | None:
    src = _sqlite_path()
    if src is None or not src.exists():
        return None
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dest = config.BACKUP_DIR / f"kalam-{datetime.now():%Y%m%d-%H%M%S}.db"
    with sqlite3.connect(src) as s, sqlite3.connect(dest) as d:
        s.backup(d)
    backups = sorted(config.BACKUP_DIR.glob("kalam-*.db"))
    for old in backups[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)
    with db_session() as db:
        set_setting(db, "last_backup", datetime.now().isoformat(timespec="seconds"))
    return dest


def list_backups() -> list[Path]:
    if not config.BACKUP_DIR.exists():
        return []
    return sorted(config.BACKUP_DIR.glob("kalam-*.db"), reverse=True)


def restore(path: str) -> None:
    dest = _sqlite_path()
    src = Path(path)
    if dest is None or not src.exists():
        raise SystemExit("Backup file not found, or the database is not SQLite.")
    with sqlite3.connect(src) as s, sqlite3.connect(dest) as d:
        s.backup(d)


def backup_due() -> bool:
    with db_session() as db:
        last = get_setting(db, "last_backup")
    if not last:
        return True
    return datetime.now() - datetime.fromisoformat(last) > timedelta(hours=24)


# ---------------------------------------------------------------- loop

_started = False


def start_scheduler() -> None:
    global _started
    if _started:
        return
    _started = True

    def loop() -> None:
        while True:
            try:
                if backup_due():
                    backup_now()
            except Exception:  # keep the loop alive no matter what
                pass
            time.sleep(1800)

    threading.Thread(target=loop, daemon=True, name="kalam-scheduler").start()
