"""Public pages: privacy policy, terms, security, health check."""
from fastapi import APIRouter, Request

from ..web import render

router = APIRouter()


@router.get("/legal/{page}")
def legal(page: str, request: Request):
    if page not in ("privacy", "terms", "security"):
        from fastapi import HTTPException
        raise HTTPException(404, "Not found.")
    return render(request, f"legal/{page}.html")


@router.get("/healthz")
def health():
    return {"ok": True}
