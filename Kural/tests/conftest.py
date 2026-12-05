import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = tempfile.mkdtemp()
os.environ["KURAL_DB"] = os.path.join(_tmp, "test.db")
os.environ["ADMIN_EMAIL"] = "admin@test-kural.local"
os.environ["ADMIN_PASSWORD"] = "Admin-Test-Pass-2026"
os.environ["OPENAI_API_KEY"] = ""
os.environ["DEMO_SEED"] = "1"
os.environ["APP_ENV"] = "test"
