"""Real requests through the real nginx.conf, in front of the real backend.

Catches what tests of the backend alone cannot: an address nginx refuses (the admin sign-in bug of Dec 2026),
a missing redirect, a header that isn't sent. Skipped where nginx isn't installed (the server itself runs nginx in Docker).
"""
import http.client
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NGINX = shutil.which("nginx") or ("/usr/sbin/nginx" if os.path.exists("/usr/sbin/nginx") else None)
pytestmark = pytest.mark.skipif(not NGINX, reason="nginx is not installed here")


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    d = tmp_path_factory.mktemp("ng")
    api_port, web_port = free_port(), free_port()
    data = d / "data"; data.mkdir()
    env = dict(os.environ, DATA_DIR=str(data), ENV_FILE=str(d / "none.env"), CHECK_EMAIL_DNS="0", DIGEST_HOUR="off",
               SITE_URL="https://www.allyhive.in", ADMIN_USER="owner")
    sys.path.insert(0, str(ROOT))
    from api.hashpw import make
    env["ADMIN_PASSWORD_HASH"] = make("correct horse battery")
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
                           cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in ("security-headers.conf", "security-headers-admin.conf", "security-headers-shared.conf"):
        shutil.copy(ROOT / f, d / f)
    conf = (ROOT / "nginx.conf").read_text()
    conf = (conf.replace("/etc/nginx/security-headers", f"{d}/security-headers").replace("http://api:8000", f"http://127.0.0.1:{api_port}")
                .replace("root /usr/share/nginx/html;", f"root {ROOT / 'dist'};").replace("listen 8080;", f"listen 127.0.0.1:{web_port};"))
    (d / "site.conf").write_text(conf)
    tmp = " ".join(f"{k}_temp_path {d}/{k};" for k in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))
    (d / "nginx.conf").write_text(f"daemon off;\npid {d}/n.pid;\nerror_log {d}/err.log;\nevents {{}}\nhttp {{\n include /etc/nginx/mime.types;\n"
                                  f" access_log off;\n {tmp}\n include {d}/site.conf;\n}}\n")
    ng = subprocess.Popen([NGINX, "-c", str(d / "nginx.conf")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            if req(web_port, "GET", "/api/health")[0] == 200:
                break
        except OSError:
            pass
        time.sleep(0.25)
    yield web_port
    ng.terminate(); api.terminate()
    ng.wait(5); api.wait(5)


def req(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, body=body, headers={"Host": "www.allyhive.in", **(headers or {})})
    r = c.getresponse()
    out = (r.status, dict(r.getheaders()), r.read())
    c.close()
    return out


FORM = {"Origin": "https://www.allyhive.in", "Content-Type": "application/x-www-form-urlencoded"}
JSONH = {"Origin": "https://www.allyhive.in", "Content-Type": "application/json"}


def test_pages_and_security_headers(site):
    st, h, body = req(site, "GET", "/")
    assert st == 200 and b"AllyHive" in body
    assert "max-age" in h.get("Strict-Transport-Security", "") and "default-src 'self'" in h.get("Content-Security-Policy", "")
    assert req(site, "GET", "/pricing/")[0] == 200 and req(site, "GET", "/roi-calculator/")[0] == 200


def test_admin_sign_in_reaches_the_app(site):
    st, _, body = req(site, "POST", "/admin/login", "username=x&password=y&code=000000", FORM)
    assert st == 401 and b"Wrong username, password or code" in body      # the app answered: nginx let it through
    assert req(site, "POST", "/admin/logout", "token=x", FORM)[0] != 405


def test_forms_and_counts_reach_the_app(site):
    assert req(site, "POST", "/api/event", '{"e":"view","p":"/"}', JSONH)[0] == 204
    st, _, body = req(site, "POST", "/api/leads", "{}", JSONH)
    assert st in (400, 422) and body                                         # the app validated it


def test_everything_else_is_refused(site):
    assert req(site, "GET", "/api/leads")[0] == 405
    assert req(site, "DELETE", "/")[0] == 405
    assert req(site, "POST", "/pricing/", "x", FORM)[0] == 405
    assert req(site, "GET", "/api/anything")[0] == 404
    with pytest.raises((http.client.RemoteDisconnected, ConnectionResetError)):   # scanners get no answer at all
        req(site, "GET", "/wp-login.php")


def test_old_addresses_redirect(site):
    for old, new in (("/privacy", "/privacy-policy/"), ("/privacy/", "/privacy-policy/"), ("/terms-of-service/", "/terms/"), ("/blog/", "/resources/"),
                     ("/ai-automation-salem/", "/"), ("/services/digital-marketing-seo/", "/services/")):
        st, h, _ = req(site, "GET", old)
        assert st == 301 and h["Location"].endswith(new), old


def test_shared_images_can_be_embedded_elsewhere(site):
    # email signatures (Gmail), share previews and Google's logo fetch need these images from another site
    for path in ("/email-logo.png", "/logo.png", "/og.png"):
        st, h, _ = req(site, "GET", path)
        assert st == 200 and h.get("Cross-Origin-Resource-Policy") == "cross-origin", path
    st, h, _ = req(site, "GET", "/favicon.svg")
    assert h.get("Cross-Origin-Resource-Policy") == "same-origin"
