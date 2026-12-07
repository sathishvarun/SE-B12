"""All AI work goes through here. One provider: Anthropic Claude (model from AI_MODEL, default claude-opus-5-5).
Every function has a plain fallback so the CRM keeps working when no key is set."""
import json
import re

from . import config

_client = None


def ready():
    return config.ai_ready()


def _ask(system, prompt, max_tokens=900):
    global _client
    if not ready():
        raise RuntimeError("Claude key not set. Ask your admin to add it (set-keys.sh).")
    if _client is None:
        from anthropic import Anthropic
        _client = Anthropic(api_key=config.get("ANTHROPIC_API_KEY"))
    msg = _client.messages.create(model=config.AI_MODEL, max_tokens=max_tokens, system=system,
                                  messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()


def _json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


SALES_VOICE = ("You write for a small business sales team. Warm, short, plain English, no hype, no emojis. "
               "Never invent prices, discounts or facts that are not given.")


def welcome_email(company_name, sender_name, lead):
    """Returns (subject, body, by_ai)."""
    first = lead.get("first_name") or lead.get("last_name") or "there"
    if ready():
        try:
            out = _json(_ask(SALES_VOICE + " Reply only with JSON {\"subject\":..., \"body\":...}.",
                             f"Write a first reply to a new enquiry.\nOur company: {company_name}\nSender: {sender_name}\n"
                             f"Lead: {json.dumps({k: lead.get(k) for k in ('first_name','last_name','company','title','source','notes')})}\n"
                             "Thank them, show we understood their need, propose a short call this week. Under 120 words."))
            if out.get("subject") and out.get("body"):
                return out["subject"], out["body"], True
        except Exception as e:
            print("Claude call failed, using plain fallback:", e)
    return (f"Thanks for reaching out to {company_name}",
            f"Hi {first},\n\nThank you for your enquiry. We would love to understand what you need. "
            f"Could we have a short 15-minute call this week? Just reply with a time that suits you.\n\n"
            f"Thank you so much,\n{sender_name}\n{company_name}", False)


def followup_email(company_name, sender_name, lead, n):
    first = lead.get("first_name") or "there"
    if ready():
        try:
            out = _json(_ask(SALES_VOICE + " Reply only with JSON {\"subject\":..., \"body\":...}.",
                             f"Write polite follow-up #{n} to a lead who has not replied.\nOur company: {company_name}\n"
                             f"Sender: {sender_name}\nLead: {lead.get('first_name')} {lead.get('last_name')} at {lead.get('company')}\n"
                             f"Their note: {lead.get('notes') or '-'}\nUnder 80 words. Easy to answer."))
            if out.get("subject") and out.get("body"):
                return out["subject"], out["body"], True
        except Exception as e:
            print("Claude call failed, using plain fallback:", e)
    return (f"Quick follow-up from {company_name}",
            f"Hi {first},\n\nJust following up on my earlier note. Is this still something you are looking at? "
            f"A one-line reply is perfect.\n\nThank you so much,\n{sender_name}", False)


def draft_email(company_name, sender_name, record, instruction):
    out = _json(_ask(SALES_VOICE + " Reply only with JSON {\"subject\":..., \"body\":...}.",
                     f"Our company: {company_name}\nSender: {sender_name}\nRecord: {json.dumps(record, default=str)}\n"
                     f"Write an email: {instruction or 'a helpful next-step email'}. Under 150 words."))
    return out.get("subject", ""), out.get("body", "")


def score_lead(lead):
    """0-100 interest score + Hot/Warm/Cold."""
    if ready():
        try:
            out = _json(_ask("You score B2B/B2C sales leads. Reply only JSON {\"score\":0-100,\"rating\":\"Hot|Warm|Cold\"}.",
                             json.dumps({k: lead.get(k) for k in ('company', 'title', 'source', 'notes', 'email', 'phone')}),
                             max_tokens=100))
            s = int(out.get("score", 0))
            return max(0, min(100, s)), out.get("rating") if out.get("rating") in ("Hot", "Warm", "Cold") else _rating(s)
        except Exception as e:
            print("Claude call failed, using plain fallback:", e)
    s = 20 + (15 if lead.get("email") else 0) + (15 if lead.get("phone") else 0) + (10 if lead.get("company") else 0)
    s += {"Referral": 25, "Website": 15, "WhatsApp": 15, "Event": 10}.get(lead.get("source") or "", 5)
    s += min(15, len(lead.get("notes") or "") // 10)
    s = min(100, s)
    return s, _rating(s)


def _rating(s):
    return "Hot" if s >= 70 else "Warm" if s >= 40 else "Cold"


def meeting_notes(transcript, context):
    """Summarise a meeting. Returns dict(summary, action_items[], sentiment, interested, amount)."""
    out = _json(_ask("You take sales meeting notes. Reply only JSON: {\"summary\":str (3-5 sentences),"
                     "\"action_items\":[str],\"sentiment\":\"positive|neutral|negative\",\"interested\":bool,"
                     "\"amount\":number or null (budget mentioned, in rupees)}",
                     f"Context: {json.dumps(context, default=str)}\nTranscript or rough notes:\n{transcript}", 1200))
    return {"summary": out.get("summary", ""), "action_items": [a for a in out.get("action_items", []) if a][:8],
            "sentiment": out.get("sentiment", "neutral"), "interested": bool(out.get("interested")),
            "amount": out.get("amount")}


def sentiment(text):
    if ready():
        try:
            out = _json(_ask("Classify customer message mood. Reply only JSON {\"sentiment\":\"positive|neutral|negative\"}.",
                             text, 50))
            if out.get("sentiment") in ("positive", "neutral", "negative"):
                return out["sentiment"]
        except Exception as e:
            print("Claude call failed, using plain fallback:", e)
    t = text.lower()
    if any(w in t for w in ("disappoint", "delay", "bad", "worst", "angry", "refund", "complain", "not happy", "poor")):
        return "negative"
    if any(w in t for w in ("thank", "great", "good", "happy", "love", "excellent", "interested")):
        return "positive"
    return "neutral"


def answer(question, data):
    return _ask("You are the CRM assistant. Answer only from the data given. Be short and specific; "
                "use names and numbers. Amounts are Indian rupees. If the data does not say, say so.",
                f"Data:\n{json.dumps(data, default=str)}\n\nQuestion: {question}", 700)
