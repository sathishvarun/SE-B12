"""Builds dist/index.html: ONE self-contained file (fonts, styles, scripts and content inside).
Every word is rendered into the HTML at build time, so search engines, ATS parsers and visitors
without JavaScript all see the full content; JavaScript only adds motion and the Ask panel.

    python3 build.py
"""
import base64
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
SRC, DIST = ROOT / "src", ROOT / "dist"
DIST.mkdir(exist_ok=True)
SITE = "https://sathishsakthivel.tech"

raw = (SRC / "data.js").read_text(encoding="utf-8")
P = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
person = P["person"]
e = lambda s: html.escape(str(s), quote=True)  # noqa: E731
STATUS = {"live": ("Live", "st-live"), "built": ("Built", "st-built"), "building": ("In progress", "st-building")}


def font(name: str) -> str:
    return "data:font/woff2;base64," + base64.b64encode((SRC / "fonts" / name).read_bytes()).decode()


# ------------------------------------------------------------------ sections
def hero_h1() -> str:
    words = "Marketing automation lead who also builds the AI agents.".split()
    out = []
    for i, w in enumerate(words):
        inner = f"<span style=\"--i:{i}\">{e(w)}</span>"
        if w in ("AI", "agents."):
            inner = f"<em><span style=\"--i:{i}\">{e(w)}</span></em>"
        out.append(f'<span class="w">{inner}</span>')
    return " ".join(out)


def facts() -> str:
    items = [("12", "years in marketing automation"), ("50–70", "campaigns shipped a month at Visa"),
             ("15 → 2", "people needed after one automation"), ("8", "AI apps live on my own server")]
    return "".join(f'<div class="fact"><b>{e(v)}</b><span>{e(l)}</span></div>' for v, l in items)


def marquee() -> str:
    a = ["Oracle Eloqua", "Marketo", "Salesforce", "Dynamics 365", "ON24", "Cvent", "Swoogo", "Power BI", "Power Automate", "Demandbase", "HubSpot", "Adobe Campaign", "Tableau", "SQL"]
    b = ["RAG", "CrewAI", "AutoGen", "LangChain", "LangSmith", "n8n", "FastAPI", "Streamlit", "Qdrant", "FAISS", "Playwright", "Docker", "Claude Code", "Hugging Face", "Ollama"]
    row = lambda xs, k: "".join(f'<span class="{"k" if i % 5 == k else ""}">{e(x)}</span>' for i, x in enumerate(xs))  # noqa: E731
    return (f'<div class="row">{row(a, 0) * 2}</div><div class="row rev">{row(b, 2) * 2}</div>')


PICK = {"dev": [0, 1], "verticurl": [0, 1, 3], "athena": [0, 2, 3], "visa": [0, 1, 3, 4], "ai": [0, 1, 2]}
CONCEPT = {"dev": ("Shown as a radar", "The foundation stack"), "verticurl": ("Shown as a fan-out network", "One team, many global brands"),
           "athena": ("Shown as an orbit", "Channels around one engine"), "visa": ("Shown as a management hub", "Global work, reported to leadership"),
           "ai": ("Shown as a multi-agent graph", "One router, many agents")}


STEPS = [
    ("Segment", "Recruiters hiring for MarOps", "#top", "seg"),
    ("Marketing automation + CRM", "12 years across many platforms", "#experience", "crm"),
    ("RAG", "Virundhu · Kural · AI Help Desk", "rag", "rag"),
    ("Multi-agent", "SK CRM's 13 agents, Kural's LangChain agents, Kalam's CrewAI crew, Kanakku's AutoGen team", "multi-agent", "agt"),
    ("Streamlit + FastAPI", "The screens and APIs people use", "streamlit", "app"),
    ("Docker on my VPS", "8 apps live with HTTPS", "docker", "dck"),
    ("n8n + Power Automate", "Work automations that run themselves", "n8n", "flw"),
    ("Goal: a conversation", "Email, call or WhatsApp", "#contact", "goal"),
]
ICON = {"seg": "◎", "crm": "✉", "rag": "⌕", "agt": "⋔", "app": "▦", "dck": "⬢", "flw": "⇄", "goal": "★"}


def campaign() -> str:
    out = []
    for n, (t, sub, target, ic) in enumerate(STEPS):
        attr = f'href="{target}"' if target.startswith("#") else f'href="#ai" data-concept="{target}"'
        out.append(f'<li class="cn c{n}" style="--n:{n}"><a {attr}><span class="ic" aria-hidden="true">{ICON[ic]}</span>'
                   f'<span class="tx"><b>{e(t)}</b><small>{e(sub)}</small></span><span class="no">{n + 1:02d}</span></a></li>')
    return "".join(out)


def visual(t) -> str:
    i = t["id"]
    if i == "dev":  # radar: the foundation stack on rings, a sweep passing over it
        rings = [("Java / J2EE", 30, 205), (".NET", 30, 335), ("SQL", 45, 25), ("Oracle DB", 45, 100), ("MySQL", 45, 155), ("Specs & UAT", 45, 268)]
        return ('<div class="v-radar"><span class="r r1"></span><span class="r r2"></span><span class="r r3"></span><span class="sweep"></span><div class="core">Code</div>'
                + "".join(f'<div class="blip" style="--rad:{rad};--ang:{ang}deg;--i:{n}"><span>{e(lbl)}</span></div>' for n, (lbl, rad, ang) in enumerate(rings)) + "</div>")
    if i == "verticurl":  # fan-out network: brands in, one platform, channels out
        top = ["Tupperware", "Twilio", "Dell EMC"]
        bot = ["Emails", "Landing pages", "Forms", "Nurture"]
        tx, bx = [18, 50, 82], [12, 37, 63, 88]
        lines = "".join(f'<path d="M{x} 16 C{x} 36,50 30,50 46" style="--i:{n}"/>' for n, x in enumerate(tx))
        lines += "".join(f'<path d="M50 54 C50 70,{x} 64,{x} 84" style="--i:{n + 3}"/>' for n, x in enumerate(bx))
        return ('<div class="v-fan"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">' + lines + '</svg>'
                + "".join(f'<div class="nd top" style="left:{x}%;--i:{n}">{e(v)}</div>' for n, (v, x) in enumerate(zip(top, tx)))
                + '<div class="nd mid">Global Brand Campaigns</div>'
                + "".join(f'<div class="nd bot" style="left:{x}%;--i:{n + 3}">{e(v)}</div>' for n, (v, x) in enumerate(zip(bot, bx))) + "</div>")
    if i == "athena":  # orbit: channels circling the demand-gen engine
        sats = ["ON24 webcasts", "Email", "Landing pages", "Lead scoring", "Salesforce"]
        return ('<div class="v-orbit"><div class="core">Lead<br>Engine</div><div class="ringo">'
                + "".join(f'<div class="pl" style="--a:{n * 72}deg"><span><em>{e(v)}</em></span></div>' for n, v in enumerate(sats))
                + '</div><div class="stat"><b>+40%</b> leads</div></div>')
    if i == "visa":
        nodes = ["KPI reports", "Power BI dashboards", "Eloqua · Marketo", "Power Automate", "CRM · SFDC + D365", "Events · ON24 + Cvent"]
        pos = [(50, 8), (88, 30), (88, 72), (50, 92), (12, 72), (12, 30)]
        lines = "".join(f'<line x1="50" y1="50" x2="{x}" y2="{y}" style="--i:{n}"/>' for n, (x, y) in enumerate(pos))
        return ('<div class="v-hub"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">' + lines + '</svg>'
                '<div class="hub">Global<br>Marketing<br>Ops</div>' + "".join(f'<div class="sat" style="left:{x}%;top:{y}%;--i:{n}">{e(t)}</div>' for n, (t, (x, y)) in enumerate(zip(nodes, pos))) + "</div>")
    agents = ["Research", "Writer", "QA", "Ticket"]
    return ('<div class="v-graph"><div class="hub">Router</div>' + "".join(f'<div class="ag a{n}" style="--i:{n}">{e(a)}</div>' for n, a in enumerate(agents)) + "</div>")


def experience() -> tuple[str, str]:
    tabs, panes = [], []
    tl = P["timeline"][::-1]  # newest first: recruiters read the latest role first
    for n, t in enumerate(tl):
        on = n == 0  # open on the newest chapter first
        tabs.append(f'<button role="tab" type="button" id="xt-{t["id"]}" aria-controls="xp-{t["id"]}" aria-selected="{str(on).lower()}"><b>{e(t["company"].split(" · ")[0])}</b><small>{e(t["years"])}</small></button>')
        kpis = "".join(f'<div class="kpi" style="--i:{j}"><b>{e(v)}</b><span>{e(l)}</span></div>' for j, (v, l) in enumerate(t["kpis"]))
        c1, c2 = CONCEPT[t["id"]]
        panes.append(f'<article class="xp{" on" if on else ""}" id="xp-{t["id"]}" role="tabpanel" aria-labelledby="xt-{t["id"]}"{"" if on else " hidden"}>'
                     f'<div class="xp-text"><span class="yr">{e(t["years"])} · {e(t["place"])}</span><h3>{e(t["role"])}</h3><p class="co">{e(t["company"])}</p>'
                     f'<p class="brief">{e(t["brief"])}</p><div class="kpis" aria-label="Results">{kpis}</div>'
                     f'<ul>{"".join(f"<li>{e(x)}</li>" for x in t["impact"])}</ul></div>'
                     f'<figure class="xp-vis glass" aria-label="{e(c1)}"><figcaption><span>{e(c1)}</span><b>{e(c2)}</b></figcaption>{visual(t)}</figure></article>')
    return "".join(tabs), "".join(panes)


SCREENS = {
    "kanakku": (
        '<div class="ui ui-bx"><div class="ui-top"><b>Ask Kanakku</b><span class="pill">Manager + 5 agents</span></div>'
        '<p class="me">Last month evlo selavu aachu?</p>'
        '<p class="bot">₹48,250 spent in November, 12% less than October. Biggest: stock purchase ₹21,400.'
        '<small>From your GPay, PhonePe and bank · checked by the Reviewer agent</small></p>'
        '<p class="me">Credit book-la yaar pending?</p><p class="bot typing"><i></i><i></i><i></i></p></div>'
    ),
    "kalam": (
        '<div class="ui ui-vr"><div class="ui-top"><b>Competitor report · Coimbatore</b><span class="pill">Manager + 4 agents</span></div>'
        '<div class="rv"><span class="src">Market Researcher</span><span class="stars">●●●●○</span>'
        '<p>12 cafes found, average filter coffee ₹45</p><span class="tag ok">6 sources cited</span></div>'
        '<div class="rv"><span class="src">Review Analyst</span><span class="stars">●●●○○</span>'
        '<p>"Parking problem" in 31% of reviews</p><span class="tag">Gap you can win</span></div>'
        '<div class="rv bad"><span class="src">Manager</span><span class="stars">●●○○○</span>'
        '<p>Price without a source, sent back to Researcher</p><span class="tag">Guardrail</span></div></div>'
    ),
    "kalam": (
        '<div class="ui ui-hd"><div class="ui-top"><b>Agents at work</b><span class="pill">Live</span></div>'
        '<p class="q">"Millet lunch boxes · Coimbatore"</p>'
        '<div class="route"><span class="on">Manager</span><span>Researcher</span><span>Reviews</span></div>'
        '<p class="a">Found 3 competitors, Rs 150 to Rs 240 a meal, each with a source link.<small>Market Researcher → Manager</small></p>'
        '<div class="hitl"><span>Report</span><b>6 sections · 30-day plan</b></div></div>'),
    "virundhu": (
        '<div class="ui ui-vr"><div class="ui-top"><b>Review inbox</b><span class="pill red">1 food-safety alert</span></div>'
        '<div class="rv bad"><span class="src">Zomato</span><span class="stars">★★☆☆☆</span><p>"Sambar was cold, found a hair in the dosa"</p><span class="tag">Alert sent · 40s</span></div>'
        '<div class="rv"><span class="src">Google</span><span class="stars">★★★★★</span><p>"Semma taste, ghee roast super!"</p><span class="tag ok">Reply drafted</span></div>'
        '<div class="rv"><span class="src">Swiggy</span><span class="stars">★★★★☆</span><p>"Delivery late, but food was hot"</p><span class="tag">Tanglish · Delivery</span></div></div>'),
    "beldex-ai": (
        '<div class="ui ui-bx"><div class="ui-top"><b>Beldex AI</b><span class="pill">EN · தமிழ்</span></div>'
        '<p class="me">BDX staking eppadi pannuradhu?</p>'
        '<p class="bot">Open the wallet, choose Stake, enter the amount and confirm. Rewards arrive every block.<small>Source: Beldex docs · staking</small></p>'
        '<p class="me">Today\'s BDX news?</p><p class="bot typing"><i></i><i></i><i></i></p></div>'),
    "ai-help-desk": (
        '<div class="ui ui-hd"><div class="ui-top"><b>Help Desk</b><span class="pill">Router agent</span></div>'
        '<p class="q">"Can I carry forward unused leave?"</p>'
        '<div class="route"><span class="on">HR agent</span><span>IT</span><span>Finance</span></div>'
        '<p class="a">Up to 10 days carry forward to next year, per Leave Policy §4.<small>Ticket #1042 · answered from policy</small></p>'
        '<div class="hitl"><span>Salary question</span><b>Waiting for human approval</b></div></div>'),
}






# >>> project visuals
_KK_BARS = "".join(
    f'<span class="m"><i class="in" style="--h:{a}%;--d:{n*.08:.2f}s"></i><i class="out" style="--h:{b}%;--d:{n*.08+.04:.2f}s"></i><em>{mo}</em></span>'
    for n, (mo, a, b) in enumerate([("Jun", 58, 40), ("Jul", 66, 47), ("Aug", 61, 52), ("Sep", 74, 45), ("Oct", 70, 55), ("Nov", 88, 42)]))
NEW_SCREENS = {
    "kanakku": (
        '<div class="vz v-kk"><div class="kk-top"><span class="kk-logo"><i></i><i></i><i></i></span><b>Kanakku</b>'
        '<span class="kk-m">November books</span><span class="kk-pill">6 agents checked</span></div>'
        '<div class="kk-tiles"><div class="t in"><small>Money in</small><b>₹1,24,500</b></div>'
        '<div class="t out"><small>Money out</small><b>₹48,250</b></div>'
        '<div class="t due"><small>Credit due</small><b>₹12,800</b></div></div>'
        f'<div class="kk-chart">{_KK_BARS}</div>'
        '<div class="kk-src"><span>GPay</span><span>PhonePe</span><span>Paytm</span><span>Bank</span><span>Cash book</span></div></div>'
    ),
    "kalam": (
        '<div class="vz v-kl"><div class="kl-top"><b>Competitor map</b><span>Coimbatore · cafés</span></div>'
        '<div class="kl-map"><span class="kl-y">Rating ↑</span><span class="kl-x">Price →</span>'
        '<span class="kl-gap">Gap you can win</span>'
        '<span class="kl-dot" style="left:44%;top:26%;--i:0"><i></i><em>Brew Lab</em></span>'
        '<span class="kl-dot" style="left:30%;top:62%;--i:1"><i></i><em>Kaapi Corner</em></span>'
        '<span class="kl-dot" style="left:55%;top:70%;--i:2"><i></i><em>Bean Street</em></span>'
        '<span class="kl-dot" style="left:84%;top:52%;--i:3"><i></i><em>Cafe Ritz</em></span>'
        '<span class="kl-dot" style="left:22%;top:40%;--i:4"><i></i><em>Filter House</em></span>'
        '<span class="kl-dot" style="left:62%;top:48%;--i:5"><i></i><em>Roast & Co</em></span>'
        '<span class="kl-dot you" style="left:78%;top:16%"><i></i><em>You</em></span></div>'
        '<div class="kl-facts"><span><b>₹45</b> avg filter coffee</span><span><b>31%</b> say parking</span><span><b>18</b> sources</span></div></div>'
    ),
    "beldex-ai": (
        '<div class="vz v-bx"><div class="bx-top"><span class="bx-coin">B</span><b>BDX</b><span class="bx-ch">▲ 24h trend</span>'
        '<span class="bx-lang">EN · தமிழ்</span></div>'
        '<svg class="bx-chart" viewBox="0 0 300 90" preserveAspectRatio="none" aria-hidden="true">'
        '<defs><linearGradient id="bxg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3ddc97" stop-opacity=".45"/>'
        '<stop offset="1" stop-color="#3ddc97" stop-opacity="0"/></linearGradient></defs>'
        '<path class="bx-area" d="M0 70 L25 64 L50 68 L75 55 L100 58 L125 44 L150 49 L175 36 L200 40 L225 28 L250 31 L275 18 L300 22 L300 90 L0 90Z"/>'
        '<path class="bx-line" d="M0 70 L25 64 L50 68 L75 55 L100 58 L125 44 L150 49 L175 36 L200 40 L225 28 L250 31 L275 18 L300 22"/>'
        '<circle class="bx-dot" cx="300" cy="22" r="4"/></svg>'
        '<div class="bx-row"><div class="bx-card"><small>Staking</small><b>Rewards every block</b></div>'
        '<div class="bx-voice"><span class="bx-mic"></span><span class="bx-wave"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span>'
        '<small>Ask by voice</small></div></div></div>'
    ),
}
_KR_LV = [0,1,0,2,0,0,1,3,1,0, 1,0,2,1,0,1,0,0,2,1, 0,2,1,0,4,1,0,1,0,0, 1,0,0,1,2,0,3,1,0,1]
_KR_GRID = "".join(f'<i class="l{lv}" style="--d:{(n % 10) * .05 + (n // 10) * .08:.2f}s"></i>' for n, lv in enumerate(_KR_LV))
NEW_SCREENS["kural"] = (
    '<div class="vz v-kr"><div class="kr-top"><span class="kr-logo"><i></i><i></i><i></i></span><b>Kural</b>'
    '<span class="kr-m">West zone · 40 wards</span><span class="kr-pill">26 agents</span></div>'
    f'<div class="kr-map"><div class="kr-grid">{_KR_GRID}</div>'
    '<div class="kr-call"><small>Ward 45 · voice · தமிழ்</small><b>Sewage in houses</b><em>Critical · fix in 1 day</em></div></div>'
    '<div class="kr-ladder"><span class="on">Ward team</span><span class="ar">→</span><span>Zone lead</span><span class="ar">→</span><span>City head</span>'
    '<span class="kr-dup">+3 same report</span></div></div>'
)
NEW_SCREENS["skcrm"] = (
    '<div class="vz v-sk"><div class="sk-top"><span class="sk-logo">SK</span><b>SK Mini Mart CRM</b>'
    '<span class="sk-m">Home · Head of Sales</span><span class="sk-pill">13 agents</span></div>'
    '<div class="sk-hero"><p><small>Good morning, Sakthivel</small><b>17 customers.<br>10 worth a call today.</b></p>'
    '<span class="sk-stack"><i></i><i></i><i></i></span></div>'
    '<div class="sk-cards"><div class="sk-vc hot"><span class="sk-av">PR</span><em>99</em><b>Priya Raman</b><small>Textile mill · Tiruppur</small>'
    '<span class="sk-act"><i>Call</i><i>WhatsApp</i></span></div>'
    '<div class="sk-vc"><span class="sk-av b">RG</span><em>97</em><b>Ramesh G</b><small>Hotel · Erode</small>'
    '<span class="sk-act"><i>Call</i><i>WhatsApp</i></span></div></div>'
    '</div>'
)
SCREENS.update(NEW_SCREENS)
# <<< project visuals


def featured() -> str:
    out = []
    for p in (x for x in P["projects"] if x["featured"]):
        out.append(f'<article class="feat glass lift"><div class="browser" aria-hidden="true"><div class="bar"><span class="dots"><i></i><i></i><i></i></span>'
                   f'<span class="url">{e(p["live"].replace("https://", ""))}</span></div><div class="screen">{SCREENS.get(p["id"], "")}</div></div>'
                   f'<h3>{e(p["name"].split(": ")[0])}</h3><p>{e(p["summary"].split(". ")[0].rstrip("."))}.</p>'
                   f'<div class="goes"><a class="ul" href="{e(p["live"])}" target="_blank" rel="noopener">Open live ↗</a><a class="ul" href="{e(p["code"])}" target="_blank" rel="noopener">Code ↗</a></div></article>')
    return "".join(out)


def explorer() -> str:
    used = [c for c in P["concepts"] if any(c["id"] in p["concepts"] for p in P["projects"])]
    return "".join(f'<button class="chip{" on" if c["id"] == "rag" else ""}" type="button" data-c="{e(c["id"])}">{e(c["name"])}</button>' for c in used)


def concept_pane(cid="rag") -> str:
    c = next(x for x in P["concepts"] if x["id"] == cid)
    ps = [p for p in P["projects"] if cid in p["concepts"]]
    li = "".join(f'<li><a class="ul" href="{e(p["code"] or p["live"] or "#ai")}"{" target=_blank rel=noopener" if (p["code"] or p["live"]) else ""}>{e(p["name"].split(": ")[0])}</a><span class="st {STATUS[p["status"]][1]}">{STATUS[p["status"]][0]}</span></li>' for p in ps)
    return f'<p class="cp-def"><b>{e(c["name"])}.</b> {e(c["plain"])}</p><ul class="cp-list">{li}</ul>'


LEVEL = {"Marketing automation": ("Expert", 12), "CRM & customer data": ("Expert", 12), "Webinars & events": ("Expert", 10),
         "Analytics & reporting": ("Advanced", 10), "Automation": ("Advanced", 6), "Generative AI": ("Building daily", 2),
         "Data & vector search": ("Hands-on", 2), "Build & ship": ("Hands-on", 3), "Work & collaboration": ("Daily", 12)}


def skills() -> str:
    out = []
    for g, items in P["skills"].items():
        lvl, yrs = LEVEL.get(g, ("Hands-on", 1))
        out.append(f'<div class="sk glass lift"><div class="sk-top"><h3>{e(g)}</h3><span class="lv lv-{lvl.split()[0].lower()}">{e(lvl)}</span></div>'
                   f'<p>{" · ".join(e(x) for x in items)}</p><span class="yrs" style="--y:{min(yrs, 12) / 12 * 100:.0f}%"><i></i>{yrs}+ yrs</span></div>')
    return "".join(out)

def posts() -> str:
    out = []
    for b in P["blog"]:
        d = date.fromisoformat(b["date"]).strftime("%b %Y")
        out.append(f'<details class="post glass" id="post-{e(b["id"])}"><summary><span class="pm">{d} · {b["minutes"]} min</span><h3>{e(b["title"])}</h3><span class="pl" aria-hidden="true">+</span></summary>'
                   f'<div class="body">{"".join(f"<p>{e(x)}</p>" for x in b["body"])}</div></details>')
    return "".join(out)


def creds() -> str:
    c = P["credentials"]
    award = c["awards"][0]
    certs = "".join(f'<li><span class="seal" aria-hidden="true">{"EQ" if "Oracle" in x else "24" if "ON24" in x else "✓"}</span>{e(x.replace(" 2013", ""))}</li>' for x in c["certifications"])
    def edu_li(x):
        m = re.match(r"(.+?):\s*(.+?)\s*\((.+)\)", x)
        return f'<li><b>{e(m.group(1))}</b><span>{e(m.group(2))} · {e(m.group(3))}</span></li>' if m else f"<li><b>{e(x)}</b></li>"
    edu = "".join(edu_li(x) for x in c["education"])
    return (f'<div class="award"><span class="mini">Award</span><b>Highest Uplift Award</b><p>{e(award.split(", for ")[-1].capitalize() if ", for " in award else award)}</p><span class="when">Visa · FY26 Q1 and Q2</span></div>'
            f'<div class="cred"><h3>Certifications</h3><ul class="certs">{certs}</ul></div>'
            f'<div class="cred"><h3>Education</h3><ul class="edu">{edu}</ul></div>')


# ------------------------------------------------------------------ SEO: structured data
def jsonld() -> str:
    skills_all = [s for xs in P["skills"].values() for s in xs]
    graph = [
        {"@type": "Person", "@id": f"{SITE}/#me", "name": person["name"], "url": SITE + "/", "jobTitle": "Marketing Automation Lead and AI Agent Builder", "image": f"{SITE}/og.jpg",
         "description": person["tagline"], "email": "mailto:" + person["email"], "telephone": person["phone_e164"],
         "address": {"@type": "PostalAddress", "addressLocality": "Coimbatore", "addressRegion": "Tamil Nadu", "addressCountry": "IN"},
         "sameAs": [person["linkedin"], person["github"]], "knowsAbout": skills_all,
         "alumniOf": [{"@type": "CollegeOrUniversity", "name": "Bharathiar University"}],
         "hasCredential": [{"@type": "EducationalOccupationalCredential", "name": x} for x in P["credentials"]["certifications"]],
         "worksFor": {"@type": "Organization", "name": "Visa"}},
        {"@type": "Organization", "@id": f"{SITE}/#allyhive", "name": "AllyHive", "description": "AI automation solutions: AI chatbots, AI voice agents, custom CRM and ERP, and automation for manual work.",
         "url": "https://www.allyhive.in/", "sameAs": ["https://www.allyhive.in/"], "founder": {"@id": f"{SITE}/#me"}, "areaServed": "IN",
         "address": {"@type": "PostalAddress", "addressLocality": "Coimbatore", "addressRegion": "Tamil Nadu", "addressCountry": "IN"}},
        {"@type": "WebSite", "@id": f"{SITE}/#site", "url": SITE + "/", "name": "Sathish Sakthivel", "inLanguage": "en"},
        {"@type": "ProfilePage", "url": SITE + "/", "mainEntity": {"@id": f"{SITE}/#me"}, "dateModified": date.today().isoformat()},
        {"@type": "ItemList", "name": "Projects", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": {"@type": "CreativeWork", "name": p["name"], "description": p["summary"], **({"url": p["live"]} if p["live"] else {})}}
            for i, p in enumerate(P["projects"])]},
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")


KEYWORDS = ("Sathish Sakthivel, marketing automation lead, Oracle Eloqua consultant, Eloqua architect, Marketo specialist, "
            "marketing operations manager, MarOps, Salesforce Eloqua integration, ON24 webinar automation, Cvent, lead scoring, "
            "lead nurturing, account-based marketing, demand generation, AI agents for marketing, RAG assistant, CrewAI, AutoGen, n8n, "
            "Power Automate, marketing automation India, Bengaluru, Coimbatore")


def build() -> None:
    tpl = (SRC / "page.html").read_text(encoding="utf-8")
    css = (SRC / "style.css").read_text(encoding="utf-8").replace("__FONT_ONEST__", font("onest-latin-wght-normal.woff2"))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)          # minify: comments
    css = re.sub(r"\s*([{};:,>])\s*", r"\1", re.sub(r"\s+", " ", css)).replace(";}", "}")  # and whitespace
    data_js = "window.PROFILE=" + json.dumps(P, ensure_ascii=False, separators=(",", ":")) + ";"  # compact copy of src/data.js
    js = "\n".join([data_js] + [(SRC / f).read_text(encoding="utf-8") for f in ("tamil.js", "agents.js", "app.js")]).replace("</script", "<\\/script")
    tabs, panes = experience()
    parts = {
        "CSS": css, "JS": js, "CAMPAIGN": campaign(), "JSONLD": jsonld(), "KEYWORDS": e(KEYWORDS), "SITE": SITE, "H1": hero_h1(), "FACTS": facts(),
        "TAGLINE": e(person["tagline"]), "STATUS": e(P["status"]), "XTABS": tabs, "XPANES": panes,
        "FEATURED": featured(), "CHIPS": explorer(), "CPANE": concept_pane(), "COUNT": str(len(P["projects"])),
        "SKILLS": skills(), "CREDS": creds(),
        "EMAIL": e(person["email"]), "PHONE": e(person["phone"]), "PHONE_E164": e(person["phone_e164"]), "WA": person["phone_e164"].lstrip("+"),
        "LINKEDIN": e(person["linkedin"]), "GITHUB": e(person["github"]), "YEAR": str(date.today().year),
    }
    out = re.sub(r"\{\{(\w+)\}\}", lambda m: parts[m.group(1)], tpl)
    left = re.findall(r"\{\{\w+\}\}", out)
    assert not left, left
    (DIST / "index.html").write_text(out, encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>{SITE}/</loc><lastmod>{date.today().isoformat()}</lastmod></url>\n</urlset>\n')
    import shutil  # AllyHive visiting card: images shown on the page + the PDF to download
    for f in (SRC / "assets").glob("*"):
        shutil.copy2(f, DIST / f.name)
    print(f"dist/index.html  {len(out) / 1024:.0f} KB  (self-contained)")


if __name__ == "__main__":
    build()

# kanakku-live-counted
