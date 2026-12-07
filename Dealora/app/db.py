"""SQLite storage. Every business row carries company_id so many companies can share one install."""
import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, name TEXT, email TEXT UNIQUE NOT NULL,
  role TEXT DEFAULT 'user', password_hash TEXT, google_sub TEXT, status TEXT DEFAULT 'invited',
  invite_token TEXT, created_at TEXT, last_login TEXT);
CREATE TABLE IF NOT EXISTS google_tokens(
  user_id INTEGER PRIMARY KEY, email TEXT, refresh_token TEXT, access_token TEXT, expires_at REAL, scopes TEXT);
CREATE TABLE IF NOT EXISTS settings(company_id INTEGER, key TEXT, value TEXT, PRIMARY KEY(company_id,key));
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, name TEXT NOT NULL, industry TEXT, website TEXT,
  phone TEXT, city TEXT, annual_revenue REAL, owner_id INTEGER, demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS contacts(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, account_id INTEGER, first_name TEXT, last_name TEXT NOT NULL,
  email TEXT, phone TEXT, title TEXT, telegram_chat_id TEXT, owner_id INTEGER, demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, first_name TEXT, last_name TEXT NOT NULL, company TEXT,
  title TEXT, email TEXT, phone TEXT, source TEXT, status TEXT DEFAULT 'New', rating TEXT DEFAULT 'Warm',
  score INTEGER DEFAULT 0, notes TEXT, telegram_chat_id TEXT, owner_id INTEGER,
  converted_account_id INTEGER, converted_contact_id INTEGER, converted_opportunity_id INTEGER,
  last_contacted_at TEXT, followups_sent INTEGER DEFAULT 0, replied INTEGER DEFAULT 0,
  demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS opportunities(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, name TEXT NOT NULL, account_id INTEGER, contact_id INTEGER,
  amount REAL DEFAULT 0, stage TEXT DEFAULT 'Prospecting', probability INTEGER DEFAULT 10, close_date TEXT,
  loss_reason TEXT, next_step TEXT, owner_id INTEGER, demo INTEGER DEFAULT 0, created_at TEXT, closed_at TEXT);
CREATE TABLE IF NOT EXISTS activities(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, type TEXT, subject TEXT, body TEXT, status TEXT,
  due_at TEXT, related_type TEXT, related_id INTEGER, sentiment TEXT, meet_link TEXT, detail TEXT,
  by_ai INTEGER DEFAULT 0, created_by INTEGER, demo INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS expenses(
  id INTEGER PRIMARY KEY, company_id INTEGER NOT NULL, date TEXT, category TEXT, amount REAL, note TEXT,
  demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY, company_id INTEGER, user_id INTEGER, action TEXT, detail TEXT, created_at TEXT);
"""

DEFAULT_SETTINGS = {"auto_welcome": "1", "auto_followup": "1", "followup_days": "3", "max_followups": "3"}


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect():
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def q(sql, args=(), one=False):
    con = connect()
    try:
        cur = con.execute(sql, args)
        rows = [dict(r) for r in cur.fetchall()]
        con.commit()
        return (rows[0] if rows else None) if one else rows
    finally:
        con.close()


def run(sql, args=()):
    con = connect()
    try:
        cur = con.execute(sql, args)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def insert(table, data):
    keys = list(data)
    return run(f"INSERT INTO {table}({','.join(keys)}) VALUES({','.join('?' * len(keys))})", [data[k] for k in keys])


def update(table, row_id, company_id, data):
    if not data:
        return
    sets = ",".join(f"{k}=?" for k in data)
    run(f"UPDATE {table} SET {sets} WHERE id=? AND company_id=?", [*data.values(), row_id, company_id])


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 240_000).hex()
    return f"{salt}${h}"


def check_pw(pw, stored):
    if not stored or "$" not in stored:
        return False
    salt, _ = stored.split("$", 1)
    return secrets.compare_digest(hash_pw(pw, salt), stored)


def get_setting(company_id, key):
    r = q("SELECT value FROM settings WHERE company_id=? AND key=?", (company_id, key), one=True)
    return r["value"] if r else DEFAULT_SETTINGS.get(key, "")


def set_setting(company_id, key, value):
    run("INSERT INTO settings(company_id,key,value) VALUES(?,?,?) "
        "ON CONFLICT(company_id,key) DO UPDATE SET value=excluded.value", (company_id, key, str(value)))


def audit(company_id, user_id, action, detail=""):
    insert("audit", {"company_id": company_id, "user_id": user_id, "action": action,
                     "detail": detail, "created_at": now()})


def init():
    con = connect()
    con.executescript(SCHEMA)
    con.commit()
    con.close()
    if not q("SELECT id FROM companies LIMIT 1"):
        insert("companies", {"name": os.environ.get("COMPANY_NAME", "My Company"), "created_at": now()})
    email = config.get("ADMIN_EMAIL").lower()
    pw = config.get("ADMIN_PASSWORD")
    if email:
        existing = q("SELECT id FROM users WHERE email=?", (email,), one=True)
        if not existing:
            insert("users", {"company_id": 1, "name": config.get("ADMIN_NAME", "Admin"), "email": email,
                             "role": "admin", "password_hash": hash_pw(pw) if pw else None,
                             "status": "active", "created_at": now()})
        elif pw:
            run("UPDATE users SET password_hash=?, role='admin', status='active' WHERE id=?",
                (hash_pw(pw), existing["id"]))
