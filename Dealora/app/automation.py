"""Automatic sales work: welcome on new lead, scoring, follow-ups until a reply, reply detection."""
from datetime import datetime, timedelta, timezone

from . import ai, db, google


def _company(cid):
    return (db.q("SELECT name FROM companies WHERE id=?", (cid,), one=True) or {}).get("name", "")


def _sender(lead):
    """Owner if they have Gmail connected, else any admin with Gmail, else the owner."""
    owner = db.q("SELECT * FROM users WHERE id=?", (lead.get("owner_id"),), one=True)
    if owner and google.connection(owner["id"]):
        return owner
    alt = db.q("SELECT u.* FROM users u JOIN google_tokens g ON g.user_id=u.id WHERE u.company_id=? "
               "AND u.role='admin' AND g.refresh_token IS NOT NULL LIMIT 1", (lead["company_id"],), one=True)
    return alt or owner


def log(cid, typ, subject, body, related_type, related_id, status, detail="", by_ai=1, user_id=None,
        due_at=None, sentiment=None, meet_link=None):
    return db.insert("activities", {
        "company_id": cid, "type": typ, "subject": subject, "body": body, "status": status, "detail": detail,
        "related_type": related_type, "related_id": related_id, "by_ai": by_ai, "created_by": user_id,
        "due_at": due_at, "sentiment": sentiment, "meet_link": meet_link, "created_at": db.now()})


def on_new_lead(lead_id):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lead_id,), one=True)
    cid = lead["company_id"]
    score, rating = ai.score_lead(lead)
    db.update("leads", lead_id, cid, {"score": score, "rating": rating})
    if db.get_setting(cid, "auto_welcome") != "1":
        return
    sender = _sender(lead)
    sname = (sender or {}).get("name") or "The team"
    subject, body, by_ai = ai.welcome_email(_company(cid), sname, lead)
    ok, detail = google.send_mail(sender["id"], lead["email"], subject, body, sname) if sender else (False, "No sender")
    log(cid, "email", subject, body, "lead", lead_id, "sent" if ok else "not_sent", detail, 1)
    days = int(db.get_setting(cid, "followup_days") or 3)
    due = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")  # local time, like the date pickers
    log(cid, "task", f"Follow up with {lead['first_name'] or ''} {lead['last_name']}".strip(),
        "Created automatically. Follow-up emails go out on their own until they reply.",
        "lead", lead_id, "open", "", 1, None, due)
    db.update("leads", lead_id, cid, {"last_contacted_at": db.now()})


def run_followups(cid):
    """Returns a summary dict. Safe to run any time."""
    out = {"checked": 0, "replies": 0, "sent": 0, "not_sent": 0}
    if db.get_setting(cid, "auto_followup") != "1":
        return out
    days = float(db.get_setting(cid, "followup_days") or 3)
    maxn = int(db.get_setting(cid, "max_followups") or 3)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).replace(microsecond=0).isoformat()
    leads = db.q("SELECT * FROM leads WHERE company_id=? AND status IN ('New','Working','Nurturing') AND replied=0 "
                 "AND followups_sent<? AND email IS NOT NULL AND email<>'' AND demo=0 "
                 "AND (last_contacted_at IS NULL OR last_contacted_at<=?)", (cid, maxn, cutoff))
    for lead in leads:
        out["checked"] += 1
        sender = _sender(lead)
        if sender and lead["last_contacted_at"]:
            reply = google.has_reply(sender["id"], lead["email"], lead["last_contacted_at"])
            if reply:
                db.update("leads", lead["id"], cid, {"replied": 1, "status": "Working"})
                log(cid, "note", "Reply received", f"{lead['email']} replied by email. Follow-ups stopped.",
                    "lead", lead["id"], "done")
                out["replies"] += 1
                continue
        n = lead["followups_sent"] + 1
        sname = (sender or {}).get("name") or "The team"
        subject, body, _ = ai.followup_email(_company(cid), sname, lead, n)
        ok, detail = google.send_mail(sender["id"], lead["email"], subject, body, sname) if sender else (False, "No sender")
        log(cid, "email", subject, body, "lead", lead["id"], "sent" if ok else "not_sent", f"Follow-up {n}. {detail}")
        db.update("leads", lead["id"], cid, {"followups_sent": n, "last_contacted_at": db.now(),
                                             "status": "Working" if lead["status"] == "New" else lead["status"]})
        out["sent" if ok else "not_sent"] += 1
    return out
