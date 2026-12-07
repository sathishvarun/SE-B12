"""Google: one-click sign-in (SSO), and per-user 'Connect Gmail' for sending mail, spotting replies and Meet invites."""
import base64
import calendar
import time
import urllib.parse
from email.mime.text import MIMEText

import httpx

from . import config, db

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
SIGNIN_SCOPES = "openid email profile"
CONNECT_SCOPES = ("openid email https://www.googleapis.com/auth/gmail.send "
                  "https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/calendar.events")
REDIRECT = "/auth/google/callback"


def auth_url(state, connect=False):
    p = {"client_id": config.get("GOOGLE_CLIENT_ID"), "redirect_uri": config.BASE_URL + REDIRECT,
         "response_type": "code", "state": state,
         "scope": CONNECT_SCOPES if connect else SIGNIN_SCOPES}
    if connect:
        p.update(access_type="offline", prompt="consent", include_granted_scopes="true")
    else:
        p["prompt"] = "select_account"
    return AUTH_URL + "?" + urllib.parse.urlencode(p)


def exchange(code):
    r = httpx.post(TOKEN_URL, data={"code": code, "client_id": config.get("GOOGLE_CLIENT_ID"),
                                    "client_secret": config.get("GOOGLE_CLIENT_SECRET"),
                                    "redirect_uri": config.BASE_URL + REDIRECT, "grant_type": "authorization_code"},
                   timeout=20)
    r.raise_for_status()
    tok = r.json()
    info = httpx.get(USERINFO_URL, headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=20).json()
    return tok, info


def save_tokens(user_id, tok, email):
    old = db.q("SELECT refresh_token FROM google_tokens WHERE user_id=?", (user_id,), one=True)
    refresh = tok.get("refresh_token") or (old or {}).get("refresh_token")
    db.run("INSERT OR REPLACE INTO google_tokens(user_id,email,refresh_token,access_token,expires_at,scopes) "
           "VALUES(?,?,?,?,?,?)", (user_id, email, refresh, tok["access_token"],
                                   time.time() + int(tok.get("expires_in", 3600)) - 60, tok.get("scope", "")))


def connection(user_id):
    return db.q("SELECT user_id,email,scopes FROM google_tokens WHERE user_id=? AND refresh_token IS NOT NULL",
                (user_id,), one=True)


def _token(user_id):
    t = db.q("SELECT * FROM google_tokens WHERE user_id=?", (user_id,), one=True)
    if not t or not t["refresh_token"]:
        return None
    if t["expires_at"] and t["expires_at"] > time.time():
        return t["access_token"]
    r = httpx.post(TOKEN_URL, data={"client_id": config.get("GOOGLE_CLIENT_ID"),
                                    "client_secret": config.get("GOOGLE_CLIENT_SECRET"),
                                    "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}, timeout=20)
    if r.status_code != 200:
        return None
    tok = r.json()
    db.run("UPDATE google_tokens SET access_token=?, expires_at=? WHERE user_id=?",
           (tok["access_token"], time.time() + int(tok.get("expires_in", 3600)) - 60, user_id))
    return tok["access_token"]


def send_mail(user_id, to, subject, body, from_name=None):
    """Returns (ok, detail)."""
    token = _token(user_id)
    if not token:
        return False, "Not sent: connect Gmail first (top-right menu → Connect Gmail)."
    if not to:
        return False, "Not sent: no email address on this record."
    conn = connection(user_id)
    msg = MIMEText(body, "plain", "utf-8")
    msg["To"] = to
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{conn['email']}>" if from_name else conn["email"]
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    r = httpx.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                   headers={"Authorization": f"Bearer {token}"}, json={"raw": raw}, timeout=30)
    if r.status_code == 200:
        return True, f"Sent from {conn['email']}"
    return False, f"Gmail refused: {r.status_code} {r.text[:160]}"


def has_reply(user_id, from_email, since_iso):
    """True if this address has emailed the user since the given time."""
    token = _token(user_id)
    if not token or not from_email:
        return None
    since = calendar.timegm(time.strptime(since_iso[:19], "%Y-%m-%dT%H:%M:%S"))  # stored in UTC
    r = httpx.get("https://gmail.googleapis.com/gmail/v1/users/me/messages",
                  headers={"Authorization": f"Bearer {token}"},
                  params={"q": f"from:{from_email} after:{since}", "maxResults": 1}, timeout=20)
    if r.status_code != 200:
        return None
    return bool(r.json().get("messages"))


def create_meet(user_id, title, start_iso, minutes, attendee_email, description=""):
    """Creates a Google Calendar event with a Meet link and emails the invite. Returns (ok, link_or_reason)."""
    token = _token(user_id)
    if not token:
        return False, "Saved in Dealora only: connect Gmail to send a Google Meet invite."
    start = start_iso if len(start_iso) > 16 else start_iso + ":00"
    t0 = time.strptime(start[:19], "%Y-%m-%dT%H:%M:%S")
    end = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.mktime(t0) + minutes * 60))
    tz = config.get("TIMEZONE", "Asia/Kolkata")
    body = {"summary": title, "description": description,
            "start": {"dateTime": start[:19], "timeZone": tz}, "end": {"dateTime": end, "timeZone": tz},
            "attendees": [{"email": attendee_email}] if attendee_email else [],
            "conferenceData": {"createRequest": {"requestId": f"dl-{int(time.time()*1000)}",
                                                 "conferenceSolutionKey": {"type": "hangoutsMeet"}}}}
    r = httpx.post("https://www.googleapis.com/calendar/v3/calendars/primary/events",
                   params={"conferenceDataVersion": 1, "sendUpdates": "all"},
                   headers={"Authorization": f"Bearer {token}"}, json=body, timeout=30)
    if r.status_code in (200, 201):
        ev = r.json()
        return True, ev.get("hangoutLink") or ev.get("htmlLink", "")
    return False, f"Calendar refused: {r.status_code} {r.text[:160]}"
