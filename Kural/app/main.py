"""Kural — public grievance portal + officer and admin consoles + multi-agent API."""
from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agents, analytics, chains, config, db, kb, master, photos, security, voice

config.check_production()
app = FastAPI(title="Kural", docs_url=None, redoc_url=None, openapi_url=None)
DEPT_KEYS = "^(water_supply|sewage_drainage|roads|streetlights|solid_waste|public_health|encroachment|property_tax|other)$"


# ------------------------------------------------------------------ startup
def seed_admin() -> None:
    with db.tx() as con:
        master.seed(con)
        if con.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            return
        email = config.ADMIN_EMAIL or "admin@kural.local"
        pw = config.ADMIN_PASSWORD or secrets.token_urlsafe(14)
        con.execute("INSERT INTO users(name,email,password_hash,role,level,designation,created_at) "
                    "VALUES(?,?,?,?,?,?,?)", ("Workspace Admin", email, security.hash_pw(pw), "admin", 3,
                                              "City head · Workspace admin", db.now()))
        if not config.ADMIN_PASSWORD:
            (config.DATA_DIR / "admin-login.txt").write_text(f"Kural admin login\nEmail: {email}\nPassword: {pw}\n")


db.init()
seed_admin()
if config.DEMO_SEED:
    from . import demo
    demo.seed()


def _sweeper():
    while True:
        time.sleep(600)
        try:
            agents.escalation_sweep()
        except Exception:  # noqa: BLE001
            pass


if config.APP_ENV != "test":
    threading.Thread(target=_sweeper, daemon=True).start()


@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data: blob:; "
        "media-src 'self'; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=(self)"
    if config.APP_URL.startswith("https"):
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    else:  # always check for a newer version of pages, scripts and styles after an update
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."}, status_code=500)


def ip(request: Request) -> str:
    return request.client.host if request.client else ""


# ------------------------------------------------------------------ models
class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(max_length=200)


class PwIn(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


class CitizenIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[6-9]\d{9}$")
    ward_id: int
    text: str = Field(min_length=10, max_length=2000)
    address: str = Field(default="", max_length=200)
    town: str = Field(default="", max_length=60)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    consent: bool
    website: str = Field(default="", max_length=200)  # honeypot: humans leave it empty


class TrackIn(BaseModel):
    ext_id: str = Field(min_length=4, max_length=40)
    last4: str = Field(pattern=r"^\d{4}$")


class FeedbackIn(TrackIn):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)


class CounterIn(BaseModel):
    text: str = Field(min_length=5, max_length=2000)
    ward_id: int
    channel: str = Field(default="counter", pattern="^(counter|phone|whatsapp|email|letter)$")
    petitioner: str = Field(default="", max_length=80)
    contact: str = Field(default="", max_length=20)


class UpdateIn(BaseModel):
    status: str | None = Field(default=None, pattern="^(new|assigned|in_progress|resolved)$")
    assigned_to: str | None = Field(default=None, max_length=80)
    resolution_note: str | None = Field(default=None, max_length=500)
    department: str | None = Field(default=None, pattern=DEPT_KEYS)
    urgency: str | None = Field(default=None, pattern="^(low|medium|high|critical)$")


class StaffIn(BaseModel):
    ward_id: int
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(default="", max_length=20)
    department: str = Field(pattern=DEPT_KEYS)


class OfficerIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    designation: str = Field(default="Ward Officer", max_length=80)
    phone: str = Field(default="", max_length=20)
    level: int = Field(ge=1, le=2)
    ward_ids: list[int] = Field(default_factory=list, max_length=100)


class OfficerPatch(BaseModel):
    active: bool | None = None
    level: int | None = Field(default=None, ge=1, le=2)
    designation: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, max_length=20)
    ward_ids: list[int] | None = Field(default=None, max_length=100)


class WardPatch(BaseModel):
    area: str | None = Field(default=None, max_length=60)
    zone_id: int | None = None


class HelpIn(BaseModel):
    q: str = Field(min_length=1, max_length=300)
    lang: str = Field(default="en", pattern="^(en|ta|hi)$")


# ------------------------------------------------------------------ scope (who may see which wards)
def my_wards(con, u) -> set[int] | None:
    """None = everything (admin)."""
    if u["role"] == "admin":
        return None
    return {r[0] for r in con.execute("SELECT ward_id FROM user_wards WHERE user_id=?", (u["id"],))}


def scope_sql(con, u, zone_id: int | None = None, ward_id: int | None = None, alias: str = "p"):
    allowed = my_wards(con, u)
    where, args = ["1=1"], []
    if allowed is not None:
        if not allowed:
            return "1=0", []
        where.append(f"{alias}.ward_id IN ({','.join('?' * len(allowed))})")
        args += sorted(allowed)
    if ward_id:
        if allowed is not None and ward_id not in allowed:
            raise HTTPException(403, "This ward is not in your charge.")
        where.append(f"{alias}.ward_id=?")
        args.append(ward_id)
    elif zone_id:
        where.append(f"{alias}.ward_id IN (SELECT id FROM wards WHERE zone_id=?)")
        args.append(zone_id)
    return " AND ".join(where), args


PET_SELECT = ("SELECT p.*, 'Ward ' || w.number AS ward, w.number AS ward_no, w.area AS ward_area, z.name AS zone, "
              "z.id AS zone_id, u.name AS officer_name FROM petitions p LEFT JOIN wards w ON w.id=p.ward_id "
              "LEFT JOIN zones z ON z.id=w.zone_id LEFT JOIN users u ON u.id=p.officer_id")


def scoped_frame(con, u, zone_id=None, ward_id=None) -> pd.DataFrame:
    where, args = scope_sql(con, u, zone_id, ward_id)
    return analytics.frame(con.execute(f"{PET_SELECT} WHERE {where}", args).fetchall())


def get_petition(con, u, pid: int):
    where, args = scope_sql(con, u)
    p = con.execute(f"{PET_SELECT} WHERE p.id=? AND {where}", [pid] + args).fetchone()
    if not p:
        raise HTTPException(404, "Not found.")
    return p


def user_out(con, u) -> dict:
    wards = [dict(r) for r in con.execute(
        "SELECT w.id, w.number, w.area, z.id zone_id, z.name zone FROM user_wards uw JOIN wards w ON w.id=uw.ward_id "
        "JOIN zones z ON z.id=w.zone_id WHERE uw.user_id=? ORDER BY w.number", (u["id"],))]
    return {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"], "level": u["level"],
            "designation": u["designation"], "phone": u["phone"], "wards": wards, "is_demo": bool(u["is_demo"])}


# ------------------------------------------------------------------ public portal
@app.get("/healthz")
def healthz():
    with db.tx() as con:
        con.execute("SELECT 1").fetchone()
    return {"ok": True}


@app.get("/api/config")
def get_config():
    return {"mode": config.mode(), "model": config.OPENAI_MODEL if config.mode() == "live" else "Demo engine",
            "org": config.ORG_NAME, "org_ta": config.ORG_NAME_TA, "helpline": config.HELPLINE,
            "email": config.SUPPORT_EMAIL, "demo": config.DEMO_SEED, "sla": chains.SLA_DAYS}


@app.get("/api/public/zones")
def public_zones():
    with db.tx() as con:
        zones = [dict(r) for r in con.execute("SELECT * FROM zones ORDER BY id")]
        wards = [dict(r) for r in con.execute("SELECT id, number, area, zone_id FROM wards ORDER BY number")]
        officers = {r["ward_id"]: r["designation"] for r in con.execute(
            "SELECT uw.ward_id, u.designation FROM user_wards uw JOIN users u ON u.id=uw.user_id "
            "WHERE u.active=1 AND u.level=1")}
    for w in wards:
        w["officer"] = officers.get(w["id"], "Zone team")
    for z in zones:
        z["wards"] = [w for w in wards if w["zone_id"] == z["id"]]
    return {"zones": zones}


@app.post("/api/public/grievances")
def lodge(body: CitizenIn, request: Request):
    security.rate_limit(request, "lodge", 5, 3600)
    if body.website:
        raise HTTPException(400, "Please try again.")
    if not body.consent:
        raise HTTPException(400, "Please accept the privacy notice to continue.")
    with db.tx() as con:
        w = con.execute("SELECT number FROM wards WHERE id=?", (body.ward_id,)).fetchone()
    if not w:
        raise HTTPException(400, "Please choose your ward.")
    ext = f"KRL-{datetime.now():%y%m%d}-{secrets.token_hex(3).upper()}"
    text = body.text.strip() + (f" (Address: {body.address.strip()})" if body.address.strip() else "")
    res = agents.process([{"ext_id": ext, "date": date.today().isoformat(), "channel": "portal",
                           "ward_raw": f"Ward {w['number']}", "petition_text": text, "petitioner": body.name.strip(),
                           "contact": body.mobile, "source": "citizen", "town": body.town.strip(),
                           "lat": body.lat, "lng": body.lng}], "citizen", None)
    with db.tx() as con:
        p = con.execute("SELECT p.ext_id, p.department, p.urgency, p.sla_due, p.status, d.ext_id same_as, d.me_too "
                        "FROM petitions p LEFT JOIN petitions d ON d.id=p.duplicate_of WHERE p.id=?",
                        (res["saved"][0],)).fetchone()
        db.log(con, "citizen_grievance", ext, ip=ip(request))
    return {"ext_id": p["ext_id"], "department": chains.DEPT_LABEL.get(p["department"] or "other"),
            "urgency": p["urgency"], "due": p["sla_due"], "status": p["status"], "same_as": p["same_as"], "others": p["me_too"]}


def _voice_intake(data: bytes, ctype: str, ext: str, lang: str, browser_text: str, row: dict, kind: str):
    if len(data) > voice.MAX_BYTES:
        raise HTTPException(413, "Recording is too long. Please keep it under 2 minutes.")
    if len(data) < 800 or not voice.looks_like_audio(data):
        raise HTTPException(400, "We couldn't read that recording. Please try again.")
    name = voice.save(data, ctype, ext)
    ai_text = voice.transcribe(name, lang)
    text = ai_text or browser_text.strip()
    heard = bool(text)
    how = "AI transcription" if ai_text else ("browser speech recognition" if heard else "audio only — needs listening")
    if not heard:
        text = "Voice complaint received; transcript not available. Please listen to the recording."
    row.update({"ext_id": ext, "date": date.today().isoformat(), "petition_text": text[:2000], "audio_path": name,
                "voice_lang": lang})
    res = agents.process([row], kind, None)
    with db.tx() as con:
        pid = res["saved"][0]
        if not heard:
            con.execute("UPDATE petitions SET status='needs_review', department=NULL, urgency=NULL, summary=NULL "
                        "WHERE id=?", (pid,))
        db.event(con, pid, "Intake Agent", "voice received", how)
        p = con.execute("SELECT p.ext_id, p.department, p.urgency, p.sla_due, p.status, p.text_redacted, d.ext_id same_as, d.me_too "
                        "FROM petitions p LEFT JOIN petitions d ON d.id=p.duplicate_of WHERE p.id=?",
                        (pid,)).fetchone()
    return p


@app.post("/api/public/voice-grievance")
async def lodge_voice(request: Request, audio: UploadFile = File(...), name: str = Form(..., min_length=2, max_length=80),
                      mobile: str = Form(..., pattern=r"^[6-9]\d{9}$"), ward_id: int = Form(...),
                      town: str = Form("", max_length=60), lat: float | None = Form(None), lng: float | None = Form(None),
                      lang: str = Form("ta", pattern="^(ta|en|hi)$"), transcript: str = Form("", max_length=2000),
                      consent: bool = Form(False), website: str = Form("", max_length=200)):
    security.rate_limit(request, "lodge", 5, 3600)
    if website:
        raise HTTPException(400, "Please try again.")
    if not consent:
        raise HTTPException(400, "Please accept the privacy notice to continue.")
    if lat is not None and not (-90 <= lat <= 90) or lng is not None and not (-180 <= lng <= 180):
        lat = lng = None
    with db.tx() as con:
        w = con.execute("SELECT number FROM wards WHERE id=?", (ward_id,)).fetchone()
    if not w:
        raise HTTPException(400, "Please choose your ward.")
    data = await audio.read(voice.MAX_BYTES + 1)
    ext = f"KRL-{datetime.now():%y%m%d}-{secrets.token_hex(3).upper()}"
    p = _voice_intake(data, audio.content_type or "", ext, lang, transcript, {
        "channel": "voice", "ward_raw": f"Ward {w['number']}", "petitioner": name.strip(), "contact": mobile,
        "source": "citizen", "town": town.strip(), "lat": lat, "lng": lng}, "citizen")
    with db.tx() as con:
        db.log(con, "citizen_voice_grievance", ext, ip=ip(request))
    return {"ext_id": p["ext_id"], "department": chains.DEPT_LABEL.get(p["department"] or "other"),
            "urgency": p["urgency"], "due": p["sla_due"], "status": p["status"], "heard": p["text_redacted"],
            "same_as": p["same_as"], "others": p["me_too"]}


@app.post("/api/voice/call")
async def phone_call_webhook(request: Request, audio: UploadFile = File(...), From: str = Form(..., max_length=20),
                             Digits: str = Form("", max_length=4), CallerCity: str = Form("", max_length=60),
                             CallerState: str = Form("", max_length=60), lang: str = Form("ta", pattern="^(ta|en|hi)$")):
    """Phone-line intake for an IVR provider (Exotel / Twilio / Knowlarity): the caller says the complaint,
    keys in the ward number, and the provider posts the recording here with the caller's number and city."""
    token = config.os.getenv("VOICE_WEBHOOK_TOKEN", "")
    if not token or not secrets.compare_digest(request.headers.get("X-Kural-Token", ""), token):
        raise HTTPException(401, "Not allowed.")
    security.rate_limit(request, "ivr", 120, 600)
    mobile = "".join(ch for ch in From if ch.isdigit())[-10:]
    with db.tx() as con:
        w = con.execute("SELECT id, number FROM wards WHERE number=?", (int(Digits) if Digits.isdigit() else -1,)).fetchone()
    data = await audio.read(voice.MAX_BYTES + 1)
    ext = f"CALL-{datetime.now():%y%m%d}-{secrets.token_hex(3).upper()}"
    town = ", ".join(x for x in (CallerCity.strip(), CallerState.strip()) if x)
    p = _voice_intake(data, audio.content_type or "", ext, lang, "", {
        "channel": "phone", "ward_raw": f"Ward {w['number']}" if w else "", "petitioner": "Phone caller",
        "contact": mobile, "source": "phone", "town": town}, "phone")
    return {"ext_id": p["ext_id"], "status": p["status"]}


def _citizen_petition(con, ext_id: str, last4: str):
    p = con.execute(f"{PET_SELECT} WHERE p.ext_id=?", (ext_id.strip().upper(),)).fetchone()
    if not p or not (p["contact"] or "").endswith(last4):
        raise HTTPException(404, "No grievance matches this number and mobile.")
    return p


@app.post("/api/public/track")
def track(body: TrackIn, request: Request):
    security.rate_limit(request, "track", 30, 600)
    with db.tx() as con:
        p = _citizen_petition(con, body.ext_id, body.last4)
        ev = [dict(r) for r in con.execute("SELECT actor, action, created_at FROM petition_events WHERE petition_id=? "
                                           "ORDER BY id", (p["id"],))]
        dup_ext = _ext_of(con, p["duplicate_of"])
    return {"ext_id": p["ext_id"], "date": p["date"], "ward": p["ward"], "zone": p["zone"],
            "department": chains.DEPT_LABEL.get(p["department"] or "other"), "urgency": p["urgency"],
            "status": p["status"], "level": p["level"], "due": p["sla_due"], "summary": p["summary"],
            "reply": p["reply_local"] or p["reply_en"], "resolution_note": p["resolution_note"],
            "resolved_at": p["resolved_at"], "rating": p["rating"], "events": ev,
            "me_too": p["me_too"] or 0, "duplicate_of": dup_ext,
            "has_before": bool(p["photo_before"]), "has_after": bool(p["photo_after"])}


def _ext_of(con, pid):
    if not pid:
        return None
    r = con.execute("SELECT ext_id FROM petitions WHERE id=?", (pid,)).fetchone()
    return r["ext_id"] if r else None


class PhotoViewIn(TrackIn):
    kind: str = Field(pattern="^(before|after)$")


@app.post("/api/public/photo")
async def citizen_photo(request: Request, photo: UploadFile = File(...), ext_id: str = Form(..., max_length=40),
                        last4: str = Form(..., pattern=r"^\d{4}$")):
    """The citizen adds a 'before' photo to their own report (tracking number + last 4 digits of mobile)."""
    security.rate_limit(request, "photo", 10, 3600)
    data = await photo.read(photos.MAX_BYTES + 1)
    with db.tx() as con:
        p = _citizen_petition(con, ext_id, last4)
        if p["photo_before"]:
            raise HTTPException(400, "A photo is already attached to this report.")
        if p["status"] == "resolved":
            raise HTTPException(400, "This report is already closed.")
    try:
        name = photos.save(data, p["id"], "before")
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    with db.tx() as con:
        con.execute("UPDATE petitions SET photo_before=?, updated_at=? WHERE id=?", (name, db.now(), p["id"]))
        db.event(con, p["id"], "Citizen", "photo added", "before photo")
    return {"ok": True}


@app.post("/api/public/photo-view")
def citizen_photo_view(body: PhotoViewIn, request: Request):
    security.rate_limit(request, "track", 30, 600)
    with db.tx() as con:
        p = _citizen_petition(con, body.ext_id, body.last4)
    f = photos.path_of(p["photo_" + body.kind])
    if not f:
        raise HTTPException(404, "No photo yet.")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/public/ward-scores")
def ward_scores():
    """Public ward report card: counts and speed only, no personal details."""
    with db.tx() as con:
        rows = [dict(r) for r in con.execute(
            "SELECT w.id, w.number, w.area, z.name zone, z.name_ta zone_ta, COUNT(p.id) total, "
            "SUM(p.status='resolved') resolved, SUM(p.status!='resolved' AND p.sla_due < date('now')) overdue, "
            "SUM(p.status='resolved' AND p.resolved_at <= p.sla_due || 'T23:59:59') on_time, "
            "ROUND(AVG(CASE WHEN p.status='resolved' THEN julianday(p.resolved_at) - julianday(p.date) END),1) days, "
            "ROUND(AVG(p.rating),1) rating FROM wards w JOIN zones z ON z.id=w.zone_id "
            "LEFT JOIN petitions p ON p.ward_id=w.id AND p.duplicate_of IS NULL GROUP BY w.id HAVING total > 0")]
    for r in rows:
        res = r["resolved"] or 0
        close = res / r["total"]
        ontime = (r["on_time"] or 0) / res if res else 0
        rate = (r["rating"] or 3) / 5
        r["score"] = round(100 * (0.5 * close + 0.3 * ontime + 0.2 * rate))
    rows.sort(key=lambda r: -r["score"])
    return {"wards": rows}


@app.post("/api/public/feedback")
def feedback(body: FeedbackIn, request: Request):
    security.rate_limit(request, "track", 30, 600)
    with db.tx() as con:
        p = _citizen_petition(con, body.ext_id, body.last4)
        if p["status"] != "resolved":
            raise HTTPException(400, "You can rate the service after the grievance is resolved.")
        if p["rating"]:
            raise HTTPException(400, "Feedback was already given for this grievance.")
        con.execute("UPDATE petitions SET rating=?, feedback=?, updated_at=? WHERE id=?",
                    (body.rating, body.comment.strip(), db.now(), p["id"]))
        db.event(con, p["id"], "Citizen", "feedback", f"{body.rating}/5")
    return {"ok": True}


@app.get("/api/public/tour")
def tour_videos():
    names = {"en": "English", "ta": "தமிழ்", "hi": "हिन्दी"}
    state_f = config.WEB_DIR / "assets" / "tour" / "voiced.json"
    voiced = json.loads(state_f.read_text()) if state_f.exists() else {}
    out = [{"code": c, "name": n, "voiced": bool(voiced.get(c)),
            "src": f"/assets/kural-tour-{c}.mp4?v={int((config.WEB_DIR / 'assets' / f'kural-tour-{c}.mp4').stat().st_mtime)}"}
           for c, n in names.items() if (config.WEB_DIR / "assets" / f"kural-tour-{c}.mp4").exists()]
    return {"videos": out}


@app.get("/api/public/agents")
def public_agents():
    return {"agents": [{"key": k, "name": n, "name_ta": ta, "parent": p, "job": j, "llm": llm}
                       for k, n, ta, p, j, llm in agents.AGENTS]}


@app.get("/api/public/stats")
def public_stats():
    with db.tx() as con:
        z = [dict(r) for r in con.execute(
            "SELECT z.id, z.name, z.name_ta, COUNT(p.id) total, SUM(p.status='resolved') resolved, "
            "SUM(p.status!='resolved' AND p.sla_due < date('now')) overdue, ROUND(AVG(p.rating),1) rating "
            "FROM zones z LEFT JOIN wards w ON w.zone_id=z.id LEFT JOIN petitions p ON p.ward_id=w.id "
            "GROUP BY z.id ORDER BY z.id")]
        d = [dict(r) for r in con.execute("SELECT department, COUNT(*) n, SUM(status='resolved') resolved FROM petitions "
                                          "WHERE department IS NOT NULL GROUP BY department ORDER BY n DESC")]
        t = con.execute("SELECT COUNT(*) n, SUM(status='resolved') r, ROUND(AVG(rating),1) rt, "
                        "SUM(source='citizen') c FROM petitions").fetchone()
    for x in d:
        x["label"] = chains.DEPT_LABEL.get(x["department"], x["department"])
    return {"total": t["n"], "resolved": t["r"] or 0, "rating": t["rt"], "citizen": t["c"] or 0, "zones": z,
            "departments": d}


# ------------------------------------------------------------------ auth
@app.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    security.rate_limit(request, "login", 20, 300)
    email = body.email.lower().strip()
    generic = HTTPException(401, "Email or password is not correct.")
    with db.tx() as con:
        u = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if u and u["locked_until"] and u["locked_until"] > db.now():
            security.check_pw(body.password, None)
            raise HTTPException(423, "Too many wrong passwords. This account is locked for 15 minutes.")
        if not u or not u["active"] or not security.check_pw(body.password, u["password_hash"]):
            if u:
                failed = u["failed"] + 1
                lock = ((datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(timespec="seconds")
                        if failed >= 5 else None)
                con.execute("UPDATE users SET failed=?, locked_until=? WHERE id=?", (0 if lock else failed, lock, u["id"]))
                db.log(con, "lockout" if lock else "failed_login", email, u["id"], ip(request))
                con.commit()
            raise generic
        con.execute("UPDATE users SET failed=0, locked_until=NULL, last_login=? WHERE id=?", (db.now(), u["id"]))
        db.log(con, "signin", "", u["id"], ip(request))
        out = user_out(con, u)
    resp = JSONResponse({"user": out})
    security.set_cookie(resp, security.make_token(u))
    return resp


@app.post("/api/auth/demo")
def demo_login(request: Request):
    """One-click live demo: signs a visitor into the demo ward team without showing any password."""
    security.rate_limit(request, "demo", 30, 600)
    if not config.DEMO_SEED:
        raise HTTPException(404, "The live demo is not enabled on this site.")
    with db.tx() as con:
        u = con.execute("SELECT * FROM users WHERE is_demo=1 AND active=1 ORDER BY id LIMIT 1").fetchone()
        if not u:
            raise HTTPException(404, "The live demo is not available right now.")
        db.log(con, "demo_started", "", u["id"], ip(request))
        out = user_out(con, u)
    resp = JSONResponse({"user": out})
    security.set_cookie(resp, security.make_token(u))
    return resp


@app.post("/api/auth/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(security.COOKIE, path="/")
    return resp


@app.post("/api/auth/logout-all")
def logout_all(u=Depends(security.current_user)):
    with db.tx() as con:
        con.execute("UPDATE users SET token_version=token_version+1 WHERE id=?", (u["id"],))
        db.log(con, "signout_everywhere", "", u["id"])
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(security.COOKIE, path="/")
    return resp


@app.post("/api/auth/change-password")
def change_password(body: PwIn, u=Depends(security.current_user)):
    if u["is_demo"]:
        raise HTTPException(403, "The demo account's password can't be changed.")
    if not security.check_pw(body.current, u["password_hash"]):
        raise HTTPException(400, "Current password is not correct.")
    why = security.weak_reason(body.new, u["name"], u["email"])
    if why:
        raise HTTPException(400, why)
    with db.tx() as con:
        con.execute("UPDATE users SET password_hash=?, token_version=token_version+1 WHERE id=?",
                    (security.hash_pw(body.new), u["id"]))
        db.log(con, "password_changed", "", u["id"])
        nu = con.execute("SELECT * FROM users WHERE id=?", (u["id"],)).fetchone()
    resp = JSONResponse({"ok": True})
    security.set_cookie(resp, security.make_token(nu))
    return resp


@app.get("/api/me")
def me(u=Depends(security.current_user)):
    with db.tx() as con:
        return {"user": user_out(con, u)}


# ------------------------------------------------------------------ desk (officer + admin, scoped)
@app.get("/api/dashboard")
def dashboard(zone_id: int | None = None, ward_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        df = scoped_frame(con, u, zone_id, ward_id)
    return analytics.dashboard(df)


VIEWS = {
    "new": "p.status='new'", "critical": "p.urgency='critical' AND p.status!='resolved'",
    "escalated": "p.level>1 AND p.status NOT IN ('resolved','needs_review')",
    "overdue": "p.status NOT IN ('resolved','needs_review') AND p.sla_due < date('now')",
    "resolved": "p.status='resolved'", "needs_review": "p.status='needs_review'", "citizen": "p.source IN ('citizen','phone')",
    "voice": "p.channel IN ('voice','phone') AND p.audio_path IS NOT NULL",
    "in_progress": "p.status IN ('assigned','in_progress')",
    "duplicates": "p.duplicate_of IS NOT NULL", "with_photo": "p.photo_before IS NOT NULL",
}


@app.get("/api/petitions")
def petitions(zone_id: int | None = None, ward_id: int | None = None, view: str = "", urgency: str = "",
              department: str = "", q: str = "", page: int = 1, u=Depends(security.current_user)):
    with db.tx() as con:
        where, args = scope_sql(con, u, zone_id, ward_id)
        if view in VIEWS:
            where += " AND " + VIEWS[view]
        if urgency in chains.URGENCY:
            where += " AND p.urgency=?"
            args.append(urgency)
        if department in chains.DEPARTMENTS:
            where += " AND p.department=?"
            args.append(department)
        if q.strip():
            like = f"%{q.strip()[:60]}%"
            where += " AND (p.text_redacted LIKE ? OR p.summary LIKE ? OR p.ext_id LIKE ? OR p.location_hint LIKE ?)"
            args += [like] * 4
        page = max(1, min(page, 2000))
        total = con.execute(f"SELECT COUNT(*) FROM petitions p WHERE {where}", args).fetchone()[0]
        rows = con.execute(
            f"{PET_SELECT} WHERE {where} ORDER BY CASE p.urgency WHEN 'critical' THEN 0 WHEN 'high' THEN 1 "
            "WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END, p.level DESC, p.date DESC, p.id DESC LIMIT 25 OFFSET ?",
            args + [(page - 1) * 25]).fetchall()
        counts = {k: con.execute(f"SELECT COUNT(*) FROM petitions p WHERE {scope_sql(con, u, zone_id, ward_id)[0]} AND {v}",
                                 scope_sql(con, u, zone_id, ward_id)[1]).fetchone()[0] for k, v in VIEWS.items()}
    return {"total": total, "page": page, "pages": max(1, -(-total // 25)), "items": [dict(r) for r in rows],
            "counts": counts}


@app.get("/api/petitions/{pid}")
def petition_detail(pid: int, u=Depends(security.current_user)):
    with db.tx() as con:
        p = get_petition(con, u, pid)
        ev = [dict(r) for r in con.execute("SELECT * FROM petition_events WHERE petition_id=? ORDER BY id", (pid,))]
        staff = [dict(r) for r in con.execute("SELECT name, phone, department FROM field_staff WHERE ward_id=?",
                                              (p["ward_id"],))]
        parent = con.execute("SELECT id, ext_id, status FROM petitions WHERE id=?", (p["duplicate_of"],)).fetchone() \
            if p["duplicate_of"] else None
        same = [dict(r) for r in con.execute("SELECT id, ext_id, date, status FROM petitions WHERE duplicate_of=? ORDER BY id",
                                             (pid,))]
    return {"petition": dict(p), "events": ev, "staff": staff, "parent": dict(parent) if parent else None, "same": same}


@app.get("/api/petitions/{pid}/audio")
def petition_audio(pid: int, u=Depends(security.current_user)):
    with db.tx() as con:
        p = get_petition(con, u, pid)
        db.log(con, "voice_played", p["ext_id"], u["id"])
    f = voice.path_of(p["audio_path"] or "")
    if not f:
        raise HTTPException(404, "No recording for this report.")
    return FileResponse(f, media_type="audio/" + f.suffix.lstrip(".").replace("m4a", "mp4"))


@app.post("/api/petitions/{pid}/photo")
async def staff_photo(pid: int, photo: UploadFile = File(...), kind: str = Form("after", pattern="^(before|after)$"),
                      u=Depends(security.current_user)):
    data = await photo.read(photos.MAX_BYTES + 1)
    with db.tx() as con:
        get_petition(con, u, pid)
    try:
        name = photos.save(data, pid, kind)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    with db.tx() as con:
        con.execute(f"UPDATE petitions SET photo_{kind}=?, updated_at=? WHERE id=?", (name, db.now(), pid))
        db.event(con, pid, u["name"], "photo added", f"{kind} photo")
    return {"ok": True}


@app.get("/api/petitions/{pid}/photo/{kind}")
def staff_photo_view(pid: int, kind: str, u=Depends(security.current_user)):
    if kind not in ("before", "after"):
        raise HTTPException(404, "No photo.")
    with db.tx() as con:
        p = get_petition(con, u, pid)
    f = photos.path_of(p["photo_" + kind])
    if not f:
        raise HTTPException(404, "No photo yet.")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@app.patch("/api/petitions/{pid}")
def update_petition(pid: int, body: UpdateIn, u=Depends(security.current_user)):
    with db.tx() as con:
        p = get_petition(con, u, pid)
        sets, args, notes = [], [], []
        if body.department and body.department != p["department"]:
            sets.append("department=?"); args.append(body.department); notes.append(f"department → {body.department}")
        if body.urgency and body.urgency != p["urgency"]:
            sets += ["urgency=?", "sla_due=?"]
            args += [body.urgency, analytics.sla_due(p["date"], body.urgency)]
            notes.append(f"urgency → {body.urgency}")
        if (body.department or body.urgency) and p["status"] == "needs_review":
            if not (body.department or p["department"]) or not (body.urgency or p["urgency"]):
                raise HTTPException(400, "Set both department and urgency to finish the review.")
            sets.append("status='new'"); notes.append("reviewed by officer")
            if not p["sla_due"] and (body.urgency or p["urgency"]):
                sets.append("sla_due=?"); args.append(analytics.sla_due(p["date"], body.urgency or p["urgency"]))
        if body.assigned_to is not None:
            sets.append("assigned_to=?"); args.append(body.assigned_to.strip())
            if p["status"] == "new" and not body.status:
                sets.append("status='assigned'")
            notes.append(f"assigned to {body.assigned_to.strip() or '—'}")
        if body.status:
            if p["status"] == "needs_review" and not (body.department or body.urgency):
                raise HTTPException(400, "Review this petition first: set its department and urgency.")
            if body.status == "resolved" and not (body.resolution_note or p["resolution_note"] or "").strip():
                raise HTTPException(400, "Write what was done before marking it resolved.")
            sets.append("status=?"); args.append(body.status); notes.append(f"status → {body.status}")
            sets.append("resolved_at=?"); args.append(db.now() if body.status == "resolved" else None)
        if body.resolution_note is not None:
            sets.append("resolution_note=?"); args.append(body.resolution_note.strip())
        if not sets:
            return {"ok": True}
        sets.append("updated_at=?"); args.append(db.now())
        con.execute(f"UPDATE petitions SET {', '.join(sets)} WHERE id=?", args + [pid])
        db.event(con, pid, u["name"], "updated", "; ".join(notes) or "note added")
        if body.status == "resolved":
            note = (body.resolution_note or p["resolution_note"] or "").strip()
            kids = [r["id"] for r in con.execute("SELECT id FROM petitions WHERE duplicate_of=? AND status!='resolved'", (pid,))]
            for k in kids:
                con.execute("UPDATE petitions SET status='resolved', resolution_note=?, resolved_at=?, updated_at=? WHERE id=?",
                            (note, db.now(), db.now(), k))
                db.event(con, k, "Duplicate Finder", "closed with the first report", f"{p['ext_id']} fixed: {note}")
    return {"ok": True}


@app.post("/api/petitions/counter")
def counter(body: CounterIn, request: Request, u=Depends(security.current_user)):
    security.rate_limit(request, "counter", 60, 600)
    with db.tx() as con:
        allowed = my_wards(con, u)
        w = con.execute("SELECT number FROM wards WHERE id=?", (body.ward_id,)).fetchone()
    if not w or (allowed is not None and body.ward_id not in allowed):
        raise HTTPException(403, "This ward is not in your charge.")
    ext = f"CTR-{datetime.now():%y%m%d}-{secrets.token_hex(3).upper()}"
    res = agents.process([{"ext_id": ext, "date": date.today().isoformat(), "channel": body.channel,
                           "ward_raw": f"Ward {w['number']}", "petition_text": body.text.strip(),
                           "petitioner": body.petitioner.strip(), "contact": body.contact.strip(),
                           "source": "counter"}], "counter", dict(u))
    with db.tx() as con:
        p = con.execute(f"{PET_SELECT} WHERE p.id=?", (res["saved"][0],)).fetchone()
    return {"petition": dict(p), "run_id": res["run_id"]}


# ------------------------------------------------------------------ bulk intake
def _run_batch(bid: int, rows: list[dict], user: dict) -> None:
    def progress(n):
        with db.tx() as con:
            con.execute("UPDATE batches SET processed=? WHERE id=?", (n, bid))
    try:
        res = agents.process(rows, "bulk", user, bid, progress)
        with db.tx() as con:
            con.execute("UPDATE batches SET state='done', processed=rows, needs_review=?, outside=?, tokens_in=?, "
                        "tokens_out=?, finished_at=? WHERE id=?", (res["needs_review"], res["outside"],
                                                                   res["tokens_in"], res["tokens_out"], db.now(), bid))
            db.log(con, "batch_done", f"batch {bid}: {res['kept']} saved, {res['outside']} outside charge", user["id"])
    except Exception as e:  # noqa: BLE001
        with db.tx() as con:
            con.execute("UPDATE batches SET state='failed', error=? WHERE id=?", (type(e).__name__, bid))


@app.post("/api/batches")
async def upload(bg: BackgroundTasks, request: Request, file: UploadFile = File(...), u=Depends(security.current_user)):
    security.rate_limit(request, "upload", 20, 3600)
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a .csv file.")
    raw = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is larger than 2 MB. Split it into smaller files.")
    df, dropped, problems = analytics.read_csv(raw)
    if problems:
        raise HTTPException(400, problems[0])
    if df.empty:
        raise HTTPException(400, "No usable rows found. Each row needs an id, a date and the petition text.")
    if len(df) > config.MAX_ROWS:
        raise HTTPException(400, f"Up to {config.MAX_ROWS} petitions per upload.")
    with db.tx() as con:
        known = {r[0] for r in con.execute("SELECT ext_id FROM petitions WHERE ext_id IN (%s)" %
                                           ",".join("?" * len(df)), list(df.petition_id))}
        df = df[~df.petition_id.isin(known)]
        dropped += len(known)
        if df.empty:
            raise HTTPException(400, "All petitions in this file were uploaded before.")
        bid = con.execute("INSERT INTO batches(user_id,filename,rows,dropped,mode,created_at) VALUES(?,?,?,?,?,?)",
                          (u["id"], file.filename[:120], len(df), dropped, config.mode(), db.now())).lastrowid
        db.log(con, "upload", f"{file.filename} ({len(df)} rows, {dropped} skipped)", u["id"], ip(request))
    rows = [{"ext_id": r.petition_id[:40], "date": r.date, "channel": r.channel, "ward_raw": r.ward,
             "petition_text": r.petition_text, "petitioner": r.petitioner, "contact": r.contact, "source": "bulk"}
            for r in df.itertuples(index=False)]
    bg.add_task(_run_batch, bid, rows, dict(u))
    return {"batch_id": bid, "rows": len(df), "dropped": dropped}


@app.get("/api/batches")
def list_batches(u=Depends(security.current_user)):
    with db.tx() as con:
        sql = "SELECT b.*, us.name AS by_name FROM batches b LEFT JOIN users us ON us.id=b.user_id"
        rows = con.execute(sql + (" ORDER BY b.id DESC" if u["role"] == "admin" else " WHERE b.user_id=? ORDER BY b.id DESC"),
                           () if u["role"] == "admin" else (u["id"],)).fetchall()
    return {"batches": [{k: r[k] for k in r.keys() if k != "brief_json"} for r in rows]}


@app.get("/api/batches/{bid}")
def get_batch(bid: int, u=Depends(security.current_user)):
    with db.tx() as con:
        b = con.execute("SELECT * FROM batches WHERE id=?", (bid,)).fetchone()
    if not b or (u["role"] != "admin" and b["user_id"] != u["id"]):
        raise HTTPException(404, "Not found.")
    return {k: b[k] for k in b.keys() if k != "brief_json"}


@app.get("/api/export.csv")
def export(zone_id: int | None = None, ward_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        df = scoped_frame(con, u, zone_id, ward_id)
        db.log(con, "export", f"zone={zone_id} ward={ward_id} rows={len(df)}", u["id"])
    if df.empty:
        df = pd.DataFrame(columns=analytics.EXPORT_COLS)
    return Response(analytics.to_csv(df), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="kural-grievances.csv"'})


# ------------------------------------------------------------------ reports
@app.post("/api/brief")
def make_brief(zone_id: int | None = None, ward_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        df = scoped_frame(con, u, zone_id, ward_id)
        label = ("Ward " + str(con.execute("SELECT number FROM wards WHERE id=?", (ward_id,)).fetchone()[0]) if ward_id
                 else (con.execute("SELECT name FROM zones WHERE id=?", (zone_id,)).fetchone()[0] + " Zone" if zone_id
                       else ("Whole city" if u["role"] == "admin" else "All my wards")))
    if df.empty:
        raise HTTPException(400, "No petitions in this selection yet.")
    out = agents.write_brief(df, label)
    if not out:
        raise HTTPException(502, "The Brief Writer could not finish this time. Please try again.")
    with db.tx() as con:
        con.execute("INSERT INTO briefs(user_id,scope,json,created_at) VALUES(?,?,?,?)",
                    (u["id"], label, json.dumps(out, ensure_ascii=False), db.now()))
        db.log(con, "brief", label, u["id"])
    return out


@app.get("/api/brief")
def last_brief(u=Depends(security.current_user)):
    with db.tx() as con:
        b = con.execute("SELECT json FROM briefs WHERE user_id=? ORDER BY id DESC LIMIT 1", (u["id"],)).fetchone()
    return json.loads(b["json"]) if b else {"brief": None}


@app.get("/api/reports/sla")
def sla_report(zone_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        where, args = scope_sql(con, u, zone_id)
        rows = con.execute(
            "SELECT w.id, w.number, w.area, z.name zone, COUNT(p.id) total, SUM(p.status='resolved') resolved, "
            "SUM(p.status='resolved' AND substr(p.resolved_at,1,10) <= p.sla_due) on_time, "
            "SUM(p.status NOT IN ('resolved','needs_review') AND p.sla_due < date('now')) overdue, "
            "SUM(p.level>1 AND p.status!='resolved') escalated, ROUND(AVG(p.rating),1) rating "
            f"FROM petitions p JOIN wards w ON w.id=p.ward_id JOIN zones z ON z.id=w.zone_id WHERE {where} "
            "GROUP BY w.id ORDER BY overdue DESC, total DESC", args).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["compliance"] = round(100 * (d["on_time"] or 0) / d["resolved"]) if d["resolved"] else None
        out.append(d)
    return {"wards": out}


@app.get("/api/reports/departments")
def dept_report(zone_id: int | None = None, ward_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        where, args = scope_sql(con, u, zone_id, ward_id)
        rows = con.execute(
            "SELECT p.department, COUNT(*) total, SUM(p.status='new') new, SUM(p.status IN ('assigned','in_progress')) working, "
            "SUM(p.status='resolved') resolved, SUM(p.urgency='critical') critical, "
            "SUM(p.status NOT IN ('resolved','needs_review') AND p.sla_due < date('now')) overdue "
            f"FROM petitions p WHERE {where} AND p.department IS NOT NULL GROUP BY p.department ORDER BY total DESC",
            args).fetchall()
    return {"departments": [dict(r) | {"label": chains.DEPT_LABEL.get(r["department"], r["department"])} for r in rows]}


@app.get("/api/reports/feedback")
def feedback_report(zone_id: int | None = None, ward_id: int | None = None, u=Depends(security.current_user)):
    with db.tx() as con:
        where, args = scope_sql(con, u, zone_id, ward_id)
        rows = con.execute(f"{PET_SELECT} WHERE {where} AND p.rating IS NOT NULL ORDER BY p.updated_at DESC LIMIT 100",
                           args).fetchall()
    items = [{"ext_id": r["ext_id"], "ward": r["ward"], "department": chains.DEPT_LABEL.get(r["department"] or "other"),
              "rating": r["rating"], "feedback": r["feedback"], "assigned_to": r["assigned_to"]} for r in rows]
    avg = round(sum(i["rating"] for i in items) / len(items), 1) if items else None
    dist = {s: sum(1 for i in items if i["rating"] == s) for s in range(1, 6)}
    return {"items": items, "average": avg, "distribution": dist}


# ------------------------------------------------------------------ field staff
@app.get("/api/field-staff")
def staff_list(u=Depends(security.current_user)):
    with db.tx() as con:
        allowed = my_wards(con, u)
        rows = con.execute("SELECT f.*, w.number ward_no FROM field_staff f JOIN wards w ON w.id=f.ward_id ORDER BY w.number, f.name").fetchall()
    return {"staff": [dict(r) for r in rows if allowed is None or r["ward_id"] in allowed]}


@app.post("/api/field-staff")
def staff_add(body: StaffIn, u=Depends(security.current_user)):
    with db.tx() as con:
        allowed = my_wards(con, u)
        if allowed is not None and body.ward_id not in allowed:
            raise HTTPException(403, "This ward is not in your charge.")
        con.execute("INSERT INTO field_staff(ward_id,name,phone,department,created_by,created_at) VALUES(?,?,?,?,?,?)",
                    (body.ward_id, body.name.strip(), body.phone.strip(), body.department, u["id"], db.now()))
    return {"ok": True}


@app.delete("/api/field-staff/{sid}")
def staff_delete(sid: int, u=Depends(security.current_user)):
    with db.tx() as con:
        allowed = my_wards(con, u)
        s = con.execute("SELECT ward_id FROM field_staff WHERE id=?", (sid,)).fetchone()
        if not s or (allowed is not None and s["ward_id"] not in allowed):
            raise HTTPException(404, "Not found.")
        con.execute("DELETE FROM field_staff WHERE id=?", (sid,))
    return {"ok": True}


# ------------------------------------------------------------------ agents
@app.get("/api/agents")
def agent_tree(u=Depends(security.current_user)):
    with db.tx() as con:
        runs = _visible_runs(con, u)
        ids = [r["id"] for r in runs] or [0]
        stats = {r["agent"]: dict(r) for r in con.execute(
            f"SELECT agent, SUM(calls) calls, SUM(ok) ok, SUM(flagged) flagged, SUM(ms) ms, SUM(tokens_in) tin, "
            f"SUM(tokens_out) tout FROM agent_stats WHERE run_id IN ({','.join('?' * len(ids))}) GROUP BY agent", ids)}
    tree = []
    for key, name, ta, parent, job, llm in agents.AGENTS:
        s = stats.get(key, {})
        tree.append({"key": key, "name": name, "name_ta": ta, "parent": parent, "job": job, "llm": llm,
                     "calls": s.get("calls") or 0, "ok": s.get("ok") or 0, "flagged": s.get("flagged") or 0,
                     "ms": s.get("ms") or 0, "tokens": (s.get("tin") or 0) + (s.get("tout") or 0)})
    tokens_in = sum((v.get("tin") or 0) for v in stats.values())
    tokens_out = sum((v.get("tout") or 0) for v in stats.values())
    cost = tokens_in / 1e6 * config.PRICE_IN_PER_M + tokens_out / 1e6 * config.PRICE_OUT_PER_M
    return {"agents": tree, "runs": len(runs), "mode": config.mode(),
            "model": config.OPENAI_MODEL if config.mode() == "live" else "Demo engine",
            "tokens": tokens_in + tokens_out, "cost_usd": round(cost, 4)}


def _visible_runs(con, u):
    rows = con.execute("SELECT * FROM agent_runs ORDER BY id DESC LIMIT 500").fetchall()
    if u["role"] == "admin":
        return rows
    mine = my_wards(con, u)
    return [r for r in rows if set(json.loads(r["ward_ids"] or "[]")) & mine]


@app.get("/api/agents/runs")
def agent_runs(page: int = 1, u=Depends(security.current_user)):
    with db.tx() as con:
        runs = _visible_runs(con, u)
        page = max(1, page)
        chunk = runs[(page - 1) * 15: page * 15]
        out = []
        for r in chunk:
            st = [dict(x) for x in con.execute("SELECT * FROM agent_stats WHERE run_id=?", (r["id"],))]
            out.append({"id": r["id"], "kind": r["kind"], "items": r["items"], "mode": r["mode"], "status": r["status"],
                        "started_at": r["started_at"], "ms": r["ms"], "steps": json.loads(r["steps_json"] or "[]"),
                        "stats": st})
    return {"runs": out, "total": len(runs), "pages": max(1, -(-len(runs) // 15))}


@app.get("/api/activity")
def my_activity(u=Depends(security.current_user)):
    with db.tx() as con:
        rows = con.execute("SELECT action, detail, created_at FROM activity WHERE user_id=? ORDER BY id DESC LIMIT 100",
                           (u["id"],)).fetchall()
    return {"items": [dict(r) for r in rows]}


# ------------------------------------------------------------------ admin
@app.get("/api/admin/overview")
def admin_overview(u=Depends(security.require_admin)):
    with db.tx() as con:
        t = con.execute("SELECT COUNT(*) n, SUM(urgency='critical' AND status!='resolved') crit, "
                        "SUM(status='resolved') res, SUM(status NOT IN ('resolved','needs_review') AND sla_due<date('now')) od, "
                        "SUM(level=2 AND status!='resolved') l2, SUM(level=3 AND status!='resolved') l3, "
                        "SUM(source='citizen') cit, SUM(status='needs_review') rev, ROUND(AVG(rating),1) rt FROM petitions").fetchone()
        o = con.execute("SELECT COUNT(*) n, SUM(active) a FROM users WHERE role='officer'").fetchone()
        uncovered = con.execute("SELECT COUNT(*) FROM wards WHERE id NOT IN (SELECT uw.ward_id FROM user_wards uw "
                                "JOIN users us ON us.id=uw.user_id WHERE us.active=1 AND us.level=1)").fetchone()[0]
        daily = [dict(r) for r in con.execute("SELECT date d, COUNT(*) n FROM petitions GROUP BY date ORDER BY date DESC LIMIT 14")]
        alerts = [dict(r) for r in con.execute("SELECT action, detail, created_at FROM activity WHERE action IN "
                                               "('critical_alert','escalation','lockout','citizen_grievance') "
                                               "ORDER BY id DESC LIMIT 8")]
    zones = public_stats()["zones"]
    return {"total": t["n"], "critical": t["crit"] or 0, "resolved": t["res"] or 0, "overdue": t["od"] or 0,
            "level2": t["l2"] or 0, "level3": t["l3"] or 0, "citizen": t["cit"] or 0, "needs_review": t["rev"] or 0,
            "rating": t["rt"], "officers": o["n"], "officers_active": o["a"] or 0, "uncovered_wards": uncovered,
            "zones": zones, "daily": list(reversed(daily)), "alerts": alerts, "mode": config.mode()}


@app.get("/api/admin/wards")
def admin_wards(u=Depends(security.require_admin)):
    with db.tx() as con:
        rows = con.execute(
            "SELECT w.id, w.number, w.area, z.id zone_id, z.name zone, "
            "(SELECT GROUP_CONCAT(us.name, ', ') FROM user_wards uw JOIN users us ON us.id=uw.user_id "
            " WHERE uw.ward_id=w.id AND us.active=1 AND us.level=1) officers, "
            "COUNT(p.id) total, SUM(p.urgency='critical' AND p.status!='resolved') critical, "
            "SUM(p.status='resolved') resolved, SUM(p.status NOT IN ('resolved','needs_review') AND p.sla_due<date('now')) overdue, "
            "ROUND(AVG(p.rating),1) rating FROM wards w JOIN zones z ON z.id=w.zone_id "
            "LEFT JOIN petitions p ON p.ward_id=w.id GROUP BY w.id ORDER BY w.number").fetchall()
    return {"wards": [dict(r) for r in rows]}


@app.patch("/api/admin/wards/{wid}")
def admin_ward_patch(wid: int, body: WardPatch, u=Depends(security.require_admin)):
    with db.tx() as con:
        if not con.execute("SELECT 1 FROM wards WHERE id=?", (wid,)).fetchone():
            raise HTTPException(404, "Not found.")
        if body.zone_id and not con.execute("SELECT 1 FROM zones WHERE id=?", (body.zone_id,)).fetchone():
            raise HTTPException(400, "Unknown zone.")
        if body.area is not None:
            con.execute("UPDATE wards SET area=? WHERE id=?", (body.area.strip(), wid))
        if body.zone_id:
            con.execute("UPDATE wards SET zone_id=? WHERE id=?", (body.zone_id, wid))
        db.log(con, "ward_updated", f"ward id {wid}", u["id"])
    return {"ok": True}


def _set_wards(con, uid: int, ward_ids: list[int]) -> None:
    valid = {r[0] for r in con.execute("SELECT id FROM wards")}
    con.execute("DELETE FROM user_wards WHERE user_id=?", (uid,))
    for w in set(ward_ids) & valid:
        con.execute("INSERT INTO user_wards(user_id,ward_id) VALUES(?,?)", (uid, w))


@app.get("/api/admin/officers")
def admin_officers(u=Depends(security.require_admin)):
    with db.tx() as con:
        rows = con.execute("SELECT id, name, email, designation, phone, level, active, last_login, is_demo, "
                           "locked_until FROM users WHERE role='officer' ORDER BY level DESC, name").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["wards"] = [x[0] for x in con.execute("SELECT w.number FROM user_wards uw JOIN wards w ON w.id=uw.ward_id "
                                                    "WHERE uw.user_id=? ORDER BY w.number", (r["id"],))]
            d["ward_ids"] = [x[0] for x in con.execute("SELECT ward_id FROM user_wards WHERE user_id=?", (r["id"],))]
            d["open"] = con.execute("SELECT COUNT(*) FROM petitions WHERE status NOT IN ('resolved') AND ward_id IN "
                                    "(SELECT ward_id FROM user_wards WHERE user_id=?)", (r["id"],)).fetchone()[0]
            out.append(d)
    return {"officers": out}


@app.post("/api/admin/officers")
def admin_officer_add(body: OfficerIn, u=Depends(security.require_admin)):
    temp = "Kural-" + secrets.token_urlsafe(9)
    with db.tx() as con:
        if con.execute("SELECT 1 FROM users WHERE email=?", (body.email.lower(),)).fetchone():
            raise HTTPException(409, "An officer with this email already exists.")
        uid = con.execute("INSERT INTO users(name,email,password_hash,role,level,designation,phone,created_at) "
                          "VALUES(?,?,?,?,?,?,?,?)", (body.name.strip(), body.email.lower(), security.hash_pw(temp),
                                                      "officer", body.level, body.designation.strip(),
                                                      body.phone.strip(), db.now())).lastrowid
        _set_wards(con, uid, body.ward_ids)
        db.log(con, "officer_created", f"{body.name} ({body.email.lower()})", u["id"])
    return {"id": uid, "temp_password": temp}


@app.patch("/api/admin/officers/{oid}")
def admin_officer_patch(oid: int, body: OfficerPatch, u=Depends(security.require_admin)):
    with db.tx() as con:
        o = con.execute("SELECT * FROM users WHERE id=? AND role='officer'", (oid,)).fetchone()
        if not o:
            raise HTTPException(404, "Not found.")
        if body.active is not None:
            con.execute("UPDATE users SET active=?, token_version=token_version+1 WHERE id=?", (int(body.active), oid))
        for k in ("level", "designation", "phone"):
            v = getattr(body, k)
            if v is not None:
                con.execute(f"UPDATE users SET {k}=? WHERE id=?", (v, oid))
        if body.ward_ids is not None:
            _set_wards(con, oid, body.ward_ids)
        db.log(con, "officer_updated", o["email"], u["id"])
    return {"ok": True}


@app.post("/api/admin/officers/{oid}/reset")
def admin_officer_reset(oid: int, u=Depends(security.require_admin)):
    temp = "Kural-" + secrets.token_urlsafe(9)
    with db.tx() as con:
        o = con.execute("SELECT email, is_demo FROM users WHERE id=? AND role='officer'", (oid,)).fetchone()
        if not o:
            raise HTTPException(404, "Not found.")
        if o["is_demo"]:
            raise HTTPException(400, "The demo account keeps its published password.")
        con.execute("UPDATE users SET password_hash=?, token_version=token_version+1, failed=0, locked_until=NULL "
                    "WHERE id=?", (security.hash_pw(temp), oid))
        db.log(con, "officer_password_reset", o["email"], u["id"])
    return {"temp_password": temp}


@app.post("/api/admin/escalation-sweep")
def admin_sweep(u=Depends(security.require_admin)):
    return agents.escalation_sweep()


@app.get("/api/admin/activity")
def admin_activity(u=Depends(security.require_admin)):
    with db.tx() as con:
        rows = con.execute("SELECT a.action, a.detail, a.ip, a.created_at, us.name FROM activity a LEFT JOIN users us "
                           "ON us.id=a.user_id ORDER BY a.id DESC LIMIT 300").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.get("/api/admin/security")
def admin_security(u=Depends(security.require_admin)):
    with db.tx() as con:
        locked = [dict(r) for r in con.execute("SELECT name, email, locked_until FROM users WHERE locked_until > ?",
                                               (db.now(),))]
        failed = [dict(r) for r in con.execute("SELECT detail email, ip, created_at FROM activity WHERE action IN "
                                               "('failed_login','lockout') ORDER BY id DESC LIMIT 50")]
    return {"locked": locked, "failed": failed, "headers": ["CSP", "X-Frame-Options DENY", "nosniff", "HSTS (https)"],
            "mode": config.mode()}


@app.get("/api/admin/officers.csv")
def admin_officers_csv(u=Depends(security.require_admin)):
    data = admin_officers(u)["officers"]
    df = pd.DataFrame([{**d, "wards": " ".join(map(str, d["wards"]))} for d in data],
                      columns=["name", "email", "designation", "phone", "level", "active", "wards", "open", "last_login"])
    return Response(df.to_csv(index=False).encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="kural-officers.csv"'})


# ------------------------------------------------------------------ help
@app.post("/api/help")
def help_bot(body: HelpIn, request: Request):
    """Quick help: RAG over everything published on this site (see app/kb.py)."""
    security.rate_limit(request, "help", 60, 600)
    return kb.answer(body.q.strip(), body.lang)


# ------------------------------------------------------------------ web
app.mount("/assets", StaticFiles(directory=config.WEB_DIR / "assets"), name="assets")


@app.get("/api/sample.csv")
def sample():
    return FileResponse(config.DATA_DIR / "sample_petitions_week49.csv", media_type="text/csv",
                        filename="sample_petitions_week49.csv")


@app.get("/privacy")
def privacy():
    return FileResponse(config.WEB_DIR / "privacy.html")


@app.get("/terms")
def terms():
    return FileResponse(config.WEB_DIR / "terms.html")


@app.api_route("/{path:path}", methods=["GET", "HEAD"])
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    return FileResponse(config.WEB_DIR / "index.html")
