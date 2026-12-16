"""Local preview on your Mac: the website and the forms backend together on one address.
    uvicorn api.dev:app --port 8620       (start.sh does this for you)
"""
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from .main import app

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "dist", html=True), name="site")
