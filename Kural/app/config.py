"""Settings read from .env (never hard-coded)."""
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
WEB_DIR = ROOT / "web"


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

APP_ENV = os.getenv("APP_ENV", "development")
APP_URL = os.getenv("APP_URL", "http://localhost:8040")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
ORG_NAME = os.getenv("ORG_NAME", "Demo City Corporation")
ORG_NAME_TA = os.getenv("ORG_NAME_TA", "டெமோ நகர மாநகராட்சி")
HELPLINE = os.getenv("HELPLINE", "+91 95001 30111")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "kural.info@skminimart.com")
DEMO_SEED = os.getenv("DEMO_SEED", "1") == "1"
MAX_CONCURRENCY = int(os.getenv("KURAL_MAX_CONCURRENCY", "5"))
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DB_PATH = Path(os.getenv("KURAL_DB", str(DATA_DIR / "kural.db")))

_secret = os.getenv("SECRET_KEY", "")
if not _secret:
    # development only: a stable random secret stored beside the database
    sf = DATA_DIR / ".secret"
    DATA_DIR.mkdir(exist_ok=True)
    if not sf.exists():
        sf.write_text(secrets.token_urlsafe(48))
    _secret = sf.read_text().strip()
SECRET_KEY = _secret

# rough OpenAI price per million tokens (USD) for the admin cost view; edit if pricing changes
PRICE_IN_PER_M = float(os.getenv("KURAL_PRICE_IN", "0.40"))
PRICE_OUT_PER_M = float(os.getenv("KURAL_PRICE_OUT", "1.60"))

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000


def check_production() -> None:
    """Refuse to start in production with unsafe settings."""
    if APP_ENV != "production":
        return
    problems = []
    if len(os.getenv("SECRET_KEY", "")) < 32:
        problems.append("SECRET_KEY missing or shorter than 32 characters")
    if not APP_URL.startswith("https://"):
        problems.append("APP_URL must start with https://")
    if not ADMIN_PASSWORD or len(ADMIN_PASSWORD) < 12:
        problems.append("ADMIN_PASSWORD must be set and at least 12 characters")
    if DEMO_SEED and os.getenv("SHOWCASE", "0") != "1":
        problems.append("DEMO_SEED must be 0 in production (set SHOWCASE=1 only for a public sample-data demo site)")
    if problems:
        raise SystemExit("Kural will not start in production: " + "; ".join(problems))


def mode() -> str:
    return "live" if OPENAI_API_KEY else "demo"
