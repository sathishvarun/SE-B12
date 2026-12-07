"""Dealora API + pages. Run: uvicorn app.main:app --port 8640"""
import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from collections import defaultdict
from datetime import date, datetime, timezone

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from . import ai, automation, channels, config, db, google, seed

STATIC = config.ROOT / "static"


@asynccontextmanager
async def lifespan(_app):
    db.init()
    if config.get("DISABLE_SCHEDULER") != "1":
        asyncio.create_task(_scheduler())
    yield


app = FastAPI(title=config.APP_NAME, docs_url=None, redoc_url=None, lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY, same_site="lax",
                   https_only=config.BASE_URL.startswith("https"), max_age=60 * 60 * 12)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    return resp


async def _scheduler():
    while True:
        await asyncio.sleep(int(config.get("FOLLOWUP_EVERY_SECONDS", "900")))
        for c in db.q("SELECT id FROM companies"):
            try:
                await run_in_threadpool(automation.run_followups, c["id"])
            except Exception as e:  # keep the loop alive
                print("follow-up run failed:", e)


# ---------------- auth ----------------
FAILS = defaultdict(list)


def current_user(request: Request):
    uid = request.session.get("uid")
    u = db.q("SELECT * FROM users WHERE id=? AND status='active'", (uid,), one=True) if uid else None
    if not u:
        raise HTTPException(401, "Please sign in")
    return u


def admin_user(u=Depends(current_user)):
    if u["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return u


def _login(request, u):
    request.session.clear()
    request.session["uid"] = u["id"]
    db.run("UPDATE users SET last_login=? WHERE id=?", (db.now(), u["id"]))
    db.audit(u["company_id"], u["id"], "sign in")


@app.get("/")
def root(request: Request):
    return RedirectResponse("/app" if request.session.get("uid") else "/login")


@app.get("/login")
def login_page():
    return FileResponse(STATIC / "login.html")


@app.get("/invite/{token}")
def invite_page(token: str):
    return FileResponse(STATIC / "login.html")


@app.get("/app")
def app_page(request: Request):
    if not request.session.get("uid"):
        return RedirectResponse("/login")
    return FileResponse(STATIC / "index.html")


@app.get("/api/public")
def public_info():
    return {"app": config.APP_NAME, "google": config.google_ready()}


@app.post("/api/login")
async def login(request: Request):
    body = await request.json()
    email = (body.get("email") or "").strip().lower()
    recent = [t for t in FAILS[email] if t > time.time() - 600]
    FAILS[email] = recent
    if len(recent) >= 5:
        raise HTTPException(429, "Too many tries. Wait 10 minutes.")
    u = db.q("SELECT * FROM users WHERE email=? AND status='active'", (email,), one=True)
    if not u or not db.check_pw(body.get("password") or "", u["password_hash"]):
        FAILS[email].append(time.time())
        raise HTTPException(401, "Wrong email or password")
    _login(request, u)
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/api/invite/{token}")
def invite_info(token: str):
    u = db.q("SELECT name,email FROM users WHERE invite_token=? AND status='invited'", (token,), one=True)
    if not u:
        raise HTTPException(404, "This invite link is used or not valid.")
    return {**u, "google": config.google_ready()}


@app.post("/api/invite/{token}")
async def invite_accept(token: str, request: Request):
    body = await request.json()
    pw = body.get("password") or ""
    if len(pw) < 10:
        raise HTTPException(400, "Use at least 10 characters.")
    u = db.q("SELECT * FROM users WHERE invite_token=? AND status='invited'", (token,), one=True)
    if not u:
        raise HTTPException(404, "This invite link is used or not valid.")
    db.run("UPDATE users SET password_hash=?, status='active', invite_token=NULL WHERE id=?", (db.hash_pw(pw), u["id"]))
    _login(request, u)
    return {"ok": True}


@app.get("/auth/google/start")
def google_start(request: Request, mode: str = "signin", invite: str = ""):
    if not config.google_ready():
        return RedirectResponse("/login?err=Google+sign-in+is+not+set+up+yet")
    if mode == "connect" and not request.session.get("uid"):
        return RedirectResponse("/login")
    state = secrets.token_urlsafe(24)
    request.session["g_state"] = state
    request.session["g_mode"] = mode
    request.session["g_invite"] = invite
    return RedirectResponse(google.auth_url(state, connect=(mode == "connect")))


@app.get("/auth/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code or state != request.session.get("g_state"):
        return RedirectResponse("/login?err=Google+sign-in+was+cancelled")
    mode = request.session.get("g_mode")
    invite = request.session.get("g_invite")
    try:
        tok, info = google.exchange(code)
    except Exception:
        return RedirectResponse("/login?err=Google+did+not+accept+the+sign-in")
    email = (info.get("email") or "").lower()
    if not info.get("email_verified"):
        return RedirectResponse("/login?err=Google+email+is+not+verified")
    if mode == "connect":
        uid = request.session.get("uid")
        u = db.q("SELECT * FROM users WHERE id=?", (uid,), one=True)
        google.save_tokens(uid, tok, email)
        db.audit(u["company_id"], uid, "connected Gmail", email)
        return RedirectResponse("/app#/home?connected=1")
    u = db.q("SELECT * FROM users WHERE email=?", (email,), one=True)
    if invite and not u:
        return RedirectResponse("/login?err=Sign+in+with+the+same+Google+account+the+invite+was+sent+to")
    if not u or u["status"] == "disabled":
        return RedirectResponse("/login?err=" + "This+Google+account+has+no+access.+Ask+your+admin+for+an+invite")
    db.run("UPDATE users SET status='active', invite_token=NULL, google_sub=?, name=COALESCE(NULLIF(name,''),?) "
           "WHERE id=?", (info.get("sub"), info.get("name"), u["id"]))
    _login(request, u)
    return RedirectResponse("/app")


# ---------------- me / settings ----------------
@app.get("/api/me")
def me(u=Depends(current_user)):
    c = db.q("SELECT * FROM companies WHERE id=?", (u["company_id"],), one=True)
    g = google.connection(u["id"])
    return {"user": {k: u[k] for k in ("id", "name", "email", "role")}, "company": c, "app": config.APP_NAME,
            "gmail": g["email"] if g else None,
            "status": {"google": config.google_ready(), "ai": config.ai_ready(), "ai_model": config.AI_MODEL,
                       "whatsapp": config.whatsapp_ready(), "telegram": config.telegram_ready()},
            "users": db.q("SELECT id,name FROM users WHERE company_id=? AND status<>'disabled'", (u["company_id"],))}


@app.post("/api/gmail/disconnect")
def gmail_disconnect(u=Depends(current_user)):
    db.run("DELETE FROM google_tokens WHERE user_id=?", (u["id"],))
    return {"ok": True}


# ---------------- generic records ----------------
OBJ = {
    "leads": ["first_name", "last_name", "company", "title", "email", "phone", "source", "status", "rating",
              "notes", "telegram_chat_id", "owner_id"],
    "accounts": ["name", "industry", "website", "phone", "city", "annual_revenue", "owner_id"],
    "contacts": ["first_name", "last_name", "account_id", "email", "phone", "title", "telegram_chat_id", "owner_id"],
    "opportunities": ["name", "account_id", "contact_id", "amount", "stage", "close_date", "next_step", "owner_id"],
}
REQUIRED = {"leads": "last_name", "accounts": "name", "contacts": "last_name", "opportunities": "name"}
STAGES = {"Prospecting": 10, "Qualification": 25, "Proposal": 50, "Negotiation": 75, "Closed Won": 100,
          "Closed Lost": 0}
LEAD_STATUS = ["New", "Working", "Nurturing", "Qualified", "Unqualified", "Converted"]
SINGULAR = {"leads": "lead", "accounts": "account", "contacts": "contact", "opportunities": "opportunity"}


def _obj(name):
    if name not in OBJ:
        raise HTTPException(404, "Unknown object")
    return name


def _clean(obj, body):
    data = {k: (body[k] if body[k] != "" else None) for k in OBJ[obj] if k in body}
    for k in ("annual_revenue", "amount"):
        if data.get(k) is not None:
            try:
                data[k] = float(str(data[k]).replace(",", ""))
            except ValueError:
                raise HTTPException(400, f"{k.replace('_', ' ')} must be a number")
    for k in ("email",):
        if data.get(k):
            data[k] = data[k].strip().lower()
            if "@" not in data[k]:
                raise HTTPException(400, "Email looks wrong")
    if obj == "opportunities" and data.get("stage"):
        if data["stage"] not in STAGES:
            raise HTTPException(400, "Unknown stage")
        if data["stage"].startswith("Closed"):
            raise HTTPException(400, "Use Close Won / Close Lost so the reason is recorded")
        data["probability"] = STAGES[data["stage"]]
    if obj == "leads" and data.get("status"):
        if data["status"] not in LEAD_STATUS or data["status"] == "Converted":
            raise HTTPException(400, "Use Convert to convert a lead")
    return data


LIST_SQL = {
    "leads": "SELECT l.*, u.name owner FROM leads l LEFT JOIN users u ON u.id=l.owner_id WHERE l.company_id=?",
    "accounts": "SELECT a.*, u.name owner, (SELECT COUNT(*) FROM contacts c WHERE c.account_id=a.id) contacts_count, "
                "(SELECT COALESCE(SUM(amount),0) FROM opportunities o WHERE o.account_id=a.id AND o.stage NOT LIKE 'Closed%') open_amount "
                "FROM accounts a LEFT JOIN users u ON u.id=a.owner_id WHERE a.company_id=?",
    "contacts": "SELECT c.*, a.name account, u.name owner FROM contacts c LEFT JOIN accounts a ON a.id=c.account_id "
                "LEFT JOIN users u ON u.id=c.owner_id WHERE c.company_id=?",
    "opportunities": "SELECT o.*, a.name account, u.name owner FROM opportunities o LEFT JOIN accounts a ON a.id=o.account_id "
                     "LEFT JOIN users u ON u.id=o.owner_id WHERE o.company_id=?",
}
SEARCH = {"leads": "(l.first_name||' '||l.last_name||' '||COALESCE(l.company,'')||' '||COALESCE(l.email,''))",
          "accounts": "(a.name||' '||COALESCE(a.city,'')||' '||COALESCE(a.industry,''))",
          "contacts": "(c.first_name||' '||c.last_name||' '||COALESCE(c.email,'')||' '||COALESCE(a.name,''))",
          "opportunities": "(o.name||' '||COALESCE(a.name,''))"}
FILTER = {"leads": "l.status", "opportunities": "o.stage"}


def list_records(obj: str, q: str = "", filter: str = "", u=Depends(current_user)):
    obj = _obj(obj)
    sql, args = LIST_SQL[obj], [u["company_id"]]
    if q:
        sql += f" AND {SEARCH[obj]} LIKE ?"
        args.append(f"%{q}%")
    if filter == "mine":
        sql += f" AND {SEARCH[obj][1]}.owner_id=?"
        args.append(u["id"])
    elif filter == "open" and obj == "opportunities":
        sql += " AND o.stage NOT LIKE 'Closed%'"
    elif filter == "open" and obj == "leads":
        sql += " AND l.status NOT IN ('Converted','Unqualified')"
    elif filter and obj in FILTER:
        sql += f" AND {FILTER[obj]}=?"
        args.append(filter)
    sql += " ORDER BY " + SEARCH[obj][1] + ".id DESC LIMIT 500"
    return db.q(sql, args)


async def create_record(obj: str, request: Request, bg: BackgroundTasks, u=Depends(current_user)):
    obj = _obj(obj)
    body = await request.json()
    data = _clean(obj, body)
    if not data.get(REQUIRED[obj]):
        raise HTTPException(400, f"{REQUIRED[obj].replace('_', ' ').capitalize()} is required")
    if obj == "leads":
        data.pop("status", None)
    data.update(company_id=u["company_id"], created_at=db.now())
    data.setdefault("owner_id", u["id"])
    if obj == "opportunities":
        data.setdefault("stage", "Prospecting")
        data["probability"] = STAGES[data["stage"]]
    rid = db.insert(obj, data)
    db.audit(u["company_id"], u["id"], f"created {SINGULAR[obj]}", str(rid))
    if obj == "leads":
        bg.add_task(automation.on_new_lead, rid)
    return {"id": rid}


def _get(obj, rid, cid):
    r = db.q(LIST_SQL[obj] + f" AND {SEARCH[obj][1]}.id=?", (cid, rid), one=True)
    if not r:
        raise HTTPException(404, "Not found")
    return r


def _timeline(cid, rtype, rid):
    rels = [(rtype, rid)]
    if rtype == "account":
        rels += [("contact", c["id"]) for c in db.q("SELECT id FROM contacts WHERE account_id=?", (rid,))]
        rels += [("opportunity", o["id"]) for o in db.q("SELECT id FROM opportunities WHERE account_id=?", (rid,))]
    if rtype == "contact":
        l = db.q("SELECT id FROM leads WHERE converted_contact_id=?", (rid,), one=True)
        if l:
            rels.append(("lead", l["id"]))
    if rtype == "opportunity":
        l = db.q("SELECT id FROM leads WHERE converted_opportunity_id=?", (rid,), one=True)
        if l:
            rels.append(("lead", l["id"]))
    where = " OR ".join("(related_type=? AND related_id=?)" for _ in rels)
    args = [x for pair in rels for x in pair]
    return db.q(f"SELECT a.*, u.name by_name FROM activities a LEFT JOIN users u ON u.id=a.created_by "
                f"WHERE a.company_id=? AND ({where}) ORDER BY a.id DESC", [cid, *args])


def get_record(obj: str, rid: int, u=Depends(current_user)):
    obj = _obj(obj)
    cid = u["company_id"]
    r = _get(obj, rid, cid)
    rel = {}
    if obj == "accounts":
        rel["contacts"] = db.q("SELECT * FROM contacts WHERE account_id=? AND company_id=?", (rid, cid))
        rel["opportunities"] = db.q("SELECT * FROM opportunities WHERE account_id=? AND company_id=?", (rid, cid))
    if obj == "contacts":
        rel["opportunities"] = db.q("SELECT * FROM opportunities WHERE contact_id=? AND company_id=?", (rid, cid))
    if obj == "opportunities" and r.get("contact_id"):
        rel["contact"] = db.q("SELECT * FROM contacts WHERE id=?", (r["contact_id"],), one=True)
    return {"record": r, "related": rel, "activities": _timeline(cid, SINGULAR[obj], rid)}


async def update_record(obj: str, rid: int, request: Request, u=Depends(current_user)):
    obj = _obj(obj)
    cur = _get(obj, rid, u["company_id"])
    data = _clean(obj, await request.json())
    # Stage/status only move through their own actions once closed or converted (Reopen / Convert).
    if obj == "opportunities" and ((cur["stage"] or "").startswith("Closed") or data.get("stage") is None):
        data.pop("stage", None), data.pop("probability", None)
    if obj == "leads" and (cur["status"] == "Converted" or data.get("status") is None):
        data.pop("status", None)
    db.update(obj, rid, u["company_id"], data)
    db.audit(u["company_id"], u["id"], f"updated {SINGULAR[obj]}", f"{rid}: {', '.join(data)}")
    return {"ok": True}


def delete_record(obj: str, rid: int, u=Depends(current_user)):
    obj = _obj(obj)
    _get(obj, rid, u["company_id"])
    db.run(f"DELETE FROM {obj} WHERE id=? AND company_id=?", (rid, u["company_id"]))
    db.run("DELETE FROM activities WHERE related_type=? AND related_id=? AND company_id=?",
           (SINGULAR[obj], rid, u["company_id"]))
    db.audit(u["company_id"], u["id"], f"deleted {SINGULAR[obj]}", str(rid))
    return {"ok": True}


# ---------------- lead convert / opportunity close ----------------
@app.post("/api/leads/{rid}/convert")
async def convert_lead(rid: int, request: Request, u=Depends(current_user)):
    cid = u["company_id"]
    lead = _get("leads", rid, cid)
    if lead["status"] == "Converted":
        raise HTTPException(400, "Already converted")
    body = await request.json()
    acc_name = (body.get("account_name") or lead["company"] or f"{lead['first_name'] or ''} {lead['last_name']}").strip()
    acc = db.q("SELECT id FROM accounts WHERE company_id=? AND lower(name)=lower(?)", (cid, acc_name), one=True)
    acc_id = acc["id"] if acc else db.insert("accounts", {"company_id": cid, "name": acc_name, "phone": lead["phone"],
                                                          "owner_id": lead["owner_id"], "created_at": db.now()})
    con_id = db.insert("contacts", {"company_id": cid, "account_id": acc_id, "first_name": lead["first_name"],
                                    "last_name": lead["last_name"], "email": lead["email"], "phone": lead["phone"],
                                    "title": lead["title"], "telegram_chat_id": lead["telegram_chat_id"],
                                    "owner_id": lead["owner_id"], "created_at": db.now()})
    opp_id = None
    if body.get("create_opportunity", True):
        amount = float(str(body.get("amount") or 0).replace(",", "") or 0)
        opp_id = db.insert("opportunities", {
            "company_id": cid, "name": body.get("opportunity_name") or f"{acc_name} - New deal",
            "account_id": acc_id, "contact_id": con_id, "amount": amount, "stage": "Qualification",
            "probability": STAGES["Qualification"], "close_date": body.get("close_date"),
            "owner_id": lead["owner_id"], "created_at": db.now()})
    db.update("leads", rid, cid, {"status": "Converted", "converted_account_id": acc_id,
                                  "converted_contact_id": con_id, "converted_opportunity_id": opp_id})
    db.run("UPDATE activities SET status='done' WHERE related_type='lead' AND related_id=? AND type='task' "
           "AND status='open' AND by_ai=1", (rid,))
    db.audit(cid, u["id"], "converted lead", str(rid))
    return {"account_id": acc_id, "contact_id": con_id, "opportunity_id": opp_id}


@app.post("/api/opportunities/{rid}/close")
async def close_opp(rid: int, request: Request, u=Depends(current_user)):
    cid = u["company_id"]
    _get("opportunities", rid, cid)
    body = await request.json()
    won = bool(body.get("won"))
    reason = (body.get("reason") or "").strip()
    if not won and not reason:
        raise HTTPException(400, "Pick why the deal was lost")
    data = {"stage": "Closed Won" if won else "Closed Lost", "probability": 100 if won else 0,
            "loss_reason": None if won else reason, "closed_at": db.now()}
    if body.get("amount") not in (None, ""):
        data["amount"] = float(str(body["amount"]).replace(",", ""))
    db.update("opportunities", rid, cid, data)
    db.audit(cid, u["id"], "closed won" if won else "closed lost", f"{rid} {reason}")
    return {"ok": True}


@app.post("/api/opportunities/{rid}/reopen")
def reopen_opp(rid: int, u=Depends(current_user)):
    _get("opportunities", rid, u["company_id"])
    db.update("opportunities", rid, u["company_id"], {"stage": "Negotiation", "probability": 75,
                                                      "loss_reason": None, "closed_at": None})
    return {"ok": True}


# ---------------- activities ----------------
def _related(cid, rtype, rid):
    table = {"lead": "leads", "account": "accounts", "contact": "contacts", "opportunity": "opportunities"}.get(rtype)
    if not table:
        raise HTTPException(400, "Bad related record")
    r = db.q(f"SELECT * FROM {table} WHERE id=? AND company_id=?", (rid, cid), one=True)
    if not r:
        raise HTTPException(404, "Related record not found")
    if rtype == "opportunity" and r.get("contact_id"):
        c = db.q("SELECT * FROM contacts WHERE id=?", (r["contact_id"],), one=True) or {}
        r = {**r, "email": c.get("email"), "phone": c.get("phone"), "telegram_chat_id": c.get("telegram_chat_id"),
             "first_name": c.get("first_name"), "person": f"{c.get('first_name') or ''} {c.get('last_name') or ''}"}
    if rtype == "account":
        c = db.q("SELECT * FROM contacts WHERE account_id=? ORDER BY id LIMIT 1", (rid,), one=True) or {}
        r = {**r, "email": c.get("email"), "telegram_chat_id": c.get("telegram_chat_id"),
             "phone": r.get("phone") or c.get("phone")}
    return r


@app.get("/api/activities/list")
def list_activities(type: str = "", status: str = "", mine: int = 0, u=Depends(current_user)):
    sql = ("SELECT a.*, u.name by_name FROM activities a LEFT JOIN users u ON u.id=a.created_by "
           "WHERE a.company_id=?")
    args = [u["company_id"]]
    if type:
        sql += " AND a.type=?"
        args.append(type)
    if status:
        sql += " AND a.status=?"
        args.append(status)
    sql += " ORDER BY CASE WHEN a.due_at IS NULL THEN 1 ELSE 0 END, a.due_at, a.id DESC LIMIT 300"
    rows = db.q(sql, args)
    return [{**r, "related_name": _name(r["related_type"], r["related_id"])} for r in rows]


def _name(rtype, rid):
    if rtype in ("lead", "contact"):
        r = db.q(f"SELECT first_name, last_name FROM {rtype}s WHERE id=?", (rid,), one=True)
        return f"{r['first_name'] or ''} {r['last_name']}".strip() if r else ""
    if rtype == "account":
        r = db.q("SELECT name FROM accounts WHERE id=?", (rid,), one=True)
    elif rtype == "opportunity":
        r = db.q("SELECT name FROM opportunities WHERE id=?", (rid,), one=True)
    else:
        return ""
    return r["name"] if r else ""


@app.post("/api/activities")
async def create_activity(request: Request, u=Depends(current_user)):
    b = await request.json()
    cid = u["company_id"]
    typ = b.get("type")
    rtype, rid = b.get("related_type"), int(b.get("related_id") or 0)
    rec = _related(cid, rtype, rid)
    subject = (b.get("subject") or "").strip()
    body = (b.get("body") or "").strip()
    status, detail, link, sent_ok = "done", "", None, None
    if typ == "email":
        if not subject or not body:
            raise HTTPException(400, "Subject and message are needed")
        to = (b.get("to") or rec.get("email") or "").strip()
        sent_ok, detail = await run_in_threadpool(google.send_mail, u["id"], to, subject, body, u["name"])
        status = "sent" if sent_ok else "not_sent"
    elif typ == "whatsapp":
        if not body:
            raise HTTPException(400, "Write a message")
        sent_ok, detail = await run_in_threadpool(channels.whatsapp, rec.get("phone"), body)
        status, subject = ("sent" if sent_ok else "not_sent"), "WhatsApp message"
    elif typ == "telegram":
        if not body:
            raise HTTPException(400, "Write a message")
        sent_ok, detail = await run_in_threadpool(channels.telegram, rec.get("telegram_chat_id"), body)
        status, subject = ("sent" if sent_ok else "not_sent"), "Telegram message"
    elif typ == "task":
        if not subject:
            raise HTTPException(400, "Give the task a name")
        status = "open"
    elif typ == "meeting":
        if not b.get("due_at"):
            raise HTTPException(400, "Pick a date and time")
        subject = subject or f"Meeting with {rec.get('first_name') or rec.get('name') or ''}".strip()
        sent_ok, out = await run_in_threadpool(google.create_meet, u["id"], subject, b["due_at"],
                                               int(b.get("minutes") or 30), b.get("to") or rec.get("email"), body)
        link, detail, status = (out, "Google Meet invite sent", "scheduled") if sent_ok else (None, out, "scheduled")
    elif typ in ("call", "note"):
        if not body and not subject:
            raise HTTPException(400, "Write what happened")
        subject = subject or ("Call" if typ == "call" else "Note")
    else:
        raise HTTPException(400, "Unknown activity type")
    senti = await run_in_threadpool(ai.sentiment, body) if typ in ("call", "note") and body else None
    aid = automation.log(cid, typ, subject, body, rtype, rid, status, detail, 0, u["id"], b.get("due_at"), senti, link)
    if typ in ("email", "whatsapp", "telegram", "call", "meeting") and rtype == "lead":
        db.update("leads", rid, cid, {"last_contacted_at": db.now()})
    if typ == "call" and rtype == "lead" and b.get("replied"):
        db.update("leads", rid, cid, {"replied": 1, "status": "Working"})
    return {"id": aid, "status": status, "detail": detail, "meet_link": link}


@app.patch("/api/activities/{aid:int}")
async def update_activity(aid: int, request: Request, u=Depends(current_user)):
    b = await request.json()
    data = {k: b[k] for k in ("status", "subject", "body", "due_at") if k in b}
    if data.get("status") and data["status"] not in ("open", "done", "scheduled"):
        raise HTTPException(400, "Bad status")
    db.update("activities", aid, u["company_id"], data)
    return {"ok": True}


@app.delete("/api/activities/{aid:int}")
def delete_activity(aid: int, u=Depends(current_user)):
    db.run("DELETE FROM activities WHERE id=? AND company_id=?", (aid, u["company_id"]))
    return {"ok": True}


@app.post("/api/activities/{aid}/notes")
async def meeting_notes(aid: int, request: Request, u=Depends(current_user)):
    cid = u["company_id"]
    a = db.q("SELECT * FROM activities WHERE id=? AND company_id=?", (aid, cid), one=True)
    if not a:
        raise HTTPException(404, "Not found")
    text = ((await request.json()).get("transcript") or "").strip()
    if len(text) < 20:
        raise HTTPException(400, "Paste the transcript or your rough notes (a few lines at least)")
    if not ai.ready():
        db.update("activities", aid, cid, {"body": text, "status": "done"})
        return {"summary": text, "action_items": [], "ai": False}
    rec = _related(cid, a["related_type"], a["related_id"])
    try:
        n = await run_in_threadpool(ai.meeting_notes, text, {"meeting": a["subject"], "with": rec})
    except Exception as e:
        raise HTTPException(502, f"Claude could not read the notes: {e}")
    body = n["summary"] + ("\n\nAction items:\n- " + "\n- ".join(n["action_items"]) if n["action_items"] else "")
    db.update("activities", aid, cid, {"body": body, "status": "done", "sentiment": n["sentiment"],
                                       "detail": "Interested" if n["interested"] else "Not clearly interested"})
    for item in n["action_items"]:
        automation.log(cid, "task", item[:140], "From meeting notes", a["related_type"], a["related_id"], "open",
                       "", 1, None, None)
    if a["related_type"] == "lead" and n["interested"]:
        db.update("leads", a["related_id"], cid, {"status": "Qualified", "replied": 1})
    return {**n, "ai": True}


# ---------------- AI ----------------
@app.post("/api/ai/draft")
async def ai_draft(request: Request, u=Depends(current_user)):
    b = await request.json()
    rec = _related(u["company_id"], b.get("related_type"), int(b.get("related_id") or 0))
    if not ai.ready():
        raise HTTPException(400, "Claude key not set. Admin: run ./set-keys.sh and add ANTHROPIC_API_KEY.")
    comp = db.q("SELECT name FROM companies WHERE id=?", (u["company_id"],), one=True)["name"]
    safe = {k: v for k, v in rec.items() if k not in ("company_id", "owner_id")}
    try:
        s, body = await run_in_threadpool(ai.draft_email, comp, u["name"], safe, b.get("instruction", ""))
    except Exception as e:
        raise HTTPException(502, f"Claude error: {e}")
    return {"subject": s, "body": body}


@app.post("/api/ai/ask")
async def ai_ask(request: Request, u=Depends(current_user)):
    question = ((await request.json()).get("question") or "").strip()
    if not question:
        raise HTTPException(400, "Type a question")
    if not ai.ready():
        raise HTTPException(400, "Claude key not set. Admin: run ./set-keys.sh and add ANTHROPIC_API_KEY.")
    cid = u["company_id"]
    data = {
        "today": date.today().isoformat(),
        "open_leads": db.q("SELECT first_name,last_name,company,status,rating,score,source,followups_sent,replied,"
                           "created_at FROM leads WHERE company_id=? AND status NOT IN ('Converted','Unqualified') "
                           "ORDER BY id DESC LIMIT 80", (cid,)),
        "opportunities": db.q("SELECT o.name,a.name account,amount,stage,close_date,loss_reason,closed_at FROM "
                              "opportunities o LEFT JOIN accounts a ON a.id=o.account_id WHERE o.company_id=? "
                              "ORDER BY o.id DESC LIMIT 120", (cid,)),
        "open_tasks": db.q("SELECT subject,due_at,related_type FROM activities WHERE company_id=? AND type='task' "
                           "AND status='open' LIMIT 60", (cid,)),
        "recent_negative": db.q("SELECT subject,body,created_at FROM activities WHERE company_id=? AND "
                                "sentiment='negative' ORDER BY id DESC LIMIT 20", (cid,)),
    }
    try:
        return {"answer": await run_in_threadpool(ai.answer, question, data)}
    except Exception as e:
        raise HTTPException(502, f"Claude error: {e}")


# ---------------- home / search / reports ----------------
@app.get("/api/home/summary")
def home(u=Depends(current_user)):
    cid = u["company_id"]
    month = date.today().strftime("%Y-%m")
    one = lambda sql, *a: list(db.q(sql, (cid, *a), one=True).values())[0] or 0
    return {
        "open_leads": one("SELECT COUNT(*) FROM leads WHERE company_id=? AND status NOT IN ('Converted','Unqualified')"),
        "new_leads_7d": one("SELECT COUNT(*) FROM leads WHERE company_id=? AND created_at>=date('now','-7 day')"),
        "pipeline": one("SELECT SUM(amount) FROM opportunities WHERE company_id=? AND stage NOT LIKE 'Closed%'"),
        "won_month": one("SELECT SUM(amount) FROM opportunities WHERE company_id=? AND stage='Closed Won' AND "
                         "substr(COALESCE(closed_at,close_date),1,7)=?", month),
        "overdue": one("SELECT COUNT(*) FROM activities WHERE company_id=? AND type='task' AND status='open' AND "
                       "due_at<?", datetime.now().strftime("%Y-%m-%dT%H:%M")),
        "stages": db.q("SELECT stage, COUNT(*) n, COALESCE(SUM(amount),0) amount FROM opportunities WHERE company_id=? "
                       "AND stage NOT LIKE 'Closed%' GROUP BY stage", (cid,)),
        "tasks": [{**t, "related_name": _name(t["related_type"], t["related_id"])} for t in db.q(
            "SELECT * FROM activities WHERE company_id=? AND type='task' AND status='open' ORDER BY "
            "CASE WHEN due_at IS NULL THEN 1 ELSE 0 END, due_at LIMIT 8", (cid,))],
        "meetings": [{**t, "related_name": _name(t["related_type"], t["related_id"])} for t in db.q(
            "SELECT * FROM activities WHERE company_id=? AND type='meeting' AND status='scheduled' ORDER BY due_at "
            "LIMIT 5", (cid,))],
        "auto": [{**t, "related_name": _name(t["related_type"], t["related_id"])} for t in db.q(
            "SELECT * FROM activities WHERE company_id=? AND by_ai=1 ORDER BY id DESC LIMIT 8", (cid,))],
        "recent_leads": db.q("SELECT id,first_name,last_name,company,status,rating,score,source FROM leads "
                             "WHERE company_id=? ORDER BY id DESC LIMIT 6", (cid,)),
    }


@app.get("/api/search/all")
def search(q: str = "", u=Depends(current_user)):
    if len(q.strip()) < 2:
        return []
    out = []
    for obj in OBJ:
        for r in list_records(obj, q.strip(), "", u)[:5]:
            name = r.get("name") or f"{r.get('first_name') or ''} {r.get('last_name')}".strip()
            out.append({"obj": obj, "id": r["id"], "name": name,
                        "sub": r.get("company") or r.get("account") or r.get("city") or ""})
    return out


@app.get("/api/reports/fy")
def report(fy: int = 0, u=Depends(current_user)):
    cid = u["company_id"]
    today = date.today()
    fy = fy or (today.year if today.month >= 4 else today.year - 1)
    start, end = f"{fy}-04-01", f"{fy + 1}-04-01"
    closed = "substr(COALESCE(closed_at,close_date),1,10)"
    won = db.q(f"SELECT amount, {closed} d FROM opportunities WHERE company_id=? AND stage='Closed Won' "
               f"AND {closed}>=? AND {closed}<?", (cid, start, end))
    lost = db.q(f"SELECT amount, loss_reason FROM opportunities WHERE company_id=? AND stage='Closed Lost' "
                f"AND {closed}>=? AND {closed}<?", (cid, start, end))
    exp = db.q("SELECT * FROM expenses WHERE company_id=? AND date>=? AND date<? ORDER BY date DESC", (cid, start, end))
    months = [0.0] * 12
    costs = [0.0] * 12
    for w in won:
        m = int(w["d"][5:7])
        months[(m - 4) % 12] += w["amount"] or 0
    for e in exp:
        m = int(e["date"][5:7])
        costs[(m - 4) % 12] += e["amount"] or 0
    reasons = defaultdict(int)
    for l in lost:
        reasons[l["loss_reason"] or "Other"] += 1
    revenue, cost = sum(months), sum(costs)
    senti = db.q("SELECT sentiment, COUNT(*) n FROM activities WHERE company_id=? AND sentiment IS NOT NULL AND "
                 "created_at>=? AND created_at<? GROUP BY sentiment", (cid, start, end))
    return {
        "fy": fy, "label": f"FY {fy}-{str(fy + 1)[2:]}", "revenue": revenue, "cost": cost, "profit": revenue - cost,
        "won": len(won), "lost": len(lost), "lost_amount": sum(l["amount"] or 0 for l in lost),
        "win_rate": round(100 * len(won) / (len(won) + len(lost)), 1) if (won or lost) else 0,
        "months": months, "costs": costs,
        "reasons": sorted(reasons.items(), key=lambda x: -x[1]),
        "sources": db.q("SELECT COALESCE(source,'Other') source, COUNT(*) n, SUM(status='Converted') converted "
                        "FROM leads WHERE company_id=? AND created_at>=? AND created_at<? GROUP BY 1 ORDER BY n DESC",
                        (cid, start, end)),
        "pipeline": db.q("SELECT stage, COUNT(*) n, COALESCE(SUM(amount),0) amount FROM opportunities WHERE "
                         "company_id=? AND stage NOT LIKE 'Closed%' GROUP BY stage", (cid,)),
        "sentiment": {s["sentiment"]: s["n"] for s in senti},
        "negative": [{**n, "related_name": _name(n["related_type"], n["related_id"])} for n in db.q(
            "SELECT * FROM activities WHERE company_id=? AND sentiment='negative' AND created_at>=? AND created_at<? "
            "ORDER BY id DESC LIMIT 10", (cid, start, end))],
        "expenses": exp,
    }


@app.post("/api/expenses/add")
async def add_expense(request: Request, u=Depends(current_user)):
    b = await request.json()
    try:
        amount = float(str(b.get("amount")).replace(",", ""))
        datetime.strptime(b.get("date", ""), "%Y-%m-%d")
    except (ValueError, TypeError):
        raise HTTPException(400, "Enter a date and an amount")
    return {"id": db.insert("expenses", {"company_id": u["company_id"], "date": b["date"],
                                         "category": b.get("category") or "Other", "amount": amount,
                                         "note": b.get("note")})}


@app.delete("/api/expenses/{eid:int}")
def del_expense(eid: int, u=Depends(current_user)):
    db.run("DELETE FROM expenses WHERE id=? AND company_id=?", (eid, u["company_id"]))
    return {"ok": True}


# ---------------- admin / setup ----------------
@app.get("/api/admin/users")
def users(u=Depends(admin_user)):
    rows = db.q("SELECT u.id,u.name,u.email,u.role,u.status,u.invite_token,u.last_login,u.created_at,g.email gmail "
                "FROM users u LEFT JOIN google_tokens g ON g.user_id=u.id WHERE u.company_id=? ORDER BY u.id",
                (u["company_id"],))
    for r in rows:
        tok = r.pop("invite_token")
        r["invite_link"] = f"{config.BASE_URL}/invite/{tok}" if tok else None
    return rows


@app.post("/api/admin/users")
async def invite(request: Request, u=Depends(admin_user)):
    b = await request.json()
    email = (b.get("email") or "").strip().lower()
    if "@" not in email or not (b.get("name") or "").strip():
        raise HTTPException(400, "Name and a valid email are needed")
    if db.q("SELECT id FROM users WHERE email=?", (email,), one=True):
        raise HTTPException(400, "This email already has an account")
    role = "admin" if b.get("role") == "admin" else "user"
    tok = secrets.token_urlsafe(24)
    uid = db.insert("users", {"company_id": u["company_id"], "name": b["name"].strip(), "email": email, "role": role,
                              "status": "invited", "invite_token": tok, "created_at": db.now()})
    link = f"{config.BASE_URL}/invite/{tok}"
    comp = db.q("SELECT name FROM companies WHERE id=?", (u["company_id"],), one=True)["name"]
    ok, detail = await run_in_threadpool(
        google.send_mail, u["id"], email, f"You're invited to {comp} on {config.APP_NAME}",
        f"Hi {b['name'].strip().split()[0]},\n\n{u['name']} has added you to {comp} on {config.APP_NAME}.\n\n"
        f"Open this link and continue with your Google account (no password needed), or set a password:\n{link}\n\n"
        f"Thank you so much,\nThe {config.APP_NAME} team", config.APP_NAME)
    db.audit(u["company_id"], u["id"], "invited user", email)
    return {"id": uid, "invite_link": link, "emailed": ok, "detail": detail}


@app.patch("/api/admin/users/{uid:int}")
async def edit_user(uid: int, request: Request, u=Depends(admin_user)):
    b = await request.json()
    if uid == u["id"] and (b.get("status") == "disabled" or b.get("role") == "user"):
        raise HTTPException(400, "You cannot remove your own admin access")
    data = {}
    if b.get("role") in ("admin", "user"):
        data["role"] = b["role"]
    if b.get("status") in ("active", "disabled"):
        data["status"] = b["status"]
    db.update("users", uid, u["company_id"], data)
    db.audit(u["company_id"], u["id"], "changed user", f"{uid} {data}")
    return {"ok": True}


@app.get("/api/admin/settings")
def get_settings(u=Depends(admin_user)):
    return {k: db.get_setting(u["company_id"], k) for k in db.DEFAULT_SETTINGS}


@app.put("/api/admin/settings")
async def put_settings(request: Request, u=Depends(admin_user)):
    b = await request.json()
    for k in db.DEFAULT_SETTINGS:
        if k in b:
            db.set_setting(u["company_id"], k, b[k])
    if b.get("company_name"):
        db.run("UPDATE companies SET name=? WHERE id=?", (b["company_name"].strip(), u["company_id"]))
    db.audit(u["company_id"], u["id"], "changed settings")
    return {"ok": True}


@app.post("/api/admin/followups/run")
async def run_now(u=Depends(admin_user)):
    return await run_in_threadpool(automation.run_followups, u["company_id"])


@app.get("/api/admin/audit")
def audit_log(u=Depends(admin_user)):
    return db.q("SELECT a.*, u.name by_name FROM audit a LEFT JOIN users u ON u.id=a.user_id WHERE a.company_id=? "
                "ORDER BY a.id DESC LIMIT 200", (u["company_id"],))


@app.post("/api/admin/demo")
def demo_load(u=Depends(admin_user)):
    seed.load(u["company_id"], u["id"])
    return {"ok": True}


@app.delete("/api/admin/demo")
def demo_clear(u=Depends(admin_user)):
    seed.clear(u["company_id"])
    return {"ok": True}


@app.exception_handler(HTTPException)
async def http_err(request: Request, exc: HTTPException):
    if exc.status_code == 401 and not request.url.path.startswith("/api"):
        return RedirectResponse("/login")
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


# Generic object routes are registered last so specific routes above win.
app.add_api_route("/api/{obj}", list_records, methods=["GET"])
app.add_api_route("/api/{obj}", create_record, methods=["POST"])
app.add_api_route("/api/{obj}/{rid:int}", get_record, methods=["GET"])
app.add_api_route("/api/{obj}/{rid:int}", update_record, methods=["PATCH"])
app.add_api_route("/api/{obj}/{rid:int}", delete_record, methods=["DELETE"])
