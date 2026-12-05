"""SQLite storage. Every query uses parameters (no string-built SQL)."""
import json
import sqlite3
import threading
import time
from contextlib import contextmanager

from . import config

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  business TEXT DEFAULT '',
  city TEXT DEFAULT '',
  pw_hash TEXT,
  google_sub TEXT,
  role TEXT NOT NULL DEFAULT 'user',
  blocked INTEGER NOT NULL DEFAULT 0,
  must_change_pw INTEGER NOT NULL DEFAULT 0,
  consent_at REAL,
  created_at REAL NOT NULL,
  last_login REAL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  csrf TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  orig_name TEXT NOT NULL,
  stored_name TEXT NOT NULL,
  size INTEGER NOT NULL,
  n_rows INTEGER NOT NULL,
  n_cols INTEGER NOT NULL,
  columns_json TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  file_id INTEGER,
  file_name TEXT,
  question TEXT NOT NULL,
  lang TEXT NOT NULL DEFAULT 'en',
  status TEXT NOT NULL DEFAULT 'queued',
  steps_json TEXT NOT NULL DEFAULT '[]',
  answer_json TEXT,
  code TEXT,
  retries INTEGER NOT NULL DEFAULT 0,
  tokens_in INTEGER NOT NULL DEFAULT 0,
  tokens_out INTEGER NOT NULL DEFAULT 0,
  cost_inr REAL NOT NULL DEFAULT 0,
  error TEXT,
  created_at REAL NOT NULL,
  finished_at REAL
);
CREATE TABLE IF NOT EXISTS security_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  kind TEXT NOT NULL,
  user_id INTEGER,
  email TEXT,
  ip TEXT,
  detail TEXT
);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  admin_id INTEGER,
  action TEXT NOT NULL,
  detail TEXT
);
CREATE TABLE IF NOT EXISTS help_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  user_id INTEGER,
  name TEXT,
  contact TEXT,
  message TEXT NOT NULL,
  reply TEXT,
  status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sales_leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  user_id INTEGER,
  name TEXT NOT NULL,
  phone TEXT,
  email TEXT,
  business TEXT,
  city TEXT,
  message TEXT,
  status TEXT NOT NULL DEFAULT 'new',
  sample INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS money_imports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  ts REAL NOT NULL,
  source TEXT,
  file_kind TEXT,
  added INTEGER NOT NULL DEFAULT 0,
  dupes INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL,
  error TEXT,
  tokens INTEGER NOT NULL DEFAULT 0,
  cost_inr REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS transactions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  import_id INTEGER,
  date TEXT NOT NULL,
  time TEXT DEFAULT '',
  counterparty TEXT NOT NULL,
  description TEXT DEFAULT '',
  amount REAL NOT NULL,
  direction TEXT NOT NULL,
  app TEXT DEFAULT '',
  upi_ref TEXT DEFAULT '',
  category TEXT NOT NULL,
  cat_source TEXT DEFAULT 'rule',
  tag TEXT NOT NULL DEFAULT 'personal',
  note TEXT DEFAULT '',
  created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS category_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  pattern TEXT NOT NULL,
  category TEXT NOT NULL,
  tag TEXT
);
CREATE TABLE IF NOT EXISTS budgets (
  user_id INTEGER NOT NULL,
  category TEXT NOT NULL,
  monthly_limit REAL NOT NULL,
  PRIMARY KEY(user_id, category)
);
CREATE INDEX IF NOT EXISTS idx_tx_user ON transactions(user_id, date);
CREATE INDEX IF NOT EXISTS idx_runs_user ON runs(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_files_user ON files(user_id);
CREATE INDEX IF NOT EXISTS idx_sec_ts ON security_log(ts);
"""


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


_conn: sqlite3.Connection | None = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = connect()
    return _conn


def reset_connection() -> None:
    global _conn
    if _conn is not None:
        _conn.close()
    _conn = None


@contextmanager
def tx():
    with _lock:
        c = conn()
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise


def q(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    with _lock:
        return conn().execute(sql, args).fetchall()


def one(sql: str, args: tuple = ()):
    rows = q(sql, args)
    return rows[0] if rows else None


def run(sql: str, args: tuple = ()) -> int:
    with tx() as c:
        cur = c.execute(sql, args)
        return cur.lastrowid


MIGRATIONS = [
    ("users", "money_ai", "INTEGER NOT NULL DEFAULT 1"),
    ("files", "kind", "TEXT NOT NULL DEFAULT 'upload'"),
    ("runs", "kind", "TEXT NOT NULL DEFAULT 'question'"),
    ("help_requests", "sample", "INTEGER NOT NULL DEFAULT 0"),
]


def init() -> None:
    with tx() as c:
        c.executescript(SCHEMA)
        for table, col, decl in MIGRATIONS:
            have = [r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]
            if col not in have:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        for k, v in config.DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))


def setting(key: str) -> int:
    row = one("SELECT value FROM settings WHERE key=?", (key,))
    return int(row["value"] if row else config.DEFAULT_SETTINGS[key])


def all_settings() -> dict:
    return {r["key"]: r["value"] for r in q("SELECT key,value FROM settings")}


def log_security(kind: str, detail: str = "", user_id=None, email=None, ip=None) -> None:
    run(
        "INSERT INTO security_log(ts,kind,user_id,email,ip,detail) VALUES(?,?,?,?,?,?)",
        (time.time(), kind, user_id, email, ip, detail[:500]),
    )


def audit(admin_id: int, action: str, detail: str = "") -> None:
    run("INSERT INTO audit(ts,admin_id,action,detail) VALUES(?,?,?,?)", (time.time(), admin_id, action, detail[:500]))


def row_dict(r) -> dict:
    return dict(r) if r else {}


def dumps(o) -> str:
    return json.dumps(o, ensure_ascii=False, default=str)
