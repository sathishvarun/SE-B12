"""Kanakku web server (FastAPI)."""
import io
import json
import re
import secrets
import shutil
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import agents, assistant, books, config, db, files, help as helpbot, mailer, money, money_agents, security

BASE = config.BASE_DIR
TEMPLATES = BASE / "templates"

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


class ApiError(Exception):
    def __init__(self, status: int, msg: str):
        self.status, self.msg = status, msg


async def _api_error(_, e: ApiError):
    return JSONResponse({"error": e.msg}, status_code=e.status)


async def _any_error(_, e: Exception):
    db.log_security("server_error", type(e).__name__)
    return JSONResponse({"error": "Something went wrong on our side. Please try again."}, status_code=500)


# ---------------- startup ----------------

def ensure_accounts() -> None:
    now = time.time()
    if config.ADMIN_PASSWORD and not db.one("SELECT id FROM users WHERE email=?", (config.ADMIN_EMAIL,)):
        db.run("INSERT INTO users(email,name,pw_hash,role,created_at,consent_at) VALUES(?,?,?,?,?,?)",
               (config.ADMIN_EMAIL, "Admin", security.hash_pw(config.ADMIN_PASSWORD), "admin", now, now))
    if not db.one("SELECT id FROM users WHERE email=?", (config.DEMO_EMAIL,)):
        uid = db.run("INSERT INTO users(email,name,business,city,pw_hash,role,created_at,consent_at) "
                     "VALUES(?,?,?,?,?,?,?,?)",
                     (config.DEMO_EMAIL, "Murugan", "Sri Murugan Stores", "Coimbatore",
                      security.hash_pw(config.DEMO_PASSWORD), "user", now, now))
        add_samples(uid)
        add_money_samples(uid)


def add_samples(uid: int) -> None:
    for name in ("sri_murugan_stores_sales.csv",):
        raw = (BASE / "samples" / name).read_bytes()
        info = files.check_and_store(raw, name, 50, 10**6)
        db.run("INSERT INTO files(user_id,orig_name,stored_name,size,n_rows,n_cols,columns_json,created_at) "
               "VALUES(?,?,?,?,?,?,?,?)", (uid, name, info["stored_name"], info["size"], info["n_rows"],
                                          info["n_cols"], db.dumps(info["columns"]), time.time()))


def add_money_samples(uid: int) -> None:
    """Demo shop: three months of made-up PhonePe, Google Pay, Paytm and bank statements."""
    sources = [("phonepe_statement_sample.pdf", "pdf"), ("gpay_statement_sample.pdf", "pdf"),
               ("bank_statement_sample.csv", "csv"), ("paytm_statement_sample.xlsx", "xlsx")]
    for name, ext in sources:
        raw = (BASE / "samples" / name).read_bytes()
        if ext == "pdf":
            txs, src = money.parse_upi_pdf_text(money.pdf_text(raw))
        else:
            df = money.read_table(raw, ext)
            cols = [str(c) for c in df.columns]
            src = money.detect_table_source(cols, name)
            txs = money.parse_table(df, money.guess_mapping(cols), src)
        imp = db.run("INSERT INTO money_imports(user_id,ts,source,file_kind,added,dupes,status) VALUES(?,?,?,?,?,?,?)",
                     (uid, time.time(), src, ext.upper(), 0, 0, "done"))
        r = money.save_transactions(uid, imp, txs, [])
        db.run("UPDATE money_imports SET added=?, dupes=? WHERE id=?", (r["added"], r["dupes"], imp))
    db.run("INSERT OR REPLACE INTO budgets(user_id,category,monthly_limit) VALUES(?,?,?)", (uid, "Food delivery", 8000))
    db.run("INSERT OR REPLACE INTO budgets(user_id,category,monthly_limit) VALUES(?,?,?)", (uid, "Shopping", 5000))


def retention_sweep() -> int:
    """Delete files (and their questions) older than the retention period. Demo samples are re-added."""
    cutoff = time.time() - db.setting("retention_days") * 86400
    old = db.q("SELECT * FROM files WHERE created_at < ?", (cutoff,))
    for f in old:
        delete_file_row(f)
    db.run("DELETE FROM runs WHERE created_at < ?", (cutoff,))
    mdays = db.setting("money_retention_days")
    db.run("DELETE FROM transactions WHERE date < date('now', ?)", (f"-{mdays} days",))
    db.run("DELETE FROM money_imports WHERE ts < ?", (time.time() - mdays * 86400,))
    db.run("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
    db.run("DELETE FROM security_log WHERE ts < ?", (time.time() - 180 * 86400,))
    demo = db.one("SELECT id FROM users WHERE email=?", (config.DEMO_EMAIL,))
    if demo and not db.one("SELECT id FROM files WHERE user_id=? AND kind='upload'", (demo["id"],)):
        add_samples(demo["id"])
    if demo and not db.one("SELECT id FROM transactions WHERE user_id=?", (demo["id"],)):
        add_money_samples(demo["id"])
    if demo:
        books.seed_demo(demo["id"])
    return len(old)


def _retention_loop():
    while True:
        time.sleep(3600)
        try:
            retention_sweep()
        except Exception:
            pass


def startup():
    if config.APP_ENV == "production":
        problems = config.production_problems()
        if problems:
            print("Kanakku refuses to start in production:\n - " + "\n - ".join(problems), file=sys.stderr)
            raise SystemExit(1)
    db.init()
    books.init()
    assistant.init()
    ensure_accounts()
    retention_sweep()
    tidy_old_samples()
    adm = db.one("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1")
    if adm and db.one("SELECT value FROM settings WHERE key='admin_samples'") and \
            db.one("SELECT value FROM settings WHERE key='admin_samples'")["value"] == "1":
        books.seed_demo(adm["id"])
    flag = db.one("SELECT value FROM settings WHERE key='admin_samples'")
    if adm and not flag and config.APP_ENV != "production":
        load_admin_samples(adm["id"])
    db.run("UPDATE runs SET status='failed', error='Server restarted during this run. Press Re-run.' "
           "WHERE status IN ('queued','running')")
    threading.Thread(target=_retention_loop, daemon=True).start()


@asynccontextmanager
async def lifespan(_app):
    startup()
    yield


app = FastAPI(title="Kanakku", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
app.add_exception_handler(ApiError, _api_error)
app.add_exception_handler(Exception, _any_error)


# ---------------- middleware: security headers + CSRF ----------------

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self' https://accounts.google.com")


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and path.startswith("/api/"):
        user, csrf = security.session_user(request.cookies.get(security.COOKIE))
        pre_auth = path in ("/api/auth/login", "/api/auth/signup", "/api/auth/demo", "/api/help", "/api/help/handover", "/api/sales")
        allowed = []
        if user:
            allowed.append(csrf)
        if not user or pre_auth:
            allowed.append(request.cookies.get(security.CSRF_COOKIE))
        sent = request.headers.get("x-csrf-token")
        if not any(security.csrf_ok(a, sent) for a in allowed):
            return JSONResponse({"error": "Your session expired. Refresh the page and try again."}, 403)
        if not security.rate_ok("ip:" + client_ip(request), 120, 60):
            return JSONResponse({"error": "Too many requests. Wait a minute."}, 429)
    resp = await call_next(request)
    h = resp.headers
    h["Content-Security-Policy"] = CSP
    h["X-Frame-Options"] = "DENY"
    h["X-Content-Type-Options"] = "nosniff"
    h["Referrer-Policy"] = "strict-origin-when-cross-origin"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    h["Cross-Origin-Opener-Policy"] = "same-origin"
    if config.SECURE_COOKIES:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if path.startswith("/api/"):
        h["Cache-Control"] = "no-store"
    elif path.startswith("/static/"):
        h["Cache-Control"] = "no-cache"
    return resp


def client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown") or "unknown"


def current(request: Request, admin: bool = False):
    user, _ = security.session_user(request.cookies.get(security.COOKIE))
    if not user:
        raise ApiError(401, "Please sign in.")
    if admin and user["role"] != "admin":
        db.log_security("admin_denied", request.url.path, user_id=user["id"], ip=client_ip(request))
        raise ApiError(403, "Admins only.")
    return user


def set_login(resp: Response, user_id: int) -> None:
    token, csrf = security.create_session(user_id)
    resp.set_cookie(security.COOKIE, token, httponly=True, secure=config.SECURE_COOKIES, samesite="lax",
                    max_age=security.SESSION_DAYS * 86400, path="/")


async def body(request: Request) -> dict:
    try:
        d = await request.json()
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def clean(s, n=200) -> str:
    return re.sub(r"[\x00-\x1f\x7f<>]", "", str(s or "")).strip()[:n]


# ---------------- pages ----------------

def asset_version() -> str:
    """Changes whenever a CSS/JS file changes, so browsers never run an old copy."""
    return str(int(max(f.stat().st_mtime for f in (BASE / "static").rglob("*") if f.is_file())))


def page(name: str, request: Request | None = None) -> HTMLResponse:
    html = (TEMPLATES / name).read_text(encoding="utf-8")
    v = asset_version()
    html = re.sub(r'(/static/[^"?]+\.(?:js|css))"', lambda m: f'{m.group(1)}?v={v}"', html)
    resp = HTMLResponse(html)
    resp.headers["Cache-Control"] = "no-cache"
    if request is not None and not request.cookies.get(security.CSRF_COOKIE):
        resp.set_cookie(security.CSRF_COOKIE, secrets.token_urlsafe(24), httponly=False,
                        secure=config.SECURE_COOKIES, samesite="strict", path="/")
    return resp


@app.get("/")
def home(request: Request):
    return page("index.html", request)


@app.get("/signin")
def signin_page(request: Request):
    return page("signin.html", request)


@app.get("/app")
def app_page(request: Request):
    user, _ = security.session_user(request.cookies.get(security.COOKIE))
    if not user:
        return RedirectResponse("/signin", 303)
    return page("app.html")


@app.get("/privacy")
def privacy(request: Request):
    return page("privacy.html", request)


@app.get("/terms")
def terms(request: Request):
    return page("terms.html", request)


@app.get("/security")
def security_page(request: Request):
    return page("security.html", request)


@app.get("/favicon.ico")
def favicon():
    return FileResponse(BASE / "static" / "img" / "favicon.svg", media_type="image/svg+xml")


APP_VERSION = "1.5.1"


@app.get("/healthz")
def health():
    return {"ok": True, "version": APP_VERSION}


# ---------------- auth ----------------

@app.post("/api/auth/signup")
async def signup(request: Request):
    if not security.rate_ok("signup:" + client_ip(request), 10, 3600):
        raise ApiError(429, "Too many sign-ups from this network. Try again later.")
    d = await body(request)
    name, email = clean(d.get("name"), 80), clean(d.get("email"), 200).lower()
    business, city = clean(d.get("business"), 120), clean(d.get("city"), 80)
    pw = str(d.get("password") or "")
    if len(name) < 2:
        raise ApiError(400, "Please enter your name.")
    if not EMAIL_RE.match(email):
        raise ApiError(400, "Please enter a valid email address.")
    if not d.get("consent"):
        raise ApiError(400, "Please agree to the Terms and Privacy Policy.")
    problem = security.password_problem(pw, name, email, business)
    if problem:
        raise ApiError(400, problem)
    if db.one("SELECT id FROM users WHERE email=?", (email,)):
        raise ApiError(400, "An account with this email already exists. Sign in instead.")
    now = time.time()
    uid = db.run("INSERT INTO users(email,name,business,city,pw_hash,created_at,consent_at) VALUES(?,?,?,?,?,?,?)",
                 (email, name, business, city, security.hash_pw(pw), now, now))
    db.log_security("signup", "email sign-up", user_id=uid, email=email, ip=client_ip(request))
    resp = JSONResponse({"ok": True})
    set_login(resp, uid)
    return resp


@app.post("/api/auth/login")
async def login(request: Request):
    ip = client_ip(request)
    d = await body(request)
    email, pw = clean(d.get("email"), 200).lower(), str(d.get("password") or "")
    if not security.rate_ok("login:" + ip, 20, 600):
        raise ApiError(429, "Too many attempts. Wait 10 minutes.")
    if security.locked(email):
        db.log_security("login_locked", "", email=email, ip=ip)
        raise ApiError(429, "Too many wrong passwords. This account is locked for 15 minutes.")
    u = db.one("SELECT * FROM users WHERE email=?", (email,))
    ok = security.check_pw(pw, u["pw_hash"] if u else None)
    if not ok or not u:
        db.log_security("login_failed", "", email=email, ip=ip)
        raise ApiError(400, "Email or password is wrong.")
    if u["blocked"]:
        db.log_security("login_blocked_user", "", user_id=u["id"], email=email, ip=ip)
        raise ApiError(403, "This account is blocked. Use Quick help to contact the admin.")
    resp = JSONResponse({"ok": True, "role": u["role"], "must_change_pw": bool(u["must_change_pw"])})
    set_login(resp, u["id"])
    return resp


@app.post("/api/auth/demo")
async def demo_login(request: Request):
    if not security.rate_ok("demo:" + client_ip(request), 10, 600):
        raise ApiError(429, "Too many demo sign-ins. Wait a few minutes.")
    u = db.one("SELECT * FROM users WHERE email=?", (config.DEMO_EMAIL,))
    if not u or u["blocked"]:
        raise ApiError(403, "The demo account is switched off right now.")
    resp = JSONResponse({"ok": True})
    set_login(resp, u["id"])
    return resp


@app.post("/api/auth/logout")
async def logout(request: Request):
    security.end_session(request.cookies.get(security.COOKIE))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(security.COOKIE, path="/")
    return resp


@app.post("/api/auth/logout-all")
async def logout_all(request: Request):
    u = current(request)
    security.end_all_sessions(u["id"])
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(security.COOKIE, path="/")
    return resp


@app.post("/api/auth/change-password")
async def change_password(request: Request):
    u = current(request)
    if u["email"] == config.DEMO_EMAIL:
        raise ApiError(400, "The demo account's password can't be changed.")
    d = await body(request)
    old, new = str(d.get("current") or ""), str(d.get("new") or "")
    if u["pw_hash"] and not security.check_pw(old, u["pw_hash"]):
        db.log_security("pw_change_failed", "", user_id=u["id"], ip=client_ip(request))
        raise ApiError(400, "Your current password is wrong.")
    problem = security.password_problem(new, u["name"], u["email"], u["business"])
    if problem:
        raise ApiError(400, problem)
    db.run("UPDATE users SET pw_hash=?, must_change_pw=0 WHERE id=?", (security.hash_pw(new), u["id"]))
    security.end_all_sessions(u["id"])
    db.log_security("pw_changed", "", user_id=u["id"], ip=client_ip(request))
    resp = JSONResponse({"ok": True})
    set_login(resp, u["id"])
    return resp


@app.get("/api/me")
def me(request: Request):
    u, csrf = security.session_user(request.cookies.get(security.COOKIE))
    if not u:
        raise ApiError(401, "Please sign in.")
    return {"id": u["id"], "name": u["name"], "email": u["email"], "business": u["business"], "city": u["city"],
            "role": u["role"], "csrf": csrf, "demo": u["email"] == config.DEMO_EMAIL,
            "must_change_pw": bool(u["must_change_pw"]), "google": bool(u["google_sub"]),
            "money_enabled": bool(db.setting("money_enabled")), "money_ai": bool(u["money_ai"]),
            "money_ai_global": bool(db.setting("money_ai_categorise")),
            "books": {k: bool(db.setting(v)) for k, v in books.BOOK_SETTINGS.items()},
            "money_sources": {k: bool(db.setting("money_src_" + k)) for k in ("phonepe", "gpay", "paytm", "bank", "other")},
            "ai_ready": bool(config.OPENAI_API_KEY) or config.LLM_MODE == "fake",
            "settings": {"max_upload_mb": db.setting("max_upload_mb"),
                         "retention_days": db.setting("retention_days"),
                         "daily_question_limit": db.setting("daily_question_limit")}}


@app.get("/api/auth/config")
def auth_config():
    return {"google": bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)}


# ---- Google sign-in (OAuth 2.0 / OpenID Connect) ----

@app.get("/auth/google")
def google_start(request: Request):
    if not (config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET):
        return RedirectResponse("/signin?err=google_off", 303)
    from urllib.parse import urlencode
    state = secrets.token_urlsafe(24)
    params = {"client_id": config.GOOGLE_CLIENT_ID, "redirect_uri": config.APP_URL + "/auth/google/callback",
              "response_type": "code", "scope": "openid email profile", "state": state, "prompt": "select_account"}
    resp = RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params), 303)
    resp.set_cookie("kk_oauth", state, httponly=True, secure=config.SECURE_COOKIES, samesite="lax", max_age=600)
    return resp


@app.get("/auth/google/callback")
async def google_callback(request: Request, code: str = "", state: str = ""):
    if not state or not secrets.compare_digest(state, request.cookies.get("kk_oauth", "")):
        return RedirectResponse("/signin?err=google", 303)
    import urllib.parse
    import urllib.request

    def _fetch():
        data = urllib.parse.urlencode({
            "code": code, "client_id": config.GOOGLE_CLIENT_ID, "client_secret": config.GOOGLE_CLIENT_SECRET,
            "redirect_uri": config.APP_URL + "/auth/google/callback", "grant_type": "authorization_code"}).encode()
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=15) as r:
            tok = json.loads(r.read())
        req = urllib.request.Request("https://openidconnect.googleapis.com/v1/userinfo",
                                     headers={"Authorization": "Bearer " + tok.get("access_token", "")})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    try:
        import asyncio
        info = await asyncio.to_thread(_fetch)
    except Exception:
        return RedirectResponse("/signin?err=google", 303)
    email, sub = str(info.get("email", "")).lower(), str(info.get("sub", ""))
    if not email or not sub or not info.get("email_verified"):
        return RedirectResponse("/signin?err=google", 303)
    u = db.one("SELECT * FROM users WHERE email=?", (email,))
    now = time.time()
    if u and u["role"] == "admin":
        return RedirectResponse("/signin?err=admin_google", 303)
    if not u:
        uid = db.run("INSERT INTO users(email,name,google_sub,created_at,consent_at) VALUES(?,?,?,?,?)",
                     (email, clean(info.get("name") or email.split("@")[0], 80), sub, now, now))
        db.log_security("signup", "google sign-up", user_id=uid, email=email, ip=client_ip(request))
    else:
        if u["blocked"]:
            return RedirectResponse("/signin?err=blocked", 303)
        uid = u["id"]
        db.run("UPDATE users SET google_sub=? WHERE id=?", (sub, uid))
    resp = RedirectResponse("/app", 303)
    set_login(resp, uid)
    resp.delete_cookie("kk_oauth")
    return resp


# ---------------- files ----------------

def file_json(f) -> dict:
    return {"id": f["id"], "name": f["orig_name"], "size": f["size"], "rows": f["n_rows"], "cols": f["n_cols"],
            "columns": json.loads(f["columns_json"]), "created_at": f["created_at"]}


def own_file(user, file_id: int):
    f = db.one("SELECT * FROM files WHERE id=? AND user_id=?", (file_id, user["id"]))
    if not f:
        raise ApiError(404, "File not found.")
    return f


@app.get("/api/files")
def list_files(request: Request):
    u = current(request)
    return [file_json(f) for f in db.q("SELECT * FROM files WHERE user_id=? AND kind='upload' ORDER BY created_at DESC",
                                       (u["id"],))]


@app.post("/api/files")
async def upload(request: Request, file: UploadFile = File(...)):
    u = current(request)
    if not security.rate_ok(f"upload:{u['id']}", 20, 3600):
        raise ApiError(429, "Too many uploads this hour.")
    max_mb = db.setting("max_upload_mb")
    raw = await file.read(max_mb * 1024 * 1024 + 1)
    name = files.safe_display_name(file.filename)
    try:
        info = files.check_and_store(raw, name, max_mb, db.setting("max_rows"))
    except files.UploadError as e:
        db.log_security("upload_rejected", f"{name}: {e}", user_id=u["id"], ip=client_ip(request))
        raise ApiError(400, str(e))
    fid = db.run("INSERT INTO files(user_id,orig_name,stored_name,size,n_rows,n_cols,columns_json,created_at) "
                 "VALUES(?,?,?,?,?,?,?,?)", (u["id"], name, info["stored_name"], info["size"], info["n_rows"],
                                            info["n_cols"], db.dumps(info["columns"]), time.time()))
    return file_json(db.one("SELECT * FROM files WHERE id=?", (fid,)))


@app.get("/api/files/{file_id}/preview")
def file_preview(request: Request, file_id: int):
    f = own_file(current(request), file_id)
    return files.preview(files.read_stored(f["stored_name"]))


def delete_file_row(f) -> None:
    (config.UPLOAD_DIR / Path(f["stored_name"]).name).unlink(missing_ok=True)
    db.run("DELETE FROM files WHERE id=?", (f["id"],))
    db.run("UPDATE runs SET file_id=NULL WHERE file_id=?", (f["id"],))


@app.delete("/api/files/{file_id}")
def delete_file(request: Request, file_id: int):
    delete_file_row(own_file(current(request), file_id))
    return {"ok": True}


# ---------------- questions (runs) ----------------

def run_json(r, full=True) -> dict:
    d = {"id": r["id"], "question": r["question"], "file_id": r["file_id"], "file_name": r["file_name"],
         "status": r["status"], "lang": r["lang"], "retries": r["retries"], "created_at": r["created_at"],
         "finished_at": r["finished_at"], "error": r["error"], "kind": r["kind"]}
    if full:
        d["steps"] = json.loads(r["steps_json"] or "[]")
        d["answer"] = json.loads(r["answer_json"]) if r["answer_json"] else None
    return d


def start_run(user, f, question: str, kind: str = "question") -> int:
    since = time.time() - 86400
    n = db.one("SELECT COUNT(*) n FROM runs WHERE user_id=? AND created_at>?", (user["id"], since))["n"]
    if n >= db.setting("daily_question_limit"):
        raise ApiError(429, "You've reached today's question limit. Please come back tomorrow.")
    if db.one("SELECT COUNT(*) n FROM runs WHERE user_id=? AND status IN ('queued','running')", (user["id"],))["n"] >= 2:
        raise ApiError(429, "Two questions are already being worked on. Wait for one to finish.")
    rid = db.run("INSERT INTO runs(user_id,file_id,file_name,question,lang,status,created_at,kind) VALUES(?,?,?,?,?,?,?,?)",
                 (user["id"], f["id"] if f else None, f["orig_name"] if f else "My money", question,
                  agents.detect_lang(question), "queued", time.time(), kind))
    if kind == "money_report":
        threading.Thread(target=money_agents.run_insights, args=(rid, user["id"], f_month(question), agents.detect_lang(question)),
                         daemon=True).start()
    else:
        threading.Thread(target=agents.run_team, args=(rid, question, f, user["id"], kind), daemon=True).start()
    return rid


def f_month(q: str) -> str:
    m = re.search(r"\d{4}-\d{2}", q)
    return m.group(0) if m else ""


@app.post("/api/ask")
async def ask(request: Request):
    u = current(request)
    d = await body(request)
    q = clean(d.get("question"), 500)
    if len(q) < 4:
        raise ApiError(400, "Please type a question.")
    try:
        fid = int(d.get("file_id"))
    except (TypeError, ValueError):
        raise ApiError(400, "Please choose a file.")
    f = own_file(u, fid)
    if not (config.OPENAI_API_KEY or config.LLM_MODE == "fake"):
        raise ApiError(503, "The OpenAI API key isn't set yet. The admin needs to add it to .env.")
    return {"id": start_run(u, f, q)}


def own_run(user, run_id: int):
    r = db.one("SELECT * FROM runs WHERE id=? AND user_id=?", (run_id, user["id"]))
    if not r:
        raise ApiError(404, "Not found.")
    return r


@app.get("/api/runs")
def list_runs(request: Request, limit: int = 100):
    u = current(request)
    rows = db.q("SELECT * FROM runs WHERE user_id=? ORDER BY created_at DESC LIMIT ?", (u["id"], min(limit, 500)))
    return [run_json(r, full=False) for r in rows]


@app.get("/api/runs/{run_id}")
def get_run(request: Request, run_id: int):
    return run_json(own_run(current(request), run_id))


@app.post("/api/runs/{run_id}/rerun")
def rerun(request: Request, run_id: int):
    u = current(request)
    r = own_run(u, run_id)
    if r["kind"] == "money_report":
        return {"id": start_run(u, None, r["question"], "money_report")}
    if r["kind"] == "money_question":
        return {"id": start_run(u, ensure_ledger(u), r["question"], "money_question")}
    if not r["file_id"]:
        raise ApiError(400, "The file for this question was deleted. Upload it again to re-run.")
    return {"id": start_run(u, own_file(u, r["file_id"]), r["question"])}


@app.delete("/api/runs/{run_id}")
def delete_run(request: Request, run_id: int):
    r = own_run(current(request), run_id)
    db.run("DELETE FROM runs WHERE id=?", (r["id"],))
    return {"ok": True}


@app.get("/api/runs/{run_id}/excel")
def run_excel(request: Request, run_id: int):
    r = own_run(current(request), run_id)
    ans = json.loads(r["answer_json"]) if r["answer_json"] else None
    if not ans:
        raise ApiError(400, "No answer to download yet.")
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Answer"
    ws.append(["Question", files.excel_safe(r["question"])])
    ws.append(["Answer", files.excel_safe(ans.get("text", ""))])
    ws.append(["File", files.excel_safe(r["file_name"] or "")])
    ws.append([])
    res = ans.get("result") or {}
    if res.get("kind") == "table":
        ws.append([files.excel_safe(c) for c in res["columns"]])
        for row in res["rows"]:
            ws.append([files.excel_safe(v) for v in row])
    else:
        ws.append(["Result", files.excel_safe(res.get("value"))])
    hw = wb.create_sheet("How we calculated")
    for i, s in enumerate(ans.get("how", []), 1):
        hw.append([i, files.excel_safe(s)])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="kanakku-answer-{r["id"]}.xlsx"'})


# ---------------- account ----------------

@app.post("/api/account/profile")
async def update_profile(request: Request):
    u = current(request)
    d = await body(request)
    name = clean(d.get("name"), 80)
    if len(name) < 2:
        raise ApiError(400, "Please enter your name.")
    db.run("UPDATE users SET name=?, business=?, city=? WHERE id=?",
           (name, clean(d.get("business"), 120), clean(d.get("city"), 80), u["id"]))
    return {"ok": True}


@app.get("/api/account/export")
def export_account(request: Request):
    u = current(request)
    data = {
        "account": {k: u[k] for k in ("email", "name", "business", "city", "created_at", "consent_at")},
        "files": [file_json(f) for f in db.q("SELECT * FROM files WHERE user_id=?", (u["id"],))],
        "questions": [run_json(r) for r in db.q("SELECT * FROM runs WHERE user_id=?", (u["id"],))],
        "money_transactions": [dict(t) for t in db.q(
            "SELECT date,time,counterparty,amount,direction,app,category,tag,note FROM transactions WHERE user_id=?", (u["id"],))],
        "cash_book": [dict(r) for r in db.q("SELECT date,kind,amount,category,person,note FROM cash_entries WHERE user_id=?", (u["id"],))],
        "credit_parties": [dict(r) for r in db.q("SELECT id,name,phone,kind FROM credit_parties WHERE user_id=?", (u["id"],))],
        "credit_entries": [dict(r) for r in db.q("SELECT party_id,date,kind,amount,due_date,note FROM credit_entries WHERE user_id=?", (u["id"],))],
        "loans": [dict(r) for r in db.q("SELECT kind,name,lender,principal,rate,rate_basis,tenure_months,start_date,due_date,grams,status FROM loans WHERE user_id=?", (u["id"],))],
        "chits": [dict(r) for r in db.q("SELECT name,organiser,chit_value,months,monthly_amount,start_date,prize_month,prize_amount FROM chits WHERE user_id=?", (u["id"],))],
        "bills": [dict(r) for r in db.q("SELECT name,category,amount,repeat,next_due FROM bills WHERE user_id=?", (u["id"],))],
        "money_budgets": [dict(b) for b in db.q("SELECT category, monthly_limit FROM budgets WHERE user_id=?", (u["id"],))],
        "help_requests": [dict(h) for h in db.q("SELECT ts,message,reply,status FROM help_requests WHERE user_id=?",
                                                  (u["id"],))],
    }
    return Response(json.dumps(data, ensure_ascii=False, indent=2, default=str), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="my-kanakku-data.json"'})


def wipe_user(uid: int) -> None:
    for f in db.q("SELECT * FROM files WHERE user_id=?", (uid,)):
        delete_file_row(f)
    books.wipe(uid)
    db.run("DELETE FROM kb_chunks WHERE user_id=?", (uid,))
    db.run("DELETE FROM kb_state WHERE user_id=?", (uid,))
    for sql in ("DELETE FROM transactions WHERE user_id=?", "DELETE FROM money_imports WHERE user_id=?",
                "DELETE FROM category_rules WHERE user_id=?", "DELETE FROM budgets WHERE user_id=?",
                "DELETE FROM runs WHERE user_id=?", "DELETE FROM sessions WHERE user_id=?",
                "DELETE FROM help_requests WHERE user_id=?", "DELETE FROM users WHERE id=?"):
        db.run(sql, (uid,))


@app.post("/api/account/delete")
async def delete_account(request: Request):
    u = current(request)
    d = await body(request)
    if u["role"] == "admin" or u["email"] == config.DEMO_EMAIL:
        raise ApiError(400, "This account can't be deleted here.")
    if d.get("confirm") != "DELETE":
        raise ApiError(400, "Type DELETE to confirm.")
    wipe_user(u["id"])
    db.log_security("account_deleted", "self-service", email=u["email"], ip=client_ip(request))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(security.COOKIE, path="/")
    return resp


# ---------------- quick help ----------------

@app.post("/api/help")
async def help_chat(request: Request):
    if not security.rate_ok("help:" + client_ip(request), 30, 600):
        raise ApiError(429, "Too many messages. Wait a few minutes.")
    d = await body(request)
    msg = clean(d.get("message"), 500)
    if len(msg) < 2:
        raise ApiError(400, "Please type your question.")
    import asyncio
    user, _ = security.session_user(request.cookies.get(security.COOKIE))
    if user:  # signed in: answer from the user's own books (RAG), never send it to the admin by itself
        ai_ok = (bool(config.OPENAI_API_KEY) or config.LLM_MODE == "fake") and security.rate_ok(f"chat:{user['id']}", 40, 3600)
        return await asyncio.to_thread(assistant.answer, user["id"], msg, ai_ok)
    ai_ok = (bool(config.OPENAI_API_KEY) or config.LLM_MODE == "fake") and security.rate_ok("helpai:" + client_ip(request), 15, 3600)
    r = await asyncio.to_thread(helpbot.answer, msg, ai_ok)
    return {"answer": r["answer"], "sources": ["Kanakku guide"], "team": False}


@app.post("/api/help/handover")
async def help_handover(request: Request):
    user, _ = security.session_user(request.cookies.get(security.COOKIE))
    key = f"handover:{user['id']}" if user else "handover-ip:" + client_ip(request)
    if not security.rate_ok(key, 5, 3600):
        raise ApiError(429, "You've sent several requests. The admin will reply soon.")
    d = await body(request)
    msg = clean(d.get("message"), 1000)
    contact = clean(d.get("contact"), 200)
    if len(msg) < 5:
        raise ApiError(400, "Please describe what you need.")
    if not user and not EMAIL_RE.match(contact.lower()):
        raise ApiError(400, "Please enter the email of your Kanakku account.")
    name = user["name"] if user else "Signed-out visitor"
    db.run("INSERT INTO help_requests(ts,user_id,name,contact,message) VALUES(?,?,?,?,?)",
           (time.time(), user["id"] if user else None, name, contact or user["email"], msg))
    mailer.send(f"Kanakku help request from {name}", "New help request",
                [("From", name), ("Contact", contact or user["email"]), ("Message", msg)],
                "Reply from Admin → Help requests. The user sees your reply in My account.",
                reply_to=(contact if EMAIL_RE.match(contact.lower()) else (user["email"] if user else None)))
    return {"ok": True, "emailed": mailer.configured()}


@app.get("/api/help/mine")
def my_help(request: Request):
    u = current(request)
    return [dict(h) for h in db.q("SELECT id,ts,message,reply,status FROM help_requests WHERE user_id=? "
                                  "ORDER BY ts DESC LIMIT 20", (u["id"],))]


# ---------------- admin ----------------

DAY = 86400


@app.get("/api/admin/overview")
def admin_overview(request: Request):
    current(request, admin=True)
    now = time.time()
    t0 = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    one_v = lambda sql, a=(): db.one(sql, a)[0] or 0
    days = []
    for i in range(13, -1, -1):
        s = t0 - i * DAY
        days.append({"day": time.strftime("%d %b", time.localtime(s)),
                     "questions": one_v("SELECT COUNT(*) FROM runs WHERE created_at>=? AND created_at<?", (s, s + DAY)),
                     "signups": one_v("SELECT COUNT(*) FROM users WHERE created_at>=? AND created_at<? AND role='user'",
                                      (s, s + DAY))})
    done = one_v("SELECT COUNT(*) FROM runs WHERE status='done'")
    failed = one_v("SELECT COUNT(*) FROM runs WHERE status='failed'")
    return {
        "users": one_v("SELECT COUNT(*) FROM users WHERE role='user'"),
        "new_today": one_v("SELECT COUNT(*) FROM users WHERE created_at>=? AND role='user'", (t0,)),
        "active_7d": one_v("SELECT COUNT(DISTINCT user_id) FROM runs WHERE created_at>=?", (now - 7 * DAY,)),
        "questions_today": one_v("SELECT COUNT(*) FROM runs WHERE created_at>=?", (t0,)),
        "questions_total": one_v("SELECT COUNT(*) FROM runs"),
        "success_rate": round(100 * done / (done + failed)) if done + failed else None,
        "self_corrected": one_v("SELECT COUNT(*) FROM runs WHERE status='done' AND retries>0"),
        "avg_seconds": round(one_v("SELECT AVG(finished_at-created_at) FROM runs WHERE status='done'") or 0, 1),
        "cost_today": round(one_v("SELECT SUM(cost_inr) FROM runs WHERE created_at>=?", (t0,)), 2),
        "cost_month": round(one_v("SELECT SUM(cost_inr) FROM runs WHERE created_at>=?", (now - 30 * DAY,)), 2),
        "files": one_v("SELECT COUNT(*) FROM files"),
        "open_help": one_v("SELECT COUNT(*) FROM help_requests WHERE status='open'"),
        "security_24h": one_v("SELECT COUNT(*) FROM security_log WHERE ts>=? AND kind IN "
                              "('login_failed','login_locked','sandbox_block','upload_rejected','admin_denied')",
                              (now - DAY,)),
        "blocked": one_v("SELECT COUNT(*) FROM users WHERE blocked=1"),
        "open_leads": one_v("SELECT COUNT(*) FROM sales_leads WHERE status='new'"),
        "email_on": mailer.configured(),
        "money_users": one_v("SELECT COUNT(DISTINCT user_id) FROM transactions"),
        "money_imports_today": one_v("SELECT COUNT(*) FROM money_imports WHERE ts>=?", (t0,)),
        "days": days,
        "ai_ready": bool(config.OPENAI_API_KEY) or config.LLM_MODE == "fake",
    }


@app.get("/api/admin/users")
def admin_users(request: Request, search: str = ""):
    current(request, admin=True)
    s = "%" + clean(search, 80) + "%"
    rows = db.q("""SELECT u.id,u.email,u.name,u.business,u.city,u.role,u.blocked,u.created_at,u.last_login,
                   u.google_sub IS NOT NULL AS google,
                   (SELECT COUNT(*) FROM runs r WHERE r.user_id=u.id) AS questions,
                   (SELECT COUNT(*) FROM files f WHERE f.user_id=u.id) AS files,
                   (SELECT ROUND(COALESCE(SUM(cost_inr),0),2) FROM runs r WHERE r.user_id=u.id) AS cost
                   FROM users u WHERE u.email LIKE ? OR u.name LIKE ? OR u.business LIKE ?
                   ORDER BY u.created_at DESC LIMIT 500""", (s, s, s))
    return [dict(r) for r in rows]


def target_user(uid: int):
    t = db.one("SELECT * FROM users WHERE id=?", (uid,))
    if not t:
        raise ApiError(404, "User not found.")
    if t["role"] == "admin":
        raise ApiError(400, "Admin accounts can't be changed here.")
    return t


@app.post("/api/admin/users/{uid}/block")
def admin_block(request: Request, uid: int):
    a = current(request, admin=True)
    t = target_user(uid)
    db.run("UPDATE users SET blocked=1 WHERE id=?", (uid,))
    security.end_all_sessions(uid)
    db.audit(a["id"], "block_user", t["email"])
    return {"ok": True}


@app.post("/api/admin/users/{uid}/unblock")
def admin_unblock(request: Request, uid: int):
    a = current(request, admin=True)
    t = target_user(uid)
    db.run("UPDATE users SET blocked=0 WHERE id=?", (uid,))
    db.audit(a["id"], "unblock_user", t["email"])
    return {"ok": True}


@app.post("/api/admin/users/{uid}/reset-password")
def admin_reset_pw(request: Request, uid: int):
    a = current(request, admin=True)
    t = target_user(uid)
    if t["email"] == config.DEMO_EMAIL:
        raise ApiError(400, "The demo account's password is fixed.")
    tmp = security.temp_password()
    db.run("UPDATE users SET pw_hash=?, must_change_pw=1 WHERE id=?", (security.hash_pw(tmp), uid))
    security.end_all_sessions(uid)
    db.audit(a["id"], "reset_password", t["email"])
    return {"ok": True, "temporary_password": tmp}


@app.post("/api/admin/users/{uid}/delete")
async def admin_delete_user(request: Request, uid: int):
    a = current(request, admin=True)
    t = target_user(uid)
    if t["email"] == config.DEMO_EMAIL:
        raise ApiError(400, "The demo account can't be deleted.")
    d = await body(request)
    if d.get("confirm") != t["email"]:
        raise ApiError(400, "Type the user's email to confirm.")
    wipe_user(uid)
    db.audit(a["id"], "delete_user", t["email"])
    return {"ok": True}


@app.get("/api/admin/runs")
def admin_runs(request: Request, status: str = "", limit: int = 100):
    current(request, admin=True)
    sql = ("SELECT r.id,r.kind,r.question,r.status,r.retries,r.tokens_in,r.tokens_out,r.cost_inr,r.error,r.created_at,"
           "r.finished_at,r.file_name,r.steps_json,u.email FROM runs r LEFT JOIN users u ON u.id=r.user_id")
    args: tuple = ()
    if status in ("failed", "done", "running"):
        sql += " WHERE r.status=?"
        args = (status,)
    rows = db.q(sql + " ORDER BY r.created_at DESC LIMIT ?", args + (min(limit, 500),))
    out = []
    for r in rows:
        d = dict(r)
        d["steps"] = json.loads(d.pop("steps_json") or "[]")
        if d.get("kind") in ("money_question", "money_report"):  # personal finance stays private, even from the admin
            d["question"] = "Private money report" if d["kind"] == "money_report" else "Private money question"
            d["steps"] = [{"agent": s["agent"], "text": "(hidden for privacy)", "kind": s["kind"]} for s in d["steps"]]
            d["file_name"] = "My money"
        out.append(d)
    return out


@app.get("/api/admin/costs")
def admin_costs(request: Request):
    current(request, admin=True)
    now = time.time()
    per_day = db.q("SELECT strftime('%d %m', created_at, 'unixepoch', 'localtime') d, ROUND(SUM(cost_inr),2) c, "
                   "SUM(tokens_in) ti, SUM(tokens_out) tout, COUNT(*) n FROM runs WHERE created_at>=? "
                   "GROUP BY d ORDER BY MIN(created_at)", (now - 30 * DAY,))
    per_user = db.q("SELECT u.email, COUNT(*) n, SUM(r.tokens_in) ti, SUM(r.tokens_out) tout, "
                    "ROUND(SUM(r.cost_inr),2) c FROM runs r JOIN users u ON u.id=r.user_id "
                    "WHERE r.created_at>=? GROUP BY u.id ORDER BY c DESC LIMIT 50", (now - 30 * DAY,))
    return {"per_day": [dict(r) for r in per_day], "per_user": [dict(r) for r in per_user],
            "model": config.OPENAI_MODEL,
            "prices": {"in_usd_per_m": config.PRICE_IN_USD_PER_M, "out_usd_per_m": config.PRICE_OUT_USD_PER_M,
                       "usd_to_inr": config.USD_TO_INR}}


@app.get("/api/admin/security")
def admin_security(request: Request):
    current(request, admin=True)
    return [dict(r) for r in db.q("SELECT id,ts,kind,email,ip,detail FROM security_log ORDER BY ts DESC LIMIT 300")]


@app.get("/api/admin/audit")
def admin_audit(request: Request):
    current(request, admin=True)
    return [dict(r) for r in db.q("SELECT a.ts,a.action,a.detail,u.email FROM audit a LEFT JOIN users u "
                                  "ON u.id=a.admin_id ORDER BY a.ts DESC LIMIT 300")]


@app.get("/api/admin/help")
def admin_help(request: Request):
    current(request, admin=True)
    return [dict(r) for r in db.q("SELECT * FROM help_requests ORDER BY status='open' DESC, ts DESC LIMIT 300")]


@app.post("/api/admin/help/{hid}/reply")
async def admin_help_reply(request: Request, hid: int):
    a = current(request, admin=True)
    d = await body(request)
    reply = clean(d.get("reply"), 1000)
    if not db.one("SELECT id FROM help_requests WHERE id=?", (hid,)):
        raise ApiError(404, "Not found.")
    db.run("UPDATE help_requests SET reply=?, status='closed' WHERE id=?", (reply or "Resolved.", hid))
    db.audit(a["id"], "help_reply", str(hid))
    return {"ok": True}


@app.get("/api/admin/settings")
def admin_get_settings(request: Request):
    current(request, admin=True)
    return db.all_settings()


LIMITS = {"max_upload_mb": (1, 50), "max_retries": (0, 5), "retention_days": (1, 365),
          "daily_question_limit": (1, 1000), "max_rows": (1000, 1_000_000), "money_enabled": (0, 1),
          "money_ai_categorise": (0, 1), "money_retention_days": (30, 3650), "money_max_pdf_pages": (1, 200),
          "money_src_phonepe": (0, 1), "money_src_gpay": (0, 1), "money_src_paytm": (0, 1), "money_src_bank": (0, 1),
          "money_src_other": (0, 1)}


@app.post("/api/admin/settings")
async def admin_set_settings(request: Request):
    a = current(request, admin=True)
    d = await body(request)
    for k, (lo, hi) in LIMITS.items():
        if k in d:
            try:
                v = int(d[k])
            except (TypeError, ValueError):
                raise ApiError(400, f"{k} must be a number.")
            if not lo <= v <= hi:
                raise ApiError(400, f"{k} must be between {lo} and {hi}.")
            db.run("UPDATE settings SET value=? WHERE key=?", (str(v), k))
            db.audit(a["id"], "setting", f"{k}={v}")
    return db.all_settings()


@app.get("/api/admin/users.xlsx")
def admin_users_xlsx(request: Request):
    current(request, admin=True)
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Users"
    ws.append(["Email", "Name", "Business", "City", "Google", "Blocked", "Questions", "Files", "AI cost (₹)",
               "Joined", "Last sign-in"])
    for u in admin_users(request):
        if u["role"] == "admin":
            continue
        ws.append([files.excel_safe(u[k]) for k in ("email", "name", "business", "city")] +
                  ["Yes" if u["google"] else "No", "Yes" if u["blocked"] else "No", u["questions"], u["files"],
                   u["cost"], time.strftime("%Y-%m-%d", time.localtime(u["created_at"])),
                   time.strftime("%Y-%m-%d %H:%M", time.localtime(u["last_login"])) if u["last_login"] else ""])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": 'attachment; filename="kanakku-users.xlsx"'})


# ---------------- My money ----------------

def money_user(request: Request):
    u = current(request)
    if not db.setting("money_enabled"):
        raise ApiError(403, "My money is switched off by the admin right now.")
    return u


def ensure_ledger(u):
    """Writes every book (UPI/bank, petty cash, credit, loan EMIs, chits) to one private CSV for Ask Kanakku."""
    import pandas as pd
    rows = books.ledger_rows(u["id"])
    cols = ["book", "date", "party", "category", "direction", "amount", "interest_part", "tag", "source"]
    df = pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)
    raw = df[cols].to_csv(index=False).encode()
    old = db.one("SELECT * FROM files WHERE user_id=? AND kind='ledger'", (u["id"],))
    if old:
        delete_file_row(old)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = secrets.token_hex(16) + ".csv"
    (config.UPLOAD_DIR / stored).write_bytes(raw)
    fid = db.run("INSERT INTO files(user_id,orig_name,stored_name,size,n_rows,n_cols,columns_json,created_at,kind) "
                 "VALUES(?,?,?,?,?,?,?,?,'ledger')", (u["id"], "All my books", stored, len(raw), int(df.shape[0]),
                                                      int(df.shape[1]), db.dumps(files.describe_columns(df)), time.time()))
    return db.one("SELECT * FROM files WHERE id=?", (fid,))


@app.get("/api/money/meta")
def money_meta(request: Request):
    money_user(request)
    return {"out": money.CATEGORIES_OUT, "in": money.CATEGORIES_IN}


@app.get("/api/money/summary")
def money_summary(request: Request, month: str = ""):
    u = money_user(request)
    return money.summary(u["id"], clean(month, 7) or None)


@app.post("/api/money/import")
async def money_import(request: Request, file: UploadFile = File(...)):
    u = money_user(request)
    if not security.rate_ok(f"mimport:{u['id']}", 20, 3600):
        raise ApiError(429, "Too many imports this hour.")
    form = await request.form()
    password = str(form.get("password") or "")[:64]
    max_mb = db.setting("max_upload_mb")
    raw = await file.read(max_mb * 1024 * 1024 + 1)
    if len(raw) > max_mb * 1024 * 1024:
        raise ApiError(400, f"The file is larger than {max_mb} MB.")
    if not raw:
        raise ApiError(400, "The file is empty.")
    name = files.safe_display_name(file.filename)
    import asyncio
    res = await asyncio.to_thread(money_agents.run_import, u["id"], raw, name, password)
    del raw, password  # the statement file is never stored
    if not res["ok"]:
        db.log_security("money_import_failed", res["error"][:120], user_id=u["id"], ip=client_ip(request))
    return res


@app.get("/api/money/transactions")
def money_transactions(request: Request, month: str = "", category: str = "", direction: str = "", tag: str = "",
                       search: str = ""):
    u = money_user(request)
    sql = "SELECT id,date,time,counterparty,amount,direction,app,category,cat_source,tag,note,upi_ref FROM transactions WHERE user_id=?"
    args: list = [u["id"]]
    if re.fullmatch(r"\d{4}-\d{2}", month or ""):
        sql += " AND substr(date,1,7)=?"
        args.append(month)
    if category in money.ALL_CATEGORIES:
        sql += " AND category=?"
        args.append(category)
    if direction in ("debit", "credit"):
        sql += " AND direction=?"
        args.append(direction)
    if tag in ("personal", "business"):
        sql += " AND tag=?"
        args.append(tag)
    if search:
        sql += " AND counterparty LIKE ?"
        args.append("%" + clean(search, 60) + "%")
    return [dict(r) for r in db.q(sql + " ORDER BY date DESC, time DESC LIMIT 1000", tuple(args))]


@app.post("/api/money/transactions/{tid}")
async def money_edit(request: Request, tid: int):
    u = money_user(request)
    t = db.one("SELECT * FROM transactions WHERE id=? AND user_id=?", (tid, u["id"]))
    if not t:
        raise ApiError(404, "Not found.")
    d = await body(request)
    cat = d.get("category", t["category"])
    tag = d.get("tag", t["tag"])
    if cat not in money.ALL_CATEGORIES or tag not in ("personal", "business"):
        raise ApiError(400, "Pick a category and tag from the list.")
    note = clean(d.get("note", t["note"]), 200)
    db.run("UPDATE transactions SET category=?, tag=?, note=?, cat_source='you' WHERE id=?", (cat, tag, note, tid))
    changed = 1
    if d.get("remember"):
        db.run("DELETE FROM category_rules WHERE user_id=? AND pattern=?", (u["id"], t["counterparty"]))
        db.run("INSERT INTO category_rules(user_id,pattern,category,tag) VALUES(?,?,?,?)", (u["id"], t["counterparty"], cat, tag))
        with db.tx() as c:
            changed = c.execute("UPDATE transactions SET category=?, tag=?, cat_source='you' WHERE user_id=? AND counterparty=? "
                                "AND direction=?", (cat, tag, u["id"], t["counterparty"], t["direction"])).rowcount
    return {"ok": True, "changed": changed}


@app.delete("/api/money/transactions/{tid}")
def money_delete_tx(request: Request, tid: int):
    u = money_user(request)
    if not db.one("SELECT id FROM transactions WHERE id=? AND user_id=?", (tid, u["id"])):
        raise ApiError(404, "Not found.")
    db.run("DELETE FROM transactions WHERE id=?", (tid,))
    return {"ok": True}


@app.delete("/api/money/imports/{iid}")
def money_delete_import(request: Request, iid: int):
    u = money_user(request)
    if not db.one("SELECT id FROM money_imports WHERE id=? AND user_id=?", (iid, u["id"])):
        raise ApiError(404, "Not found.")
    db.run("DELETE FROM transactions WHERE import_id=? AND user_id=?", (iid, u["id"]))
    db.run("DELETE FROM money_imports WHERE id=?", (iid,))
    return {"ok": True}


@app.post("/api/money/budgets")
async def money_budget(request: Request):
    u = money_user(request)
    d = await body(request)
    cat = d.get("category")
    if cat not in money.CATEGORIES_OUT:
        raise ApiError(400, "Pick a spending category.")
    try:
        lim = float(d.get("limit") or 0)
    except (TypeError, ValueError):
        raise ApiError(400, "Enter the budget in rupees.")
    if lim < 0 or lim > 1e8:
        raise ApiError(400, "Enter a budget between ₹0 and ₹10 crore.")
    db.run("DELETE FROM budgets WHERE user_id=? AND category=?", (u["id"], cat))
    if lim > 0:
        db.run("INSERT INTO budgets(user_id,category,monthly_limit) VALUES(?,?,?)", (u["id"], cat, lim))
    return {"ok": True}


@app.post("/api/money/ask")
async def money_ask(request: Request):
    u = money_user(request)
    d = await body(request)
    q = clean(d.get("question"), 500)
    if len(q) < 4:
        raise ApiError(400, "Please type a question.")
    if not books.ledger_rows(u["id"]):
        raise ApiError(400, "Add some entries or import a statement first.")
    if not (config.OPENAI_API_KEY or config.LLM_MODE == "fake"):
        raise ApiError(503, "The OpenAI API key isn't set yet. The admin needs to add it to .env.")
    return {"id": start_run(u, ensure_ledger(u), q, "money_question")}


@app.post("/api/money/insights")
async def money_insights(request: Request):
    u = money_user(request)
    d = await body(request)
    s = money.summary(u["id"], clean(d.get("month"), 7) or None)
    if s.get("empty") and not books.ledger_rows(u["id"]):
        raise ApiError(400, "Add some entries or import a statement first.")
    if s.get("empty"):
        s = {"month": books.today().strftime("%Y-%m")}
    if not (config.OPENAI_API_KEY or config.LLM_MODE == "fake"):
        raise ApiError(503, "The OpenAI API key isn't set yet. The admin needs to add it to .env.")
    lang = "ta" if d.get("lang") == "ta" else "en"
    title = f"Monthly கணக்கு report for {s['month']}" + (" (தமிழ்)" if lang == "ta" else "")
    return {"id": start_run(u, None, title, "money_report")}


@app.get("/api/money/export.xlsx")
def money_export(request: Request, month: str = ""):
    u = money_user(request)
    data = money.excel_report(u["id"], clean(month, 7) or None)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="kanakku-money-{clean(month, 7) or "all"}.xlsx"'})


@app.post("/api/money/settings")
async def money_settings(request: Request):
    u = money_user(request)
    d = await body(request)
    db.run("UPDATE users SET money_ai=? WHERE id=?", (1 if d.get("money_ai") else 0, u["id"]))
    return {"ok": True}


@app.post("/api/money/delete-all")
async def money_delete_all(request: Request):
    u = money_user(request)
    d = await body(request)
    if d.get("confirm") != "DELETE":
        raise ApiError(400, "Type DELETE to confirm.")
    for sql in ("DELETE FROM transactions WHERE user_id=?", "DELETE FROM money_imports WHERE user_id=?",
                "DELETE FROM category_rules WHERE user_id=?", "DELETE FROM budgets WHERE user_id=?",
                "DELETE FROM runs WHERE user_id=? AND kind IN ('money_question','money_report')"):
        db.run(sql, (u["id"],))
    old = db.one("SELECT * FROM files WHERE user_id=? AND kind='ledger'", (u["id"],))
    if old:
        delete_file_row(old)
    return {"ok": True}


@app.get("/api/admin/money")
def admin_money(request: Request):
    current(request, admin=True)
    now = time.time()
    by_source = db.q("SELECT source, COUNT(*) n, SUM(added) added, SUM(dupes) dupes FROM money_imports "
                     "WHERE ts>=? AND status='done' GROUP BY source ORDER BY n DESC", (now - 30 * DAY,))
    failed = db.q("SELECT m.ts, m.file_kind, m.error, u.email FROM money_imports m LEFT JOIN users u ON u.id=m.user_id "
                  "WHERE m.status='failed' ORDER BY m.ts DESC LIMIT 50")
    return {
        "users": db.one("SELECT COUNT(DISTINCT user_id) n FROM transactions")["n"],
        "transactions": db.one("SELECT COUNT(*) n FROM transactions")["n"],
        "imports_30d": db.one("SELECT COUNT(*) n FROM money_imports WHERE ts>=?", (now - 30 * DAY,))["n"],
        "failed_30d": db.one("SELECT COUNT(*) n FROM money_imports WHERE ts>=? AND status='failed'", (now - 30 * DAY,))["n"],
        "ai_cost_30d": round(db.one("SELECT COALESCE(SUM(cost_inr),0) c FROM money_imports WHERE ts>=?", (now - 30 * DAY,))["c"]
                             + db.one("SELECT COALESCE(SUM(cost_inr),0) c FROM runs WHERE created_at>=? AND kind!='question'",
                                      (now - 30 * DAY,))["c"], 2),
        "reports_30d": db.one("SELECT COUNT(*) n FROM runs WHERE created_at>=? AND kind!='question'", (now - 30 * DAY,))["n"],
        "by_source": [dict(r) for r in by_source],
        "failed": [dict(r) for r in failed],
        "settings": {k: db.setting(k) for k in ("money_enabled", "money_ai_categorise", "money_retention_days",
                                                 "money_max_pdf_pages")},
        "sources": [dict(name=n, key=k, enabled=bool(db.setting(k)), **source_stats(n, now)) for n, k in
                    [("PhonePe", "money_src_phonepe"), ("Google Pay", "money_src_gpay"), ("Paytm", "money_src_paytm"),
                     ("Bank", "money_src_bank"), ("Other UPI apps and sheets", "money_src_other")]],
    }


def source_stats(name: str, now: float) -> dict:
    names = (name,) if name != "Other UPI apps and sheets" else ("UPI app", "BHIM", "Sheet", "Unknown")
    marks = ",".join("?" * len(names))
    r = db.one(f"SELECT COUNT(*) n, COALESCE(SUM(added),0) added, MAX(ts) last FROM money_imports WHERE status='done' "
               f"AND source IN ({marks})", names)
    f = db.one(f"SELECT COUNT(*) n FROM money_imports WHERE status='failed' AND ts>=? AND source IN ({marks})",
               (now - 30 * DAY,) + names)
    return {"imports": r["n"], "added": r["added"], "last": r["last"], "failed_30d": f["n"]}


@app.post("/api/admin/money/source")
async def admin_money_source(request: Request):
    a = current(request, admin=True)
    d = await body(request)
    key = d.get("key")
    if key not in ("money_src_phonepe", "money_src_gpay", "money_src_paytm", "money_src_bank", "money_src_other",
                   "money_enabled", "money_ai_categorise", "book_cash", "book_credit", "book_loans", "book_chits",
                   "book_bills"):
        raise ApiError(400, "Unknown option.")
    v = "1" if d.get("enabled") else "0"
    db.run("UPDATE settings SET value=? WHERE key=?", (v, key))
    db.audit(a["id"], "setting", f"{key}={v}")
    return {"ok": True}


# ---------------- Contact sales ----------------

PHONE_RE = re.compile(r"^\+?[\d\s-]{8,16}$")


@app.get("/api/contact")
def contact_info():
    return {"phone": config.SALES_PHONE, "email": config.SALES_EMAIL, "whatsapp": config.SALES_WHATSAPP}


@app.post("/api/sales")
async def sales_lead(request: Request):
    if not security.rate_ok("sales:" + client_ip(request), 5, 3600):
        raise ApiError(429, "You've sent several requests. We'll call you soon.")
    user, _ = security.session_user(request.cookies.get(security.COOKIE))
    d = await body(request)
    name, phone = clean(d.get("name"), 80), clean(d.get("phone"), 20)
    email, business = clean(d.get("email"), 200).lower(), clean(d.get("business"), 120)
    city, msg = clean(d.get("city"), 80), clean(d.get("message"), 1000)
    if len(name) < 2:
        raise ApiError(400, "Please enter your name.")
    if not PHONE_RE.match(phone) and not EMAIL_RE.match(email):
        raise ApiError(400, "Please enter a phone number or an email so we can reach you.")
    if phone and not PHONE_RE.match(phone):
        raise ApiError(400, "Please check the phone number.")
    if email and not EMAIL_RE.match(email):
        raise ApiError(400, "Please check the email address.")
    db.run("INSERT INTO sales_leads(ts,user_id,name,phone,email,business,city,message) VALUES(?,?,?,?,?,?,?,?)",
           (time.time(), user["id"] if user else None, name, phone, email, business, city, msg))
    mailer.send(f"New Kanakku sales lead: {name}" + (f" ({business})" if business else ""), "New sales lead",
                [("Name", name), ("Phone", phone or "-"), ("Email", email or "-"), ("Business", business or "-"),
                 ("City", city or "-"), ("Message", msg or "-")],
                "Open Admin → Sales leads to mark it contacted.", reply_to=email or None)
    return {"ok": True, "phone": config.SALES_PHONE, "email": config.SALES_EMAIL}


@app.get("/api/admin/leads")
def admin_leads(request: Request):
    current(request, admin=True)
    return [dict(r) for r in db.q("SELECT * FROM sales_leads ORDER BY status='new' DESC, ts DESC LIMIT 500")]


@app.post("/api/admin/leads/{lid}")
async def admin_lead_status(request: Request, lid: int):
    a = current(request, admin=True)
    d = await body(request)
    st = d.get("status")
    if st not in ("new", "contacted", "won", "lost"):
        raise ApiError(400, "Pick a status.")
    if not db.one("SELECT id FROM sales_leads WHERE id=?", (lid,)):
        raise ApiError(404, "Not found.")
    db.run("UPDATE sales_leads SET status=? WHERE id=?", (st, lid))
    db.audit(a["id"], "lead_status", f"{lid}={st}")
    return {"ok": True}


@app.get("/api/admin/leads.xlsx")
def admin_leads_xlsx(request: Request):
    current(request, admin=True)
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Sales leads"
    ws.append(["When", "Name", "Phone", "Email", "Business", "City", "Message", "Status"])
    for r in db.q("SELECT * FROM sales_leads ORDER BY ts DESC"):
        ws.append([time.strftime("%Y-%m-%d %H:%M", time.localtime(r["ts"]))] +
                  [files.excel_safe(r[k] or "") for k in ("name", "phone", "email", "business", "city", "message", "status")])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": 'attachment; filename="kanakku-sales-leads.xlsx"'})


@app.post("/api/admin/test-email")
async def admin_test_email(request: Request):
    a = current(request, admin=True)
    if not mailer.configured():
        raise ApiError(400, "Email isn't set up yet. Fill SMTP_USER, SMTP_PASSWORD and ADMIN_NOTIFY_EMAIL in .env, then restart.")
    import asyncio
    ok = await asyncio.to_thread(mailer.send, "Kanakku test email", "Test email",
                                 [("Status", "Email alerts are working"), ("Sent to", config.ADMIN_NOTIFY_EMAIL)],
                                 "You'll get an email like this for every sales lead and help request.", None, None, True)
    db.audit(a["id"], "test_email", "ok" if ok else "failed")
    if not ok:
        raise ApiError(400, "Sending failed. Check SMTP_USER and the App Password in .env (see Security log).")
    return {"ok": True, "to": config.ADMIN_NOTIFY_EMAIL}


# ---------------- Sample data for the admin ----------------

def tidy_old_samples() -> None:
    """v1.4: one demo person (Murugan). Removes the old pharmacy sample from the demo and admin accounts."""
    db.run("UPDATE users SET name='Murugan' WHERE email=? AND name='Demo Shop'", (config.DEMO_EMAIL,))
    for f in db.q("SELECT f.* FROM files f JOIN users u ON u.id=f.user_id WHERE f.orig_name='arogya_pharmacy_stock.csv' "
                  "AND (u.email=? OR u.role='admin')", (config.DEMO_EMAIL,)):
        delete_file_row(f)


def load_admin_samples(admin_id: int) -> None:
    books.seed_demo(admin_id)
    if not db.one("SELECT id FROM files WHERE user_id=? AND kind='upload'", (admin_id,)):
        add_samples(admin_id)
    if not db.one("SELECT id FROM transactions WHERE user_id=?", (admin_id,)):
        add_money_samples(admin_id)
    now = time.time()
    if not db.one("SELECT id FROM sales_leads WHERE sample=1"):
        for i, (n, ph, em, biz, city, m) in enumerate([
            ("Karthik R", "+91 98430 11223", "karthik@annapoornastores.in", "Annapoorna Stores", "Coimbatore",
             "We have 3 supermarkets. Want a demo for Tally data questions in Tamil."),
            ("Dr. Priya M", "+91 94420 55667", "", "Priya Medicals", "Tiruppur", "Need expiry and dead-stock reports."),
            ("Senthil K", "", "senthil@kumarantex.com", "Kumaran Textiles", "Erode", "Pricing for 10 users?")]):
            db.run("INSERT INTO sales_leads(ts,name,phone,email,business,city,message,status,sample) VALUES(?,?,?,?,?,?,?,?,1)",
                   (now - i * 5400, n, ph, em, biz, city, m, "new" if i < 2 else "contacted"))
    if not db.one("SELECT id FROM help_requests WHERE sample=1"):
        db.run("INSERT INTO help_requests(ts,name,contact,message,sample) VALUES(?,?,?,?,1)",
               (now - 3600, "Meena (sample)", "meena@shopmail.in", "Password reset request. I forgot my password."))
    db.run("INSERT OR REPLACE INTO settings(key,value) VALUES('admin_samples','1')")


@app.post("/api/admin/samples")
async def admin_samples(request: Request):
    a = current(request, admin=True)
    d = await body(request)
    if d.get("action") == "remove":
        for f in db.q("SELECT * FROM files WHERE user_id=?", (a["id"],)):
            delete_file_row(f)
        for sql in ("DELETE FROM transactions WHERE user_id=?", "DELETE FROM money_imports WHERE user_id=?",
                    "DELETE FROM budgets WHERE user_id=?", "DELETE FROM runs WHERE user_id=?"):
            db.run(sql, (a["id"],))
        books.wipe(a["id"])
        db.run("DELETE FROM sales_leads WHERE sample=1")
        db.run("DELETE FROM help_requests WHERE sample=1")
        db.run("INSERT OR REPLACE INTO settings(key,value) VALUES('admin_samples','removed')")
        db.audit(a["id"], "samples", "removed")
        return {"ok": True}
    load_admin_samples(a["id"])
    db.audit(a["id"], "samples", "loaded")
    return {"ok": True}


# ---------------- The other books: petty cash, credit, loans, chits, bills ----------------


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def book_user(request: Request, book: str):
    u = current(request)
    if not db.setting(books.BOOK_SETTINGS[book]):
        raise ApiError(403, "This book is switched off by the admin right now.")
    return u


def num(v, lo=0.01, hi=1e9, what="amount") -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ApiError(400, f"Enter the {what} as a number.")
    if not lo <= x <= hi:
        raise ApiError(400, f"The {what} looks wrong.")
    return round(x, 2)


def day_ok(v, required=True) -> str:
    v = str(v or "").strip()
    if not v and not required:
        return ""
    if not DATE_RE.match(v):
        raise ApiError(400, "Pick a date.")
    try:
        books.d(v)
    except ValueError:
        raise ApiError(400, "Pick a valid date.")
    return v


def owned(table: str, rid: int, uid: int):
    r = db.one(f"SELECT * FROM {table} WHERE id=? AND user_id=?", (rid, uid))
    if not r:
        raise ApiError(404, "Not found.")
    return r


@app.get("/api/home")
def home_screen(request: Request):
    u = current(request)
    out = {"books": {k: bool(db.setting(v)) for k, v in books.BOOK_SETTINGS.items()},
           "money_enabled": bool(db.setting("money_enabled"))}
    cash = books.cash_book(u["id"]) if out["books"]["cash"] else None
    cr = books.credit_book(u["id"]) if out["books"]["credit"] else None
    lo = books.loans_book(u["id"]) if out["books"]["loans"] else None
    ms = money.summary(u["id"]) if out["money_enabled"] else {"empty": True}
    out.update({
        "cash_in_hand": cash["cash_in_hand"] if cash else None,
        "owed_to_me": round((cr["owed_to_me"] if cr else 0) + (lo["lent_out"] if lo else 0), 2),
        "i_owe": round((cr["i_owe"] if cr else 0) + (lo["you_owe"] if lo else 0), 2),
        "monthly_emi": lo["monthly_emi"] if lo else 0,
        "upcoming": books.upcoming(u["id"], 7),
        "month": ms.get("month"), "spent": ms.get("spent"), "received": ms.get("received"),
        "business_spent": ms.get("business_spent"),
        "alerts": (ms.get("alerts") or [])[:4],
    })
    extra = []
    if cr:
        for p in cr["overdue"][:3]:
            extra.append({"level": "high" if p["kind"] == "customer" else "mid",
                          "text": (f"{p['name']} owes ₹{p['balance']:,.0f}, due {p['next_due']}." if p["kind"] == "customer"
                                   else f"Supplier {p['name']} is due ₹{p['balance']:,.0f} since {p['next_due']}.")})
    if out["books"]["chits"]:
        for c in books.chits_book(u["id"])["chits"]:
            if c["behind"]:
                extra.append({"level": "high", "text": f"Chit {c['name']}: {c['behind']} month(s) not paid yet."})
    if out["books"]["bills"]:
        for b in books.bills_book(u["id"])["bills"]:
            if b["overdue"]:
                extra.append({"level": "high", "text": f"Bill overdue: {b['name']} ₹{b['amount']:,.0f} (was due {b['next_due']})."})
    if cash and cash["closes"] and abs(cash["closes"][0]["counted"] - cash["closes"][0]["book_balance"]) >= 1:
        x = cash["closes"][0]
        extra.append({"level": "mid", "text": f"Cash count on {x['date']} was off by ₹{x['counted'] - x['book_balance']:,.0f}."})
    out["alerts"] = extra + out["alerts"]
    return out


# petty cash
@app.get("/api/books/cash")
def cash_get(request: Request, day: str = ""):
    u = book_user(request, "cash")
    return books.cash_book(u["id"], day_ok(day) if day else None)


@app.post("/api/books/cash")
async def cash_add(request: Request):
    u = book_user(request, "cash")
    d = await body(request)
    kind = d.get("kind")
    cats = books.CASH_IN if kind == "in" else books.CASH_OUT if kind == "out" else None
    if not cats or d.get("category") not in cats:
        raise ApiError(400, "Pick cash in or out and a category.")
    db.run("INSERT INTO cash_entries(user_id,date,kind,amount,category,person,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
           (u["id"], day_ok(d.get("date")), kind, num(d.get("amount"), hi=1e8), d["category"], clean(d.get("person"), 60),
            clean(d.get("note"), 200), time.time()))
    return {"ok": True}


@app.delete("/api/books/cash/{eid}")
def cash_del(request: Request, eid: int):
    u = book_user(request, "cash")
    r = owned("cash_entries", eid, u["id"])
    if db.one("SELECT 1 FROM cash_closes WHERE user_id=? AND date=?", (u["id"], r["date"])):
        raise ApiError(400, "This day is already closed. Entries of a closed day can't be deleted.")
    db.run("DELETE FROM cash_entries WHERE id=?", (eid,))
    return {"ok": True}


@app.post("/api/books/cash/close")
async def cash_close(request: Request):
    u = book_user(request, "cash")
    d = await body(request)
    day = day_ok(d.get("date"))
    cb = books.cash_book(u["id"], day)
    counted = num(d.get("counted"), lo=0, hi=1e9, what="counted cash")
    db.run("INSERT OR REPLACE INTO cash_closes(user_id,date,book_balance,counted,note,closed_at) VALUES(?,?,?,?,?,?)",
           (u["id"], day, cb["closing"], counted, clean(d.get("note"), 200), time.time()))
    return {"ok": True, "difference": round(counted - cb["closing"], 2)}


# credit book
@app.get("/api/books/credit")
def credit_get(request: Request):
    return books.credit_book(book_user(request, "credit")["id"])


@app.post("/api/books/credit/party")
async def credit_party(request: Request):
    u = book_user(request, "credit")
    d = await body(request)
    name = clean(d.get("name"), 80)
    if len(name) < 2 or d.get("kind") not in ("customer", "supplier"):
        raise ApiError(400, "Enter a name and choose customer or supplier.")
    ph = clean(d.get("phone"), 20)
    if ph and not PHONE_RE.match(ph):
        raise ApiError(400, "Please check the phone number.")
    pid = db.run("INSERT INTO credit_parties(user_id,name,phone,kind,created_at) VALUES(?,?,?,?,?)",
                 (u["id"], name, ph, d["kind"], time.time()))
    return {"ok": True, "id": pid}


@app.post("/api/books/credit/entry")
async def credit_entry(request: Request):
    u = book_user(request, "credit")
    d = await body(request)
    try:
        pid = int(d.get("party_id"))
    except (TypeError, ValueError):
        raise ApiError(400, "Choose a person.")
    owned("credit_parties", pid, u["id"])
    if d.get("kind") not in ("bill", "payment"):
        raise ApiError(400, "Choose credit given/taken or payment.")
    db.run("INSERT INTO credit_entries(user_id,party_id,date,kind,amount,due_date,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
           (u["id"], pid, day_ok(d.get("date")), d["kind"], num(d.get("amount"), hi=1e9), day_ok(d.get("due_date"), False),
            clean(d.get("note"), 200), time.time()))
    return {"ok": True}


@app.delete("/api/books/credit/entry/{eid}")
def credit_entry_del(request: Request, eid: int):
    u = book_user(request, "credit")
    owned("credit_entries", eid, u["id"])
    db.run("DELETE FROM credit_entries WHERE id=?", (eid,))
    return {"ok": True}


@app.delete("/api/books/credit/party/{pid}")
def credit_party_del(request: Request, pid: int):
    u = book_user(request, "credit")
    owned("credit_parties", pid, u["id"])
    db.run("DELETE FROM credit_entries WHERE party_id=? AND user_id=?", (pid, u["id"]))
    db.run("DELETE FROM credit_parties WHERE id=?", (pid,))
    return {"ok": True}


# loans
@app.get("/api/books/loans")
def loans_get(request: Request):
    return books.loans_book(book_user(request, "loans")["id"])


@app.post("/api/books/loans")
async def loans_add(request: Request):
    u = book_user(request, "loans")
    d = await body(request)
    kind = d.get("kind")
    if kind not in books.LOAN_KINDS:
        raise ApiError(400, "Choose the loan type.")
    name = clean(d.get("name"), 80) or books.LOAN_KINDS[kind]
    simple = kind in ("gold", "lent", "borrowed")
    basis = "month" if d.get("rate_basis") == "month" else "year"
    tenure = 0 if simple else int(num(d.get("tenure_months"), 1, 480, "number of months"))
    db.run("INSERT INTO loans(user_id,kind,name,lender,principal,rate,rate_basis,tenure_months,start_date,due_date,grams,"
           "note,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
           (u["id"], kind, name, clean(d.get("lender"), 80), num(d.get("principal"), 1, 1e10, "loan amount"),
            num(d.get("rate") or 0, 0, 60 if basis == "year" else 10, "interest rate"), basis if simple else "year", tenure,
            day_ok(d.get("start_date")), day_ok(d.get("due_date"), False), num(d.get("grams") or 0, 0, 1e5, "grams"),
            clean(d.get("note"), 200), time.time()))
    return {"ok": True}


@app.post("/api/books/loans/{lid}/payment")
async def loans_pay(request: Request, lid: int):
    u = book_user(request, "loans")
    owned("loans", lid, u["id"])
    d = await body(request)
    kind = "prepay" if d.get("kind") == "prepay" else "payment"
    db.run("INSERT INTO loan_payments(user_id,loan_id,date,amount,kind,note,created_at) VALUES(?,?,?,?,?,?,?)",
           (u["id"], lid, day_ok(d.get("date")), num(d.get("amount"), hi=1e10), kind, clean(d.get("note"), 200), time.time()))
    return {"ok": True}


@app.post("/api/books/loans/{lid}/close")
def loans_close(request: Request, lid: int):
    u = book_user(request, "loans")
    owned("loans", lid, u["id"])
    db.run("UPDATE loans SET status='closed' WHERE id=?", (lid,))
    return {"ok": True}


@app.delete("/api/books/loans/{lid}")
def loans_del(request: Request, lid: int):
    u = book_user(request, "loans")
    owned("loans", lid, u["id"])
    db.run("DELETE FROM loan_payments WHERE loan_id=? AND user_id=?", (lid, u["id"]))
    db.run("DELETE FROM loans WHERE id=?", (lid,))
    return {"ok": True}


@app.get("/api/books/loans/{lid}/schedule")
def loans_schedule(request: Request, lid: int):
    u = book_user(request, "loans")
    l = dict(owned("loans", lid, u["id"]))
    if l["kind"] in ("gold", "lent", "borrowed"):
        raise ApiError(400, "This loan has no EMI schedule.")
    emi = books.emi_amount(l["principal"], l["rate"], l["tenure_months"])
    return books.schedule(l["principal"], l["rate"], l["tenure_months"], books.d(l["start_date"]), emi)


@app.get("/api/books/loans/{lid}/prepay")
def loans_prepay(request: Request, lid: int, amount: float = 0):
    u = book_user(request, "loans")
    l = dict(owned("loans", lid, u["id"]))
    pays = [dict(p) for p in db.q("SELECT * FROM loan_payments WHERE loan_id=?", (lid,))]
    return books.prepay_saving(l, books.loan_view(l, pays), num(amount, hi=1e10))


# chits
@app.get("/api/books/chits")
def chits_get(request: Request):
    return books.chits_book(book_user(request, "chits")["id"])


@app.post("/api/books/chits")
async def chits_add(request: Request):
    u = book_user(request, "chits")
    d = await body(request)
    name = clean(d.get("name"), 80)
    if len(name) < 2:
        raise ApiError(400, "Enter the chit name.")
    months = int(num(d.get("months"), 2, 120, "number of months"))
    value = num(d.get("chit_value"), 1000, 1e9, "chit value")
    monthly = num(d.get("monthly_amount") or value / months, 1, 1e9, "monthly amount")
    db.run("INSERT INTO chits(user_id,name,organiser,chit_value,months,monthly_amount,start_date,created_at) VALUES(?,?,?,?,?,?,?,?)",
           (u["id"], name, clean(d.get("organiser"), 120), value, months, monthly, day_ok(d.get("start_date")), time.time()))
    return {"ok": True}


@app.post("/api/books/chits/{cid}/payment")
async def chits_pay(request: Request, cid: int):
    u = book_user(request, "chits")
    c = owned("chits", cid, u["id"])
    d = await body(request)
    m = int(num(d.get("month_no"), 1, c["months"], "month number"))
    if db.one("SELECT id FROM chit_payments WHERE chit_id=? AND month_no=?", (cid, m)):
        raise ApiError(400, f"Month {m} is already recorded.")
    db.run("INSERT INTO chit_payments(user_id,chit_id,month_no,date,paid,dividend,created_at) VALUES(?,?,?,?,?,?,?)",
           (u["id"], cid, m, day_ok(d.get("date")), num(d.get("paid"), hi=1e9), num(d.get("dividend") or 0, 0, 1e9, "dividend"),
            time.time()))
    return {"ok": True}


@app.post("/api/books/chits/{cid}/prize")
async def chits_prize(request: Request, cid: int):
    u = book_user(request, "chits")
    c = owned("chits", cid, u["id"])
    d = await body(request)
    db.run("UPDATE chits SET prize_month=?, prize_amount=? WHERE id=?",
           (int(num(d.get("month"), 1, c["months"], "month")), num(d.get("amount"), 1, 1e10), cid))
    return {"ok": True}


@app.delete("/api/books/chits/{cid}")
def chits_del(request: Request, cid: int):
    u = book_user(request, "chits")
    owned("chits", cid, u["id"])
    db.run("DELETE FROM chit_payments WHERE chit_id=? AND user_id=?", (cid, u["id"]))
    db.run("DELETE FROM chits WHERE id=?", (cid,))
    return {"ok": True}


# bills
@app.get("/api/books/bills")
def bills_get(request: Request):
    return books.bills_book(book_user(request, "bills")["id"])


@app.post("/api/books/bills")
async def bills_add(request: Request):
    u = book_user(request, "bills")
    d = await body(request)
    name = clean(d.get("name"), 80)
    if len(name) < 2 or d.get("category") not in books.BILL_CATS or d.get("repeat") not in books.BILL_REPEAT:
        raise ApiError(400, "Enter the bill name, category and how often it repeats.")
    db.run("INSERT INTO bills(user_id,name,category,amount,repeat,next_due,book,created_at) VALUES(?,?,?,?,?,?,?,?)",
           (u["id"], name, d["category"], num(d.get("amount"), hi=1e9), d["repeat"], day_ok(d.get("next_due")),
            "shop" if d.get("book") == "shop" else "home", time.time()))
    return {"ok": True}


@app.post("/api/books/bills/{bid}/paid")
def bills_paid(request: Request, bid: int):
    u = book_user(request, "bills")
    b = dict(owned("bills", bid, u["id"]))
    nxt = books.mark_bill_paid(b)
    if nxt:
        db.run("UPDATE bills SET last_paid=?, next_due=? WHERE id=?", (books.today().isoformat(), nxt, bid))
    else:
        db.run("DELETE FROM bills WHERE id=?", (bid,))
    return {"ok": True, "next_due": nxt}


@app.delete("/api/books/bills/{bid}")
def bills_del(request: Request, bid: int):
    u = book_user(request, "bills")
    owned("bills", bid, u["id"])
    db.run("DELETE FROM bills WHERE id=?", (bid,))
    return {"ok": True}


@app.get("/api/books/pack.xlsx")
def books_pack(request: Request, month: str = ""):
    u = current(request)
    month = month if re.fullmatch(r"\d{4}-\d{2}", month or "") else books.today().strftime("%Y-%m")
    return Response(books.accounts_pack(u["id"], month),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="kanakku-accounts-{month}.xlsx"'})


@app.get("/api/admin/books")
def admin_books(request: Request):
    current(request, admin=True)
    cnt = lambda t: db.one(f"SELECT COUNT(*) n, COUNT(DISTINCT user_id) u FROM {t}")
    rows = []
    for key, label, table in [("book_cash", "Petty cash", "cash_entries"), ("book_credit", "Credit book", "credit_entries"),
                              ("book_loans", "Loans, gold loans and கைமாத்து", "loans"), ("book_chits", "Chit funds (சீட்டு)", "chits"),
                              ("book_bills", "Bills calendar", "bills")]:
        c = cnt(table)
        rows.append({"key": key, "label": label, "enabled": bool(db.setting(key)), "records": c["n"], "users": c["u"]})
    return rows
