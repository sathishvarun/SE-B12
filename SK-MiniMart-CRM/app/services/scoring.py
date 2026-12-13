"""Explainable lead scoring: every point has a reason the user can read."""
import re

TARGET_CITIES = {"coimbatore", "tiruppur", "erode", "salem", "pollachi", "mettupalayam", "karur", "namakkal",
                 "chennai", "madurai", "trichy", "tiruchirappalli", "udumalpet", "palladam"}

SIGNAL_POINTS = {
    "asked_price": (20, "Asked for price or quotation"),
    "bulk_intent": (12, "Talked about bulk or regular orders"),
    "whatsapp_reply": (12, "Replied on WhatsApp"),
    "email_reply": (10, "Replied to an email"),
    "email_open": (4, "Opened an email"),
    "long_call": (15, "Call longer than 2 minutes"),
    "meeting_booked": (8, "Meeting booked"),
    "visited_pricing": (10, "Looked at the price list"),
    "no_reply_14d": (-10, "No reply for 14 days"),
    "not_interested": (-30, "Said not interested"),
}

PRICE_WORDS = r"price|rate|quote|quotation|cost|how much|விலை|ரேட்|எவ்வளவு|கொட்டேஷன்|quotation anupp|rate enna|evvalavu"
BULK_WORDS = r"bulk|wholesale|monthly|every month|units|kg|tons?|order|மொத்த|மாதம்|ஆர்டர்"
NEGATIVE_WORDS = r"worst|cheat|fraud|angry|complaint|legal|police|court|refund now|disgusting|மோசம்|ஏமாற்|புகார்|கோர்ட்|போலீஸ்"
NOT_INTERESTED = r"not interested|stop messaging|unsubscribe|don't call|dont call|வேண்டாம்|தேவையில்லை"


def is_tamil(text: str) -> bool:
    return bool(re.search(r"[஀-௿]", text or ""))


def signals_from_text(text: str) -> list[str]:
    t = (text or "").lower()
    found = []
    if re.search(PRICE_WORDS, t):
        found.append("asked_price")
    if re.search(BULK_WORDS, t):
        found.append("bulk_intent")
    if re.search(NOT_INTERESTED, t):
        found.append("not_interested")
    return found


def is_negative(text: str) -> bool:
    return bool(re.search(NEGATIVE_WORDS, (text or "").lower()))


def score_lead(contact, lead, signals: list[str]) -> tuple[int, list[str]]:
    score, reasons = 0, []
    # Fit (max 40)
    if contact.business_type:
        score += 10
        reasons.append(f"+10 Business type known ({contact.business_type})")
    if (contact.city or "").strip().lower() in TARGET_CITIES:
        score += 10
        reasons.append(f"+10 In our service area ({contact.city})")
    if lead.budget and lead.budget >= 50000:
        score += 20
        reasons.append("+20 Budget ₹50,000 or more")
    elif lead.budget and lead.budget >= 10000:
        score += 10
        reasons.append("+10 Budget ₹10,000 or more")
    # Interest (max 60, each signal counted once)
    interest = 0
    for sig in dict.fromkeys(signals):
        pts, label = SIGNAL_POINTS.get(sig, (0, ""))
        if not label:
            continue
        if pts > 0:
            if interest + pts > 60:
                continue  # interest is capped at 60
            interest += pts
        score += pts
        reasons.append(f"{'+' if pts > 0 else ''}{pts} {label}")
    return max(0, min(100, score)), reasons


def stage_for(score: int, current: str, mql: int = 50, sql: int = 75) -> str:
    if current in ("opportunity", "won", "lost"):
        return current
    if score >= sql:
        return "sql"
    if score >= mql:
        return "mql"
    if score >= 15:
        return "nurturing"
    return "new" if current == "new" else "nurturing"
