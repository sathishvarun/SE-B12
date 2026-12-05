"""Email alerts to the admin (new sales leads, help requests). Uses any SMTP account set in .env.

Gmail / Google Workspace: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER=<the mailbox>,
SMTP_PASSWORD=<a 16-letter App Password from myaccount.google.com/apppasswords>.
If SMTP isn't set, nothing is sent and the admin panel shows the alerts instead.
"""
import html
import smtplib
import ssl
import threading
from email.message import EmailMessage

from . import config, db


def configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_USER and config.SMTP_PASSWORD and config.ADMIN_NOTIFY_EMAIL)


def _body(title: str, rows: list[tuple[str, str]], note: str) -> str:
    cells = "".join(f'<tr><td style="padding:6px 12px 6px 0;color:#6F6457">{html.escape(k)}</td>'
                    f'<td style="padding:6px 0;color:#171717;font-weight:600">{html.escape(v)}</td></tr>' for k, v in rows)
    return f"""<div style="background:#FBF5EA;padding:24px;font-family:Segoe UI,Arial,sans-serif">
<div style="max-width:560px;margin:auto;background:#fffdf8;border-radius:14px;overflow:hidden;border:1px solid #E9DCC3">
<div style="background:#171717;color:#fff;padding:16px 20px;font-size:18px"><b style="color:#C8792C">Kanakku</b> · {html.escape(title)}</div>
<div style="padding:20px"><table style="font-size:15px;border-collapse:collapse">{cells}</table>
<p style="color:#6F6457;font-size:13px;margin-top:18px">{html.escape(note)}</p></div>
<div style="background:#5B4632;height:6px"></div></div></div>"""


def send(subject: str, title: str, rows: list[tuple[str, str]], note: str = "", to: str | None = None,
         reply_to: str | None = None, wait: bool = False) -> bool:
    if not configured():
        return False

    def work():
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"Kanakku <{config.MAIL_FROM or config.SMTP_USER}>"
        msg["To"] = to or config.ADMIN_NOTIFY_EMAIL
        if reply_to:
            msg["Reply-To"] = reply_to
        msg.set_content("\n".join(f"{k}: {v}" for k, v in rows) + ("\n\n" + note if note else ""))
        msg.add_alternative(_body(title, rows, note), subtype="html")
        try:
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(config.SMTP_USER, config.SMTP_PASSWORD)
                s.send_message(msg)
            db.log_security("mail_sent", subject[:120])
            return True
        except Exception as e:  # never show the password or server reply to users
            db.log_security("mail_failed", f"{type(e).__name__}: {subject[:80]}")
            return False

    if wait:
        return work()
    threading.Thread(target=work, daemon=True).start()
    return True
