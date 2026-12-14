"""SK Mini Mart CRM — app entry point. Run with ./start.sh"""
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import settings
from .db import Base, engine
from .routes import (agents, api, auth, crm, demo, erp_extra, finance, sales_extra, helpdesk, insights, inventory, legal, marketing, pages, people, platform,
                     service, setup)
from .security import LoginRequired
from .web import render

_stop = threading.Event()


def _journey_loop():
    from .agents.orchestrator import run_journeys
    from .agents import collections_agent, helpdesk_agent, stock_agent
    from .db import session_scope
    while not _stop.wait(settings.JOURNEY_TICK_SECONDS):
        try:
            run_journeys()
            with session_scope() as db:
                helpdesk_agent.escalate_overdue(db)
                stock_agent.check(db)
                collections_agent.check(db)
                from .routes.erp_extra import remind_tasks
                remind_tasks(db)
            with session_scope() as db:
                from .services.feedback_report import nightly
                nightly(db)  # 9 PM IST Excel feedback report
        except Exception:  # noqa: BLE001 - keep the loop alive
            time.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from .cleanup import clear_on_start_if_asked, restore_ceo_login
    from .upgrade import upgrade_sqlite
    cleared = clear_on_start_if_asked()
    if cleared:
        print(f"\n  {cleared}\n")
    note = upgrade_sqlite(Base.metadata)
    if note:
        print(f"\n  {note}\n")
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        from sqlalchemy import text
        raw = (Path(__file__).resolve().parent.parent / "db" / "postgres_rls.sql").read_text()
        sql = "\n".join(line for line in raw.splitlines() if not line.strip().startswith("--"))
        with engine.begin() as conn:
            for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
                conn.execute(text(stmt))
    from .seed import seed
    seed(quiet_owner=bool(cleared))
    restore_ceo_login()
    from .demo import ensure_demo_company
    ensure_demo_company()
    try:  # self-check so a missing library shows up in the server log at start, not as an error page later
        import openpyxl
        print(f"[startup] Excel reports ready (openpyxl {openpyxl.__version__})", flush=True)
    except ImportError:
        print("[startup] WARNING Excel reports unavailable: openpyxl is not installed", flush=True)
    worker = None
    if not settings.TESTING:
        worker = threading.Thread(target=_journey_loop, daemon=True)
        worker.start()
    yield
    _stop.set()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY, session_cookie="skcrm_session",
                   max_age=settings.SESSION_HOURS * 3600, same_site="lax", https_only=settings.COOKIE_SECURE)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(self)"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'self'")
    if settings.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith(("/static", "/legal")) is False:
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(LoginRequired)
async def _login_required(request: Request, exc: LoginRequired):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "Please sign in again."}, status_code=401)
    return RedirectResponse(f"/login?next={request.url.path}", status_code=303)


@app.exception_handler(HTTPException)
async def _http_error(request: Request, exc: HTTPException):
    if request.url.path.startswith(("/api/", "/webhooks/")):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)
    titles = {403: "You don't have access to this", 404: "We couldn't find that page"}
    return render(request, "error.html", status_code=exc.status_code, code=exc.status_code,
                  title=titles.get(exc.status_code, "Something went wrong"), message=exc.detail)


app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
for module in (auth, demo, pages, crm, sales_extra, erp_extra, marketing, service, people, finance, helpdesk, legal, inventory, insights, agents, setup, platform, api):
    app.include_router(module.router)
