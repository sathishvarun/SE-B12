"""Quick-help knowledge base + RAG.

Knowledge = everything published on the Kural site (product, citizen app, how-to, response targets, escalation, agents,
categories, zones & wards, privacy, terms, contact, live public numbers) in English and Tamil.
Retrieval = BM25 always; plus OpenAI embeddings (multilingual) when an API key is set.
Answer = OpenAI writes a short answer ONLY from the retrieved passages (live mode), or the best passage is returned
as-is (demo mode). If nothing relevant is found, the reply says the information is not on this site.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import threading
from collections import Counter

from . import agents, chains, config, db

NOT_FOUND = {
    "en": "Sorry, that information isn't available on this website.",
    "ta": "மன்னிக்கவும், அந்தத் தகவல் இந்த இணையதளத்தில் இல்லை.",
    "hi": "माफ़ कीजिए, यह जानकारी इस वेबसाइट पर उपलब्ध नहीं है।",
}

STATIC = [
    ("Photos, photo of the problem, before and after photo, picture, upload image",
     "Citizens can add one photo of the problem when they send a report, or later from the Track page using the "
     "tracking number and the last 4 digits of their mobile. JPG, PNG or WebP up to 8 MB. Kural shrinks the photo and "
     "saves a fresh copy, which removes the location (GPS) and phone details hidden inside it. The ward crew adds an "
     "'after' photo when they fix it, and the citizen sees both photos on the Track page. Only the citizen with the "
     "tracking number and the ward team for that ward can see the photos."),
    ("படம், புகைப்படம், முன் பின் படம்",
     "புகார் அனுப்பும்போதோ பின்னர் 'நிலை அறிய' பக்கத்திலோ ஒரு படத்தைச் சேர்க்கலாம் (JPG/PNG, 8 MB வரை). படத்தில் உள்ள "
     "இருப்பிடத் தகவல் நீக்கப்படும். சரிசெய்த பின் களக் குழு 'பின்' படத்தைச் சேர்க்கும்; இரண்டையும் நீங்கள் பார்க்கலாம்."),
    ("Same problem reported again, duplicate report, many people reported, me too",
     "When someone reports a problem that is already open in the same ward and category in the last 14 days, the "
     "Duplicate Finder agent links the new report to the first one. The citizen still gets their own tracking number, "
     "the ward team sees how many people are waiting ('+N reported again'), and when the first report is closed every "
     "linked report closes with the same note. Ward teams see them under Issues → Reported again."),
    ("ஒரே புகார் மீண்டும், பலர் புகார்",
     "அதே வார்டில் அதே பிரச்சினை ஏற்கனவே திறந்திருந்தால், புதிய புகார் முதல் புகாருடன் இணைக்கப்படும். உங்களுக்கும் "
     "தனி எண் கிடைக்கும்; முதல் புகார் சரிசெய்யப்பட்டதும் உங்கள் புகாரும் முடிவடையும்."),
    ("Ward scorecard, ward ranking, best ward, worst ward, ward score",
     "Live status shows a public ward scorecard. Each ward gets a score out of 100: 50% for the share of reports "
     "closed, 30% for closing them on time and 20% for citizens' star ratings. Repeat reports of the same problem "
     "count once. You can filter by zone, search a ward and sort best or needs-attention first. Only counts are shown, "
     "never names or phone numbers."),
    ("வார்டு மதிப்பெண் அட்டை",
     "'நேரலை நிலை' பக்கத்தில் ஒவ்வொரு வார்டுக்கும் 100-க்கு மதிப்பெண்: தீர்த்த புகார்கள் 50%, நேரத்தில் தீர்த்தது 30%, "
     "மக்கள் மதிப்பீடு 20%. எண்ணிக்கைகள் மட்டுமே; பெயர்கள் அல்லது எண்கள் இல்லை."),
    ("Share on WhatsApp, send tracking number to family",
     "After sending a report, and on the Track page, the 'Share on WhatsApp' link opens WhatsApp with the tracking "
     "number and the tracking page link, so you can send it to family or the residents' association."),
    ("What is Kural — about the Kural product", "Kural is a SaaS grievance desk for municipal corporations, town and village panchayats, gated "
     "townships, councillor and MLA offices and industrial estates. Its AI agents read every civic complaint in English, "
     "Tamil or Tanglish, find the ward and the category, set a target date, draft a reply in the citizen's language and "
     "escalate anything that runs late. It is a product of SK Mini Mart, Coimbatore."),
    ("குரல் என்றால் என்ன", "குரல் என்பது நகராட்சிகள், பஞ்சாயத்துகள், குடியிருப்புகள், கவுன்சிலர் அலுவலகங்களுக்கான SaaS "
     "குறைதீர் மேசை. இதன் AI முகவர்கள் தமிழ், ஆங்கிலம், Tanglish புகார்களைப் படித்து, வார்டு, வகை, காலக்கெடு கண்டுபிடித்து, "
     "குடிமக்களின் மொழியில் பதில் தயாரித்து, தாமதமானவற்றை மேலனுப்புகின்றன. இது கோவை SK Mini Mart நிறுவனத்தின் தயாரிப்பு."),
    ("How to report an issue (citizen app) — raise or file a complaint", "Open Citizen app → Report. Choose 'Type it' or 'Say it'. Enter your name, "
     "10-digit mobile number, zone, ward and town or area, describe the problem (English, Tamil or Tanglish), optionally "
     "add a street or landmark and your current location, tick the sharing box and press Send report. You get a tracking "
     "number at once. No login is needed."),
    ("புகார் அளிப்பது எப்படி", "குடிமக்கள் செயலி → புகார் அளிக்க. 'எழுதி அனுப்ப' அல்லது 'பேசி அனுப்ப' தேர்வு செய்யுங்கள். "
     "பெயர், 10 இலக்கக் கைபேசி எண், மண்டலம், வார்டு, ஊர் / பகுதி நிரப்பி, பிரச்சினையை எழுதுங்கள் அல்லது பேசுங்கள். "
     "விரும்பினால் இருப்பிடத்தைச் சேர்க்கலாம். அனுப்பியதும் உடனே கண்காணிப்பு எண் கிடைக்கும். கணக்கு தேவையில்லை."),
    ("Voice complaints — complain by speaking, voice or phone call", "Citizens can speak their complaint: choose 'Say it', pick Tamil, English or Hindi, tap Start "
     "recording, speak for up to 2 minutes and tap Stop. The words are written out (you can correct them), and the "
     "recording, mobile number, ward, town and location go to the ward team and the admin. Ward teams can play the "
     "recording on the issue page and see the list under Issues → Voice complaints. A phone-call line can also be "
     "connected through an IVR provider such as Exotel or Twilio: the caller speaks, keys in the ward number and the "
     "caller's number and city are stored."),
    ("குரல் புகார்", "'பேசி அனுப்ப' தேர்வு செய்து தமிழ், ஆங்கிலம் அல்லது இந்தியில் 2 நிமிடம் வரை பேசலாம். பேசியது எழுத்தாக "
     "மாறும்; திருத்தலாம். குரல் பதிவு, கைபேசி எண், வார்டு, ஊர், இருப்பிடம் வார்டு குழுவுக்கும் நிர்வாகிக்கும் செல்லும்."),
    ("How to track a report or complaint status", "Open Citizen app → Track. Enter the tracking number (for example KRL-261205-AB12CD) and "
     "the last 4 digits of your mobile number. You see the status (Received, Assigned, Working, Closed), the ward, the "
     "team, the target date, the timeline and the reply in your language. After it is closed you can rate the fix "
     "from 1 to 5 stars."),
    ("புகார் நிலையை அறிவது எப்படி", "குடிமக்கள் செயலி → நிலை. கண்காணிப்பு எண்ணையும் கைபேசியின் கடைசி 4 இலக்கங்களையும் "
     "உள்ளிடுங்கள். நிலை, வார்டு, குழு, இலக்குத் தேதி, காலவரிசை தெரியும். தீர்வு முடிந்ததும் 1 முதல் 5 நட்சத்திரம் "
     "வரை மதிப்பிடலாம்."),
    ("Response targets, deadlines — how long it takes, how many days, when it will be fixed", f"Target times by urgency: critical {chains.SLA_DAYS['critical']} day, high "
     f"{chains.SLA_DAYS['high']} days, medium {chains.SLA_DAYS['medium']} days, low {chains.SLA_DAYS['low']} days, "
     "counted from the report date. Danger such as a live wire, sewage entering homes, contaminated water, dengue or an "
     "accident risk is always critical."),
    ("காலக்கெடு", "அவசர நிலைக்கு ஏற்ப இலக்கு: மிக அவசரம் 1 நாள், அவசரம் 3 நாட்கள், நடுத்தரம் 7 நாட்கள், குறைவு 15 "
     "நாட்கள். மின்கம்பி, வீட்டுக்குள் கழிவுநீர், மாசடைந்த நீர், டெங்கு போன்றவை எப்போதும் மிக அவசரம்."),
    ("Escalation — what happens when a complaint is late", "If a report is still open after its target date it moves automatically from the ward team (level 1) "
     "to the zone lead (level 2). If it is still open after twice the time it moves to the city head (level 3). The "
     "Escalation Agent checks every 10 minutes; the admin can also run it from City pulse."),
    ("மேலனுப்புதல்", "இலக்குத் தேதி தாண்டியும் முடியாவிட்டால் புகார் தானாக வார்டு குழுவிலிருந்து (நிலை 1) மண்டலத் "
     "தலைவருக்கு (நிலை 2) செல்லும்; இருமடங்கு தாமதமானால் நகரத் தலைவருக்கு (நிலை 3) செல்லும். ஒவ்வொரு 10 நிமிடமும் "
     "சரிபார்க்கப்படுகிறது."),
    ("Live demo", "On the Live demo page you can watch the 4-minute tour video (voice in English, Tamil or Hindi) and "
     "press Start live demo to open the ward team workspace of a sample city with 5 zones, 100 wards and about 280 "
     "reports. No account or password is needed. Please don't enter real personal details in the demo."),
    ("Ward team workspace", "Ward teams sign in, pick their ward with the Zone → Ward picker and work the queues: Inbox, "
     "Urgent, In progress, Escalated, Overdue, Closed, Needs review, Citizen app & calls and Voice complaints. On an "
     "issue they assign field crew, write what was done and mark it Closed. Other pages: Pulse, Heatmap, Quick entry, "
     "Import CSV, Import history, Field crew, AI brief, SLA tracker, Category insights, Citizen ratings, Exports, Agent "
     "map and Agent runs."),
    ("Accounts, sign in, how to become a ward officer or team member", "There is no public sign-up. Ward team and zone lead accounts are "
     "created by the workspace admin under Team & access, who also assigns their wards. Forgot your password? Ask your "
     "admin to reset it. Visitors who just want to look around can press Start live demo on the Live demo page."),
    ("Admin workspace", "Admins see the whole city: City pulse, Zones, Wards (all 100), Heatmap, every issue, Team & "
     "access (create ward teams and zone leads, assign wards, disable or reset passwords), Field crew, Zones & wards "
     "(area names and zone of each ward), Categories & SLAs, Audit trail and Security."),
    ("Import CSV", "Ward teams and admins can import many reports at once: Capture → Import CSV. Columns: petition_id, "
     "date, channel, ward, petition_text, and optional petitioner and contact. Up to 2 MB and 2,000 rows. Rows for "
     "wards outside the user's charge and IDs already in the system are skipped and counted."),
    ("AI weekly brief", "Insights → AI brief writes a one-page brief for the selected ward, zone or city. The numbers "
     "are counted by code first; the AI only writes the wording (headline, three observations, three actions)."),
    ("Privacy and security", "Phone numbers, email addresses and Aadhaar-style numbers are masked before any AI reads a "
     "complaint. Names and mobile numbers are shared only with the team handling the report. Ward teams see only their "
     "own wards. Passwords are hashed, sessions use a secure cookie, accounts lock for 15 minutes after 5 wrong "
     "passwords, and every action is in the audit trail. Grievance officer: Sathish Sakthivel, SK Mini Mart, "
     "Ganapathy, Coimbatore — acknowledged within 24 hours, resolved within 15 days."),
    ("தனியுரிமை", "AI படிக்கும் முன் தொலைபேசி, மின்னஞ்சல், ஆதார் எண்கள் மறைக்கப்படும். பெயரும் கைபேசி எண்ணும் புகாரைக் "
     "கையாளும் குழுவுக்கு மட்டுமே. வார்டு குழுக்கள் தங்கள் வார்டுகளை மட்டுமே பார்க்க முடியும்."),
    ("Plans, pricing, price, cost, free trial and pilot", "Kural starts with a free 30-day pilot for up to 10 wards with all 26 agents and the citizen "
     "app. The City plan is priced per ward, billed yearly (zones, teams, auto-escalation, SLA tracker, weekly AI brief). "
     "Enterprise is custom (own server or cloud, integrations and SSO, dedicated support). Exact prices are given on "
     "request through Contact."),
    ("शिकायत कैसे करें", "नागरिक ऐप → शिकायत दर्ज करें। 'लिखकर' या 'बोलकर' चुनें। नाम, 10 अंकों का मोबाइल नंबर, ज़ोन, वार्ड "
     "और शहर/इलाका भरें, समस्या लिखें या बोलें (हिन्दी, तमिल या अंग्रेज़ी) और भेजें। तुरंत ट्रैकिंग नंबर मिलता है। लॉगिन की ज़रूरत नहीं।"),
    ("शिकायत की स्थिति और समय-सीमा", "नागरिक ऐप → ट्रैक में ट्रैकिंग नंबर और मोबाइल के आख़िरी 4 अंक डालें। समय-सीमा: क्रिटिकल 1 दिन, "
     "हाई 3 दिन, मीडियम 7 दिन, लो 15 दिन। देर होने पर शिकायत अपने-आप ज़ोन लीड और फिर सिटी हेड तक जाती है।"),
    ("Contact", "Phone / WhatsApp: {helpline}. Email: {email}. Monday to Saturday, 10 am to 6 pm IST. Use the Contact "
     "page to book a demo or start a pilot."),
    ("தொடர்பு", "தொலைபேசி / வாட்ஸ்அப்: {helpline}. மின்னஞ்சல்: {email}. திங்கள்–சனி, காலை 10 – மாலை 6."),
    ("Languages", "Citizens can write or speak in English, Tamil or Tanglish (and Hindi for voice). Summaries for "
     "officers are in English; replies to citizens are drafted in the citizen's own language. The site has an "
     "English / தமிழ் switch."),
    ("Mobile phones and the app", "Kural works in the browser of any mobile phone, tablet or computer — there is nothing "
     "to install. Citizens open the site link on their phone to report, speak, track and rate. Ward teams can work their "
     "queue from a phone too."),
    ("Accessibility, text size, high contrast", "Use the A- A A+ A++ buttons to change the text size and the Contrast button "
     "for high contrast (on the Citizen app pages and in the footer). The site works with a keyboard, has a skip link "
     "and works on any phone, tablet or laptop."),
    ("Phone menu, mobile menu, help on mobile, language on mobile",
     "On a phone, tap the ☰ menu at the top right for every page, Quick help and the Tamil / English switch. On a "
     "laptop, Quick help is the Help button at the bottom right and the language switch is at the top."),
    ("How many agents, number of agents, agent team, list of agents",
     "Kural has 26 AI agents: 1 Main Agent, 6 specialist agents and 19 helper agents. Every hand-over goes through the "
     "Main Agent. Intake Agent: Format Checker, Privacy Guard, Language Detector. Ward Routing Agent: Ward Matcher, "
     "Officer Assigner, SLA Setter. Triage Agent (AI): Department Classifier, Urgency Assessor, Location Extractor, "
     "Duplicate Finder. Reply Agent: English Writer, Tamil Writer, Tone Checker. Escalation Agent: SLA Watcher, "
     "Escalator, Critical Alert. Insight Agent: Hotspot Finder, Brief Writer, Stats Publisher."),
    ("எத்தனை முகவர்கள்",
     "குரலில் 26 AI முகவர்கள் உள்ளன: 1 தலைமை முகவர், 6 நிபுணர் முகவர்கள், 19 உதவி முகவர்கள். ஒவ்வொரு பணி ஒப்படைப்பும் "
     "தலைமை முகவர் வழியாகவே நடக்கும்."),
    ("Which AI is used", "Kural uses OpenAI through LangChain for triage, the weekly brief, voice transcription and this "
     "quick help. Without a key it runs a built-in rule engine for demos."),
]


def _clean_html(path) -> list[tuple[str, str]]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return []
    raw = re.sub(r"<(script|style|nav)[^>]*>.*?</\1>", " ", raw, flags=re.S)
    parts = re.split(r"<h2[^>]*>", raw)
    out = []
    title = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S)
    doc = re.sub(r"<[^>]+>", "", title.group(1)).strip() if title else path.stem
    for part in parts[1:]:
        head, _, body = part.partition("</h2>")
        text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()
        if text:
            out.append((f"{doc}: {html.unescape(re.sub('<[^>]+>', '', head)).strip()}", text[:1200]))
    return out


def build_docs() -> list[dict]:
    docs = [{"title": t, "text": x.format(helpline=config.HELPLINE, email=config.SUPPORT_EMAIL)} for t, x in STATIC]
    for key, name, ta, parent, job, llm in agents.AGENTS:
        role = "main agent" if not parent else ("specialist agent" if parent == "main" else f"helper of the {agents.AGENT[parent][1]}")
        docs.append({"title": f"Agent: {name}", "text": f"{name} ({ta}) is a {role}. {job}" + (" It uses AI." if llm else "")})
    for k, label in chains.DEPT_LABEL.items():
        docs.append({"title": f"Category: {label}", "text": f"{label} covers: {chains.ISSUE.get(k, '')}. "
                     f"Keywords include {', '.join(chains.KEYWORDS.get(k, [])[:10])}."})
    with db.tx() as con:
        rows = con.execute("SELECT w.number, w.area, z.name zone, z.name_ta, z.office, (SELECT GROUP_CONCAT(u.name, ', ') "
                           "FROM user_wards uw JOIN users u ON u.id=uw.user_id WHERE uw.ward_id=w.id AND u.active=1 "
                           "AND u.level=1) team FROM wards w JOIN zones z ON z.id=w.zone_id ORDER BY w.number").fetchall()
    zones: dict[str, list] = {}
    for r in rows:
        zones.setdefault(r["zone"], []).append(r["number"])
        docs.append({"title": f"Ward {r['number']}", "text": f"Ward {r['number']}{' (' + r['area'] + ')' if r['area'] else ''} "
                     f"is in the {r['zone']} zone ({r['name_ta']} மண்டலம்), office: {r['office']}. Ward team: "
                     f"{r['team'] or 'handled by the zone team'}. வார்டு {r['number']} {r['name_ta']} மண்டலத்தில் உள்ளது."})
    for z, ws in zones.items():
        docs.append({"title": f"{z} zone", "text": f"The {z} zone has {len(ws)} wards: {', '.join(map(str, ws))}."})
    docs.append({"title": "Live status (public numbers)", "live": True, "text": "",
                 "alias": "how many complaints reports received closed resolved pending count number total statistics "
                          "figures rating today now எத்தனை புகார்கள் தீர்க்கப்பட்டவை कितनी शिकायतें"})
    docs.append({"title": "Zones overview", "text": f"The city has {len(zones)} zones ({', '.join(zones)}) and "
                 f"{len(rows)} wards. Use Citizen app → Find my ward to search by number or area."})
    for name in ("privacy.html", "terms.html"):
        docs += [{"title": t, "text": x} for t, x in _clean_html(config.WEB_DIR / name)]
    return docs


def live_stats_doc() -> dict:
    with db.tx() as con:
        t = con.execute("SELECT COUNT(*) n, SUM(status='resolved') r, ROUND(AVG(rating),1) rt FROM petitions").fetchone()
        z = con.execute("SELECT z.name, COUNT(p.id) n, SUM(p.status='resolved') r FROM zones z LEFT JOIN wards w ON "
                        "w.zone_id=z.id LEFT JOIN petitions p ON p.ward_id=w.id GROUP BY z.id").fetchall()
    zs = "; ".join(f"{r['name']}: {r['n']} reports, {r['r'] or 0} closed" for r in z)
    return {"title": "Live status — how many complaints, reports received, closed, resolved, rating", "text": f"Right now: {t['n']} reports received, {t['r'] or 0} "
            f"closed, average citizen rating {t['rt'] or 'not yet'} out of 5. By zone — {zs}."}


def live_stats_ta() -> str:
    with db.tx() as con:
        t = con.execute("SELECT COUNT(*) n, SUM(status='resolved') r, ROUND(AVG(rating),1) rt FROM petitions").fetchone()
    return (f"இப்போது வரை {t['n']} புகார்கள் பெறப்பட்டுள்ளன; அவற்றில் {t['r'] or 0} தீர்க்கப்பட்டுள்ளன. "
            f"குடிமக்களின் சராசரி மதிப்பீடு 5-க்கு {t['rt'] or '—'}.")


# ---------------------------------------------------------------- retrieval
TOKEN = re.compile(r"[a-z0-9]+|[஀-௿]+|[ऀ-ॿ]+")
STOP = {"the", "a", "an", "is", "are", "to", "of", "and", "or", "in", "on", "for", "how", "what", "do", "i", "my", "can",
        "it", "this", "that", "with", "be", "you", "your", "me", "does", "which", "where", "when", "who", "will", "there",
        "tell", "about", "please", "know", "want", "need", "get", "any", "have", "has", "we", "our", "us", "is", "am", "was",
        "use", "kindly", "sir", "madam", "hi", "hello"}


def stem(t: str) -> str:
    if t[0] > "z" or t.isdigit():
        return t
    for suf in ("ing", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)]
    return t


def tokens(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(text.lower()):
        if t in STOP:
            continue
        t = stem(t)
        out.append(t)
        if t[0] >= "஀" and len(t) > 4:  # Tamil: also match the word stem (suffixes change a lot)
            out.append(t[:4])
    return out


class Index:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self.toks = [Counter(tokens((d["title"] + " ") * 3 + d.get("alias", "") + " " + d["text"])) for d in docs]
        self.avg = sum(sum(c.values()) for c in self.toks) / max(len(self.toks), 1)
        df = Counter(t for c in self.toks for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.vecs = None
        self.vocab = set(t for c in self.toks for t in c)

    def coverage(self, q: str) -> float:
        qt = [t for t in TOKEN.findall(q.lower()) if t not in STOP]
        if not qt:
            return 0.0
        hit = 0
        for t in qt:
            t = stem(t)
            hit += (t in self.vocab) or (t[0] >= "\u0b80" and len(t) > 4 and t[:4] in self.vocab)
        return hit / len(qt)

    def bm25(self, q: str) -> list[float]:
        qt = tokens(q)
        scores = []
        for c in self.toks:
            ln = sum(c.values())
            s = 0.0
            for t in qt:
                if t in c:
                    tf = c[t]
                    s += self.idf.get(t, 0) * tf * 2.2 / (tf + 1.2 * (0.5 + 0.5 * ln / self.avg))
            scores.append(s)
        return scores


_lock = threading.Lock()
_index: Index | None = None
_sig = ""


def _signature() -> str:
    with db.tx() as con:
        a = con.execute("SELECT COUNT(*), COALESCE(SUM(LENGTH(area)),0) FROM wards").fetchone()
        b = con.execute("SELECT COUNT(*) FROM users WHERE active=1").fetchone()
    return f"{tuple(a)}-{b[0]}"


def index() -> Index:
    global _index, _sig
    with _lock:
        sig = _signature()
        if _index is None or sig != _sig:
            _index, _sig = Index(build_docs()), sig
            if config.mode() == "live":
                _embed_docs(_index)
        return _index


def _embed(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI
    client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=30)
    out = []
    for i in range(0, len(texts), 96):
        r = client.embeddings.create(model="text-embedding-3-small", input=texts[i:i + 96])
        out += [d.embedding for d in r.data]
    return out


def _embed_docs(ix: Index) -> None:
    cache_f = config.DATA_DIR / "kb_vectors.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    keys = [hashlib.sha1((d["title"] + d["text"]).encode()).hexdigest() for d in ix.docs]
    missing = [i for i, k in enumerate(keys) if k not in cache]
    try:
        if missing:
            vecs = _embed([ix.docs[i]["title"] + ". " + ix.docs[i]["text"] for i in missing])
            for i, v in zip(missing, vecs):
                cache[keys[i]] = v
            cache_f.write_text(json.dumps({k: cache[k] for k in keys}))
        ix.vecs = [cache[k] for k in keys]
    except Exception:  # noqa: BLE001  (no internet / quota: BM25 still works)
        ix.vecs = None


def _cos(a, b) -> float:
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1)


def lang_of(text: str, hint: str = "") -> str:
    if re.search(r"[஀-௿]", text):
        return "ta"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    return hint if hint in ("ta", "hi") and not re.search(r"[a-zA-Z]{3}", text) else "en"


def retrieve(q: str, k: int = 4) -> list[tuple[float, dict]]:
    ix = index()
    docs = [dict(d, text=live_stats_doc()["text"]) if d.get("live") else d for d in ix.docs]
    bm = ix.bm25(q)
    top = max(bm) or 1.0
    scores = [s / top if top else 0 for s in bm]
    raw_best = max(bm)
    if ix.vecs:
        try:
            qv = _embed([q])[0]
            cos = [_cos(qv, v) for v in ix.vecs]
            scores = [0.35 * b + 0.65 * max(0.0, (c - 0.2) / 0.5) for b, c in zip(scores, cos)]
            raw_best = max(raw_best, max(cos) * 10)
        except Exception:  # noqa: BLE001
            pass
    ranked = sorted(zip(scores, docs), key=lambda x: -x[0])[:k]
    need = 0.6 if re.search(r"[\u0B80-\u0BFF\u0900-\u097F]", q) else 0.75
    covered = ix.coverage(q) >= need or (ix.vecs is not None and raw_best >= 5.5)
    return [(s, d) for s, d in ranked if s > 0] if raw_best >= 1.5 and covered else []


def answer(q: str, hint: str = "") -> dict:
    lang = lang_of(q, hint)
    hits = retrieve(q)
    if not hits:
        return {"answer": NOT_FOUND[lang], "found": False, "sources": []}
    sources = [d["title"] for _, d in hits[:3]]
    if config.mode() == "live":
        try:
            from langchain_core.prompts import ChatPromptTemplate
            llm = chains._live_llm()
            prompt = ChatPromptTemplate.from_messages([
                ("system", "You are Kural's quick help on the Kural website. Answer ONLY from the passages. If the passages "
                 "do not contain the answer, reply exactly: {nf} Reply in the same language as the question "
                 "(Tamil, English or Hindi), in 1-4 short, friendly sentences. Never invent prices, phone numbers, "
                 "names or features."),
                ("human", "Passages:\n{ctx}\n\nQuestion: {q}")])
            ctx = "\n\n".join(f"[{d['title']}] {d['text']}" for _, d in hits)
            msg = (prompt | llm).invoke({"ctx": ctx, "q": q, "nf": NOT_FOUND[lang]})
            text = (msg.content or "").strip()
            found = NOT_FOUND[lang] not in text
            return {"answer": text, "found": found, "sources": sources if found else []}
        except Exception:  # noqa: BLE001
            pass
    best = hits[0][1]
    if lang == "ta":  # prefer a Tamil passage for Tamil questions
        best = next((d for _, d in hits if re.search(r"[஀-௿]{3}", d["text"])), best)
    return {"answer": best["text"], "found": True, "sources": sources}
