# Kural (குரல்) — AI public grievance portal for urban local bodies

A government-style grievance portal for a city corporation: 5 zones and 100 wards, a citizen portal,
ward and zone officer consoles, and a commissioner (admin) console. A LangChain multi-agent system reads every
petition (English, Tamil or Tanglish), routes it to the right ward and department, sets the deadline, drafts a
reply in the citizen's language and escalates late grievances automatically.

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
├─ Triage Agent (AI)   → Department Classifier · Urgency Assessor (safety override) · Location Extractor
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

## Run
```bash
./start.sh
```
Open http://localhost:8040. Full first-time steps: `GETTING_STARTED.md`.

## Tests
```bash
python -m pytest -q
python tools/qa/sweep.py http://localhost:8040 <admin email> <admin password> --shots docs/screens
```

Tech: FastAPI · LangChain · OpenAI (langchain-openai) · pandas · SQLite · vanilla JS (strict CSP).
Zone/ward grouping other than West zone is sample data; the admin edits it in Zones & wards master.
