"""Settings loaded from .env (never committed). Change APP_NAME here to rename the product."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "Dealora"


def _load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()


def get(key, default=""):
    return os.environ.get(key, default)


DB_PATH = get("DB_PATH", str(ROOT / "data" / "dealora.db"))
BASE_URL = get("BASE_URL", "http://localhost:8640").rstrip("/")
SECRET_KEY = get("SECRET_KEY", "dev-only-change-me")
AI_MODEL = get("AI_MODEL", "claude-opus-5-5")


def google_ready():
    return bool(get("GOOGLE_CLIENT_ID") and get("GOOGLE_CLIENT_SECRET"))


def ai_ready():
    return bool(get("ANTHROPIC_API_KEY"))


def whatsapp_ready():
    return bool(get("WHATSAPP_TOKEN") and get("WHATSAPP_PHONE_ID"))


def telegram_ready():
    return bool(get("TELEGRAM_BOT_TOKEN"))
