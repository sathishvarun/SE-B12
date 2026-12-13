"""App settings. Values come from the .env file in the project folder (see .env.example)."""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def _load_env() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env()


def _s(name: str, default: str = "") -> str:
    """Setting value; an empty line in .env (e.g. DATABASE_URL=) means 'use the default'."""
    return (os.getenv(name) or "").strip() or default


def _bool(name: str, default: bool = False) -> bool:
    return _s(name, str(default)).lower() in {"1", "true", "yes", "on"}


def _secret_key() -> str:
    key = _s("SECRET_KEY", "").strip()
    if key:
        return key
    key_file = DATA_DIR / ".secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_urlsafe(48)
    key_file.write_text(key)
    os.chmod(key_file, 0o600)
    return key


class Settings:
    APP_NAME = _s("APP_NAME", "SK Mini Mart CRM")
    COMPANY_NAME = _s("COMPANY_NAME", "SK Mini Mart")
    COMPANY_ADDRESS = _s("COMPANY_ADDRESS", "No 18, Ambigai Nagar, Ganapathy, Coimbatore, Tamil Nadu")
    COMPANY_PHONE = _s("COMPANY_PHONE", "+91-9500130111")
    BASE_URL = _s("BASE_URL", "http://localhost:8000").rstrip("/")
    SECRET_KEY = _secret_key()
    DATABASE_URL = _s("DATABASE_URL", f"sqlite:///{DATA_DIR / 'crm.db'}")
    COOKIE_SECURE = _bool("COOKIE_SECURE", False)
    SESSION_HOURS = int(_s("SESSION_HOURS", "8"))

    # Mail (Google Workspace SMTP relay). Empty SMTP_HOST = mails are saved to the outbox instead of sent.
    SMTP_HOST = _s("SMTP_HOST", "")
    SMTP_PORT = int(_s("SMTP_PORT", "587"))
    SMTP_USER = _s("SMTP_USER", "")
    SMTP_PASSWORD = _s("SMTP_PASSWORD", "")
    SMTP_STARTTLS = _bool("SMTP_STARTTLS", True)
    MAIL_FROM = _s("MAIL_FROM", "crm@skminimart.com")
    MAIL_FROM_NAME = _s("MAIL_FROM_NAME", "SK Mini Mart CRM")
    MAIL_SALES_FROM = _s("MAIL_SALES_FROM", "sales@skminimart.com")
    MAIL_REPLY_TO = _s("MAIL_REPLY_TO", "crm.info@skminimart.com")
    MAIL_DEMO = _s("MAIL_DEMO", "crm.demo@skminimart.com")
    ADMIN_NOTIFY_EMAIL = _s("ADMIN_NOTIFY_EMAIL", "info@skminimart.com")

    # AI models (Ollama on the same server). If Ollama is not running, agents use rule-based replies.
    AI_ENABLED = _bool("AI_ENABLED", True)
    OLLAMA_URL = _s("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    OLLAMA_MODEL = _s("OLLAMA_MODEL", "qwen2.5:7b")
    OLLAMA_FAST_MODEL = _s("OLLAMA_FAST_MODEL", "qwen2.5:1.5b")
    OLLAMA_TIMEOUT = float(_s("OLLAMA_TIMEOUT", "45"))

    # WhatsApp Cloud API (Meta). Empty token = messages are kept in the inbox as "not sent (WhatsApp not connected)".
    WHATSAPP_TOKEN = _s("WHATSAPP_TOKEN", "")
    WHATSAPP_PHONE_ID = _s("WHATSAPP_PHONE_ID", "")
    WHATSAPP_VERIFY_TOKEN = _s("WHATSAPP_VERIFY_TOKEN", "")
    WHATSAPP_APP_SECRET = _s("WHATSAPP_APP_SECRET", "")
    WHATSAPP_TENANT_SLUG = _s("WHATSAPP_TENANT_SLUG", "sk-mini-mart")

    # First owner account (created on first start only)
    OWNER_NAME = _s("OWNER_NAME", "Sathish")
    OWNER_EMAIL = _s("OWNER_EMAIL", "owner@skminimart.com")
    OWNER_PASSWORD = _s("OWNER_PASSWORD", "")
    JOURNEY_TICK_SECONDS = int(_s("JOURNEY_TICK_SECONDS", "60"))
    TESTING = _bool("TESTING", False)
    # Sample data: on by default for a first look. Once you clear it (data/live-mode exists) it is never added again.
    # data/load-sample-data asks for the sample company back (it wins over live-mode).
    LIVE_MODE = (not TESTING and not (DATA_DIR / "load-sample-data").exists()
                 and ((DATA_DIR / "live-mode").exists() or (DATA_DIR / "clear-sample-data").exists()))
    SEED_DEMO = _bool("SEED_DEMO", True) and not LIVE_MODE
    # A separate demo company for friends and testers (shared password, one-click logins, feedback form). Never touches your real company.
    DEMO_COMPANY = _bool("DEMO_COMPANY", True) and not TESTING


settings = Settings()
