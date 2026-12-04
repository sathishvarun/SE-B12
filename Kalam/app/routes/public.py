"""Public pages: landing, sample report, contact, legal, PWA files."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import FileResponse, JSONResponse

from ..config import config
from ..crew.runner import load_sample
from ..db import ContactMessage, get_db
from ..deps import load_session, redirect, render
from ..security import client_ip, limiter, valid_email
from ..services.report_view import enrich

router = APIRouter()
STATIC = config.BASE_DIR / "app" / "static"

LEGAL = {
    "terms": "Terms of use",
    "privacy": "Privacy notice",
    "ai": "AI disclaimer",
    "acceptable-use": "Acceptable use",
}


@router.get("/")
def landing(request: Request, db=Depends(get_db)):
    sample = load_sample()
    return render(request, "public/landing.html", {"sample": sample}, db=db)


@router.get("/sample")
def sample_report(request: Request, db=Depends(get_db)):
    report = load_sample()

    class _Run:  # minimal stand-in so the report template can render the sample
        id = "sample"; is_sample = True; simulated = False; created_at = None; duration_seconds = 0; searches = 0

    return render(request, "app/report.html", {"run": _Run(), "r": enrich(report), "public_sample": True}, db=db)


@router.get("/contact")
def contact_page(request: Request, db=Depends(get_db)):
    user = load_session(request, db)[0]
    prefill = request.query_params.get("q", "")[:500]
    return render(request, "public/contact.html", {"form": {"message": prefill,
                                                            "name": user.name if user else "",
                                                            "email": user.email if user else ""}}, db=db)


@router.post("/contact")
def contact(request: Request, name: str = Form(""), email: str = Form(""), topic: str = Form("question"),
            message: str = Form(""), website: str = Form(""), db=Depends(get_db)):
    form = {"name": name.strip()[:120], "email": email.strip()[:255], "message": message.strip()[:3000],
            "topic": topic if topic in {"question", "demo", "feedback", "problem"} else "question"}
    if website:
        return render(request, "public/contact.html", {"form": {}, "sent": True}, db=db)
    if not limiter.allow(f"contact:{client_ip(request)}", 5, 3600):
        return render(request, "public/contact.html", {"form": form, "error": "Too many messages. Try later."},
                      status_code=429, db=db)
    if not form["name"] or not valid_email(form["email"]) or len(form["message"]) < 5:
        return render(request, "public/contact.html",
                      {"form": form, "error": "Add your name, a valid email and a short message."},
                      status_code=400, db=db)
    user = load_session(request, db)[0]
    db.add(ContactMessage(user_id=user.id if user else None, **form))
    db.commit()
    return render(request, "public/contact.html", {"form": {}, "sent": True}, db=db)


@router.get("/legal/{page}")
def legal(page: str, request: Request, db=Depends(get_db)):
    if page not in LEGAL:
        return render(request, "public/404.html", {}, status_code=404, db=db)
    return render(request, f"legal/{page}.html", {"title": LEGAL[page], "pages": LEGAL}, db=db)


@router.get("/paused")
def paused(request: Request, db=Depends(get_db)):
    return render(request, "public/paused.html", {}, db=db)


@router.get("/manifest.webmanifest")
def manifest():
    return JSONResponse({
        "name": "Kalam", "short_name": "Kalam", "start_url": "/app", "display": "standalone",
        "background_color": "#FFF8EC", "theme_color": "#6D1131",
        "description": "Market-entry research by a team of AI agents.",
        "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }, media_type="application/manifest+json")


@router.get("/sw.js")
def service_worker():
    return FileResponse(STATIC / "js" / "sw.js", media_type="text/javascript",
                        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})


@router.get("/favicon.ico")
def favicon():
    return FileResponse(STATIC / "img" / "favicon.svg", media_type="image/svg+xml")


@router.get("/healthz")
def healthz():
    return {"ok": True}


@router.get("/robots.txt")
def robots():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse("User-agent: *\nDisallow: /app\nDisallow: /admin\nDisallow: /s/\nDisallow: /api\n")


def go_home():
    return redirect("/")
