"""Private admin page: every enquiry in one place.

    /admin/login            sign in: username + password + 6-digit code from your authenticator app
    /admin/                 list, counts, filters, search, recent admin activity
    /admin/export.csv       download (opens in Excel)
    /admin/lead/{id}        POST: change status or delete (DPDP: a person may ask us to erase their data)
    /admin/logout           POST: sign out

Settings in .env: ADMIN_USER, ADMIN_PASSWORD_HASH (python3 -m api.hashpw), ADMIN_TOTP_SECRET (python3 -m api.totp_setup),
optional ADMIN_ALLOWED_IPS. Sessions: HttpOnly + SameSite=Strict cookie, 30 minutes idle, 8 hours at most.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import html
import io
import os
import time
from contextlib import closing
from typing import Optional

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from . import security as SEC
from .lists import country_name

router = APIRouter()
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731
STATUSES = ["new", "contacted", "demo booked", "proposal sent", "won", "not interested"]
_fails: dict = {}
PAGE_CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters)).hex()
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False


def client_ip(request: Request) -> str:
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "")


def guard_ip(request: Request) -> None:
    if not SEC.ip_allowed(client_ip(request)):
        raise HTTPException(404, "Not found")              # the admin page doesn't exist for anyone else


def admin_session(request: Request) -> dict:
    """The signed-in session, or a redirect to the sign-in page."""
    guard_ip(request)
    s = SEC.get_session(request.cookies.get(SEC.SESSION_COOKIE), request.headers.get("user-agent", ""))
    if not s:
        raise HTTPException(303, "Sign in", headers={"Location": "/admin/login"})
    return s


def check_post(request: Request, s: dict, token: str) -> None:
    origin = request.headers.get("origin")
    host = request.headers.get("host", "")
    if origin and origin not in (f"https://{host}", f"http://{host}"):
        raise HTTPException(403, "Forbidden")
    if not hmac.compare_digest(token or "", s["csrf"]):
        raise HTTPException(403, "Page expired. Reload and try again.")


def _locked(ip: str) -> bool:
    fails = [t for t in _fails.get(ip, []) if time.time() - t < 900]
    _fails[ip] = fails
    return len(fails) >= 8                                  # 8 wrong tries -> locked for 15 minutes


def _cookie_secure(request: Request) -> bool:
    host = request.headers.get("host", "").split(":")[0]
    return host not in ("localhost", "127.0.0.1", "testserver")


LOGIN_CSS = """*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4efe6;font:16px/1.5 -apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#1c231f}
form{width:min(92vw,380px);background:#fffaf1;border:1px solid #ddd2bf;border-radius:20px;padding:28px;display:grid;gap:12px;box-shadow:0 24px 50px -34px rgba(31,61,43,.55)}
h1{margin:0 0 4px;font:700 22px Georgia,serif}h1 span{color:#d9731a}label{font-weight:600;font-size:14px}
input{font:inherit;min-height:48px;padding:10px 14px;border:1.5px solid #cfc3ae;border-radius:12px;background:#fff}input:focus{outline:none;border-color:#1f3d2b;box-shadow:0 0 0 3px rgba(31,61,43,.15)}
button{min-height:50px;border:0;border-radius:999px;background:#d9731a;color:#fff;font:700 16px inherit;cursor:pointer;margin-top:6px}.err{color:#b42318;font-weight:600;margin:0}.hint{color:#6b746e;font-size:13px;margin:0}"""


def login_page(error: str = "", status: int = 200) -> HTMLResponse:
    code = ('<label for="c">6-digit code from your authenticator app</label><input id="c" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required>'
            if os.environ.get("ADMIN_TOTP_SECRET") else "")
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>AllyHive admin · Sign in</title><style>{LOGIN_CSS}</style></head><body>
<form method="post" action="/admin/login" autocomplete="on"><h1><span>A</span>llyH<span>i</span>ve admin</h1>
{f'<p class="err" role="alert">{e(error)}</p>' if error else ''}
<label for="u">Username</label><input id="u" name="username" autocomplete="username" maxlength="60" required autofocus>
<label for="p">Password</label><input id="p" name="password" type="password" autocomplete="current-password" maxlength="200" required>
{code}<button>Sign in</button><p class="hint">8 wrong tries lock sign-in for 15 minutes. Every sign-in is recorded.</p></form></body></html>"""
    return HTMLResponse(page, status_code=status, headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "no-store"})


@router.get("/admin/login", response_class=HTMLResponse)
def login_form(request: Request):
    guard_ip(request)
    return login_page()


@router.post("/admin/login")
def login(request: Request, username: str = Form(""), password: str = Form(""), code: str = Form("")):
    guard_ip(request)
    user, stored, totp = os.environ.get("ADMIN_USER", ""), os.environ.get("ADMIN_PASSWORD_HASH", ""), os.environ.get("ADMIN_TOTP_SECRET", "")
    if not (user and stored):
        return login_page("Admin is not set up yet: add ADMIN_USER and ADMIN_PASSWORD_HASH to .env.", 503)
    origin = request.headers.get("origin")
    host = request.headers.get("host", "")
    if origin and origin not in (f"https://{host}", f"http://{host}"):
        raise HTTPException(403, "Forbidden")
    ip = client_ip(request)
    if _locked(ip):
        SEC.audit("sign-in blocked", "too many wrong tries", ip)
        return login_page("Too many wrong attempts. Try again in 15 minutes.", 429)
    ok = hmac.compare_digest(username[:60], user) & verify_password(password[:200], stored)
    if ok and totp:
        ok = SEC.totp_ok(totp, code, user)
    if not ok:
        _fails.setdefault(ip, []).append(time.time())
        SEC.audit("sign-in failed", f"username {username[:30]!r}", ip)
        time.sleep(0.4)                                      # slows down guessing
        return login_page("Wrong username, password or code.", 401)
    _fails.pop(ip, None)
    token = SEC.create_session(user, request.headers.get("user-agent", ""))
    SEC.audit("signed in", "two-step" if totp else "password only", ip)
    try:
        from . import notify
        notify._safe(lambda _: notify._smtp_send(os.environ.get("NOTIFY_EMAIL", ""), "AllyHive admin: new sign-in",
                                                 notify._layout("New sign-in", f"<p>Someone signed in to the AllyHive admin page at {e(time.strftime('%d %b %Y, %H:%M'))}. "
                                                                "If this wasn't you, change the admin password in .env and restart.</p>"),
                                                 "New sign-in to the AllyHive admin page. If this wasn't you, change the admin password."), {})
    except Exception:
        pass
    resp = RedirectResponse("/admin/", 303)
    resp.set_cookie(SEC.SESSION_COOKIE, token, httponly=True, secure=_cookie_secure(request), samesite="strict", path="/admin", max_age=SEC.MAX_AGE)
    return resp


@router.post("/admin/logout")
def logout(request: Request, token: str = Form("")):
    s = admin_session(request)
    check_post(request, s, token)
    SEC.end_session(request.cookies.get(SEC.SESSION_COOKIE))
    SEC.audit("signed out", "", client_ip(request))
    resp = RedirectResponse("/admin/login", 303)
    resp.delete_cookie(SEC.SESSION_COOKIE, path="/admin")
    return resp


def _rows(kind: str = "", q: str = "", status: str = "", source: str = ""):
    from .main import db
    sql, args = "SELECT * FROM leads WHERE 1=1", []
    if kind:
        sql += " AND kind=?"; args.append(kind)
    if source:
        sql += " AND COALESCE(source, 'direct')=?"; args.append(source)
    if status:
        sql += " AND status=?"; args.append(status)
    if q:
        like = f"%{q}%"
        sql += " AND (first_name LIKE ? OR last_name LIKE ? OR email LIKE ? OR phone LIKE ? OR district LIKE ? OR interest LIKE ? OR message LIKE ? OR area LIKE ? OR state LIKE ? OR country LIKE ?)"
        args += [like] * 10
    with closing(db()) as con:
        return [dict(r) for r in con.execute(sql + " ORDER BY id DESC LIMIT 2000", args)]


def _counts():
    from .main import db
    with closing(db()) as con:
        by_kind = dict(con.execute("SELECT kind, COUNT(*) FROM leads GROUP BY kind").fetchall())
        new = con.execute("SELECT COUNT(*) FROM leads WHERE status='new' AND kind!='feedback'").fetchone()[0]
        verified = con.execute("SELECT COUNT(*) FROM leads WHERE email_verified=1").fetchone()[0]
        week = con.execute("SELECT COUNT(*) FROM leads WHERE kind='demo' AND created_at >= datetime('now','-7 days')").fetchone()[0]
        rating = con.execute("SELECT ROUND(AVG(rating),1), COUNT(rating) FROM leads WHERE rating IS NOT NULL").fetchone()
        top = con.execute("SELECT interest FROM leads WHERE kind='demo'").fetchall()
        by_source = con.execute("SELECT COALESCE(source, 'direct') s, COUNT(*) c FROM leads WHERE kind!='feedback' GROUP BY s ORDER BY c DESC").fetchall()
    tally: dict = {}
    for (i,) in top:
        for part in (i or "").split(", "):
            if part:
                tally[part] = tally.get(part, 0) + 1
    return by_kind, new, week, rating, sorted(tally.items(), key=lambda x: -x[1])[:5], verified, [(r[0], r[1]) for r in by_source]


CSS = """*{box-sizing:border-box}body{margin:0;font:15px/1.5 -apple-system,Segoe UI,Roboto,Arial,sans-serif;background:#f4efe6;color:#1c231f}
header{background:#1f3d2b;color:#f4efe6;padding:16px 24px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
header b{font-size:20px}header b span{color:#f0a458}main{padding:20px 24px;max-width:1400px;margin:auto}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:18px}
.stat{background:#fffaf1;border:1px solid #ddd2bf;border-radius:14px;padding:14px 16px}.stat small{color:#6b746e;display:block}.stat strong{font-size:28px;color:#1f3d2b}
form.f{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}input,select,button{font:inherit;padding:9px 12px;border:1px solid #cfc3ae;border-radius:10px;background:#fff;min-height:42px}
button,.btn{background:#d9731a;color:#fff;border:0;font-weight:700;cursor:pointer;border-radius:10px;padding:9px 14px;text-decoration:none;display:inline-flex;align-items:center}
.btn.g{background:#1f3d2b}table{width:100%;border-collapse:collapse;background:#fffaf1;border:1px solid #ddd2bf;border-radius:14px;overflow:hidden}
th,td{padding:10px 12px;border-bottom:1px solid #eee4d3;text-align:left;vertical-align:top}th{background:#efe6d6;font-size:13px}
td.m{max-width:320px;white-space:pre-wrap;word-break:break-word}.tag{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700}
.demo{background:#fde3cb;color:#8a4310}.src{background:#e3ecf7;color:#1d3f6e}.contact{background:#d8e8dc;color:#1f3d2b}.feedback{background:#e7e0f3;color:#4b3a78}
.row-actions{display:flex;gap:6px;flex-wrap:wrap}.row-actions select,.row-actions button{min-height:34px;padding:4px 8px;font-size:13px}
.del{background:#a33}.ok{color:#2e7d32}.no{color:#b23}a{color:#1f3d2b}
@media(max-width:820px){table,thead,tbody,tr,td{display:block}thead{display:none}tr{border-bottom:2px solid #ddd2bf;padding:8px 0}td{border:0;padding:4px 12px}td::before{content:attr(data-l);font-size:12px;color:#6b746e;display:block}}"""


@router.get("/admin", include_in_schema=False)
def admin_root():
    return RedirectResponse("/admin/", 308)


EVENT_LABELS = {"view": "Page visits", "whatsapp": "WhatsApp button presses", "call": "Call button presses", "email": "Email link presses",
                "ask_open": "Ask AllyHive opened", "pricing_click": "Pricing link presses", "roi_click": "ROI calculator link presses",
                "roi_used": "ROI calculator used", "form_sent": "Demo and contact forms sent", "feedback_sent": "Feedback forms sent",
                "book_click": "Book-a-demo (calendar) button presses",
                "from_chatgpt": "Visits from ChatGPT", "from_gemini": "Visits from Gemini", "from_claude": "Visits from Claude",
                "from_perplexity": "Visits from Perplexity", "from_copilot": "Visits from Copilot", "from_justdial": "Visits from JustDial",
                "from_indiamart": "Visits from IndiaMART", "from_sulekha": "Visits from Sulekha", "from_clutch": "Visits from Clutch", "from_goodfirms": "Visits from GoodFirms",
                "from_facebook": "Visits from Facebook", "from_instagram": "Visits from Instagram", "from_linkedin": "Visits from LinkedIn",
                "from_google": "Visits from Google", "from_whatsapp": "Visits from WhatsApp", "from_youtube": "Visits from YouTube",
                "from_x": "Visits from X (Twitter)", "from_bing": "Visits from Bing", "from_email": "Visits from email links", "from_other": "Visits from other websites"}


def event_label(name: str) -> str:
    if name.startswith("btn_"):
        return "Button: \u201c" + name[4:].replace("_", " ") + "\u201d"
    return EVENT_LABELS.get(name, name)


def activity_rows() -> str:
    from datetime import datetime as _dt, timedelta as _td
    from .main import db
    since = (_dt.now() - _td(days=30)).date().isoformat()
    with closing(db()) as con:
        tot = con.execute("SELECT name, SUM(count) c FROM events WHERE day >= ? GROUP BY name ORDER BY c DESC", (since,)).fetchall()
        rows = []
        for r in tot:
            pages = con.execute("SELECT path, SUM(count) c FROM events WHERE day >= ? AND name = ? GROUP BY path ORDER BY c DESC LIMIT 3", (since, r["name"])).fetchall()
            rows.append(f'<tr><td data-l="Action">{e(event_label(r["name"]))}</td><td data-l="Count">{r["c"]}</td>'
                        f'<td data-l="Top pages">{e(" · ".join("%s (%s)" % (p["path"], p["c"]) for p in pages))}</td></tr>')
    return "".join(rows) or '<tr><td colspan="3">No activity counted yet.</td></tr>'


@router.get("/admin/", response_class=HTMLResponse)
def admin_home(request: Request, kind: str = "", q: str = "", status: str = "", source: str = ""):
    from .main import SOURCES
    sess = admin_session(request)
    kind = kind if kind in ("demo", "contact", "feedback", "guide") else ""
    status = status if status in STATUSES else ""
    source = source if source in SOURCES else ""
    q = q[:80]
    rows = _rows(kind, q, status, source)
    by_kind, new, week, rating, top, verified, by_source = _counts()
    tok = sess["csrf"]
    log_rows = "".join(f'<tr><td data-l="When">{e((a["at"] or "").replace("T", " ")[:16])}</td><td data-l="What">{e(a["action"])}</td>'
                       f'<td data-l="Detail">{e(a["detail"])}</td><td data-l="From">{e(a["ip_hash"])}</td></tr>' for a in SEC.recent_audit()) or '<tr><td colspan="4">No activity yet.</td></tr>'
    opt = lambda val, cur, label=None: f'<option value="{e(val)}"{" selected" if val == cur else ""}>{e(label or val or "All")}</option>'  # noqa: E731
    stats = "".join(f'<div class="stat"><small>{e(k)}</small><strong>{e(v)}</strong></div>' for k, v in [
        ("Demo requests", by_kind.get("demo", 0)), ("Demo requests, last 7 days", week), ("Contact messages", by_kind.get("contact", 0)), ("Guide downloads", by_kind.get("guide", 0)),
        ("Feedback", by_kind.get("feedback", 0)), ("Waiting for a reply", new), ("Emails confirmed", verified),
        ("Average rating", f"{rating[0]} / 5" if rating[1] else "-")])
    top_html = " · ".join(f"{e(n)} ({c})" for n, c in top) or "No demo requests yet"
    src_html = "".join(f'<a class="stat" style="text-decoration:none" href="/admin/?source={e(s)}"><small>From {e(SOURCES.get(s, s))}</small><strong>{c}</strong></a>' for s, c in by_source) or '<div class="stat"><small>Leads by source</small><strong>-</strong></div>'
    body = []
    for r in rows:
        ch = lambda v: '<span class="ok">✓</span>' if v else '<span class="no">✗</span>'  # noqa: E731
        name = e(f"{r['first_name'] or ''} {r['last_name'] or ''}".strip() or "-")
        phone = f'<a href="https://wa.me/{e((r["phone"] or "").lstrip("+"))}" target="_blank" rel="noopener">{e(r["phone"])}</a>' if r["phone"] else "-"
        mail = (f'<a href="mailto:{e(r["email"])}">{e(r["email"])}</a>' + ('<br><small class="ok">✓ confirmed by the visitor</small>' if r.get("email_verified") else '<br><small style="color:#6b746e">not confirmed yet</small>')) if r["email"] else "-"
        stars = ("★" * r["rating"]) if r["rating"] else ""
        sel = "".join(opt(s, r["status"]) for s in STATUSES)
        body.append(f"""<tr><td data-l="Ref">AH-{r['id']:05d}<br><small>{e((r['created_at'] or '').replace('T', ' ')[:16])}</small></td>
<td data-l="Type"><span class="tag {e(r['kind'])}">{e(r['kind'])}</span></td><td data-l="Name">{name}</td><td data-l="Phone">{phone}</td><td data-l="Email">{mail}</td>
<td data-l="Place">{e(', '.join(x for x in (r.get('area'), r['district'], r['state'], country_name(r.get('country') or '')) if x) or '-')}</td><td data-l="Came from"><span class="tag src">{e(SOURCES.get(r.get('source') or 'direct', 'Direct / typed'))}</span>{('<br><small>' + e(r['form_id']) + '</small>') if r.get('form_id') else ''}</td><td data-l="Interest">{e(r['interest'] or '-')}</td>
<td data-l="Message" class="m">{e(stars)} {e(r['message'] or '')}</td><td data-l="Alerts">Email {ch(r['email_sent'])} WhatsApp {ch(r['whatsapp_sent'])} Thank-you {ch(r['confirmation_sent'])}</td>
<td data-l="Status"><form method="post" action="/admin/lead/{r['id']}" class="row-actions"><input type="hidden" name="token" value="{tok}">
<select name="status" aria-label="Status">{sel}</select><button name="action" value="save">Save</button>
<button class="del" name="action" value="delete" onclick="return confirm('Delete this enquiry for good?')">Delete</button></form></td></tr>""")
    table = "".join(body) or '<tr><td colspan="11">Nothing here yet.</td></tr>'
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>AllyHive · Enquiries</title><style>{CSS}</style></head><body>
<header><b><span>A</span>llyH<span>i</span>ve · Enquiries</b><span>Most asked for: {top_html}</span>
<a class="btn" href="/admin/course/">Course students</a>
<form method="post" action="/admin/logout"><input type="hidden" name="token" value="{tok}"><button class="g btn">Sign out</button></form></header><main>
<div class="stats">{stats}</div>
<h2 style="font:700 18px Georgia,serif;margin:6px 0 10px">Where enquiries came from</h2>
<p style="color:#6b746e;margin:0 0 10px;font-size:14px">Facebook, Instagram, LinkedIn and others, from the link's source tag or the referring site. Click a box to see only those enquiries.</p>
<div class="stats">{src_html}</div>
<form class="f" method="get"><select name="kind" aria-label="Type">{opt('', kind)}{opt('demo', kind, 'Demo requests')}{opt('contact', kind, 'Contact')}{opt('feedback', kind, 'Feedback')}{opt('guide', kind, 'Guide downloads')}</select>
<select name="status" aria-label="Status">{opt('', status, 'Any status')}{''.join(opt(s, status) for s in STATUSES)}</select>
<select name="source" aria-label="Came from">{opt('', source, 'Any source')}{''.join(opt(k, source, 'From ' + v) for k, v in SOURCES.items())}</select>
<input name="q" value="{e(q)}" placeholder="Search name, phone, place, country, service" aria-label="Search"><button class="g btn">Filter</button>
<a class="btn" href="/admin/export.csv?kind={e(kind)}&status={e(status)}&source={e(source)}&q={e(q)}">Download Excel (CSV)</a></form>
<table><thead><tr><th>Ref</th><th>Type</th><th>Name</th><th>Phone</th><th>Email</th><th>Place</th><th>Came from</th><th>Interest</th><th>Message</th><th>Alerts</th><th>Status</th></tr></thead>
<tbody>{table}</tbody></table>
<h2 style="font:700 18px Georgia,serif;margin:26px 0 10px">Website activity, last 30 days</h2>
<p style="color:#6b746e;margin:0 0 10px;font-size:14px">Anonymous counts only: no cookies, no names, no IP addresses.</p>
<table><thead><tr><th>Action</th><th>Count</th><th>Top pages</th></tr></thead><tbody>{activity_rows()}</tbody></table>
<h2 style="font:700 18px Georgia,serif;margin:26px 0 10px">Recent admin activity</h2>
<table><thead><tr><th>When</th><th>What</th><th>Detail</th><th>From (hashed)</th></tr></thead><tbody>{log_rows}</tbody></table></main></body></html>"""
    return HTMLResponse(page, headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "no-store"})


@router.get("/admin/export.csv")
def export_csv(request: Request, kind: str = "", q: str = "", status: str = "", source: str = ""):
    from .main import SOURCES
    admin_session(request)
    SEC.audit("exported CSV", f"kind={kind or 'all'} status={status or 'any'} q={q[:40]!r}", client_ip(request))
    rows = _rows(kind if kind in ("demo", "contact", "feedback", "guide") else "", q[:80], status if status in STATUSES else "", source if source in SOURCES else "")
    cols = ["id", "created_at", "kind", "status", "first_name", "last_name", "email", "email_verified", "phone", "country", "state", "district", "area", "source", "interest", "rating", "message", "page"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:   # a leading = + - @ would run as a formula in Excel: neutralise it
        w.writerow(["'" + str(r[c]) if isinstance(r[c], str) and r[c][:1] in "=+-@\t\r" else r[c] for c in cols])
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="allyhive-enquiries-{time.strftime("%Y-%m-%d")}.csv"'})


@router.post("/admin/lead/{lead_id}")
def update_lead(request: Request, lead_id: int, action: str = Form(...), token: str = Form(""), status: Optional[str] = Form(None)):
    sess = admin_session(request)
    check_post(request, sess, token)
    from .main import db
    with closing(db()) as con, con:
        if action == "delete":
            con.execute("DELETE FROM leads WHERE id=?", (lead_id,))
        elif action == "save" and status in STATUSES:
            con.execute("UPDATE leads SET status=? WHERE id=?", (status, lead_id))
        else:
            raise HTTPException(400, "Bad request")
    SEC.audit("deleted enquiry" if action == "delete" else "changed status", f"AH-{lead_id:05d}" + ("" if action == "delete" else f" -> {status}"), client_ip(request))
    return RedirectResponse("/admin/", 303)
