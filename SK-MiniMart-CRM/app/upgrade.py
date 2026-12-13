"""Keeps an existing SQLite database working after an app update.

- Demo database (SEED_DEMO=true) from an older version: moved to data/backup-<time>/ and a fresh one is built,
  so you always see the latest demo (new people, departments, payroll…). Nothing is deleted.
- Real database (SEED_DEMO=false): missing columns are added in place; new tables are created by the app.
"""
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import Boolean, DateTime, Float, Integer

from .config import DATA_DIR, settings


def _sqlite_path() -> Path | None:
    url = settings.DATABASE_URL
    if not url.startswith("sqlite:///"):
        return None
    return Path(url.replace("sqlite:///", "", 1))


def _missing_columns(con, metadata) -> list[tuple[str, object]]:
    missing = []
    existing_tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        have = {r[1] for r in con.execute(f'PRAGMA table_info("{table.name}")')}
        missing += [(table.name, col) for col in table.columns if col.name not in have]
    return missing


def _sql_default(col) -> str:
    d = col.default.arg if col.default is not None and not callable(col.default.arg) else None
    if isinstance(col.type, Boolean):
        return " DEFAULT " + ("1" if d else "0")
    if isinstance(col.type, (Integer, Float)):
        return f" DEFAULT {d or 0}"
    if isinstance(col.type, DateTime):
        return ""
    return " DEFAULT ''" if not col.nullable else ""


def _old_demo(con) -> bool:
    """True when the demo company was built by an older version of the demo (different people or data)."""
    import json
    from .seed import DEMO_VERSION
    try:
        row = con.execute("SELECT settings FROM tenants ORDER BY id LIMIT 1").fetchone()
    except sqlite3.Error:
        return False
    if not row:
        return False
    try:
        data = json.loads(row[0] or "{}")
    except ValueError:
        return False
    # Only a demo built by an older version is rebuilt; a company that cleared its sample data has no demo_version.
    return "demo_version" in data and data.get("demo_version") != DEMO_VERSION


def upgrade_sqlite(metadata) -> str | None:
    path = _sqlite_path()
    if not path or not path.exists():
        return None
    con = sqlite3.connect(path)
    try:
        missing = _missing_columns(con, metadata)
        if not missing and not (settings.SEED_DEMO and _old_demo(con)):
            return None
        if settings.SEED_DEMO:
            con.close()
            backup = DATA_DIR / f"backup-{datetime.now():%Y%m%d-%H%M%S}"
            backup.mkdir()
            for suffix in ("", "-wal", "-shm"):
                f = Path(str(path) + suffix)
                if f.exists():
                    shutil.move(str(f), backup / f.name)
            return f"Older demo database moved to {backup}; a fresh demo is being built."
        for table, col in missing:
            con.execute(f'ALTER TABLE "{table}" ADD COLUMN "{col.name}" {col.type.compile()}{_sql_default(col)}')
        con.commit()
        return f"Database updated: added {len(missing)} new column(s)."
    finally:
        try:
            con.close()
        except sqlite3.ProgrammingError:
            pass
