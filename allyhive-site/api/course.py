"""Course terms: students read and sign them on /course-terms/, and the owner sees every signature in /admin/course/.

    POST /api/course-terms                 a signature (JSON)
    GET  /api/verify/course/{id}/{token}   the "Confirm my email" link in the student's copy
    GET  /admin/course/                    who signed, email confirmed, access start and end (6 months), days left
    GET  /admin/course/export.csv          the same list for Excel
    GET  /admin/course/signed.zip          every signed PDF of a batch, for your backup
    GET  /admin/course/{id}                one signed record
    GET  /admin/course/{id}/signed.pdf     the signed terms: text, name, signature and date
    POST /admin/course/{id}                access given / access removed / delete
"""
from __future__ import annotations

import asyncio
import calendar
import csv
import hashlib
import hmac
import html
import io
import json
import logging
import os
import re
import unicodedata
import zipfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field, field_validator

from . import checks, course_pdf, notify, security as SEC
from .admin import CSS, PAGE_CSP, admin_session, check_post, client_ip

router = APIRouter()
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731
RAW = (Path(__file__).resolve().parent / "course_terms.json").read_text(encoding="utf-8")
TERMS = json.loads(RAW)
VERSION = TERMS["version"]
DIGEST = hashlib.sha256(RAW.encode()).hexdigest()          # proves which exact text was signed
MONTHS = 6
KEEP_MONTHS = 6                                             # the terms promise: deleted at most 6 months after access ends
COURSE_EMAIL = lambda: notify._env("COURSE_EMAIL", "info@allyhive.in")  # noqa: E731  every signed PDF goes here
COURSE_FROM = lambda: f"AllyHive <{COURSE_EMAIL()}>"  # noqa: E731  students see info@, never a personal mailbox
W, H = 600, 200                                             # the signature box


def add_months(d: date, n: int = MONTHS) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def init_table(con) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS course_terms (id INTEGER PRIMARY KEY AUTOINCREMENT, signed_at TEXT NOT NULL,
        name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT, batch TEXT NOT NULL, signature TEXT, version TEXT NOT NULL, digest TEXT NOT NULL,
        ip_hash TEXT, email_verified INTEGER DEFAULT 0, copy_sent INTEGER DEFAULT 0, access_start TEXT, access_end TEXT, removed_at TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS course_roster (id INTEGER PRIMARY KEY AUTOINCREMENT, added_at TEXT NOT NULL,
        name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT, batch TEXT NOT NULL, UNIQUE(email, batch))""")
    con.execute("CREATE TABLE IF NOT EXISTS course_terms_text (digest TEXT PRIMARY KEY, version TEXT, body TEXT)")
    con.execute("INSERT OR IGNORE INTO course_terms_text VALUES (?,?,?)", (DIGEST, VERSION, RAW))


def batch_name(b: str) -> str:
    """AH-AI-Batch1 from "ah ai batch 1" and the like; empty when it is not a batch name."""
    m = re.fullmatch(r"ah-?ai-?batch-?(\d{1,3})", (b or "").lower().replace(" ", ""))
    return f"AH-AI-Batch{int(m.group(1))}" if m and int(m.group(1)) else ""


def same_name(a: str, b: str) -> bool:
    """Capitals, dots, spaces and word order do not matter: "S. Sathish" is the same as "sathish s"."""
    w = lambda n: sorted(re.sub(r"[.,'\u2019-]+", " ", unicodedata.normalize("NFKC", n)).casefold().split())  # noqa: E731
    return bool(w(a)) and w(a) == w(b)


def not_on_list(s) -> bool:
    """True when a student list exists and name + email + batch are not on it. With no list at all, everybody may sign."""
    from . import main as M
    with closing(M.db()) as con, con:
        init_table(con)
        if not con.execute("SELECT 1 FROM course_roster LIMIT 1").fetchone():
            return False
        r = con.execute("SELECT name FROM course_roster WHERE email=? AND batch=?", (s.email.lower(), s.batch)).fetchone()
    return not (r and same_name(r["name"], s.name))


def read_students(text: str):
    """Lines pasted from Excel (tabs) or CSV (commas): name, email, mobile, batch. Returns (good rows, problems)."""
    good, bad = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        c = [x.strip() for x in next(csv.reader([line], delimiter="\t" if "\t" in line else ","))]
        if n == 1 and "@" not in line and "mail" in line.lower():
            continue                                        # the heading row
        c += [""] * (4 - len(c))
        name, email, phone, batch = re.sub(r"\s+", " ", c[0]), c[1].lower(), c[2], batch_name(c[3])
        p = checks.name_problem(name) or checks.email_problem(email, check_dns=False)
        if not p and phone:
            p, phone = checks.phone_problem(phone, "IN")
        if not p and not batch:
            p = "The batch name should look like AH-AI-Batch1."
        if p:
            bad.append(f"Line {n} ({c[0] or c[1] or 'empty'}): {p}")
        else:
            good.append((name, email, phone or "", batch))
    return good, bad


def purge_old() -> int:
    """Delete signed records 6 months after access ended (or after signing, if the course was never opened)."""
    from . import main as M
    limit = add_months(datetime.now(M.IST).date(), -KEEP_MONTHS).isoformat()
    with closing(M.db()) as con, con:
        init_table(con)
        n = con.execute("""DELETE FROM course_terms WHERE
            CASE WHEN access_end IS NULL THEN substr(signed_at, 1, 10) ELSE min(access_end, coalesce(removed_at, access_end)) END <= ?""", (limit,)).rowcount
        con.execute("DELETE FROM course_roster WHERE added_at <= ?", (add_months(datetime.now(M.IST).date(), -KEEP_MONTHS - MONTHS).isoformat(),))
        con.execute("DELETE FROM course_terms_text WHERE digest<>? AND digest NOT IN (SELECT digest FROM course_terms)", (DIGEST,))
    if n:
        SEC.audit("old course records deleted automatically", str(n), "server")
    return n


def purge_loop() -> None:
    """At every start and then once a day, whatever the reminder setting is."""
    import time
    while True:
        try:
            purge_old()
        except Exception as exc:                            # never let the clean-up stop the backend
            logging.getLogger("allyhive").warning("course clean-up failed: %s", exc)
        time.sleep(86400)


def ref(i: int) -> str:
    return f"AH-CT-{i:05d}"


class Sign(BaseModel):
    name: str = Field("", max_length=80)
    email: str = Field("", max_length=120)
    phone: str = Field("", max_length=24)
    batch: str = Field("", max_length=30)
    typed: str = Field("", max_length=80)                   # the name typed under the signature
    strokes: List[List[int]] = Field(default_factory=list, max_length=60)
    no_draw: bool = False                                   # signed by typing only (keyboard and screen-reader users)
    agree: bool = False
    privacy: bool = False
    adult: bool = False
    version: str = Field("", max_length=10)
    website: str = Field("", max_length=200)                # honeypot
    elapsed_ms: int = Field(0, ge=0)

    @field_validator("name", "email", "phone", "batch", "typed", mode="before")
    @classmethod
    def _strip(cls, v):
        from .main import clean
        return re.sub(r"\s+", " ", clean(str(v or "")))


def signature_problem(strokes) -> bool:
    if not strokes or sum(len(s) for s in strokes) > 2400:
        return True
    length = 0.0
    for s in strokes:
        if len(s) % 2 or len(s) < 2 or any(not (0 <= v <= (H if i % 2 else W)) for i, v in enumerate(s)):
            return True
        length += sum(((s[i] - s[i - 2]) ** 2 + (s[i + 1] - s[i - 1]) ** 2) ** .5 for i in range(2, len(s), 2))
    return length < 60                                      # a dot is not a signature


def problem(s: Sign):
    p = checks.name_problem(s.name, required=True)
    if p:
        return "name", p
    p = checks.email_problem(s.email, check_dns=os.environ.get("CHECK_EMAIL_DNS", "1") == "1")
    if p:
        return "email", p
    p, norm = checks.phone_problem(s.phone, "IN")
    if p:
        return "phone", p
    s.phone = norm
    s.batch = batch_name(s.batch)
    if not s.batch:
        return "batch", "Please write your batch name like AH-AI-Batch1."
    if s.version != VERSION:
        return "agree", "The terms were updated while this page was open. Please reload the page and read them again."
    if not s.agree:
        return "agree", "Please tick this box to agree to the course terms."
    if not s.privacy:
        return "privacy", "Please tick this box so we may use your details for the course."
    if not s.adult:
        return "adult", "You must be 18 or older. If not, a parent or guardian should contact us first."
    if s.typed.casefold() != s.name.casefold():
        return "typed", "Please type your full name exactly as you wrote it above."
    if not s.no_draw and signature_problem(s.strokes):
        return "sign", "Please draw your signature in the box."
    if not_on_list(s):                                      # one message for all three, so nobody can test whose email is on the list
        return "form", "These details do not match our student list. Please write the same name, email address and batch name that you gave us when you registered. If they are correct, write to info@allyhive.in."
    return None


def token(i: int, email: str) -> str:
    key = (os.environ.get("SECRET_KEY") or os.environ.get("IP_SALT") or "allyhive").encode()
    return hmac.new(key, f"course:{i}:{email.lower()}".encode(), hashlib.sha256).hexdigest()[:32]


def _get(i: int):
    from .main import db
    with closing(db()) as con:
        r = con.execute("SELECT * FROM course_terms WHERE id=?", (i,)).fetchone()
    return dict(r) if r else None


def nice(d: str) -> str:
    return datetime.fromisoformat(d).strftime("%d %b %Y") if d else "-"


def signed_pdf(r) -> tuple:
    """(file name, PDF) for one signed record, always with the exact text that student signed."""
    from . import main as M
    with closing(M.db()) as con:
        t = json.loads(con.execute("SELECT body FROM course_terms_text WHERE digest=?", (r["digest"],)).fetchone()["body"])
    who = re.sub(r"[^A-Za-z0-9]+", "-", r["name"]).strip("-") or "student"
    return f"{r['batch']}_{who}_{ref(r['id'])}.pdf", course_pdf.build(t, dict(r), ref(r["id"]))


def send_copy(i: int) -> None:
    r = _get(i)
    if not r:
        return
    try:
        pdf = signed_pdf(r)
    except Exception as exc:                                # the emails still go out; the PDF stays available in the admin
        logging.getLogger("allyhive").warning("signed PDF failed: %s", exc)
        pdf = None
    url = f"{os.environ.get('SITE_URL', '').rstrip('/')}/api/verify/course/{i}/{token(i, r['email'])}"
    when = datetime.fromisoformat(r["signed_at"]).strftime("%d %b %Y, %I:%M %p") + " IST"
    terms = "".join(f'<h3 style="font:700 15px Arial,sans-serif;margin:16px 0 4px">{e(h)}</h3>' + "".join(f'<p style="margin:0 0 6px;font-size:14px">{e(p)}</p>' for p in ps) for h, ps in TERMS["sections"])
    inner = (f'<p style="margin:6px 0 12px">Hi {e(r["name"].split(" ")[0])},</p><p style="margin:0 0 12px">You have signed the AllyHive AI Course terms. Your signed copy is attached as a PDF. Please keep it.</p>'
             f'<p style="margin:0 0 12px">Reference: <b>{ref(i)}</b><br>Batch: <b>{e(r["batch"])}</b><br>Signed: <b>{e(when)}</b></p>'
             f'<p style="margin:0">Please confirm that this is your email address. We open the course for this address only.</p>{notify._button("Confirm my email", url)}'
             f'<p style="margin:0 0 4px">Thank you so much,<br><b>Team AllyHive</b></p><hr style="border:0;border-top:1px solid #e9e1d3;margin:20px 0">'
             f'<h2 style="font:700 18px Georgia,serif;margin:0">The terms you signed (version {e(r["version"])})</h2>{terms}')
    text = (f"Hi {r['name'].split(' ')[0]},\n\nYou have signed the AllyHive AI Course terms. Your signed copy is attached as a PDF.\nReference: {ref(i)}\nBatch: {r['batch']}\nSigned: {when}\n\nPlease confirm your email: {url}\n\n"
            + "\n\n".join(h.upper() + "\n" + "\n".join(ps) for h, ps in TERMS["sections"]) + "\n\nThank you so much,\nTeam AllyHive")
    ok = notify._safe(lambda _: notify._smtp_send(r["email"], f"Your signed course terms [{ref(i)}]", notify._layout("Your signed course terms", inner), text, reply_to=COURSE_EMAIL(), attach=pdf, sender=COURSE_FROM()), {})
    admin = f"{os.environ.get('SITE_URL', '').rstrip('/')}/admin/course/"
    notify._safe(lambda _: notify._smtp_send(COURSE_EMAIL(), f"Course terms signed: {r['name']} ({r['batch']}) [{ref(i)}]",
                 notify._layout("Course terms signed", f'<p><b>{e(r["name"])}</b> signed the course terms. The signed PDF is attached for your backup.</p><p>Batch: {e(r["batch"])}<br>Email: {e(r["email"])}<br>Phone: {e(r["phone"])}<br>Signed: {e(when)}</p>{notify._button("Open the student list", admin)}'),
                 f"{r['name']} signed the course terms. Batch {r['batch']}, {r['email']}, {r['phone']}, {when}. {admin}", reply_to=r["email"], attach=pdf, sender=COURSE_FROM()), {})
    from .main import db
    with closing(db()) as con, con:
        con.execute("UPDATE course_terms SET copy_sent=? WHERE id=?", (int(ok), i))


@router.post("/api/course-terms")
async def sign(request: Request, background: BackgroundTasks):
    from . import main as M
    if not M.allowed_origin(request):
        raise HTTPException(403, "Forbidden")
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(415, "JSON only")
    raw = await request.body()
    if len(raw) > 16_000:
        raise HTTPException(413, "Too large")
    try:
        s = Sign.model_validate_json(raw)
    except Exception:
        return JSONResponse({"ok": False, "error": "Please check the form and try again."}, status_code=422)
    if s.website or s.elapsed_ms < 3000:                    # a bot: pretend it worked, save nothing
        return {"ok": True, "ref": ref(0)}
    bad = await asyncio.to_thread(problem, s)
    if bad:
        return JSONResponse({"ok": False, "field": bad[0], "error": bad[1]}, status_code=422)
    ip = (request.headers.get("x-real-ip") or (request.client.host if request.client else "")).strip()
    if M.too_many("course:" + M.ip_hash(ip), limit=40):     # a whole classroom may sign from one connection
        return JSONResponse({"ok": False, "error": "Too many tries from your connection. Please wait a few minutes."}, status_code=429)
    now = datetime.now(M.IST).isoformat(timespec="seconds")
    with closing(M.db()) as con, con:
        init_table(con)
        old = con.execute("SELECT id FROM course_terms WHERE lower(email)=lower(?) AND batch=? AND digest=?", (s.email, s.batch, DIGEST)).fetchone()
        if old:                                             # already signed: say so, never change the first record
            return {"ok": True, "again": True}
        cur = con.execute("INSERT INTO course_terms (signed_at, name, email, phone, batch, signature, version, digest, ip_hash) VALUES (?,?,?,?,?,?,?,?,?)",
                          (now, s.name, s.email, s.phone, s.batch, "" if s.no_draw else json.dumps(s.strokes, separators=(",", ":")), VERSION, DIGEST, M.ip_hash(ip)))
        i = cur.lastrowid
    background.add_task(send_copy, i)
    return {"ok": True, "ref": ref(i), "signed": datetime.fromisoformat(now).strftime("%d %b %Y, %I:%M %p")}


@router.get("/api/verify/course/{i}/{tok}")
def verify(i: int, tok: str):
    from . import main as M
    with closing(M.db()) as con, con:
        init_table(con)
        r = con.execute("SELECT email FROM course_terms WHERE id=?", (i,)).fetchone()
        ok = bool(r and hmac.compare_digest(tok, token(i, r["email"])))
        if ok:
            con.execute("UPDATE course_terms SET email_verified=1 WHERE id=?", (i,))
    page = M.VERIFIED_PAGE.format(title="Email confirmed" if ok else "Link not valid", icon="\u2713" if ok else "!", color="#2e7d32" if ok else "#b42318",
                                  text="Thank you. We will open the course for this email address." if ok else "This link is not valid. Please write to info@allyhive.in.")
    return HTMLResponse(page, status_code=200 if ok else 400, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"})


# ---------------------------------------------------------------- admin
def rows(batch: str = "", q: str = ""):
    from . import main as M
    sql, a = "SELECT * FROM course_terms WHERE 1=1", []
    if batch:
        sql += " AND batch=?"; a.append(batch)
    if q:
        sql += " AND (name LIKE ? OR email LIKE ? OR phone LIKE ?)"; a += [f"%{q}%"] * 3
    with closing(M.db()) as con, con:
        init_table(con)
        return [dict(r) for r in con.execute(sql + " ORDER BY id DESC LIMIT 2000", a)]


def state(r, today: date | None = None):
    """(key, words) for one student."""
    from . import main as M
    today = today or datetime.now(M.IST).date()
    if r["removed_at"]:
        return "removed", f"Access removed on {nice(r['removed_at'])}"
    if not r["access_start"]:
        return "waiting", "Signed. Course not opened yet"
    left = (date.fromisoformat(r["access_end"]) - today).days
    if left <= 0:
        return "over", "6 months are over. Remove this student in Skool now"
    return ("soon" if left <= 14 else "active"), f"{left} days left"


def signature_svg(sig: str) -> str:
    if not sig:
        return "<i>Signed by typing the name</i>"
    d = " ".join("M" + " L".join(f"{int(s[i])} {int(s[i + 1])}" for i in range(0, len(s), 2)) + (" l0.1 0" if len(s) == 2 else "") for s in json.loads(sig))
    return f'<svg viewBox="0 0 {W} {H}" width="180" height="60" role="img" aria-label="Signature"><path d="{d}" fill="none" stroke="#1f3d2b" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>'


STATE_CSS = ".waiting{background:#fde3cb;color:#8a4310}.active{background:#d8e8dc;color:#1f3d2b}.soon{background:#fff0b8;color:#6b4d00}.over{background:#f6d0cc;color:#8c1d13}.removed{background:#e6e6e6;color:#444}.how{background:#fffaf1;border:1px solid #ddd2bf;border-radius:14px;padding:14px 18px;margin:0 0 18px}.how li{margin:4px 0}"


@router.get("/admin/course", include_in_schema=False)
def course_root():
    return RedirectResponse("/admin/course/", 308)


@router.get("/admin/course/", response_class=HTMLResponse)
def course_home(request: Request, batch: str = "", q: str = ""):
    from . import main as M
    sess = admin_session(request)
    everyone = rows()
    batches = sorted({r["batch"] for r in everyone}, key=lambda b: int(re.sub(r"\D", "", b) or 0))
    batch, q = batch if batch in batches else "", q[:80]
    n = lambda *k: sum(state(r)[0] in k for r in everyone)  # noqa: E731
    stats = "".join(f'<div class="stat"><small>{k}</small><strong>{v}</strong></div>' for k, v in
                    [("Signed", len(everyone)), ("Waiting for access", n("waiting")), ("Course open", n("active", "soon")), ("Ends within 14 days", n("soon")), ("6 months over", n("over"))])
    today = datetime.now(M.IST).date().isoformat()
    tok, body = sess["csrf"], []
    for r in rows(batch, q):
        k, words = state(r)
        dates = f"{nice(r['access_start'])} to {nice(r['access_end'])}" if r["access_start"] else "-"
        act = ""
        if k == "waiting":
            act = f'<input type="date" name="day" value="{today}" max="{today}" aria-label="Day you opened the course"><button name="action" value="give">Course opened</button>'
        elif k != "removed":
            act = '<button name="action" value="remove">Access removed</button>'
        wa = e((r["phone"] or "").lstrip("+"))
        mail = '<small class="ok">\u2713 confirmed</small>' if r["email_verified"] else '<small style="color:#6b746e">not confirmed yet</small>'
        body.append(f"""<tr><td data-l="Ref"><a href="/admin/course/{r['id']}">{ref(r['id'])}</a><br><small>{e(r['signed_at'].replace('T', ' ')[:16])}</small><br><a href="/admin/course/{r['id']}/signed.pdf">Signed PDF</a></td><td data-l="Name"><b>{e(r['name'])}</b></td>
<td data-l="Batch">{e(r['batch'])}</td><td data-l="Email">{e(r['email'])}<br>{mail}</td><td data-l="Phone"><a href="https://wa.me/{wa}" target="_blank" rel="noopener">{e(r['phone'])}</a></td>
<td data-l="Signature">{signature_svg(r['signature'])}</td><td data-l="Access">{dates}</td><td data-l="Now"><span class="tag {k}">{e(words)}</span></td>
<td data-l="Action"><form method="post" action="/admin/course/{r['id']}" class="row-actions"><input type="hidden" name="token" value="{tok}">{act}
<button class="del" name="action" value="delete" onclick="return confirm('Delete this signed record for good?')">Delete</button></form></td></tr>""")
    opts = '<option value="">All batches</option>' + "".join(f'<option{" selected" if b == batch else ""}>{e(b)}</option>' for b in batches)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>AllyHive \u00b7 Course students</title><style>{CSS}{STATE_CSS}</style></head><body><header><b><span>A</span>llyH<span>i</span>ve \u00b7 Course students</b><a class="btn" href="/admin/">Enquiries</a>
<form method="post" action="/admin/logout"><input type="hidden" name="token" value="{tok}"><button class="g btn">Sign out</button></form></header><main><div class="stats">{stats}</div>
<div class="how"><b>What to do</b><ol><li>Add your students to the Student list. Only a matching name, email address and batch can sign.</li><li>The student signs. The name appears here. Then open Week 1 for that member in Skool.</li><li>Press \u201cCourse opened\u201d here. The 6 months start from that day.</li><li>When the 6 months are over, remove the student in Skool and press \u201cAccess removed\u201d.</li><li>One year after the access ends, the record is deleted by itself. Please delete your own copies of the signed PDFs then too.</li></ol></div>
<form class="f" method="get"><select name="batch" aria-label="Batch">{opts}</select><input name="q" value="{e(q)}" placeholder="Search name, email, phone" aria-label="Search"><button class="g btn">Filter</button>
<a class="btn" href="/admin/course/export.csv?batch={e(batch)}">Download Excel (CSV)</a> <a class="btn" href="/admin/course/signed.zip?batch={e(batch)}">Download signed PDFs</a> <a class="btn" href="/admin/course/students">Student list</a></form>
<table><thead><tr><th>Ref</th><th>Name</th><th>Batch</th><th>Email</th><th>Phone</th><th>Signature</th><th>Access</th><th>Now</th><th>Action</th></tr></thead><tbody>{''.join(body) or '<tr><td colspan="9">Nobody has signed yet.</td></tr>'}</tbody></table></main></body></html>"""
    return HTMLResponse(page, headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "no-store"})


def students_page(request: Request, s: dict, text: str = "", notes=(), saved: int = -1):
    from . import main as M
    with closing(M.db()) as con, con:
        init_table(con)
        reg = [dict(r) for r in con.execute("SELECT * FROM course_roster ORDER BY batch, name COLLATE NOCASE")]
        done = {(r["email"].lower(), r["batch"]): r["id"] for r in con.execute("SELECT id, email, batch FROM course_terms")}
    tok = e(s["csrf"])
    body = "".join(f"""<tr><td data-l="Name"><b>{e(r['name'])}</b></td><td data-l="Email">{e(r['email'])}</td><td data-l="Phone">{e(r['phone'])}</td><td data-l="Batch">{e(r['batch'])}</td>
<td data-l="Signed">{f'<a class="tag active" href="/admin/course/{done[(r["email"], r["batch"])]}">Signed</a>' if (r['email'], r['batch']) in done else '<span class="tag waiting">Not signed yet</span>'}</td>
<td data-l="Action"><form method="post" action="/admin/course/students"><input type="hidden" name="token" value="{tok}"><input type="hidden" name="remove" value="{r['id']}"><button class="del" onclick="return confirm('Remove this student from the list?')">Remove</button></form></td></tr>""" for r in reg)
    signed = sum((r["email"], r["batch"]) in done for r in reg)
    msg = (f'<p class="ok">{saved} student(s) saved.</p>' if saved >= 0 else "") + ("<div class='bad'><b>Please correct these lines. They were not saved.</b><ul>" + "".join(f"<li>{e(x)}</li>" for x in notes) + "</ul></div>" if notes else "")
    rule = "Only students on this list can sign." if reg else "The list is empty, so anybody with the link can sign. Add your students to turn the check on."
    return HTMLResponse(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Student list</title>
<style>{CSS}{STATE_CSS}textarea{{width:100%;min-height:170px;font:14px/1.5 ui-monospace,Menlo,monospace;padding:12px;border:1px solid #cfc3ae;border-radius:10px;margin:8px 0 12px}}.ok{{background:#d8e8dc;border-radius:10px;padding:10px 14px}}.bad{{background:#f6d0cc;border-radius:10px;padding:10px 14px;margin-bottom:14px}}</style></head><body>
<header><b><span>A</span>llyH<span>i</span>ve \u00b7 Student list</b><a class="btn" href="/admin/course/">Signed terms</a></header><main>
<div class="stats"><div class="stat"><small>On the list</small><strong>{len(reg)}</strong></div><div class="stat"><small>Signed</small><strong>{signed}</strong></div><div class="stat"><small>Not signed yet</small><strong>{len(reg) - signed}</strong></div></div>{msg}
<div class="how"><b>Add your students before you send the link</b><ol><li>In Excel, keep four columns: Name, Email, Mobile, Batch.</li><li>Copy the rows and paste them here, up to 100 at a time.</li><li>Press Save. A student who is already on the list is updated.</li></ol><p>{rule} The name, email address and batch must match. Capitals, dots and the order of names do not matter.</p>
<form method="post" action="/admin/course/students"><input type="hidden" name="token" value="{tok}"><label for="tx"><b>Student rows</b></label><textarea id="tx" name="text" placeholder="Priya Raman, priya@gmail.com, 9443218765, AH-AI-Batch1">{e(text)}</textarea><button class="g btn">Save students</button></form></div>
<table><thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Batch</th><th>Signed</th><th>Action</th></tr></thead><tbody>{body or '<tr><td colspan="6">No students on the list yet.</td></tr>'}</tbody></table></main></body></html>""",
                        headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "no-store"})


@router.get("/admin/course/students", response_class=HTMLResponse)
def students(request: Request):
    return students_page(request, admin_session(request))


@router.post("/admin/course/students", response_class=HTMLResponse)
def students_save(request: Request, token: str = Form(""), text: str = Form(""), remove: int = Form(0)):
    from . import main as M
    s = admin_session(request)
    check_post(request, s, token)
    good, bad = read_students(text)
    with closing(M.db()) as con, con:
        init_table(con)
        if remove:
            con.execute("DELETE FROM course_roster WHERE id=?", (remove,))
        today = datetime.now(M.IST).date().isoformat()
        con.executemany("""INSERT INTO course_roster (added_at, name, email, phone, batch) VALUES (?,?,?,?,?)
            ON CONFLICT(email, batch) DO UPDATE SET name=excluded.name, phone=excluded.phone""", [(today, *g) for g in good])
    SEC.audit("student list changed", "removed 1" if remove else f"saved {len(good)}", client_ip(request))
    keep = "\n".join(text.splitlines()[int(x.split()[1]) - 1] for x in bad)
    return students_page(request, s, keep, bad, -1 if remove else len(good))


@router.get("/admin/course/export.csv")
def course_csv(request: Request, batch: str = ""):
    admin_session(request)
    SEC.audit("exported course list", f"batch={batch[:20] or 'all'}", client_ip(request))
    cols = ["ref", "signed_at", "name", "email", "email_verified", "phone", "batch", "version", "access_start", "access_end", "removed_at", "now"]
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols)
    for r in rows(batch):
        r |= {"ref": ref(r["id"]), "now": state(r)[1]}
        w.writerow(["'" + str(r[c]) if isinstance(r[c], str) and r[c][:1] in "=+-@\t\r" else r[c] for c in cols])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="allyhive-course-students.csv"'})


@router.get("/admin/course/signed.zip")
def course_zip(request: Request, batch: str = ""):
    admin_session(request)
    SEC.audit("downloaded signed terms", f"batch={batch[:20] or 'all'}", client_ip(request))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for r in rows(batch):
            z.writestr(*signed_pdf(r))
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="allyhive-signed-terms.zip"', "Cache-Control": "no-store"})


@router.get("/admin/course/{i}/signed.pdf")
def course_signed(request: Request, i: int):
    admin_session(request)
    r = _get(i) if rows() else None
    if not r:
        raise HTTPException(404, "Not found")
    SEC.audit("downloaded signed terms", ref(i), client_ip(request))
    name, pdf = signed_pdf(r)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@router.get("/admin/course/{i}", response_class=HTMLResponse)
def course_one(request: Request, i: int):
    from . import main as M
    admin_session(request)
    r = _get(i) if rows() else None
    if not r:
        raise HTTPException(404, "Not found")
    with closing(M.db()) as con:
        t = json.loads(con.execute("SELECT body FROM course_terms_text WHERE digest=?", (r["digest"],)).fetchone()["body"])
    secs = "".join(f"<h3>{e(h)}</h3>" + "".join(f"<p>{e(p)}</p>" for p in ps) for h, ps in t["sections"])
    facts = "".join(f"<tr><th>{k}</th><td>{e(v)}</td></tr>" for k, v in [("Reference", ref(i)), ("Name", r["name"]), ("Email", r["email"] + (" (confirmed)" if r["email_verified"] else " (not confirmed yet)")),
                    ("Phone", r["phone"]), ("Batch", r["batch"]), ("Signed on", r["signed_at"].replace("T", " ")[:19] + " IST"), ("Terms version", r["version"]), ("Text fingerprint (SHA-256)", r["digest"]), ("Access", f"{nice(r['access_start'])} to {nice(r['access_end'])}" if r["access_start"] else "Not opened yet")])
    return HTMLResponse(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>{ref(i)}</title>
<style>{CSS}main{{max-width:820px;background:#fff;padding:36px;margin:24px auto}}h3{{margin:18px 0 4px}}p{{margin:0 0 6px}}th{{width:210px}}@media print{{body{{background:#fff}}.np{{display:none}}main{{padding:0;margin:0}}}}</style></head><body><main>
<p class="np"><a href="/admin/course/">Back to the list</a> \u00b7 <a href="/admin/course/{i}/signed.pdf">Download the signed PDF</a></p><h1>AllyHive AI Course: signed terms</h1><table>{facts}</table><h3>Signature</h3>{signature_svg(r['signature'])}<p>{e(r['name'])}</p><hr>{secs}</main></body></html>""",
                        headers={"Content-Security-Policy": PAGE_CSP, "Cache-Control": "no-store"})


@router.post("/admin/course/{i}")
def course_update(request: Request, i: int, action: str = Form(...), token: str = Form(""), day: str = Form("")):
    from . import main as M
    check_post(request, admin_session(request), token)
    today = datetime.now(M.IST).date()
    with closing(M.db()) as con, con:
        init_table(con)
        if action == "give":
            try:
                d = date.fromisoformat(day) if day else today
            except ValueError:
                raise HTTPException(400, "Please choose a date.")
            if d > today or d < today - timedelta(days=366):
                raise HTTPException(400, "Please choose the day you opened the course.")
            con.execute("UPDATE course_terms SET access_start=?, access_end=?, removed_at=NULL WHERE id=? AND access_start IS NULL", (d.isoformat(), add_months(d).isoformat(), i))
        elif action == "remove":
            con.execute("UPDATE course_terms SET removed_at=? WHERE id=? AND access_start IS NOT NULL", (today.isoformat(), i))
        elif action == "delete":
            con.execute("DELETE FROM course_terms WHERE id=?", (i,))
        else:
            raise HTTPException(400, "Bad request")
    SEC.audit({"give": "course opened", "remove": "course access removed", "delete": "deleted signed terms"}[action], ref(i), client_ip(request))
    return RedirectResponse("/admin/course/", 303)


def send_ending() -> int:
    """Daily email to the owner: whose 6 months end within 7 days, or are already over and still open."""
    from . import main as M
    today = datetime.now(M.IST).date()
    due = [r for r in rows() if r["access_end"] and not r["removed_at"] and (date.fromisoformat(r["access_end"]) - today).days <= 7]
    if not due:
        return 0
    due.sort(key=lambda r: r["access_end"])
    lines = [f"{r['name']} \u00b7 {r['batch']} \u00b7 {r['email']} \u00b7 ends {nice(r['access_end'])}" for r in due]
    admin = f"{os.environ.get('SITE_URL', '').rstrip('/')}/admin/course/"
    inner = '<h1 style="font:700 22px Georgia,serif;margin:6px 0 12px">Course access ending</h1><ul style="padding-left:18px">' + "".join(f"<li>{e(x)}</li>" for x in lines) + f"</ul><p>When the date is reached, remove the student in Skool. Then press \u201cAccess removed\u201d.</p>{notify._button('Open the student list', admin)}"
    notify._safe(lambda _: notify._smtp_send(COURSE_EMAIL(), f"Course access ending: {len(due)} student(s)", notify._layout("Course access ending", inner), "\n".join(lines), sender=COURSE_FROM()), {})
    return len(due)
