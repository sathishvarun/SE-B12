# Kalam

**Know your competitors before you launch.**

Kalam is a competitor research app for Tamil Nadu founders, built on a team of AI agents. A founder types a business idea, a city and a target customer. A **Manager agent** gives each task to one of four agents (Market Researcher, Review Analyst, Strategy Analyst, Report Writer), checks the work and passes it on. The founder watches them work live, then gets a 6-section report with a 30-day launch plan, where every price has a source.

**Live:** https://kalam.sathishsakthivel.tech

![Agents at work](docs/agents-at-work.png)

## How it works, in pictures

### 1. The big picture
```mermaid
flowchart LR
    F["👤 Founder<br/>phone or laptop"] -->|HTTPS| T["🔒 Traefik<br/>free SSL certificate"]
    AD["🛡️ Admin"] -->|HTTPS| T
    T --> A["⚙️ Kalam app<br/>FastAPI"]
    A --> DB[("🗄️ Database<br/>users, reports,<br/>agent activity")]
    A --> C["🧠 AI crew<br/>CrewAI"]
    C --> CL["☁️ Claude<br/>thinks and writes"]
    C --> FW["🛡️ Safety firewall<br/>blocks private addresses<br/>and hidden instructions"]
    FW --> SP["🔎 SerpApi<br/>Google search<br/>Google Maps reviews"]
    A --> PDF["📄 PDF / Markdown report"]
```

### 2. The agent team: a Manager and four specialists
The **Manager** gives each task to the right agent, checks the result and sends weak work back.
```mermaid
flowchart TD
    IN["📝 Founder's idea<br/>business, city, target customer"] --> MG{{"🧑‍💼 Manager<br/>gives each task to the right agent"}}
    MG --> MR["🔎 Market Researcher<br/>3 to 5 real competitors,<br/>prices and offers"]
    MG --> RA["⭐ Review Analyst<br/>what customers like<br/>and complain about"]
    MG --> SA["♟️ Strategy Analyst<br/>market gap, price,<br/>positioning"]
    MG --> RW["✍️ Report Writer<br/>6-section report<br/>with sources"]
    MR & RA & SA & RW --> CK{"Manager checks:<br/>is every price sourced?"}
    CK -->|"no: send it back"| MG
    CK -->|"yes"| OUT["✅ Competitor report"]
```

### 3. What the founder does
```mermaid
flowchart LR
    S1["1️⃣ Sign up"] --> S2["2️⃣ Fill the form<br/>idea, city, customer"]
    S2 --> S3["3️⃣ Watch the agents<br/>work live"]
    S3 --> S4["4️⃣ Read the report"]
    S4 --> S5["📥 Download<br/>PDF or Markdown"]
    S4 --> S6["🔗 Share a<br/>read-only link"]
    S4 --> S7["🏙️ Compare with<br/>another city"]
    S4 --> S8["🔄 Re-run with<br/>fresh results"]
```

### 4. The 6 sections of every report
```mermaid
flowchart LR
    R1["1 Key competitors"] --> R2["2 Customer complaints"] --> R3["3 Market gap"] --> R4["4 Recommended positioning"] --> R5["5 30-day launch plan"] --> R6["6 Sources"]
```

## The agents

| Agent | Job | Tools |
|---|---|---|
| Manager | Gives each task to the right agent, checks the result, passes it on | Delegation |
| Market Researcher | Finds 3 to 5 real competitors with prices, offers and sales channels | Web search (SerpApi), page reader |
| Review Analyst | Finds what customers like and complain about | Google Maps reviews (SerpApi), web search |
| Strategy Analyst | Comparison, market gap, price and positioning | Reasoning only |
| Report Writer | Writes the 6-section report with sources, saved as a file | Reasoning only |

CrewAI concepts used: `Agent` (role, goal, backstory, tools, llm), `Task` (description, `expected_output`, `context`, `output_pydantic`, guardrails), `Crew` with `Process.hierarchical` and a custom Manager agent, step callbacks for the live tracker, and custom tools.

## What a user does

1. Signs up (email or Google) and lands on **New research**.
2. Fills the form: business idea, city, target customer, known competitors (optional).
3. Watches the agents work live: each agent card lights up and shows what it found.
4. Reads the report: Key Competitors, Customer Complaints, Market Gap, Recommended Positioning, 30-Day Launch Plan, Sources.
5. Downloads it as PDF or Markdown, and finds every past report in **My reports**.
6. Shares a read-only link to the report with a partner or investor (no login needed, can be turned off).
7. Compares two cities: one click runs the same idea in a second Tamil Nadu city and shows both side by side.
8. Re-runs an old report with fresh search results.

![Report](docs/report.png)
![Compare two cities](docs/compare-cities.png)

## What the admin does

- **Dashboard**: today's users, reports, failures and API cost, plus contact-form messages.
- **Users**: see everyone, block or unblock, reset a password, set reports per day.
- **All reports**: open any report, stop one that's stuck, and see what research costs: Claude and SerpApi spend per report, today, last 7 days and this month.
- **Settings**: check the API keys, set limits, pick the Manager model and a cheaper model for the 4 agents, pause new research, back up the database.

![Admin costs](docs/admin-costs.png)

**Security:** bcrypt passwords with a leaked-password blocklist, sign-in rate limits and lockout, CSRF tokens, strict Content-Security-Policy, each user sees only their own reports, a firewall that stops agents opening private addresses, a filter for instructions hidden in web pages, escaped rendering, a bot trap on sign-up, search budget per report, daily limits and daily backups.

## Tech stack

Python 3.10–3.13 · CrewAI · Claude (Anthropic) · SerpApi · FastAPI · SQLAlchemy + SQLite (PostgreSQL-ready) · Jinja templates, hand-written CSS and vanilla JS · ReportLab · pytest

## Run it locally

You need Python 3.10 to 3.13, a Claude API key and a SerpApi key.

```bash
cd Kalam
cp .env.example .env          # skip if you already have a .env
# open .env and paste ANTHROPIC_API_KEY and SERPAPI_API_KEY, set ADMIN_EMAIL and ADMIN_PASSWORD
./start.sh                    # first run installs everything, then opens on http://localhost:8000
```

Doing it by hand instead:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

The admin account is created on first start from `ADMIN_EMAIL` / `ADMIN_PASSWORD` in `.env`.

Want to see the agents work before adding keys? Set `KALAM_SIMULATE=true` in `.env`. Runs then play out with clearly labelled illustrative data.

## Tests

```bash
./start.sh test      # or: source .venv/bin/activate && pytest -q
```

64 tests cover the hierarchical crew (driven by a scripted model, no API calls), guardrails, the firewall, CSRF, lockouts, data isolation, XSS, limits and admin actions.

## Sample input and output

**Input**
```
Business idea   : Healthy millet meal boxes delivered for lunch
City            : Coimbatore
Target customer : Office workers aged 25 to 40
```

**Output (excerpt)**
```
# Competitor Report: Healthy Millet Meal Boxes, Coimbatore
1. Key Competitors     GreenBowl Kitchen Rs 180 · MilletMan Meals Rs 150 · FitPlate Express Rs 240
2. Complaints          "Same menu every day" (27 reviews) · "No monthly subscription" (14)
3. Market Gap          Rotating weekly millet menu with a monthly office plan under Rs 200 a meal
4. Positioning         "Fresh millet lunch, new menu every day, Rs 3,999 per month"
5. 30-Day Launch Plan  Week 1 tie up with 3 IT parks ... Week 4 collect 50 reviews
6. Sources             every price links to its page
```

## Project layout

```
app/
  main.py            app, security headers, error pages
  config.py, db.py   settings and database models
  security.py        passwords, rate limits, scraper firewall, injection guard
  deps.py            sessions, CSRF, rendering
  crew/              agents, tasks, guardrails, tools, runner, schemas
  routes/            public, auth, workspace, admin
  services/          PDFs, report views, events, backups
  templates/, static/
tests/               pytest suite
deploy/              Docker and server notes
```

## Database

| Table | Purpose |
|---|---|
| users | Accounts, role, status, hashed password and recovery code |
| sessions | Signed-in devices (token hashes only) |
| runs | Each research request, its status, report JSON, tokens, searches, cost |
| run_events | What each agent did, shown live |
| contact_messages | Contact form messages for the admin |
| search_cache | 24-hour cache so the same search isn't paid for twice |
| run_meta | Share link, the report a run is compared with, fresh re-run flag |
| login_attempts, audit_log, settings | Security and admin controls |

## Deployment

One command on the VPS (Docker + the Traefik already running there, which issues the free HTTPS certificate):

```bash
curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Kalam/deploy/vps/install.sh | bash
```

The first run creates `/opt/kalam/.env` with fresh secrets and asks for the two API keys. Run the same command again to update. More in [deploy/DEPLOY.md](deploy/DEPLOY.md).

## Licence

All rights reserved. Demo project by Sathish Sakthivel.
