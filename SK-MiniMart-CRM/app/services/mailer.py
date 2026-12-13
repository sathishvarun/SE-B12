"""Sends branded emails through Google Workspace SMTP relay.

If SMTP_HOST is empty (local testing), the email is saved as an HTML file in data/outbox/
so you can open it and see exactly what the customer would get.
"""
import html
import random
import smtplib
import ssl
import uuid
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from ..config import DATA_DIR, settings

OUTBOX = DATA_DIR / "outbox"
OUTBOX.mkdir(exist_ok=True)

QUOTES = [
    ("A customer remembered is a customer kept.", "SK Mini Mart"),
    ("Small steps every day make the long road short.", "SK Mini Mart"),
    ("Do the work well, and the work will speak for you.", "SK Mini Mart"),
    ("Good relationships are built one honest reply at a time.", "SK Mini Mart"),
]

# Each email type gets its own accent strip so they don't all look the same
ACCENTS = {
    "welcome": "#E9A23B",
    "reset": "#2E6B78",
    "changed": "#1F6B45",
    "invite": "#B84A2B",
    "meeting": "#0B3C49",
    "alert": "#B84A2B",
    "followup": "#E9A23B",
    "case": "#2E6B78",
}


def render_email(kind: str, first_name: str, paragraphs: list[str], button: tuple[str, str] | None = None,
                 details: list[tuple[str, str]] | None = None, sign_off_team: str = "Team SK Mini Mart") -> str:
    accent = ACCENTS.get(kind, "#E9A23B")
    quote, who = random.choice(QUOTES)
    paras = "".join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.6;color:#18211F">{html.escape(p)}</p>' for p in paragraphs)
    rows = ""
    if details:
        rows = '<table role="presentation" style="width:100%;border-collapse:collapse;margin:6px 0 18px;font-size:14px">' + "".join(
            f'<tr><td style="padding:7px 0;color:#56625F;width:40%;border-bottom:1px solid #E6EAE7">{html.escape(k)}</td>'
            f'<td style="padding:7px 0;color:#18211F;border-bottom:1px solid #E6EAE7"><b>{html.escape(v)}</b></td></tr>'
            for k, v in details) + "</table>"
    btn = ""
    if button:
        label, url = button
        btn = (f'<p style="margin:8px 0 22px"><a href="{html.escape(url)}" style="display:inline-block;background:#B84A2B;color:#ffffff;'
               f'text-decoration:none;font-weight:600;font-size:15px;padding:13px 22px;border-radius:8px">{html.escape(label)}</a></p>')
    return f"""<!doctype html><html><body style="margin:0;background:#EEF0EC;font-family:Arial,Helvetica,sans-serif">
<table role="presentation" width="100%" style="background:#EEF0EC;padding:24px 10px"><tr><td align="center">
<table role="presentation" width="100%" style="max-width:560px;background:#ffffff;border-radius:14px;overflow:hidden">
<tr><td style="background:#0B3C49;padding:20px 26px">
  <table role="presentation"><tr>
  <td style="width:40px;height:40px;background:#E9A23B;border-radius:10px;text-align:center;font-weight:800;font-size:16px;color:#0B3C49">SK</td>
  <td style="padding-left:12px;color:#ffffff;font-size:18px;font-weight:700">SK Mini Mart CRM</td></tr></table>
</td></tr>
<tr><td style="height:5px;background:{accent}"></td></tr>
<tr><td style="padding:28px 26px 8px">
  <p style="margin:0 0 16px;font-size:17px;color:#0B3C49"><b>Hi {html.escape(first_name or 'there')},</b></p>
  {paras}{rows}{btn}
  <p style="margin:0 0 4px;font-size:15px;color:#18211F">Thank you so much,</p>
  <p style="margin:0 0 20px;font-size:15px;color:#18211F"><b>{html.escape(sign_off_team)}</b></p>
  <p style="margin:0 0 22px;padding:14px 16px;background:#F6F1E6;border-radius:8px;font-size:14px;color:#3A4744;font-style:italic">"{html.escape(quote)}" <span style="font-style:normal;color:#56625F">— {html.escape(who)}</span></p>
</td></tr>
<tr><td style="padding:16px 26px;background:#F5F6F4;font-size:12px;color:#56625F;line-height:1.5">
  {html.escape(settings.COMPANY_NAME)} · {html.escape(settings.COMPANY_ADDRESS)}<br>
  Questions? Reply to this mail or write to {html.escape(settings.MAIL_REPLY_TO)}.
</td></tr></table></td></tr></table></body></html>"""


def send_email(to: str, subject: str, html_body: str, from_addr: str | None = None, from_name: str | None = None,
               reply_to: str | None = None, attachments: list[tuple[str, bytes, str]] | None = None) -> str:
    """Returns 'sent', 'outbox' (no SMTP configured) or 'failed'."""
    from_addr = from_addr or settings.MAIL_FROM
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((from_name or settings.MAIL_FROM_NAME, from_addr))
    msg["To"] = to
    msg["Reply-To"] = reply_to or settings.MAIL_REPLY_TO
    msg["Message-ID"] = make_msgid(domain=from_addr.split("@")[-1])
    msg.set_content("Please open this email in an app that shows HTML.")
    msg.add_alternative(html_body, subtype="html")
    for filename, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)

    if not settings.SMTP_HOST or settings.TESTING:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = OUTBOX / f"{stamp}-{uuid.uuid4().hex[:6]}.html"
        header = (f"<!-- From: {msg['From']} | To: {to} | Reply-To: {msg['Reply-To']} | Subject: {subject} -->\n")
        path.write_text(header + html_body, encoding="utf-8")
        return "outbox"
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls(context=ssl.create_default_context())
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)
        return "sent"
    except Exception:  # noqa: BLE001 - mail must never crash a page
        return "failed"


def outbox_files(limit: int = 50):
    files = sorted(OUTBOX.glob("*.html"), reverse=True)[:limit]
    out = []
    for f in files:
        first = f.read_text(encoding="utf-8").split("\n", 1)[0]
        out.append({"name": f.name, "header": first.replace("<!--", "").replace("-->", "").strip()})
    return out
