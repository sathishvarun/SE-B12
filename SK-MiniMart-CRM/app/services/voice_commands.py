"""Voice assistant: staff say what they want in Tamil or English; the browser turns speech into text (speech-to-text),
this module works out what they mean, shows it as a small form to check, and does it when they say yes.

Nothing happens on the first step (understand): it only fills a form. The second step (do) checks every field again,
with the same role rules as the normal pages, so a voice request can never do more than the person could do by hand.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Activity, Attendance, Contact, ExpenseClaim, Lead, LeaveRequest, Task, Tenant, Ticket, TicketMessage, User, now
from ..security import can_edit, modules_for, scoped
from .calendar import IST
from .notify import send
from .payroll import DEFAULT_LEAVE_POLICY, working_days

TA = re.compile(r"[஀-௿]")

# Words people actually say, English and Tamil (spoken Tamil spellings too)
WORDS = {
    "checkin": ["check in", "checkin", "check-in", "started work", "start work", "i am in", "reached office", "வந்துட்டேன்", "வந்தேன்",
                "வேலை ஆரம்பம்", "செக் இன்", "ஆபீஸ் வந்துட்டேன்", "அலுவலகம் வந்தேன்"],
    "checkout": ["check out", "checkout", "check-out", "leaving now", "done for today", "going home", "கிளம்புறேன்", "கிளம்புகிறேன்",
                 "வேலை முடிந்தது", "வேலை முடிஞ்சது", "செக் அவுட்", "வீட்டுக்கு போறேன்"],
    "leave": ["leave", "day off", "holiday for me", "not coming", "லீவ்", "லீவு", "விடுப்பு", "வர மாட்டேன்", "வரமாட்டேன்"],
    "claim": ["claim", "expense", "reimburse", "spent", "செலவு", "செலவானது", "கிளைம்", "பில்", "பணம் கொடுத்தேன்"],
    "task": ["task", "remind", "to do", "todo", "follow up", "follow-up", "assign", "டாஸ்க்", "பணி", "வேலை கொடு", "நினைவூட்டு", "ஞாபகப்படுத்து",
             "பண்ணணும்", "செய்யணும்", "செய்ய வேண்டும்"],
    "lead": ["new lead", "new customer", "add customer", "add lead", "add contact", "new contact", "புது கஸ்டமர்", "புதிய வாடிக்கையாளர்",
             "புது லீட்", "புதிய லீட்"],
    "note": ["note", "meeting with", "spoke to", "talked to", "called", "குறிப்பு", "பேசினேன்", "நோட்", "சந்தித்தேன்"],
    "helpdesk": ["salary", "payslip", "not credited", "laptop", "password", "problem", "issue", "complaint", "சம்பளம்", "பிரச்சனை",
                 "பிரச்சினை", "வரவில்லை", "வரல", "லேப்டாப்", "புகார்"],
}
LEAVE_KINDS = {"sick": "Sick leave", "fever": "Sick leave", "உடம்பு": "Sick leave", "காய்ச்சல்": "Sick leave", "சுகமில்லை": "Sick leave",
               "earned": "Earned leave", "loss of pay": "Loss of pay", "lop": "Loss of pay", "casual": "Casual leave"}
CLAIM_KINDS = {"petrol": "Travel & fuel", "diesel": "Travel & fuel", "fuel": "Travel & fuel", "auto": "Travel & fuel", "bus": "Travel & fuel",
               "taxi": "Travel & fuel", "travel": "Travel & fuel", "பெட்ரோல்": "Travel & fuel", "டீசல்": "Travel & fuel", "ஆட்டோ": "Travel & fuel",
               "பஸ்": "Travel & fuel", "food": "Food (client meeting)", "lunch": "Food (client meeting)", "tea": "Food (client meeting)",
               "சாப்பாடு": "Food (client meeting)", "டீ": "Food (client meeting)", "courier": "Courier", "கூரியர்": "Courier",
               "phone": "Phone & internet", "recharge": "Phone & internet", "ரீசார்ஜ்": "Phone & internet", "stationery": "Office supplies",
               "printout": "Office supplies", "xerox": "Office supplies", "visit": "Customer visit"}
DAYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAYS_TA = ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"]


def _has(text: str, words: list[str]) -> bool:
    t = text.lower()
    return any((w in t) if TA.search(w) or " " in w else re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", t) for w in words)


def today() -> date:
    return (now() + IST).date()


def find_date(text: str) -> date | None:
    t = text.lower()
    d = today()
    if "day after tomorrow" in t or "நாளை மறுநாள்" in t or "நாளன்னைக்கு" in t:
        return d + timedelta(days=2)
    if "tomorrow" in t or "நாளைக்கு" in t or "நாளை" in t:
        return d + timedelta(days=1)
    if "today" in t or "இன்னைக்கு" in t or "இன்று" in t or "இன்னிக்கு" in t:
        return d
    for i, (en, ta) in enumerate(zip(DAYS_EN, DAYS_TA)):
        if re.search(rf"\b{en}\b", t) or ta in t:
            ahead = (i - d.weekday()) % 7 or 7
            return d + timedelta(days=ahead)
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", t)
    if m:
        y = int(m.group(3) or d.year)
        y = y + 2000 if y < 100 else y
        try:
            return date(y, int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def find_days(text: str) -> int:
    t = text.lower()
    m = re.search(r"(\d+)\s*(?:days|day|நாள்|நாட்கள்)", t)
    if m:
        return max(1, min(30, int(m.group(1))))
    for word, n in (("two days", 2), ("three days", 3), ("ரெண்டு நாள்", 2), ("இரண்டு நாள்", 2), ("மூணு நாள்", 3), ("மூன்று நாள்", 3)):
        if word in t:
            return n
    return 1


def find_amount(text: str) -> float | None:
    m = re.search(r"(?:₹|rs\.?|rupees?)?\s*(\d[\d,]*(?:\.\d{1,2})?)", text.lower().replace("ரூபாய்", ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def find_phone(text: str) -> str:
    digits = re.sub(r"[^\d+]", "", text)
    m = re.search(r"(?:\+?91)?([6-9]\d{9})", digits)
    return "+91" + m.group(1) if m else ""


def find_email(text: str) -> str:
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text.replace(" at ", "@").replace(" dot ", "."))
    return m.group(0).lower() if m else ""


def _people(db: Session, user: User) -> list[User]:
    return list(db.scalars(select(User).where(User.tenant_id == user.tenant_id, User.active.is_(True)).order_by(User.name)))


def _assignable(db: Session, user: User) -> list[User]:
    from ..routes.erp_extra import _can_assign_to
    return [p for p in _people(db, user) if _can_assign_to(db, user, p.id)]


def _match_person(text: str, people: list[User]) -> User | None:
    t = text.lower()
    for p in people:
        first = p.name.split()[0].lower()
        if len(first) >= 3 and re.search(rf"(?<![a-z]){re.escape(first)}(?![a-z])", t):
            return p
    return None


def _match_contact(db: Session, user: User, text: str) -> Contact | None:
    t = text.lower()
    for c in db.scalars(scoped(db, Contact, user).where(Contact.deleted_at.is_(None)).limit(500)):
        if len(c.first_name) >= 3 and re.search(rf"(?<![a-z]){re.escape(c.first_name.lower())}(?![a-z])", t):
            return c
    return None


def _clean_title(text: str) -> str:
    t = re.sub(r"(?i)\b(please|create|add|a|new|task|remind me to|remind me|reminder|to do|for me)\b", " ", text)
    for w in ("நாளைக்கு", "நாளை", "இன்னைக்கு", "இன்று", "டாஸ்க்", "நினைவூட்டு"):
        t = t.replace(w, " ")
    t = re.sub(r"(?i)\b(today|tomorrow|day after tomorrow)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,.-")[:200] or text[:200]


def understand(db: Session, user: User, text: str) -> dict:
    """Turn what was said into a plan: which action, filled fields, and a sentence to read back. Changes nothing."""
    text = (text or "").strip()[:600]
    ta = bool(TA.search(text))
    mods = modules_for(user)
    say = (lambda en, tam: tam if ta else en)  # noqa: E731
    plan = {"text": text, "lang": "ta" if ta else "en", "fields": {}, "options": {}}
    if not text:
        return {**plan, "intent": "none", "say": say("I didn't catch that. Please try again.", "சரியாக கேட்கவில்லை. மீண்டும் சொல்லுங்கள்.")}
    d = find_date(text)

    if _has(text, WORDS["checkout"]) and "self_service" in mods:
        return {**plan, "intent": "checkout", "say": say("Check you out now?", "இப்போது செக் அவுட் செய்யட்டுமா?")}
    if _has(text, WORDS["checkin"]) and "self_service" in mods:
        mode = "Field visit" if re.search(r"(?i)field|customer|visit|கஸ்டமர்|வாடிக்கையாளர்", text) else ("Work from home" if re.search(r"(?i)home|வீட்ல|வீட்டில்", text) else "Office")
        return {**plan, "intent": "checkin", "fields": {"mode": mode}, "say": say(f"Check you in now ({mode})?", f"இப்போது செக் இன் செய்யட்டுமா ({mode})?")}
    if _has(text, WORDS["leave"]) and "self_service" in mods:
        start = d or today() + timedelta(days=1)
        days = find_days(text)
        kind = next((v for k, v in LEAVE_KINDS.items() if k in text.lower()), "Casual leave")
        end = start + timedelta(days=days - 1)
        return {**plan, "intent": "leave", "options": {"kinds": list(DEFAULT_LEAVE_POLICY)},
                "fields": {"kind": kind, "start": start.isoformat(), "end": end.isoformat(), "reason": text[:300]},
                "say": say(f"{kind} from {start:%d %b} to {end:%d %b}. Send to HR?", f"{start:%d %b} முதல் {end:%d %b} வரை {kind}. HR-க்கு அனுப்பட்டுமா?")}
    amount = find_amount(text)
    money_said = bool(re.search(r"(?i)₹|\brs\.?\b|rupee|ரூபாய்|ரூ\.", text)) or _has(text, [k for k in CLAIM_KINDS if k != "visit"])
    if amount and (_has(text, WORDS["claim"]) or money_said) and "self_service" in mods and not _has(text, WORDS["lead"]):
        cat = next((v for k, v in CLAIM_KINDS.items() if k in text.lower()), "Other")
        return {**plan, "intent": "claim", "options": {"categories": sorted(set(CLAIM_KINDS.values()) | {"Other"})},
                "fields": {"category": cat, "amount": amount, "description": text[:300], "spent_on": (d or today()).isoformat()},
                "say": say(f"Claim ₹{amount:,.0f} for {cat}?", f"{cat}-க்கு ₹{amount:,.0f} கிளைம் அனுப்பட்டுமா?")}
    if _has(text, WORDS["lead"]) and "contacts" in mods:
        name = re.sub(r"(?i).*?(new lead|new customer|add customer|add lead|add contact|new contact|புது கஸ்டமர்|புதிய வாடிக்கையாளர்|புது லீட்|புதிய லீட்)[\s:,-]*", "", text)
        name = re.split(r"(?i)\s(phone|mobile|number|email|from|city|wants|needs|போன்|நம்பர்|ஊர்)\b", name)[0].strip(" ,.")[:80] or "New customer"
        city = re.search(r"(?i)\bfrom\s+([A-Za-z]+)|\bcity\s+([A-Za-z]+)", text)
        return {**plan, "intent": "lead", "fields": {"name": name, "phone": find_phone(text), "email": find_email(text),
                                                   "city": (city.group(1) or city.group(2)) if city else "", "interest": text[:240]},
                "say": say(f"Add {name} as a new lead?", f"{name}-ஐ புதிய லீடாக சேர்க்கட்டுமா?")}
    contact = _match_contact(db, user, text) if "contacts" in mods else None
    if contact and _has(text, WORDS["note"]):
        return {**plan, "intent": "note", "fields": {"contact_id": contact.id, "contact": contact.full_name, "text": text},
                "say": say(f"Save this note on {contact.full_name}?", f"இந்த குறிப்பை {contact.full_name} பதிவில் சேர்க்கட்டுமா?")}
    if _has(text, WORDS["helpdesk"]) and not _has(text, WORDS["task"]):
        return {**plan, "intent": "helpdesk", "fields": {"subject": text[:120], "body": text},
                "say": say("Send this to the right team on the helpdesk?", "இதை சரியான டீமுக்கு ஹெல்ப்டெஸ்க்கில் அனுப்பட்டுமா?")}
    if "tasks" in mods:
        people = _assignable(db, user)
        who = _match_person(text, [p for p in people if p.id != user.id]) or user
        due = d or today()
        title = _clean_title(text)
        if who.id != user.id:
            title = re.sub(rf"(?i)^\s*{re.escape(who.name.split()[0])}\w*[\s,:-]*", "", title) or title
            title = title[:1].upper() + title[1:]
        title = re.sub(r"(?i)[\s,]*\b(urgent|important)\b|அவசரம்|முக்கியம்", "", title).strip(" ,.-") or title
        return {**plan, "intent": "task", "options": {"people": [{"id": p.id, "name": "Me" if p.id == user.id else p.name} for p in people]},
                "fields": {"title": title, "owner_id": who.id, "owner": "Me" if who.id == user.id else who.name, "due": due.isoformat(),
                           "priority": "high" if re.search(r"(?i)urgent|important|அவசரம்|முக்கியம்", text) else "normal"},
                "say": say(f"Task for {'you' if who.id == user.id else who.name}, due {due:%d %b}: {title}. Save it?",
                           f"{'உங்களுக்கு' if who.id == user.id else who.name + '-க்கு'} {due:%d %b} வரை பணி: {title}. சேமிக்கட்டுமா?")}
    return {**plan, "intent": "none", "say": say("I'm not sure what to do with that. Try: 'Remind me to call Ramesh tomorrow'.",
                                                 "என்ன செய்ய வேண்டும் என புரியவில்லை. உதாரணம்: 'நாளைக்கு ரமேஷுக்கு கால் பண்ணணும்'.")}


class VoiceError(Exception):
    pass


def _d(v: str) -> date:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise VoiceError("Please pick a valid date.")


def do(db: Session, user: User, intent: str, f: dict, text: str = "") -> dict:
    """Carry out a checked plan. Every field is validated again here; role rules are the same as the normal pages."""
    mods = modules_for(user)
    ta = bool(TA.search(text or ""))
    say = (lambda en, tam: tam if ta else en)  # noqa: E731
    day = today().isoformat()
    if intent in ("checkin", "checkout"):
        if "self_service" not in mods:
            raise VoiceError("Attendance isn't part of your login.")
        row = db.scalars(select(Attendance).where(Attendance.tenant_id == user.tenant_id, Attendance.user_id == user.id, Attendance.day == day)).first()
        if intent == "checkin":
            if row:
                return {"say": say("You're already checked in today.", "இன்று ஏற்கனவே செக் இன் ஆகிவிட்டது."), "url": "/attendance"}
            mode = f.get("mode") if f.get("mode") in ("Office", "Field visit", "Work from home") else "Office"
            db.add(Attendance(tenant_id=user.tenant_id, user_id=user.id, day=day, check_in=now(), mode=mode, note="By voice"))
            return {"say": say("Checked in. Have a good day!", "செக் இன் ஆகிவிட்டது. நல்ல நாளாக அமையட்டும்!"), "url": "/attendance"}
        if not row or row.check_out:
            raise VoiceError("Check in first." if not row else "You've already checked out today.")
        row.check_out = now()
        return {"say": say("Checked out. See you tomorrow!", "செக் அவுட் ஆகிவிட்டது. நாளை சந்திப்போம்!"), "url": "/attendance"}

    if intent == "task":
        if "tasks" not in mods:
            raise VoiceError("Tasks aren't part of your login.")
        title = str(f.get("title", "")).strip()[:200]
        if not title:
            raise VoiceError("Say or type what needs doing.")
        try:
            owner_id = int(f.get("owner_id") or user.id)
        except ValueError:
            raise VoiceError("Pick who the task is for.")
        if owner_id not in {p.id for p in _assignable(db, user)}:
            raise VoiceError("You can give tasks to yourself and the people who report to you.")
        due = _d(f.get("due") or day)
        t = Task(tenant_id=user.tenant_id, title=title, owner_id=owner_id, created_by=user.id, priority=f.get("priority") if f.get("priority") in ("high", "normal", "low") else "normal",
                 due_on=datetime(due.year, due.month, due.day, 10) - IST)
        db.add(t)
        if owner_id != user.id:
            send([db.get(User, owner_id)], f"New task from {user.name}: {title}", [f"{user.name} gave you a task: {title}.", f"Due {due:%d %b}."], "/tasks")
        return {"say": say("Task saved.", "பணி சேமிக்கப்பட்டது."), "url": "/tasks" if owner_id == user.id else "/tasks?show=given"}

    if intent == "leave":
        if "self_service" not in mods:
            raise VoiceError("Leave is handled by People & HR.")
        start, end = _d(f.get("start")), _d(f.get("end") or f.get("start"))
        kind = f.get("kind") if f.get("kind") in DEFAULT_LEAVE_POLICY else "Casual leave"
        days = working_days(start, end)
        if days <= 0 or start < today() - timedelta(days=30):
            raise VoiceError("Check the dates: the end must be on or after the start (Sundays don't count).")
        from ..routes.people import _balances, _leave_approver
        bal = next(b for b in _balances(db, db.get(Tenant, user.tenant_id), user) if b["kind"] == kind)
        if bal["left"] is not None and days > bal["left"]:
            raise VoiceError(f"You have {bal['left']:g} day(s) of {kind} left.")
        approver = _leave_approver(db, user)
        db.add(LeaveRequest(tenant_id=user.tenant_id, user_id=user.id, kind=kind, start_date=datetime.combine(start, datetime.min.time()),
                            end_date=datetime.combine(end, datetime.min.time()), days=days, reason=str(f.get("reason", ""))[:500] + " (by voice)",
                            approver_id=approver.id if approver else None, status="pending" if approver else "approved"))
        if approver:
            send([approver], f"Leave request from {user.name}: {days:g} day(s)", [f"{user.name} asked for {kind} by voice.", f"{start:%d %b} to {end:%d %b}."],
                 "/people/leave", kind="invite")
        return {"say": say(f"Leave request sent to {approver.name if approver else 'HR'}.", f"லீவு கோரிக்கை {approver.name if approver else 'HR'}-க்கு அனுப்பப்பட்டது."),
                "url": "/people/leave"}

    if intent == "claim":
        if "self_service" not in mods:
            raise VoiceError("Expense claims aren't part of your login.")
        try:
            amt = round(float(f.get("amount") or 0), 2)
        except ValueError:
            amt = 0
        if amt <= 0 or amt > 200000:
            raise VoiceError("Amount must be between ₹1 and ₹2,00,000.")
        spent = _d(f.get("spent_on") or day)
        if spent > today():
            raise VoiceError("The date can't be in the future.")
        from ..routes.erp_extra import CLAIM_KINDS as ALLOWED, _claim_approver
        cat = f.get("category") if f.get("category") in ALLOWED else "Other"
        approver = _claim_approver(db, user)
        db.add(ExpenseClaim(tenant_id=user.tenant_id, user_id=user.id, spent_on=datetime(spent.year, spent.month, spent.day, 10) - IST, category=cat, amount=amt,
                            description=(str(f.get("description", ""))[:280] + " (by voice)"), approver_id=approver.id if approver else None))
        if approver:
            send([approver], f"Expense claim from {user.name}: ₹{amt:,.0f}", [f"{user.name} spent ₹{amt:,.2f} on {cat} (said by voice)."], "/approvals")
        return {"say": say(f"Claim for ₹{amt:,.0f} sent.", f"₹{amt:,.0f} கிளைம் அனுப்பப்பட்டது."), "url": "/claims"}

    if intent == "lead":
        if "contacts" not in mods or not can_edit(user):
            raise VoiceError("Adding customers isn't part of your login.")
        name = str(f.get("name", "")).strip()[:80]
        if not name:
            raise VoiceError("Say the customer's name.")
        email = str(f.get("email", "")).strip().lower()[:160]
        phone = str(f.get("phone", "")).strip()[:30]
        if email and db.scalars(select(Contact).where(Contact.tenant_id == user.tenant_id, Contact.email == email)).first():
            raise VoiceError("Someone with this email is already in the CRM.")
        first, _, last = name.partition(" ")
        c = Contact(tenant_id=user.tenant_id, first_name=first, last_name=last, email=email, phone=phone, city=str(f.get("city", ""))[:80],
                    source="voice", owner_id=user.id, consent_note="Added by voice; ask for email/WhatsApp consent before messaging")
        db.add(c)
        db.flush()
        db.add(Lead(tenant_id=user.tenant_id, contact_id=c.id, owner_id=user.id, interest=str(f.get("interest", ""))[:240], signals=[]))
        return {"say": say(f"{name} added. The Lead agent will score them.", f"{name} சேர்க்கப்பட்டார். லீட் ஏஜென்ட் மதிப்பெண் போடும்."),
                "url": f"/contacts/{c.id}", "contact_id": c.id}

    if intent == "note":
        if "contacts" not in mods:
            raise VoiceError("Customer notes aren't part of your login.")
        try:
            cid = int(f.get("contact_id"))
        except (TypeError, ValueError):
            raise VoiceError("Pick the customer.")
        c = db.scalars(scoped(db, Contact, user).where(Contact.id == cid)).first()
        if not c:
            raise VoiceError("You can only add notes to customers you can see.")
        db.add(Activity(tenant_id=user.tenant_id, kind="note", subject=f"Voice note: {str(f.get('text', ''))[:80]}", body=str(f.get("text", ""))[:2000],
                        contact_id=c.id, status="done", owner_id=user.id))
        return {"say": say(f"Note saved on {c.full_name}.", f"{c.full_name} பதிவில் குறிப்பு சேர்க்கப்பட்டது."), "url": f"/contacts/{c.id}"}

    if intent == "helpdesk":
        from ..agents import helpdesk_agent
        subject = str(f.get("subject", "")).strip()[:120]
        if not subject:
            raise VoiceError("Say what the problem is.")
        t = Ticket(tenant_id=user.tenant_id, subject=subject, category="Other", raised_by=user.id)
        db.add(t)
        db.flush()
        db.add(TicketMessage(tenant_id=user.tenant_id, ticket_id=t.id, author_id=user.id, body=str(f.get("body", subject))[:4000]))
        helpdesk_agent.route(db, t, str(f.get("body", subject)))
        return {"say": say(f"Sent to the helpdesk as request #{t.id}.", f"ஹெல்ப்டெஸ்க் கோரிக்கை #{t.id} ஆக அனுப்பப்பட்டது."), "url": f"/helpdesk/{t.id}"}

    raise VoiceError("Nothing to do.")

