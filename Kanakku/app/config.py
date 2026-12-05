"""Settings read from .env. Nothing secret is ever printed."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file() -> None:
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env_file()


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


APP_ENV = env("APP_ENV", "development")
APP_URL = env("APP_URL", "http://localhost:8000").rstrip("/")
SECRET_KEY = env("SECRET_KEY", "")
DATA_DIR = Path(env("DATA_DIR", str(BASE_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "kanakku.db"

ADMIN_EMAIL = env("ADMIN_EMAIL", "admin@kanakku.local").lower()
ADMIN_PASSWORD = env("ADMIN_PASSWORD", "")
DEMO_EMAIL = "demo@kanakku.local"
DEMO_PASSWORD = env("DEMO_PASSWORD", "Kanakku-Demo-2026")

OPENAI_API_KEY = env("OPENAI_API_KEY", "")
OPENAI_MODEL = env("OPENAI_MODEL", "gpt-4.1-mini")
LLM_MODE = env("KANAKKU_LLM", "openai")  # "openai" or "fake" (tests / QA only)

# Cost view in admin: USD per million tokens, converted to rupees
PRICE_IN_USD_PER_M = float(env("PRICE_IN_USD_PER_M", "0.4"))
PRICE_OUT_USD_PER_M = float(env("PRICE_OUT_USD_PER_M", "1.6"))
USD_TO_INR = float(env("USD_TO_INR", "88"))

GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET", "")

SECURE_COOKIES = APP_URL.startswith("https://")

# Contact sales (shown on the site and in Quick help)
SALES_PHONE = env("SALES_PHONE", "+91 95001 30111")
SALES_EMAIL = env("SALES_EMAIL", "info@skminimart.com")
SALES_WHATSAPP = env("SALES_WHATSAPP", "919500130111")

# Email alerts to the admin (optional). Gmail / Google Workspace: smtp.gmail.com, port 587, App Password.
SMTP_HOST = env("SMTP_HOST", "")
SMTP_PORT = int(env("SMTP_PORT", "587") or 587)
SMTP_USER = env("SMTP_USER", "")
SMTP_PASSWORD = env("SMTP_PASSWORD", "")
MAIL_FROM = env("MAIL_FROM", "")
ADMIN_NOTIFY_EMAIL = env("ADMIN_NOTIFY_EMAIL", "")

DEFAULT_SETTINGS = {
    "max_upload_mb": "10",
    "max_retries": "3",
    "retention_days": "30",
    "daily_question_limit": "40",
    "max_rows": "200000",
    "money_enabled": "1",
    "money_ai_categorise": "1",
    "money_retention_days": "400",
    "money_max_pdf_pages": "50",
    "money_src_phonepe": "1",
    "money_src_gpay": "1",
    "money_src_paytm": "1",
    "money_src_bank": "1",
    "money_src_other": "1",
}


def production_problems() -> list[str]:
    """The server refuses to start in production if any of these are true."""
    p = []
    if len(SECRET_KEY) < 32:
        p.append("SECRET_KEY must be at least 32 characters")
    if not APP_URL.startswith("https://"):
        p.append("APP_URL must start with https://")
    if len(ADMIN_PASSWORD) < 12:
        p.append("ADMIN_PASSWORD must be at least 12 characters")
    if LLM_MODE != "openai":
        p.append("KANAKKU_LLM must be 'openai' in production")
    if not OPENAI_API_KEY:
        p.append("OPENAI_API_KEY is empty")
    return p
