"""Kalam settings, read once from the .env file."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    APP_NAME = "Kalam"
    BASE_DIR = BASE_DIR
    BASE_URL = os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'kalam.db'}")
    DATA_DIR = BASE_DIR / "data"
    BACKUP_DIR = BASE_DIR / "data" / "backups"
    EXPORT_DIR = BASE_DIR / "data" / "exports"

    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "")
    DEFAULT_MODEL = os.getenv("KALAM_MODEL", "claude-sonnet-5-5")

    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")

    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
    DEMO_USER_EMAIL = os.getenv("DEMO_USER_EMAIL", "")
    DEMO_USER_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "")

    COOKIE_SECURE = _bool("COOKIE_SECURE", False)
    TRUST_PROXY = _bool("TRUST_PROXY", False)  # true only behind nginx, so X-Forwarded-For can be believed
    SIMULATE_RUNS = _bool("KALAM_SIMULATE", False)
    START_SCHEDULER = _bool("KALAM_SCHEDULER", True)

    OPERATOR_NAME = os.getenv("OPERATOR_NAME", "Sathish Sakthivel")
    OPERATOR_CITY = os.getenv("OPERATOR_CITY", "Coimbatore, Tamil Nadu, India")

    @classmethod
    def google_enabled(cls) -> bool:
        return bool(cls.GOOGLE_CLIENT_ID and cls.GOOGLE_CLIENT_SECRET)

    @classmethod
    def keys_ready(cls) -> bool:
        return bool(cls.ANTHROPIC_API_KEY and cls.SERPAPI_API_KEY)


config = Config()
