"""SQLite storage for one civic-body deployment (5 zones, 100 wards).
Officers only ever see petitions of the wards assigned to them; the admin sees everything."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS zones (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, name_ta TEXT NOT NULL, office TEXT);
CREATE TABLE IF NOT EXISTS wards (
  id INTEGER PRIMARY KEY, number INTEGER NOT NULL UNIQUE, zone_id INTEGER NOT NULL REFERENCES zones(id),
  area TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT,
  role TEXT NOT NULL CHECK(role IN ('admin','officer')),
  level INTEGER NOT NULL DEFAULT 1,            -- 1 ward officer, 2 zone officer (first appellate), 3 commissioner
  designation TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', zone_id INTEGER,
  active INTEGER NOT NULL DEFAULT 1, token_version INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT, created_at TEXT NOT NULL, last_login TEXT, is_demo INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS user_wards (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  ward_id INTEGER NOT NULL REFERENCES wards(id) ON DELETE CASCADE, PRIMARY KEY(user_id, ward_id));
CREATE TABLE IF NOT EXISTS field_staff (
  id INTEGER PRIMARY KEY, ward_id INTEGER NOT NULL REFERENCES wards(id), name TEXT NOT NULL,
  phone TEXT NOT NULL DEFAULT '', department TEXT NOT NULL, created_by INTEGER, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS batches (
  id INTEGER PRIMARY KEY, user_id INTEGER, filename TEXT NOT NULL, rows INTEGER NOT NULL DEFAULT 0,
  processed INTEGER NOT NULL DEFAULT 0, needs_review INTEGER NOT NULL DEFAULT 0, dropped INTEGER NOT NULL DEFAULT 0,
  outside INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'processing', mode TEXT NOT NULL,
  tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0, brief_json TEXT, error TEXT,
  created_at TEXT NOT NULL, finished_at TEXT);
CREATE TABLE IF NOT EXISTS petitions (
  id INTEGER PRIMARY KEY, batch_id INTEGER REFERENCES batches(id) ON DELETE CASCADE,
  ext_id TEXT NOT NULL UNIQUE, source TEXT NOT NULL DEFAULT 'bulk',   -- bulk | counter | citizen
  date TEXT NOT NULL, channel TEXT NOT NULL, ward_id INTEGER REFERENCES wards(id), ward_raw TEXT NOT NULL,
  petitioner TEXT, contact TEXT, text_redacted TEXT NOT NULL, masked_items INTEGER NOT NULL DEFAULT 0,
  department TEXT, urgency TEXT, tone TEXT, language TEXT, location_hint TEXT, summary TEXT,
  reply_en TEXT, reply_local TEXT, sla_due TEXT, level INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'new',   -- new | assigned | in_progress | resolved | needs_review
  assigned_to TEXT, officer_id INTEGER, resolution_note TEXT, resolved_at TEXT,
  rating INTEGER, feedback TEXT, override_note TEXT, attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, updated_at TEXT);
CREATE INDEX IF NOT EXISTS ix_pet_ward ON petitions(ward_id, status);
CREATE INDEX IF NOT EXISTS ix_pet_batch ON petitions(batch_id);
CREATE TABLE IF NOT EXISTS petition_events (
  id INTEGER PRIMARY KEY, petition_id INTEGER NOT NULL REFERENCES petitions(id) ON DELETE CASCADE,
  actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_runs (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, batch_id INTEGER, items INTEGER NOT NULL DEFAULT 0,
  mode TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'running', steps_json TEXT, ward_ids TEXT,
  started_at TEXT NOT NULL, finished_at TEXT, ms INTEGER);
CREATE TABLE IF NOT EXISTS agent_stats (
  run_id INTEGER NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE, agent TEXT NOT NULL,
  calls INTEGER NOT NULL DEFAULT 0, ok INTEGER NOT NULL DEFAULT 0, flagged INTEGER NOT NULL DEFAULT 0,
  ms INTEGER NOT NULL DEFAULT 0, tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(run_id, agent));
CREATE TABLE IF NOT EXISTS briefs (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, scope TEXT NOT NULL, json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY, user_id INTEGER, action TEXT NOT NULL, detail TEXT, ip TEXT, created_at TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    return con


@contextmanager
def tx():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


MIGRATIONS = {"petitions": [("town", "TEXT"), ("lat", "REAL"), ("lng", "REAL"), ("audio_path", "TEXT"),
                             ("voice_lang", "TEXT"), ("duplicate_of", "INTEGER"),
                             ("me_too", "INTEGER DEFAULT 0"), ("photo_before", "TEXT"), ("photo_after", "TEXT")]}


def init() -> None:
    with tx() as con:
        con.executescript(SCHEMA)
        for table, cols in MIGRATIONS.items():  # add new columns to older databases
            have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
            for name, typ in cols:
                if name not in have:
                    con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")


def log(con, action: str, detail: str = "", user_id=None, ip: str = "") -> None:
    con.execute("INSERT INTO activity(user_id,action,detail,ip,created_at) VALUES(?,?,?,?,?)",
                (user_id, action, (detail or "")[:500], ip[:45], now()))


def event(con, petition_id: int, actor: str, action: str, detail: str = "") -> None:
    con.execute("INSERT INTO petition_events(petition_id,actor,action,detail,created_at) VALUES(?,?,?,?,?)",
                (petition_id, actor[:80], action, (detail or "")[:400], now()))
