"""Kalam web app entry point.  Run with:  uvicorn app.main:app"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from .config import config
from .db import Run, SessionLocal, User, db_session, init_db, utcnow
from .deps import CSRF_COOKIE, Redirect, csrf_protect, render
from .routes import admin, auth, public, workspace
from .security import hash_password, new_token


def seed_admin() -> None:
    if not (config.ADMIN_EMAIL and config.ADMIN_PASSWORD):
        return
    with db_session() as db:
        email = config.ADMIN_EMAIL.strip().lower()
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            # ADMIN_EMAIL was changed in .env: move the existing admin login to the new email
            old = db.scalar(select(User).where(User.role == "admin", User.name == "Kalam Admin"))
            if old is not None:
                old.email, old.password_hash = email, hash_password(config.ADMIN_PASSWORD)
                return
            db.add(User(email=email, name="Kalam Admin", role="admin", password_hash=hash_password(config.ADMIN_PASSWORD)))
        elif user.role != "admin":
            user.role = "admin"


def seed_demo_user() -> None:
    """Optional ready-made user account for demos (DEMO_USER_EMAIL / DEMO_USER_PASSWORD in .env)."""
    if not (config.DEMO_USER_EMAIL and config.DEMO_USER_PASSWORD):
        return
    from .routes.auth import create_sample_for

    with db_session() as db:
        email = config.DEMO_USER_EMAIL.strip().lower()
        if db.scalar(select(User).where(User.email == email)) is None:
            old = db.scalar(select(User).where(User.role != "admin", User.name == "Demo User"))
            if old is not None:  # DEMO_USER_EMAIL was changed in .env: keep the same account and reports
                old.email, old.password_hash = email, hash_password(config.DEMO_USER_PASSWORD)
                return
            user = User(email=email, name="Demo User", password_hash=hash_password(config.DEMO_USER_PASSWORD))
            db.add(user)
            db.flush()
            create_sample_for(db, user)


def upgrade_old_reports() -> None:
    """Reports saved by an older Kalam version use a different layout. Refresh samples,
    and mark any other old report so it doesn't break the page."""
    import json

    from .crew.runner import load_sample

    with db_session() as db:
        for run in db.scalars(select(Run).where(Run.report_json != "")):
            try:
                data = json.loads(run.report_json)
            except ValueError:
                data = {}
            if "competitors" in data:
                continue
            if run.is_sample:
                run.report_json, run.market_b = json.dumps(load_sample()), ""
            else:
                run.report_json, run.status = "", "failed"
                run.error = "This report was made with an older version of Kalam. Please run the research again."


def recover_stale_runs() -> None:
    """Runs that were working when the server stopped can't resume; mark them clearly."""
    with db_session() as db:
        for run in db.scalars(select(Run).where(Run.status.in_(["queued", "running"]))):
            run.status, run.finished_at = "failed", utcnow()
            run.error = "The server restarted while this report was being researched. Please start it again."


def setup_logging() -> None:
    """Errors go to data/logs/kalam.log so problems can be read later (keys are never logged)."""
    import logging
    from logging.handlers import RotatingFileHandler

    folder = config.DATA_DIR / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("kalam")
    if not log.handlers:
        h = RotatingFileHandler(folder / "kalam.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not config.SECRET_KEY or len(config.SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY in .env must be at least 32 characters. Run ./start.sh to create one.")
    init_db()
    setup_logging()
    seed_admin()
    seed_demo_user()
    recover_stale_runs()
    upgrade_old_reports()
    if config.START_SCHEDULER:
        from .services.maintenance import start_scheduler
        start_scheduler()
    yield


app = FastAPI(title="Kalam", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan,
              dependencies=[Depends(csrf_protect)])

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; "
       "form-action 'self' https://accounts.google.com; object-src 'none'")


@app.middleware("http")
async def security_layer(request: Request, call_next):
    token = request.cookies.get(CSRF_COOKIE) or new_token(24)
    request.state.csrf = token
    response = await call_next(request)
    if CSRF_COOKIE not in request.cookies:
        response.set_cookie(CSRF_COOKIE, token, httponly=False, secure=config.COOKIE_SECURE, samesite="strict",
                            path="/", max_age=86400 * 7)
    h = response.headers
    h["Content-Security-Policy"] = CSP
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "strict-origin-when-cross-origin"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    h["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    if config.COOKIE_SECURE:
        h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    path = request.url.path
    if path.startswith(("/app", "/admin", "/api", "/s/", "/auth")):
        h["Cache-Control"] = "no-store"
    return response


# OAuth state for Google sign-in only (signed cookie)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY or new_token(), session_cookie="kalam_oauth",
                   same_site="lax", https_only=config.COOKIE_SECURE, max_age=600)

app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "app" / "static")), name="static")
app.include_router(public.router)
app.include_router(auth.router)
app.include_router(workspace.router)
app.include_router(admin.router)


@app.exception_handler(Redirect)
async def _redirect(_: Request, exc: Redirect):
    return RedirectResponse(exc.url, status_code=303)


@app.exception_handler(StarletteHTTPException)
async def _http_error(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api") or "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"error": exc.detail if exc.status_code != 404 else "Not found"}, status_code=exc.status_code)
    with SessionLocal() as db:
        if exc.status_code == 403:
            return render(request, "public/error.html", {"title": "That didn't go through",
                                                         "message": exc.detail or "You can't do that."},
                          status_code=403, db=db)
        if exc.status_code == 404:
            return render(request, "public/404.html", {}, status_code=404, db=db)
        return render(request, "public/error.html", {"title": "Something's off", "message": str(exc.detail or "")},
                      status_code=exc.status_code, db=db)


@app.exception_handler(RequestValidationError)
async def _bad_input(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api"):
        return JSONResponse({"error": "Some input wasn't valid."}, status_code=422)
    with SessionLocal() as db:
        return render(request, "public/error.html", {"title": "Check what you entered",
                                                     "message": "Some input wasn't valid. Go back and try again."},
                      status_code=422, db=db)


@app.exception_handler(Exception)
async def _crash(request: Request, exc: Exception):  # never show tracebacks to visitors
    import logging
    logging.getLogger("kalam").error("Page error on %s", request.url.path, exc_info=exc)
    with SessionLocal() as db:
        return render(request, "public/error.html", {"title": "Something went wrong",
                                                     "message": "The error has been noted. Please try again."},
                      status_code=500, db=db)
