"""Tells the owner about every new form, and thanks the visitor.

Channels (each one is optional and switched on by its settings in .env):
  Email to you         SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, MAIL_FROM, NOTIFY_EMAIL
  WhatsApp to you      CALLMEBOT_PHONE + CALLMEBOT_APIKEY   (free; see README "WhatsApp alerts")
  Your own automation  WEBHOOK_URL                          (for example an n8n webhook: gets the lead as JSON)
  Thank-you email      SEND_CONFIRMATION=1                  (sent to the visitor from MAIL_FROM)
"""
from __future__ import annotations

import html
import json
import logging
import os
import smtplib
import ssl
import urllib.parse
import urllib.request
from contextlib import closing
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

log = logging.getLogger("allyhive.notify")
e = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731
QUOTES = ["The secret of getting ahead is getting started.", "Small steps every day add up to big results.",
          "Simplicity is the ultimate sophistication.", "Well begun is half done."]
GREEN, ORANGE, CREAM, PAPER = "#1f3d2b", "#d9731a", "#f4efe6", "#fffaf1"


def _env(k, d=""):
    return os.environ.get(k, d).strip()


def send_all(lead_id: int) -> None:
    from .main import db
    with closing(db()) as con:
        row = con.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    if not row:
        return
    lead = dict(row)
    results = {"email_sent": _safe(owner_email, lead), "whatsapp_sent": _safe(owner_whatsapp, lead), "confirmation_sent": _safe(visitor_email, lead)}
    _safe(webhook, lead)
    _safe(crm_push, lead)
    with closing(db()) as con, con:
        con.execute("UPDATE leads SET email_sent=?, whatsapp_sent=?, confirmation_sent=? WHERE id=?",
                    (int(results["email_sent"]), int(results["whatsapp_sent"]), int(results["confirmation_sent"]), lead_id))


def _safe(fn, lead) -> bool:
    try:
        return bool(fn(lead))
    except Exception as exc:                         # one failing channel must never stop the others
        log.warning("%s failed for lead %s: %s", fn.__name__, lead.get("id"), exc)
        return False


# ---------------------------------------------------------------- text
def ref(lead) -> str:
    return f"AH-{lead['id']:05d}"


def _source_label(s) -> str:
    from .main import SOURCES
    return SOURCES.get(s or "", "") if s else ""


def summary_lines(lead) -> list:
    kind = {"demo": "Demo request", "contact": "Contact message", "feedback": "Feedback"}[lead["kind"]]
    name = f"{lead.get('first_name') or ''} {lead.get('last_name') or ''}".strip() or "(no name)"
    from .lists import country_name
    place = ", ".join(x for x in (lead.get("area"), lead.get("district"), lead.get("state"), country_name(lead.get("country") or "")) if x)
    rows = [("Type", kind), ("Reference", ref(lead)), ("Name", name), ("Phone", lead.get("phone")), ("Email", lead.get("email")),
            ("Place", place), ("Interested in", lead.get("interest")),
            ("Rating", ("★" * int(lead["rating"]) + "☆" * (5 - int(lead["rating"]))) if lead.get("rating") else ""),
            ("Message", lead.get("message")), ("Came from", _source_label(lead.get("source"))), ("Page", lead.get("page")), ("Received", lead.get("created_at", "").replace("T", " "))]
    return [(k, v) for k, v in rows if v]


def whatsapp_text(lead) -> str:
    kind = {"demo": "New demo request", "contact": "New contact message", "feedback": "New feedback"}[lead["kind"]]
    lines = [f"*{kind}* · AllyHive · {ref(lead)}"] + [f"{k}: {v}" for k, v in summary_lines(lead)[2:] if k != "Page"]
    if lead.get("phone"):
        lines.append(f"Reply: https://wa.me/{lead['phone'].lstrip('+')}")
    return "\n".join(lines)[:1500]


def _layout(title: str, inner: str) -> str:
    logo = (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="width:44px;height:44px;border-radius:22px;background:{GREEN};'
            f'text-align:center;font:700 20px/44px Arial,sans-serif;color:{CREAM}">A<span style="color:{ORANGE}">i</span></td>'
            f'<td style="padding-left:10px;font:700 22px Arial,sans-serif;color:#1c231f"><span style="color:{ORANGE}">A</span>llyH<span style="color:{ORANGE}">i</span>ve</td></tr></table>')
    return f'''<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title></head>
<body style="margin:0;background:{CREAM};font-family:Arial,Helvetica,sans-serif;color:#1c231f">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{CREAM}"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:{PAPER};border:1px solid #ddd2bf;border-radius:18px">
<tr><td style="padding:24px 26px 8px">{logo}</td></tr><tr><td style="padding:8px 26px 26px;font-size:16px;line-height:1.6">{inner}</td></tr>
<tr><td style="padding:16px 26px;border-top:1px solid #e9e1d3;font-size:12px;color:#6b746e">AllyHive · AI automation solutions · Chinnavedampatti, Coimbatore, Tamil Nadu</td></tr>
</table></td></tr></table></body></html>'''


BOOKING_URL = os.environ.get("BOOKING_URL") or "https://calendar.google.com/calendar/appointments/schedules/AcZssZ2BerWx0QiBF4AsGyMF8gog1BVbX96q_eOcfVJ5I0cYbyLhiwwJcIV39QxRj48n0ArYXW9jJlwd"


def _button(text, url):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:18px 0"><tr><td style="background:{ORANGE};border-radius:999px">'
            f'<a href="{e(url)}" style="display:inline-block;padding:13px 24px;font:700 15px Arial,sans-serif;color:#fff;text-decoration:none">{e(text)}</a></td></tr></table>')


def owner_html(lead) -> str:
    rows = "".join(f'<tr><td style="padding:8px 10px;color:#6b746e;font-size:13px;vertical-align:top;white-space:nowrap">{e(k)}</td>'
                   f'<td style="padding:8px 10px;font-size:15px">{e(v)}</td></tr>' for k, v in summary_lines(lead))
    wa = _button("Reply on WhatsApp", f"https://wa.me/{lead['phone'].lstrip('+')}") if lead.get("phone") else ""
    admin = _env("SITE_URL").rstrip("/") + "/admin/"
    return _layout("New enquiry", f'<h1 style="font:700 22px Georgia,serif;margin:6px 0 14px">New {e(summary_lines(lead)[0][1].lower())}</h1>'
                   f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{CREAM};border-radius:12px">{rows}</table>{wa}'
                   f'<p style="font-size:13px;color:#6b746e">All enquiries: <a href="{e(admin)}" style="color:{GREEN}">{e(admin)}</a></p>')


def visitor_html(lead) -> str:
    name = e(lead.get("first_name") or "there")
    quote = QUOTES[lead["id"] % len(QUOTES)]
    wa = f"https://wa.me/{_env('OWNER_WHATSAPP', '917603960020')}?text=" + urllib.parse.quote(f"Hi AllyHive, about my request {ref(lead)}")
    if lead["kind"] == "feedback":
        body = "Thank you for your feedback. We read every message, and it helps us make AllyHive better for everyone."
    else:
        interest = f" about <b>{e(lead['interest'])}</b>" if lead.get("interest") else ""
        body = (f"Thank you for contacting AllyHive{interest}. We have received your request (reference <b>{ref(lead)}</b>) "
                "and the AllyHive team will get in touch with you soon to fix a time for your free 30-minute demo.")
    from .main import verify_url
    book = (f'<p style="margin:0">Want to choose the time yourself? Pick a free slot (Monday to Friday, 9 am to 6 pm IST):</p>{_button("Pick a time for your demo", BOOKING_URL)}'
            if lead["kind"] != "feedback" else "")
    confirm = (f'<p style="margin:0">Please confirm this is your email address, so our reply reaches you:</p>{_button("Confirm my email", verify_url(lead["id"], lead["email"]))}'
               if lead.get("email") and lead["kind"] != "feedback" else "")
    return _layout("Thank you", f'<p style="margin:6px 0 12px">Hi {name},</p><p style="margin:0 0 12px">{body}</p>{confirm}'
                   f'{book}<p style="margin:0">Want to talk sooner? <a href="{e(wa)}" style="color:{GREEN};font-weight:700">Message us on WhatsApp</a>.</p>'
                   f'<p style="margin:18px 0 4px">Thank you so much,<br><b>Team AllyHive</b></p>'
                   f'<p style="margin:14px 0 0;font-style:italic;color:#6b746e">"{e(quote)}"</p>')


# ---------------------------------------------------------------- channels
def _smtp_send(to: str, subject: str, html_body: str, text_body: str, reply_to: str = "") -> bool:
    host = _env("SMTP_HOST")
    if not host or not to:
        return False
    msg = EmailMessage()
    sender = _env("MAIL_FROM") or _env("SMTP_USER")
    name, _, addr = sender.partition("<")
    msg["From"] = formataddr((name.strip() or "AllyHive", addr.rstrip(">").strip() or sender)) if "<" in sender else formataddr(("AllyHive", sender))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=(sender.split("@")[-1].rstrip(">") or "allyhive"))
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    port = int(_env("SMTP_PORT", "587"))
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=20) as s:
            s.login(_env("SMTP_USER"), _env("SMTP_PASSWORD")); s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=20) as s:
            s.starttls(context=ctx)
            if _env("SMTP_USER"):
                s.login(_env("SMTP_USER"), _env("SMTP_PASSWORD"))
            s.send_message(msg)
    return True


def owner_email(lead) -> bool:
    who = f"{lead.get('first_name') or ''} {lead.get('last_name') or ''}".strip() or "Website visitor"
    what = {"demo": "Demo request", "contact": "Message", "feedback": "Feedback"}[lead["kind"]]
    place = f" ({lead['district']}{', ' + lead['country'] if lead.get('country') and lead['country'] != 'IN' else ''})" if lead.get("district") else ""
    subject = f"{what}: {who}{place}" + (f" · {lead['interest']}" if lead.get("interest") else "") + f" [{ref(lead)}]"
    text = "\n".join(f"{k}: {v}" for k, v in summary_lines(lead))
    return _smtp_send(_env("NOTIFY_EMAIL"), subject[:180], owner_html(lead), text, reply_to=lead.get("email") or "")


def visitor_email(lead) -> bool:
    if _env("SEND_CONFIRMATION", "1") != "1" or not lead.get("email"):
        return False
    subject = "Thank you for contacting AllyHive" if lead["kind"] != "feedback" else "Thank you for your feedback"
    from .main import verify_url
    text = (f"Hi {lead.get('first_name') or 'there'},\n\nThank you for contacting AllyHive. Your reference is {ref(lead)}. We will get in touch soon.\n\n"
            + (f"Please confirm your email: {verify_url(lead['id'], lead['email'])}\n\n" if lead["kind"] != "feedback" else "")
            + "Thank you so much,\nTeam AllyHive")
    return _smtp_send(lead["email"], subject, visitor_html(lead), text, reply_to=_env("NOTIFY_EMAIL"))


def owner_whatsapp(lead) -> bool:
    phone, key = _env("CALLMEBOT_PHONE"), _env("CALLMEBOT_APIKEY")
    if not (phone and key):
        return False
    url = "https://api.callmebot.com/whatsapp.php?" + urllib.parse.urlencode({"phone": phone, "text": whatsapp_text(lead), "apikey": key})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AllyHive"}), timeout=20) as r:
        body = r.read(2000).decode("utf-8", "replace").lower()
    return r.status == 200 and "error" not in body


def webhook(lead) -> bool:
    url = _env("WEBHOOK_URL")
    if not url.startswith("https://"):
        return False
    data = json.dumps({k: lead[k] for k in lead if k not in ("ip_hash",)} | {"ref": ref(lead)}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "User-Agent": "AllyHive"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


def crm_push(lead) -> bool:
    """Sends each demo request / contact message to the AllyHive CRM, signed with CRM_INTAKE_SECRET (HMAC-SHA256)."""
    import hashlib
    import hmac
    url, secret = _env("CRM_INTAKE_URL"), _env("CRM_INTAKE_SECRET")
    if not url or not secret or lead.get("kind") == "feedback":
        return False
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
        return False
    data = json.dumps({"ref": ref(lead), "first_name": lead.get("first_name", ""), "last_name": lead.get("last_name", ""), "email": lead.get("email", ""),
                       "phone": lead.get("phone", ""), "city": lead.get("district", "") or lead.get("area", ""), "interest": lead.get("interest", ""),
                       "message": lead.get("message", ""), "source": lead.get("source") or "website", "kind": lead.get("kind", "")}).encode()
    sig = "sha256=" + hmac.new(secret.encode(), data, hashlib.sha256).hexdigest()
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json", "User-Agent": "AllyHive", "X-AllyHive-Signature": sig})
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


# ---------------------------------------------------------------- morning reminder
def waiting_leads(hours: int = 12) -> list:
    """Demo requests and messages still marked "new" after `hours` hours."""
    from datetime import datetime, timedelta
    from .main import IST, db
    cutoff = (datetime.now(IST) - timedelta(hours=hours)).isoformat(timespec="seconds")
    with closing(db()) as con:
        return [dict(r) for r in con.execute("SELECT * FROM leads WHERE status='new' AND kind!='feedback' AND created_at <= ? ORDER BY id", (cutoff,))]


def send_digest() -> int:
    """One email + one WhatsApp listing every enquiry nobody has replied to yet. Returns how many were listed."""
    rows = waiting_leads()
    if not rows:
        return 0
    lines = [f"{ref(r)} · {r.get('first_name') or ''} {r.get('last_name') or ''} · {r.get('phone') or ''} · {r.get('interest') or r['kind']} · {r['created_at'][:10]}" for r in rows]
    admin = _env("SITE_URL").rstrip("/") + "/admin/?status=new"
    body = "".join(f'<li style="margin:0 0 8px">{e(x)}</li>' for x in lines)
    html_body = _layout("Waiting for a reply", f'<h1 style="font:700 22px Georgia,serif;margin:6px 0 12px">{len(rows)} enquir{"y is" if len(rows) == 1 else "ies are"} waiting for a reply</h1>'
                        f'<ul style="padding-left:18px">{body}</ul>{_button("Open the enquiries", admin)}'
                        '<p style="font-size:13px;color:#6b746e">Change the status to "contacted" once you reply, and it leaves this list.</p>')
    _safe(lambda _: _smtp_send(_env("NOTIFY_EMAIL"), f"Reminder: {len(rows)} enquiries waiting for a reply", html_body, "\n".join(lines)), {})
    phone, key = _env("CALLMEBOT_PHONE"), _env("CALLMEBOT_APIKEY")
    if phone and key:
        text = f"*AllyHive reminder*: {len(rows)} waiting for a reply\n" + "\n".join(lines[:10]) + f"\n{admin}"
        url = "https://api.callmebot.com/whatsapp.php?" + urllib.parse.urlencode({"phone": phone, "text": text[:1500], "apikey": key})
        _safe(lambda _: urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AllyHive"}), timeout=20), {})
    return len(rows)


def digest_loop() -> None:
    """Runs in the background: every day at DIGEST_HOUR (India time, default 9), send the reminder if anything is waiting."""
    import time
    from datetime import datetime, timedelta
    from .main import IST
    hour = int(_env("DIGEST_HOUR", "9"))
    while True:
        now = datetime.now(IST)
        nxt = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if nxt <= now:
            nxt += timedelta(days=1)
        time.sleep((nxt - now).total_seconds())
        try:
            send_digest()
        except Exception as exc:          # never let the reminder stop the backend
            log.warning("digest failed: %s", exc)
