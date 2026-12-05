"""LangChain pipelines.

MAP   : tag_chain    -> one petition in, one validated PetitionTag out (structured output).
REDUCE: brief_chain  -> numbers calculated in pandas in, a short written brief out.

LIVE mode uses OpenAI (ChatGPT) through langchain-openai `with_structured_output(..., include_raw=True)`.
DEMO mode (no API key) swaps in a rule-based Runnable with exactly the same input and output shape,
so the rest of the app never knows the difference.
"""
from __future__ import annotations

import re
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel, Field, ValidationError

from . import config

DEPARTMENTS = ["water_supply", "sewage_drainage", "roads", "streetlights", "solid_waste",
               "public_health", "encroachment", "property_tax", "other"]
DEPT_LABEL = {"water_supply": "Water supply", "sewage_drainage": "Sewage & drainage", "roads": "Roads",
              "streetlights": "Streetlights", "solid_waste": "Garbage", "public_health": "Public health",
              "encroachment": "Encroachment", "property_tax": "Property tax", "other": "Other"}
URGENCY = ["low", "medium", "high", "critical"]
SLA_DAYS = {"critical": 1, "high": 3, "medium": 7, "low": 15}


class PetitionTag(BaseModel):
    """Structured result for one citizen petition."""
    department: Literal["water_supply", "sewage_drainage", "roads", "streetlights", "solid_waste",
                        "public_health", "encroachment", "property_tax", "other"] = Field(
        description="Municipal department that must act")
    urgency: Literal["low", "medium", "high", "critical"] = Field(
        description="critical = danger to life or health now (live wire, sewage in homes, contaminated water, "
                    "collapse); high = basic service down 2+ days or safety risk; medium = normal; low = request/info")
    tone: Literal["calm", "frustrated", "angry"] = Field(description="Emotional tone of the petitioner")
    language: Literal["English", "Tamil", "Tanglish"] = Field(
        description="Language of the petition. Tanglish = Tamil written in English letters")
    location_hint: str = Field(description="Street, landmark or area mentioned, or empty string")
    summary: str = Field(description="One short English sentence: what is wrong and where")
    reply_en: str = Field(description="Polite 1-2 sentence acknowledgement in English, no promises of dates")
    reply_local: str = Field(description="Same acknowledgement in the petitioner's language "
                                         "(Tamil script for Tamil and Tanglish petitions; English otherwise)")


class Brief(BaseModel):
    """Weekly brief for the commissioner. Numbers are given; only wording is written by the model."""
    headline: str = Field(description="One-line headline for the week")
    observations: list[str] = Field(description="3 short observations that use the given numbers exactly")
    action_items: list[str] = Field(description="Exactly 3 concrete action items, each naming a department and ward")


TAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You triage citizen petitions for an Indian urban local body. Petitions come in English, Tamil script "
     "or Tanglish. Personal numbers are already masked as [PHONE]/[AADHAAR]/[EMAIL]; never try to restore them. "
     "Pick exactly one department and one urgency from the allowed values. Write the summary in English even "
     "when the petition is in Tamil. Replies must be polite, must not promise a date, and must not ask for "
     "Aadhaar or other ID numbers."),
    ("human", "Ward: {ward}\nChannel: {channel}\nPetition:\n{text}"),
])

BRIEF_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write a 5-minute weekly brief for a municipal commissioner. Use ONLY the numbers in the data; do not "
     "invent or recalculate numbers. Plain English, no jargon."),
    ("human", "Week data (JSON):\n{stats}"),
])


# ---------------------------------------------------------------- live (OpenAI) --
def _live_llm():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=config.OPENAI_MODEL, api_key=config.OPENAI_API_KEY,
                      temperature=0, max_tokens=700, max_retries=2, timeout=60)


# ---------------------------------------------------------------- demo engine --
TAMIL = re.compile(r"[஀-௿]")
TANGLISH_WORDS = {"illa", "illai", "irukku", "romba", "varala", "varuthu", "thanni", "kudineer", "pls", "saar",
                  "sir", "naal", "naala", "inga", "enga", "aagudhu", "aguthu", "kuppai", "vilakku", "pallam",
                  "saakadai", "konjam", "seekiram", "pannunga", "panunga", "theru", "veedu", "veetu", "kosu",
                  "naai", "innum", "yaarum", "vandhu", "vanthu", "poguthu", "pogudhu", "ellam", "mudiyala",
                  "kitta", "irundhu", "iruku", "potta", "pottanga", "paakala", "vari", "kattanum", "nalla"}

KEYWORDS = {
    "water_supply": ["water", "thanni", "kudineer", "tap", "pipe", "supply", "tanker", "motor", "borewell",
                     "தண்ணீர்", "குடிநீர்", "குழாய்", "லாரி"],
    "sewage_drainage": ["drain", "drainage", "sewage", "saakadai", "manhole", "overflow", "ugd", "kazhivu",
                        "சாக்கடை", "கழிவுநீர்", "கழிவு நீர்", "வடிகால்"],
    "roads": ["road", "pothole", "pallam", "tar", "speed breaker", "salai", "patch", "dug",
              "சாலை", "பள்ளம்", "ரோடு"],
    "streetlights": ["streetlight", "street light", "light", "vilakku", "lamp", "dark", "iruttu", "live wire", "pole",
                     "electric", "மின் கம்பி",
                     "தெருவிளக்கு", "விளக்கு", "இருட்டு"],
    "solid_waste": ["garbage", "waste", "kuppai", "bin", "dump", "litter", "burning", "vandi", "குப்பை"],
    "public_health": ["mosquito", "kosu", "dengue", "fever", "stray", "dog", "naai", "rat", "fogging",
                      "கொசு", "நாய்", "டெங்கு", "காய்ச்சல்"],
    "encroachment": ["encroach", "illegal", "occupied", "blocking", "parking", "footpath", "pedestrian",
                     "aakramippu", "ஆக்கிரமிப்பு", "நடைபாதை"],
    "property_tax": ["tax", "vari", "assessment", "receipt", "name transfer", "வரி", "ரசீது"],
}
CRITICAL = ["live wire", "current", "electric shock", "shock", "collapsed", "fell", "accident", "contaminated",
            "kalangal", "colour water", "smell in water", "into houses", "into the house", "veetukulla",
            "dengue", "hospital", "child", "fire", "மின்சாரம்", "மின் கம்பி", "வீட்டுக்குள்", "டெங்கு", "விபத்து"]
HIGH = ["days", "naal", "week", "nalu naal", "overflow", "bite", "women", "ladies", "safety", "dark", "iruttu",
        "no water", "thanni varala", "நாட்கள்", "நாளாக", "இருட்டு", "கடித்த"]
LOW = ["request", "suggest", "receipt", "name transfer", "how to", "information", "please add", "ரசீது"]
ANGRY = ["worst", "shame", "useless", "nobody cares", "3 times", "three times", "!!!", "pathetic",
         "vetkam", "வெட்கம்", "கேவலம்", "no use"]
FRUSTRATED = ["still", "again", "innum", "no response", "already complained", "follow up", "yaarum",
              "இன்னும்", "மறுபடியும்", "பலமுறை"]
PLACE = re.compile(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+)?\s(?:Main Road|Street|St|Road|Rd|Nagar|Layout|Colony|Puram|Palayam|Cross))\b")
TA_PLACE = re.compile(r"([\u0B80-\u0BFF]+\s(?:அருகில்|தெரு|நகர்|சாலை))")
NEAR = re.compile(r"(?i:near|opposite|behind|next to|in front of)\s+([A-Za-z0-9 .'-]{3,30}?)(?=[,.!?]|\s(?i:is|was|has|for|from|and|since|la|le|kitta|every)\b|$)")
WEAK = {"road", "light", "dark", "dog", "bin", "smell", "pipe", "supply", "tar", "patch", "receipt", "parking",
        "blocking", "illegal", "fever", "motor", "lamp", "salai", "ரோடு", "occupied"}


ISSUE = {"water_supply": "No or poor drinking water supply", "sewage_drainage": "Sewage or drain overflow",
         "roads": "Damaged road or pothole", "streetlights": "Streetlights not working",
         "solid_waste": "Garbage not cleared", "public_health": "Public health risk",
         "encroachment": "Encroachment blocking public space", "property_tax": "Property tax query",
         "other": "General civic complaint"}
REPLY_TA = {"water_supply": "குடிநீர்", "sewage_drainage": "சாக்கடை / வடிகால்", "roads": "சாலை",
            "streetlights": "தெருவிளக்கு", "solid_waste": "குப்பை அகற்றல்", "public_health": "பொது சுகாதாரம்",
            "encroachment": "ஆக்கிரமிப்பு", "property_tax": "சொத்து வரி", "other": "பொது"}


def _has(text: str, words) -> int:
    t = text.lower()
    return sum(1 for w in words if w in t)


def demo_tag(inp: dict) -> dict:
    text = inp["text"]
    low = text.lower()
    scores = {d: sum((1 if w in WEAK else 2) for w in kw if w in low) for d, kw in KEYWORDS.items()}
    dept = max(scores, key=lambda d: scores[d]) if max(scores.values()) else "other"
    if _has(text, CRITICAL):
        urg = "critical"
    elif _has(text, HIGH):
        urg = "high"
    elif _has(text, LOW) or dept == "property_tax":
        urg = "low"
    else:
        urg = "medium"
    tone = "angry" if _has(text, ANGRY) or text.count("!") >= 3 else ("frustrated" if _has(text, FRUSTRATED) else "calm")
    if TAMIL.search(text):
        lang = "Tamil"
    else:
        words = set(re.findall(r"[a-z]+", low))
        lang = "Tanglish" if len(words & TANGLISH_WORDS) >= 2 else "English"
    m = PLACE.search(text) or TA_PLACE.search(text) or NEAR.search(text)
    loc = re.sub(r"^(?:Sir|Saar|Madam|Dear|Pls|Please)\s+", "", m.group(1).strip(" .,'")) if m else ""
    days = re.search(r"(\d+)\s*(?:days|naal|நாட்கள்|நாளாக)", low)
    where = f" near {loc}" if loc and lang != "Tamil" else (f" ({loc})" if loc else "")
    issue = "Live electric wire hanging dangerously" if ("live wire" in low or "மின் கம்பி" in text) else ISSUE[dept]
    summary = f"{issue}{where} in {inp['ward']}" + (f", ongoing for {days.group(1)} days." if days else ".")
    reply_en = (f"Thank you for reporting this. Your {DEPT_LABEL[dept].lower()} complaint has been registered and "
                f"sent to the ward engineer for action.")
    reply_ta = (f"உங்கள் புகாருக்கு நன்றி. உங்கள் {REPLY_TA[dept]} தொடர்பான புகார் பதிவு செய்யப்பட்டு, "
                f"நடவடிக்கைக்காக வார்டு பொறியாளருக்கு அனுப்பப்பட்டுள்ளது.")
    tag = PetitionTag(department=dept, urgency=urg, tone=tone, language=lang, location_hint=loc[:60],
                      summary=summary, reply_en=reply_en, reply_local=reply_ta if lang != "English" else reply_en)
    return {"raw": None, "parsed": tag, "parsing_error": None}


def demo_brief(inp: dict) -> dict:
    import json
    s = json.loads(inp["stats"])
    top = s["top_departments"]
    hs = s["hotspots"]
    obs = [f"{s['total']} petitions this period; {s['critical']} critical and {s['high']} high urgency.",
           f"Most petitions were about {top[0]['label'].lower()} ({top[0]['count']}), then "
           f"{top[1]['label'].lower()} ({top[1]['count']})." if len(top) > 1 else
           f"Most petitions were about {top[0]['label'].lower()} ({top[0]['count']}).",
           f"{s['tamil_share']}% were written in Tamil or Tanglish; {s['repeat_share']}% sounded frustrated "
           f"or angry, usually a sign of repeat complaints."]
    acts = []
    for h in hs[:3]:
        acts.append(f"Send a {h['label'].lower()} team to {h['ward']} — {h['count']} petitions from one ward.")
    while len(acts) < 3:
        acts.append("Clear every critical petition within 24 hours and reply using the drafted messages."
                    if len(acts) == len(hs) else "Review petitions marked 'needs review' by hand.")
    head = (f"{hs[0]['ward']} {hs[0]['label'].lower()} is this week's biggest problem" if hs
            else f"{top[0]['label']} leads this week's petitions")
    return {"raw": None, "parsed": Brief(headline=head, observations=obs, action_items=acts[:3]),
            "parsing_error": None}


# ---------------------------------------------------------------- public chains --
def tag_chain() -> Runnable:
    if config.mode() == "live":
        return TAG_PROMPT | _live_llm().with_structured_output(PetitionTag, include_raw=True)
    return RunnableLambda(demo_tag)


def brief_chain() -> Runnable:
    if config.mode() == "live":
        return BRIEF_PROMPT | _live_llm().with_structured_output(Brief, include_raw=True)
    return RunnableLambda(demo_brief)


def _usage(out) -> tuple[int, int]:
    raw = out.get("raw") if isinstance(out, dict) else None
    um = getattr(raw, "usage_metadata", None) or {}
    return int(um.get("input_tokens", 0)), int(um.get("output_tokens", 0))


def _valid(out) -> PetitionTag | None:
    if isinstance(out, Exception) or not isinstance(out, dict):
        return None
    p = out.get("parsed")
    if isinstance(p, PetitionTag):
        return p
    if isinstance(p, dict):
        try:
            return PetitionTag(**p)
        except ValidationError:
            return None
    return None


def tag_many(items: list[dict], progress=None, demo: bool = False) -> tuple[list[PetitionTag | None], int, int]:
    """Batch-tag petitions. Invalid answers are retried once; still invalid -> None (needs review).
    demo=True forces the built-in engine (used for seeding demo data so no AI credits are spent)."""
    chain = RunnableLambda(demo_tag) if demo else tag_chain()
    results: list[PetitionTag | None] = [None] * len(items)
    tin = tout = 0
    step = 25
    for start in range(0, len(items), step):
        chunk = items[start:start + step]
        outs = chain.batch(chunk, config={"max_concurrency": config.MAX_CONCURRENCY}, return_exceptions=True)
        for i, out in enumerate(outs):
            a, b = _usage(out) if isinstance(out, dict) else (0, 0)
            tin, tout = tin + a, tout + b
            tag = _valid(out)
            if tag is None:  # automatic retry once
                try:
                    out2 = chain.invoke(chunk[i])
                    a, b = _usage(out2)
                    tin, tout = tin + a, tout + b
                    tag = _valid(out2)
                except Exception:
                    tag = None
            results[start + i] = tag
        if progress:
            progress(min(start + step, len(items)))
    return results, tin, tout
