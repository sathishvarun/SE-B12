"""AllyHive forms backend.

Receives the website's forms (Ask AllyHive enquiry, Contact, Feedback), checks them, saves them,
and tells the owner straight away by email and WhatsApp. Also sends the visitor a branded thank-you email.

    uvicorn api.main:app --port 8000          # settings come from environment variables (.env)

Routes
    POST /api/leads          a form submission (JSON)
    GET  /api/health         for the deploy check
    /admin/...               private leads page (see admin.py)
"""
from __future__ import annotations

import hashlib
import hmac
import html
import asyncio
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, field_validator, model_validator

from . import checks, notify

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path) -> None:
    """Read KEY=value lines from .env (on the server Docker passes them in instead). Real environment wins."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        os.environ.setdefault(k.strip(), v)


load_env(Path(os.environ.get("ENV_FILE", ROOT / ".env")))
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
DB = DATA_DIR / "leads.db"
IST = timezone(timedelta(hours=5, minutes=30))
from .lists import COUNTRIES, IN_DISTRICTS, OTHER, SERVICES, STATES, country_name  # noqa: E402,F401
KINDS = {"demo": "Demo request", "contact": "Contact message", "feedback": "Feedback", "guide": "Free guide download"}


# ---------------------------------------------------------------- storage
def db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with closing(db()) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, kind TEXT NOT NULL,
            first_name TEXT, last_name TEXT, email TEXT, phone TEXT, district TEXT, state TEXT,
            interest TEXT, message TEXT, rating INTEGER, page TEXT, ip_hash TEXT, status TEXT DEFAULT 'new',
            email_sent INTEGER DEFAULT 0, whatsapp_sent INTEGER DEFAULT 0, confirmation_sent INTEGER DEFAULT 0, notes TEXT,
            email_verified INTEGER DEFAULT 0, country TEXT, area TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS events (day TEXT NOT NULL, name TEXT NOT NULL, path TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, name, path))""")
        cols = {r[1] for r in con.execute("PRAGMA table_info(leads)")}
        for col, kind in (("email_verified", "INTEGER DEFAULT 0"), ("country", "TEXT"), ("area", "TEXT"), ("source", "TEXT"),
                          ("form_id", "TEXT"), ("utm_source", "TEXT"), ("utm_medium", "TEXT"), ("utm_campaign", "TEXT"), ("utm_term", "TEXT"), ("utm_content", "TEXT")):
            if col not in cols:                           # older database: add the new columns
                con.execute(f"ALTER TABLE leads ADD COLUMN {col} {kind}")


def ip_hash(ip: str) -> str:
    salt = os.environ.get("IP_SALT", "allyhive")       # one-way: we can spot repeat spam without storing the address
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()[:16]


# ---------------------------------------------------------------- what a form may send
# control characters, plus invisible direction/zero-width characters used to disguise text ("Trojan Source" tricks)
clean = lambda s: re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", (s or "")).strip()   # noqa: E731


class Lead(BaseModel):
    kind: str = Field("demo")
    first_name: str = Field("", max_length=60)
    last_name: str = Field("", max_length=60)
    email: str = Field("", max_length=120)
    phone: str = Field("", max_length=24)
    phone_country: str = Field("IN", max_length=2)
    country: str = Field("", max_length=2)
    state: str = Field("", max_length=80)
    district: str = Field("", max_length=80)
    area: str = Field("", max_length=80)
    interest: List[str] = Field(default_factory=list, max_length=9)
    message: str = Field("", max_length=1500)
    rating: Optional[int] = Field(None, ge=1, le=5)
    consent: bool = False
    page: str = Field("", max_length=120)
    website: str = Field("", max_length=200)          # honeypot: people never see it, bots fill it in
    elapsed_ms: int = Field(0, ge=0)                  # time spent on the form; bots submit instantly
    form_id: str = Field("", max_length=12)          # hidden field: which form this came from (AH_FRM_001 contact, 002 chat demo, 003 feedback)
    source: str = Field("", max_length=20, validate_default=True)  # facebook, instagram, linkedin, google ... (see SOURCES)
    # the five UTM tags of the link the visitor came in on (small letters, digits, _ . -)
    utm_source: str = Field("", max_length=60)
    utm_medium: str = Field("", max_length=60)
    utm_campaign: str = Field("", max_length=60)
    utm_term: str = Field("", max_length=60)
    utm_content: str = Field("", max_length=60)

    @field_validator("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", mode="before")
    @classmethod
    def _utm(cls, v):
        return re.sub(r"[^a-z0-9_.\-]", "", str(v or "").strip().lower().replace(" ", "_"))[:60]

    @field_validator("form_id", mode="before")
    @classmethod
    def _form_id(cls, v):
        v = str(v or "").strip().upper()
        return v if re.fullmatch(r"AH_FRM_\d{3}", v) else ""

    @field_validator("source", mode="before")
    @classmethod
    def _source(cls, v):
        v = clean(str(v or "")).lower()[:20]
        return v if v in SOURCES else ("direct" if not v else "other")

    @field_validator("first_name", "last_name", "district", "state", "area", "country", "phone_country", "message", "page", "email", "phone", mode="before")
    @classmethod
    def _strip(cls, v):
        return clean(str(v)) if v is not None else ""

    @model_validator(mode="after")
    def _check(self):
        if self.kind not in KINDS:
            raise ValueError("Unknown form.")
        # names, email and phone are checked in detail in check_people() (it needs a DNS lookup and names the field)
        # country, state, district, area and phone are checked in check_details() so the error can point at the field
        if self.kind == "demo" and not self.interest:
            raise ValueError("Please choose what you are interested in.")
        bad = [i for i in self.interest if i not in SERVICES]
        if bad:
            raise ValueError("Please choose from the list of services.")
        if self.kind == "contact" and len(self.message) < 5:
            raise ValueError("Please write a short message.")
        if self.kind == "feedback" and not self.rating and len(self.message) < 3:
            raise ValueError("Please give a rating or write a few words.")
        if self.kind == "guide" and len(self.message) < 3:
            raise ValueError("Please choose a guide.")
        if (self.email or self.phone) and not self.consent:
            raise ValueError("Please tick the box so we may contact you.")
        return self


# ---------------------------------------------------------------- spam and flood protection
_hits: dict = defaultdict(deque)
_lock = threading.Lock()
LIMIT, WINDOW = int(os.environ.get("RATE_LIMIT", "5")), 600     # 5 submissions per address per 10 minutes


def too_many(key: str, limit: int | None = None) -> bool:
    now = time.time()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > WINDOW:
            q.popleft()
        if len(q) >= (limit or LIMIT):
            return True
        q.append(now)
        return False


def allowed_origin(request: Request) -> bool:
    """Only our own website may post (stops other sites submitting forms in a visitor's name)."""
    origin = request.headers.get("origin") or ""
    allowed = {o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()}
    site = os.environ.get("SITE_URL", "").rstrip("/")
    if site:
        allowed |= {site, site.replace("://", "://www.")}
    host = request.headers.get("host", "")
    allowed |= {f"https://{host}", f"http://{host}"}
    return origin in allowed


# ---------------------------------------------------------------- anonymous action counts (no cookie, no IP, no ID)
EVENTS = {"view", "whatsapp", "call", "email", "ask_open", "pricing_click", "roi_click", "roi_used", "form_sent", "book_click"}
# where a visitor came from: set by the browser from ?utm_source= or the referring site, never free text
SOURCES = {"facebook": "Facebook", "instagram": "Instagram", "linkedin": "LinkedIn", "google": "Google", "whatsapp": "WhatsApp",
           "youtube": "YouTube", "x": "X (Twitter)", "bing": "Bing", "email": "Email",
           "chatgpt": "ChatGPT", "gemini": "Gemini", "claude": "Claude", "perplexity": "Perplexity", "copilot": "Copilot",
           "justdial": "JustDial", "indiamart": "IndiaMART", "sulekha": "Sulekha", "clutch": "Clutch", "goodfirms": "GoodFirms", "direct": "Direct / typed", "other": "Other website"}
EVENTS |= {f"from_{k}" for k in SOURCES if k != "direct"}
BTN_RE = re.compile(r"btn_[a-z0-9_]{1,40}")                     # any button or link, named from its label: btn_pick_a_time_for_your_free_demo
BTN_MAX_NAMES = 200                                            # most different button names counted per day (stops junk names filling the table)
_ev_hits: dict = defaultdict(deque)
EV_LIMIT, EV_WINDOW = 120, 600                                  # per address per 10 minutes; extra events are ignored


def count_event(name: str, path: str) -> None:
    day = datetime.now(IST).date().isoformat()
    with closing(db()) as con, con:
        con.execute("INSERT INTO events (day, name, path, count) VALUES (?, ?, ?, 1) "
                    "ON CONFLICT(day, name, path) DO UPDATE SET count = count + 1", (day, name, path))
        if datetime.now().minute == 0:                          # now and then, drop counts older than ~13 months
            con.execute("DELETE FROM events WHERE day < ?", ((datetime.now(IST) - timedelta(days=400)).date().isoformat(),))


def _btn_name_ok(name: str) -> bool:
    """A button name already counted today is fine; a new one only while today has fewer than BTN_MAX_NAMES."""
    day = datetime.now(IST).date().isoformat()
    with closing(db()) as con:
        if con.execute("SELECT 1 FROM events WHERE day = ? AND name = ? LIMIT 1", (day, name)).fetchone():
            return True
        n = con.execute("SELECT COUNT(DISTINCT name) FROM events WHERE day = ? AND name LIKE 'btn\\_%' ESCAPE '\\'", (day,)).fetchone()[0]
    return n < BTN_MAX_NAMES


def _ev_flood(key: str) -> bool:
    now = time.time()
    with _lock:
        q = _ev_hits[key]
        while q and now - q[0] > EV_WINDOW:
            q.popleft()
        if len(q) >= EV_LIMIT:
            return True
        q.append(now)
        return False


# ---------------------------------------------------------------- app
app = FastAPI(title="AllyHive forms", docs_url=None, redoc_url=None, openapi_url=None)
init_db()


@app.on_event("startup")
def start_reminder():
    """Daily reminder about enquiries nobody has replied to (set DIGEST_HOUR=off in .env to stop it)."""
    if os.environ.get("DIGEST_HOUR", "9").lower() != "off" and os.environ.get("DATA_DIR") != "test":
        threading.Thread(target=notify.digest_loop, name="digest", daemon=True).start()
    if os.environ.get("DATA_DIR") != "test":
        threading.Thread(target=course.purge_loop, name="course-cleanup", daemon=True).start()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Cache-Control", "no-store")
    return resp


@app.exception_handler(ValueError)
async def bad_value(_: Request, exc: ValueError):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=422)


def place_problem(lead: "Lead", need: bool):
    """Country -> state -> district/city -> area, each from the lists where we have one."""
    if not (need or lead.country):
        return None
    if lead.country not in COUNTRIES:
        return "country", "Please choose your country."
    states = STATES.get(lead.country)
    if states and lead.state not in states and not (lead.country != "IN" and lead.state == OTHER):
        return "state", "Please choose your state from the list." if lead.country == "IN" else "Please choose your state or region."
    if not states:
        lead.state = ""
    if lead.country == "IN":
        if lead.district not in IN_DISTRICTS.get(lead.state, []):
            return "district", "Please choose your district from the list."
    elif len(lead.district) < 2 or not checks.NAME_RE.match(lead.district):
        return "district", "Please enter your city or town."
    if need and (len(lead.area) < 2 or re.search(r"[<>{}\[\]=`|\\]", lead.area)):
        return "area", "Please enter your area or locality, like Chinnavedampatti."
    return None


def check_people(lead: "Lead"):
    """Detailed checks on who sent it. Returns (field, message) for the first problem, or None. Also tidies the phone number."""
    need = lead.kind in ("demo", "contact")
    p = checks.name_problem(lead.first_name, required=need or lead.kind == "guide")
    if p:
        return "first_name", p
    if lead.last_name:
        p = checks.name_problem(lead.last_name, required=False)
        if p:
            return "last_name", p.replace("your name", "your last name")
    if need or lead.email or lead.kind == "guide":
        p = checks.email_problem(lead.email, check_dns=os.environ.get("CHECK_EMAIL_DNS", "1") == "1")
        if p:
            return "email", p
    if need or lead.phone:
        p, norm = checks.phone_problem(lead.phone, lead.phone_country if lead.phone_country in COUNTRIES else (lead.country or "IN"))
        if p:
            return "phone", p
        lead.phone = norm
    return place_problem(lead, need)


def verify_token(lead_id: int, email: str) -> str:
    key = (os.environ.get("SECRET_KEY") or os.environ.get("IP_SALT") or "allyhive").encode()
    return hmac.new(key, f"{lead_id}:{email.lower()}".encode(), hashlib.sha256).hexdigest()[:32]


def verify_url(lead_id: int, email: str) -> str:
    return f"{os.environ.get('SITE_URL', '').rstrip('/')}/api/verify/{lead_id}/{verify_token(lead_id, email)}"


VERIFIED_PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{title} | AllyHive</title></head>
<body style="margin:0;font-family:Arial,Helvetica,sans-serif;background:#f4efe6;color:#1c231f;display:grid;place-items:center;min-height:100vh">
<div style="max-width:460px;margin:24px;padding:32px;background:#fffaf1;border:1px solid #ddd2bf;border-radius:20px;text-align:center">
<div style="font-size:44px;color:{color}">{icon}</div><h1 style="font-family:Georgia,serif;font-size:26px;margin:10px 0">{title}</h1>
<p style="font-size:16px;line-height:1.6;color:#545e58">{text}</p>
<a href="/" style="display:inline-block;margin-top:14px;padding:13px 24px;border-radius:999px;background:#d9731a;color:#fff;font-weight:700;text-decoration:none">Go to AllyHive</a></div></body></html>"""


@app.get("/api/verify/{lead_id}/{token}")
def verify_email(lead_id: int, token: str):
    from fastapi.responses import HTMLResponse
    with closing(db()) as con, con:
        row = con.execute("SELECT email, first_name FROM leads WHERE id=?", (lead_id,)).fetchone()
        ok = bool(row and row["email"] and hmac.compare_digest(token, verify_token(lead_id, row["email"])))
        if ok:
            con.execute("UPDATE leads SET email_verified=1 WHERE id=?", (lead_id,))
    page = VERIFIED_PAGE.format(title="Email confirmed" if ok else "Link not valid", icon="✓" if ok else "!",
                                color="#2e7d32" if ok else "#b42318",
                                text=(f"Thank you{', ' + html.escape(row['first_name']) if row['first_name'] else ''}. Your email is confirmed and the AllyHive team will be in touch soon."
                                      if ok else "This confirmation link is not valid or has expired. You can always message us on WhatsApp."))
    return HTMLResponse(page, status_code=200 if ok else 400,
                        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"})


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/event", status_code=204)
async def event(request: Request):
    """Counts one anonymous action. Always answers 204, so it tells a caller nothing."""
    if not allowed_origin(request):
        return Response(status_code=204)
    raw = await request.body()
    if len(raw) > 400:
        return Response(status_code=204)
    try:
        data = json.loads(raw)
        name, path = str(data.get("e", "")), str(data.get("p", "/"))
    except Exception:
        return Response(status_code=204)
    if name == "form_sent" or (name not in EVENTS and not BTN_RE.fullmatch(name)):   # form_sent is counted by the server itself
        return Response(status_code=204)
    if name.startswith("btn_") and not await asyncio.to_thread(_btn_name_ok, name):
        return Response(status_code=204)
    path = path if re.fullmatch(r"/[a-z0-9\-/]{0,118}", path) else "/other"
    ip = (request.headers.get("x-real-ip") or (request.client.host if request.client else "")).strip()
    if _ev_flood(ip_hash(ip)):
        return Response(status_code=204)
    await asyncio.to_thread(count_event, name, path)
    return Response(status_code=204)


@app.post("/api/leads")
async def create_lead(request: Request, background: BackgroundTasks):
    if not allowed_origin(request):
        raise HTTPException(403, "Forbidden")
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(415, "JSON only")
    raw = await request.body()
    if len(raw) > 16_000:
        raise HTTPException(413, "Too large")
    ip = (request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0] or
          (request.client.host if request.client else "")).strip()
    try:
        lead = Lead.model_validate_json(raw)
    except Exception as exc:                                     # pydantic error -> first readable message
        msg = str(exc)
        m = re.search(r"Value error, ([^\n\[]+)", msg)
        return JSONResponse({"ok": False, "error": (m.group(1).strip() if m else "Please check the form and try again.")}, status_code=422)
    if lead.website or lead.elapsed_ms < 1500:                   # a bot: pretend it worked, save nothing
        return {"ok": True, "id": 0}
    import asyncio
    problem = await asyncio.to_thread(check_people, lead)
    if problem:
        return JSONResponse({"ok": False, "field": problem[0], "error": problem[1]}, status_code=422)
    if too_many(ip_hash(ip)):                                    # counts real submissions; typos don't use up the limit
        return JSONResponse({"ok": False, "error": "Too many messages from your connection. Please try again in a few minutes, or message us on WhatsApp."}, status_code=429)
    now = datetime.now(IST).isoformat(timespec="seconds")
    if lead.email:                                               # the same person pressing send twice: one enquiry, one alert
        since = (datetime.now(IST) - timedelta(minutes=10)).isoformat(timespec="seconds")
        with closing(db()) as con:
            dup = con.execute("SELECT id FROM leads WHERE kind=? AND lower(email)=lower(?) AND created_at >= ? ORDER BY id DESC LIMIT 1",
                              (lead.kind, lead.email, since)).fetchone()
        if dup:
            return {"ok": True, "id": dup["id"], "ref": f"AH-{dup['id']:05d}"}
    with closing(db()) as con, con:
        cur = con.execute("""INSERT INTO leads (created_at, kind, first_name, last_name, email, phone, country, state, district, area, interest, message, rating, page, ip_hash, source, form_id,
                             utm_source, utm_medium, utm_campaign, utm_term, utm_content)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (now, lead.kind, lead.first_name, lead.last_name, lead.email, lead.phone, lead.country, lead.state, lead.district, lead.area,
                           ", ".join(lead.interest), lead.message, lead.rating, lead.page, ip_hash(ip), lead.source, lead.form_id or {"contact": "AH_FRM_001", "demo": "AH_FRM_002", "feedback": "AH_FRM_003", "guide": "AH_FRM_004"}.get(lead.kind, ""),
                           lead.utm_source, lead.utm_medium, lead.utm_campaign, lead.utm_term, lead.utm_content))
        lead_id = cur.lastrowid
    background.add_task(notify.send_all, lead_id)
    page = lead.page if re.fullmatch(r"/[a-z0-9\-/]{0,118}", lead.page or "") else "/other"
    background.add_task(count_event, "form_sent" if lead.kind != "feedback" else "feedback_sent", page)
    return {"ok": True, "id": lead_id, "ref": f"AH-{lead_id:05d}"}


@app.post("/api/ask")
async def ask(request: Request):
    """Ask AllyHive answered by Claude from this website's own text. {"answer": null} = not set up; the browser then uses its own search."""
    if not allowed_origin(request):
        raise HTTPException(403, "Forbidden")
    raw = await request.body()
    if len(raw) > 2000:
        raise HTTPException(413, "Too large")
    try:
        q = str(json.loads(raw).get("q", "")).strip()
    except ValueError:
        raise HTTPException(400, "Bad request")
    if not q or len(q) > 300 or re.search(r"<[^>]+>", q):
        return JSONResponse({"error": "Please type a short plain question."}, status_code=422)
    ip = (request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0] or
          (request.client.host if request.client else "")).strip()
    if too_many("ask:" + ip_hash(ip), limit=30):
        return JSONResponse({"error": "Too many questions just now. Please try again in a few minutes."}, status_code=429)
    import asyncio
    from . import ask as _ask
    out = await asyncio.to_thread(_ask.answer, q)
    return out or {"answer": None}                                # not set up: the browser answers with its own search


from . import admin  # noqa: E402  (registers /admin routes)
from . import course  # noqa: E402  (course terms: /api/course-terms and /admin/course/)
app.include_router(course.router)
app.include_router(admin.router)
