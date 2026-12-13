"""Voice agent: answers during a call (browser speech-to-text / text-to-speech) and writes the call summary."""
from ..services import llm
from ..services.scoring import is_tamil, signals_from_text

NAME = "Voice agent"


def opening_line(tenant_name: str, first_name: str, tamil: bool) -> str:
    if tamil:
        return f"வணக்கம் {first_name}, நான் {tenant_name}-இலிருந்து பேசுகிறேன். இந்த அழைப்பு பதிவு செய்யப்படுகிறது. உங்களுக்கு என்ன தேவை என்று சொல்லுங்கள்."
    return f"Hello {first_name}, this is {tenant_name}. This call is recorded so we get your order right. How can we help you today?"


def reply_turn(tenant_name: str, first_name: str, said: str) -> str:
    tamil = is_tamil(said)
    ai = llm.generate(
        f"You are on a phone call for {tenant_name}. Reply in one or two short spoken sentences, in "
        f"{'Tamil' if tamil else 'English'}. Ask one useful question (quantity, delivery place, or a good time to meet). "
        "Never quote prices or promise discounts.",
        data=f"Customer {first_name} said: {said}", fast=True, max_tokens=120)
    if ai:
        return ai
    sig = signals_from_text(said)
    if tamil:
        if "asked_price" in sig:
            return "சரி, விலைப்பட்டியலை இன்றே WhatsApp-ல் அனுப்புகிறோம். மாதம் எவ்வளவு அளவு தேவைப்படும்?"
        if "bulk_intent" in sig:
            return "நல்லது. எந்த இடத்துக்கு டெலிவரி வேண்டும்?"
        return "புரிகிறது. உங்களுக்கு எந்த நாள் பேச வசதியாக இருக்கும்?"
    if "asked_price" in sig:
        return "Sure, we'll send the price list on WhatsApp today. Roughly how much do you need each month?"
    if "bulk_intent" in sig:
        return "Good. Where should we deliver?"
    return "Got it. Which day works for a short meeting with our team?"


def summarize(transcript: str) -> tuple[str, list[str]]:
    signals = signals_from_text(transcript)
    words = len(transcript.split())
    if words > 60:
        signals.append("long_call")
    ai = llm.generate("Summarize this sales call in 3 short bullet points in English: need, quantity, next step.",
                      data=transcript[:6000], max_tokens=160)
    if ai:
        return ai, signals
    lines = [ln.strip() for ln in transcript.splitlines() if ln.strip().lower().startswith("customer")]
    gist = " / ".join(ln.split(":", 1)[-1].strip() for ln in lines[:3]) or transcript[:200]
    tags = ", ".join({"asked_price": "asked for price", "bulk_intent": "bulk / regular order",
                      "long_call": "good long talk", "not_interested": "not interested"}.get(s, s) for s in signals) or "no clear signal"
    return f"Customer said: {gist}\nSignals: {tags}", signals
