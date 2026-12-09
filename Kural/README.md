# Kural (குரல்) — AI grievance desk for cities and panchayats

**Live demo:** https://kural.sathishsakthivel.tech · press *Live demo* for the sample ward team (no password needed).

Kural is a SaaS grievance desk for municipal corporations, town and village panchayats, gated townships and
industrial estates: 5 zones and 100 wards, a citizen app, ward-team and admin consoles. A LangChain multi-agent
system reads every complaint (typed or spoken in English, Tamil, Tanglish or Hindi), finds the ward and department,
links repeat reports of the same problem, sets the deadline, drafts a reply in the citizen's language and escalates
anything that runs late.

## How it works, in pictures

### 1. The big picture
```mermaid
flowchart LR
    C["👤 Citizen<br/>type, speak or call<br/>EN · தமிழ் · Hindi"] -->|HTTPS| T["🔒 Traefik<br/>free SSL certificate"]
    IVR["📞 Phone line<br/>IVR recording"] --> T
    W["👷 Ward and zone officers"] -->|HTTPS| T
    AD["🏛️ Commissioner / admin"] -->|HTTPS| T
    T --> A["⚙️ Kural app<br/>FastAPI"]
    A --> DB[("🗄️ Database<br/>grievances, photos,<br/>agent runs")]
    A --> M["🧠 Kural Main Agent<br/>LangChain"]
    M --> O["☁️ OpenAI"]
    A --> PUB["📊 Public ward scorecard<br/>counts only, no personal data"]
```

### 2. The agent team
Every hand-over goes **Main Agent → sub-agent → Main Agent**.
```mermaid
flowchart TD
    MA{{"🧠 Kural Main Agent<br/>orchestrator"}}
    MA --> IA["📥 Intake Agent"]
    MA --> WA["📍 Ward Routing Agent"]
    MA --> TA["🏷️ Triage Agent"]
    MA --> RA["✉️ Reply Agent"]
    MA --> EA["⏰ Escalation Agent"]
    MA --> NA["📈 Insight Agent"]
    IA --- IA1["Format Checker · Privacy Guard · Language Detector"]
    WA --- WA1["Ward Matcher · Officer Assigner · SLA Setter"]
    TA --- TA1["Department · Urgency · Location · Duplicate Finder"]
    RA --- RA1["English Writer · Tamil Writer · Tone Checker"]
    EA --- EA1["SLA Watcher · Escalator L1→L2→L3 · Critical Alert"]
    NA --- NA1["Hotspot Finder · Brief Writer · Stats Publisher"]
```

### 3. The life of one complaint
```mermaid
flowchart LR
    L["📝 Citizen reports<br/>e.g. street light not working,<br/>Ward 42"] --> AG["🧠 Agents read it<br/>ward, department,<br/>urgency, deadline"]
    AG --> D{"Same problem<br/>already reported?"}
    D -->|yes| LK["🔗 Linked to the first report<br/>+1 reported again"]
    D -->|no| AS["👷 Ward officer<br/>assigns field staff"]
    LK --> AS
    AS --> FX["🔧 Fixed<br/>after photo added"]
    FX --> CL["✅ Closed<br/>reply in the citizen's language"]
    CL --> RT["⭐ Citizen rates the service"]
```

### 4. What happens when a deadline is missed
```mermaid
flowchart LR
    N["⏳ Deadline passed"] --> L1["Level 1<br/>Ward officer"]
    L1 -->|"still late"| L2["Level 2<br/>Zone officer"]
    L2 -->|"still late"| L3["Level 3<br/>Commissioner"]
    CR["🚨 Safety issue<br/>e.g. live wire, open drain"] -->|"critical alert at once"| L3
```

### 5. Who uses it
```mermaid
flowchart TD
    K(("Kural"))
    K --> P1["👤 Citizen, no login<br/>report, track, rate"]
    K --> P2["👷 Ward officer<br/>act, assign, resolve"]
    K --> P3["🧭 Zone officer<br/>handles late complaints"]
    K --> P4["🏛️ Commissioner<br/>whole city, 5 zones, 100 wards"]
```

## What's new (Dec 2026)
- **Duplicate Finder agent** — when the same problem is reported again in the same ward (same category, last 14 days),
  the new report is linked to the first one. The crew sees "+N reported again", and closing the first report closes all
  linked ones with the same note. Issues → *Reported again*.
- **Before / after photos** — citizens add a photo when reporting (or later from Track); the crew adds an "after"
  photo when fixing it. Photos are resized and re-saved, which strips GPS and phone details. Only the citizen (tracking
  number + last 4 digits of mobile) and that ward's team can open them.
- **Public ward scorecard** — Live status ranks every ward out of 100: closed share 50%, on time 30%, citizen
  rating 20%. Counts only, no personal details.
- **Share on WhatsApp** — one tap sends the tracking number and link to family or the residents' association.
- **Works on phone, tablet and laptop**, with a plain, box-free design and high-contrast / large-text modes.

## Who uses it
| Role | What they do |
|---|---|
| Citizen (no login) | Lodge a grievance (zone → ward), track it with number + last 4 mobile digits, rate the service |
| Ward officer (level 1) | Pick a ward, act on grievances, assign field staff, resolve, reports, see agent activity for their wards |
| Zone officer (level 2) | First appellate: receives grievances that missed their deadline |
| Commissioner / admin (level 3) | Whole-city view: all zones and wards, officers and ward assignment, masters, agents, audit, security |

## Public portal menus
Home · About (About, Citizen's Charter, How Kural AI works) · Grievance (Lodge, Track, Feedback) ·
Zones & Wards (Know your ward, Zone offices) · Departments · Transparency (Public dashboard, Department performance) ·
Help (FAQ, Contact, Grievance officer) · Login (Officer, Admin).
Accessibility bar: skip link, A- A A+, high contrast, English / தமிழ், helpline. "What's new" ticker.

## Officer console menus
Dashboard (Ward dashboard, Ward heat map) · Grievances (All, New, Critical, In progress, Escalated, Past deadline,
Resolved, Needs review, From citizen portal) · Intake (Lodge on behalf, Bulk upload, Intake log) · Field work
(Field staff) · Reports (Weekly brief, SLA compliance, Department report, Citizen feedback, Export) ·
AI agents (Agent hierarchy, Agent run log) · Account. A Zone → Ward picker sits on every page.

## Admin console menus
City overview (City dashboard, Zone-wise, Ward-wise (100), Heat map) · Grievances · Intake · Reports ·
AI agents (+ run escalation sweep) · Administration (Officers & wards, Field staff, Zones & wards master,
Departments & SLA) · System (Audit log, Security, Profile, Help).

## Multi-agent design (LangChain + OpenAI)
```
Kural Main Agent (orchestrator) — every hand-over goes Main → sub-agent → Main
├─ Intake Agent        → Format Checker · Privacy Guard · Language Detector
├─ Ward Routing Agent  → Ward Matcher · Officer Assigner · SLA Setter
├─ Triage Agent (AI)   → Department Classifier · Urgency Assessor (safety override) · Location Extractor · Duplicate Finder
├─ Reply Agent         → English Writer · Tamil Writer · Tone Checker
├─ Escalation Agent    → SLA Watcher · Escalator (L1→L2→L3) · Critical Alert
└─ Insight Agent       → Hotspot Finder (pandas) · Brief Writer (AI) · Stats Publisher
```
The Triage Agent makes one structured call per petition: `ChatPromptTemplate | ChatOpenAI.with_structured_output(PetitionTag)`,
batched with `max_concurrency`, invalid answers retried once, then "needs review". Child agents check and correct
each field. Every run is stored (`agent_runs`, `agent_stats`) and shown in Agent hierarchy / Agent run log.
Without an OpenAI key, a built-in demo engine with the same interface runs instead (no cost).

## Voice, quick help and video
- **Voice complaints**: citizen app → Report → *Say it* (Tamil / English / Hindi). Recording + transcript + mobile + ward + town + GPS
  go through the same agents; ward teams and the admin see them under Issues → Voice complaints and can play the audio.
- **Phone line**: an IVR provider posts the caller's recording, number, city and keyed-in ward to `/api/voice/call`
  (header `X-Kural-Token`).
- **Quick help (RAG)**: `app/kb.py` builds a knowledge base from everything on the site (product, how-to, deadlines,
  escalation, agents, categories, all 100 wards, privacy, terms, live numbers). BM25 + OpenAI embeddings retrieve passages; OpenAI
  answers only from them, in the user's language, and says the information isn't available when it isn't.
- **Tour video**: `tools/video/tour.py` films the app (captions in EN/TA/HI); `tools/video/make_voiceover.py` adds a natural
  voice-over with OpenAI TTS. Replace any line with your own recording in `web/assets/tour/<lang>/voice_override/NN.mp3`.

## Run on your computer
```bash
./start.sh
```
Open http://localhost:8040. Full first-time steps: `GETTING_STARTED.md`.

## Host it (VPS with Docker + Traefik, free HTTPS)
1. DNS: add an **A** record for your sub-domain pointing to the server's IP.
2. On the server:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Kural/deploy/vps/install.sh | bash
   ```
   It builds the Docker image, creates random secrets, asks for the OpenAI key (hidden), starts Kural behind Traefik
   with a Let's Encrypt certificate, redirects http → https, and adds a daily database backup (kept 30 days).
   The admin login is written to a root-only file on the server, never to GitHub. Run the same command to update.

Security on the live site: HTTPS only (HSTS), session cookie `HttpOnly; Secure; SameSite=Strict`, strict CSP,
`X-Frame-Options: DENY`, rate limits on every public form, lockout after 5 wrong passwords, container runs as a
non-root user with all Linux capabilities dropped, and the app refuses to start in production with weak secrets.

## Tests
```bash
python -m pytest -q          # 37 tests
python tools/qa/sweep.py http://localhost:8040 <admin email> <admin password>   # 171 page views, phone + desktop
```

Tech: FastAPI · LangChain · OpenAI (langchain-openai) · pandas · SQLite · vanilla JS (strict CSP).
Zone/ward grouping other than West zone is sample data; the admin edits it in Zones & wards master.
