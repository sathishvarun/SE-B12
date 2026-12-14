# SK Mini Mart CRM + ERP

A CRM and ERP for businesses that sell to other businesses, built by SK Mini Mart (Ganapathy, Coimbatore). Contacts, leads, deals, quotes, invoices, collections, stock, payroll, leave, attendance and helpdesk live in one place. A team of AI agents does the routine follow-up: it scores new leads, replies to customers in English or Tamil, books meetings, chases payments and raises purchase requests. It stops to ask a person whenever a decision matters.

Many companies can use one installation. Each company's data is kept completely separate. Inside a company, every person sees only what their role and department allow.

**Live:** https://skcrm.sathishsakthivel.tech (HTTPS, Let's Encrypt).
**Try it yourself:** https://skcrm.sathishsakthivel.tech/demo — one-click logins for the CEO, CFO, COO, HR, IT admin, sales and more, in a separate demo company. Then tell us what you think on the [feedback form](https://skcrm.sathishsakthivel.tech/feedback).

---

## Contents

1. [Try the demo](#try-the-demo)
1. [How it fits together](#how-it-fits-together)
2. [Who sees what — every login](#who-sees-what--every-login)
3. [Voice assistant — speak instead of typing](#voice-assistant--speak-instead-of-typing)
4. [The agents](#the-agents)
5. [Customer journey: contact → lead → deal → cash](#customer-journey-contact--lead--deal--cash)
6. [Everyday ERP flows](#everyday-erp-flows)
7. [What's inside (feature list)](#whats-inside)
8. [Security](#security)
9. [Run it on your Mac (VS Code)](#run-it-on-your-mac-vs-code)
10. [Tests](#tests)
11. [Live server](#live-server)
12. [Folder structure](#folder-structure)

---

## Try the demo

```mermaid
flowchart LR
    F[Friend / tester] --> D["/demo page<br/>pick a login"]
    D -->|one click| C["Demo company<br/>SK Mini Mart — Demo"]
    C --> R{Role}
    R --> CEO[CEO: business overview]
    R --> CFO[CFO: finance + payroll + inventory]
    R --> HR[HR: logins, roles, leave]
    R --> IT[IT admin: system only]
    R --> S[Sales: leads, quotes, voice]
    C --> FB["Feedback form<br/>stars + comments"]
    FB --> O["Owner's feedback inbox<br/>averages, CSV, demo reset"]
```

- **/demo** lists every demo login with what it **can open**, what it **can't open**, and three things to try. The menus shown there are read from the running app, so they are always accurate.
- Each card has a **Sign in as…** button. Testers who prefer typing use the email on the card and the shared demo password shown on the page.
- The demo company is **completely separate** from the real company: its own people (`@skdemo.example`), customers, invoices and payroll. Its CEO is not the platform owner.
- **Shared logins are locked**: their passwords, sign-in settings and on/off status can't be changed, and wrong passwords never lock them, so every tester gets the same experience.
- **Feedback** (`/feedback`, also in every page's banner and the profile menu): overall, ease and look ratings, voice assistant, would-you-use, liked / problems / wanted, device. The owner reads it at **Tester feedback** (`/platform/feedback`): averages, newest first, mark read or done, download CSV, and **Reset demo company** to fresh sample data. Feedback is never deleted by a reset.
- **Excel report:** *Download Excel report* on the Tester feedback page gives a workbook with a **Summary** sheet (responses, averages, would-use, voice, by login, by device, last 14 days — all live Excel formulas), **All feedback** and **Suggestions**. Every night at **9 PM India time** the CRM saves that day's report (kept 60 days, listed under *Daily Excel reports*) and emails it to the owner once mail is set up.
- Turn the demo company off with `DEMO_COMPANY=false` in `.env`.

---

## How it fits together

```mermaid
flowchart LR
    subgraph People["People (browser or phone)"]
      CEO[CEO / Owner]
      CXO[CFO · COO · CWO]
      HEAD[Department heads]
      STAFF[Team leads · seniors · juniors · assistants]
      IT[IT system admin]
    end

    subgraph App["SK Mini Mart CRM (FastAPI)"]
      WEB[Pages by role<br/>top menu only]
      VOICE[Voice assistant<br/>Tamil + English]
      HELP[Quick help + Helpdesk]
      AGENTS[Main agent + 13 sub-agents]
      SEC[Sign-in · roles · CSRF · audit log]
    end

    subgraph Data["PostgreSQL 16"]
      RLS[(Row-level security<br/>one company per row)]
      VAULT[(Encrypted bank / PAN)]
    end

    subgraph Out["Outside"]
      MAIL[Email - SMTP]
      WA[WhatsApp Cloud API]
      LLM[Ollama / Qwen<br/>optional]
    end

    People -->|HTTPS| SEC --> WEB
    WEB --- VOICE
    WEB --- HELP
    WEB --> RLS
    AGENTS --> RLS
    AGENTS --> MAIL
    AGENTS --> WA
    AGENTS -.-> LLM
    WEB --> VAULT
```

```mermaid
flowchart TB
    subgraph Platform["One installation"]
      T1[SK Mini Mart<br/>@skminimart.com]
      T2[Kovai Distributors<br/>@kovaidist.example]
      T3[Next company…]
    end
    T1 -. never sees .- T2
    T2 -. never sees .- T3
    PA[Platform page<br/>counts only, no customer data] --> T1 & T2 & T3
```

Every business row carries `tenant_id`. PostgreSQL row-level security blocks any query that crosses companies, even if the app had a bug. Sign-in works only with the company's own email domain; Gmail and other outside addresses are refused.

---

## Who sees what — every login

### The company hierarchy

```mermaid
flowchart TB
    CEO["CEO · Super admin<br/>(Owner)"]
    CFO["CFO"]
    COO["COO"]
    CWO["CWO"]
    CEO --> CFO & COO & CWO

    CFO --> FIN["Head of Accounts"] & PAY["Payroll Manager"]
    COO --> SAL["Head of Sales"] & MKT["Head of Marketing"] & SUP["Head of Support"] & CM["Head of Contact Mgmt"] & PROC["Head of Procurement"] & ITA["IT System Admin"]
    CWO --> HR["HR Manager"] & LEG["Legal Counsel"]

    SAL --> TL["Sales Team Lead"] --> SR["Senior Sales Exec"] --> JR["Sales Executive"]
    HR --> HRX["HR Executive"] --> HRA["HR Assistant"]
    FIN --> ACC["Senior Accountant"] --> ACX["Accounts Executive"]
```

The **Org chart** page shows this as a Teams-style tree: each person, their manager, their manager's manager, up to the CEO.

### What each login sees

Everyone except the CEO also gets **My work**: My tasks, Attendance, My profile, My leave, My payslips, Expense claims, Notice board, Helpdesk, Approvals (if they approve anything), Org chart. Everyone also gets the **Speak** button and **Quick help**.

```mermaid
flowchart LR
    subgraph CEO["CEO / Owner"]
      c1[Business overview:<br/>revenue, costs, profit/loss,<br/>money to collect]
      c2[Hot / warm / cold leads,<br/>MQL → SQL → deals → won]
      c3[Department heads,<br/>strengths and risks]
      c4[Department dashboards<br/>read only]
    end
    subgraph CFO["CFO"]
      f1[Finance: invoices,<br/>collections, expenses,<br/>GST, Tally export]
      f2[Payroll runs,<br/>employee records]
      f3[Approves purchases<br/>above ₹50,000]
    end
    subgraph COO["COO"]
      o1[Customers, Sales,<br/>Marketing, Service]
      o2[Inventory, IT assets]
      o3[Agents, Sales reports]
    end
    subgraph CWO["CWO"]
      w1[People: employees,<br/>logins & roles, departments,<br/>leave, attendance, holidays]
    end
```

```mermaid
flowchart LR
    subgraph HR["People & HR"]
      h1[Create logins<br/>set head / team lead /<br/>senior / junior / assistant]
      h2[Departments & heads,<br/>joining requests]
      h3[Approve everyone's leave,<br/>attendance register, holidays]
    end
    subgraph ITA["IT system admin"]
      i1[Company rules,<br/>Mail & WhatsApp]
      i2[Agent control room,<br/>audit log, data & storage]
      i3[Company assets]
      i4[No customer, salary<br/>or money data]
    end
    subgraph HEAD["Department head"]
      d1[Everything in their<br/>own department]
      d2[My department dashboard]
      d3[Approvals for their team]
    end
    subgraph JUNIOR["Junior / assistant"]
      j1[Only their own records]
      j2[Phone and email<br/>partly hidden]
    end
```

The exact top menus each demo login sees (taken from the running app):

| Login | Role | Top menus |
|---|---|---|
| **CEO / Owner** | CEO · Super admin | **Home = business Overview** plus **every department's pages to view**: Customers, Sales, Marketing, Service, Finance, Payroll, Inventory, People, Legal, IT assets, Reports. Logins & roles stay with HR, system settings with IT, approvals with the heads. |
| **CFO** | CXO | All money: **Finance** (overview, invoices, collections, expenses, staff claims to pay, Tally/CA export, GST & tax, products & prices) · **Payroll** (runs, employee records) · **Inventory** (stock, purchases, suppliers) · Departments |
| **COO** | CXO | My work · **Customers** · **Sales** · **Marketing** · **Service** · **Inventory** · **IT** assets · Agents · Departments · Reports |
| **CWO** | CXO | The workforce: **People** (employees, logins & roles, departments & heads, joining requests, all leave, attendance register, holidays) · **Payroll** · **Legal** · Departments |
| **Head of Sales** | Department head | My work · Customers (contacts, accounts, inbox, import) · **Sales** (leads, opportunities, quotations, targets, calls & meetings, voice desk, price list) · Agents · My department · Reports |
| **Sales team lead** | Team lead | Same as the Sales head, but only their own team's records, and no department dashboard |
| **Senior / Junior sales** | Senior · Junior | Customers and Sales for their own records (seniors also see people who report to them) |
| **Head of Marketing** | Department head | Customers (contacts, inbox, import) · **Marketing** (segments, templates, journeys) · Agents · My department · Reports |
| **Head of Support** | Department head | Customers (contacts, inbox, import) · **Service** (cases) · My department |
| **Head of Contact management** | Department head | **Customers** (contacts, accounts, data quality, import, privacy requests) · My department |
| **Head of Accounts** | Department head | Everything under Accounts: **Finance** (all pages) · **Payroll** · **Inventory** · My department. Accounts juniors see Finance only. |
| **Payroll manager** | Department head | **Payroll** (runs, employee records) · My department |
| **HR manager** | Department head | **People** (all HR pages) · My department |
| **HR assistant** | Assistant | People pages for day-to-day work; cannot create heads, CXOs or admins |
| **Legal counsel** | Department head | **Legal** (contracts register) · My department |
| **Head of Procurement** | Department head | **Inventory** (stock, purchase requests, suppliers, price list) · My department |
| **IT system admin** | System admin | **IT** (company assets) · **Agents** control room · **System** (company rules, mail & WhatsApp, audit log, data & storage) |
| **IT support** | Junior | **IT** (company assets) |
| **Viewer** | Viewer | Read only |

Rules that always hold:

- Nobody can change their own role. Only the HR head can create department heads, CXOs or system admins.
- A finance person never sees Sales or Marketing menus. A marketing person never sees Finance.
- Leave is decided by People & HR; the team lead only gets a copy.
- Credit limits, salaries and bank details are visible only to the people whose job needs them.

---

## Voice assistant — speak instead of typing

For staff who find typing in English or Tamil slow. A **Speak** button sits on every page.

```mermaid
sequenceDiagram
    autonumber
    actor E as Employee
    participant B as Browser (speech-to-text)
    participant S as CRM server
    participant D as Database
    E->>B: Taps mic, speaks in தமிழ் or English
    B->>B: Speech → text (shown, can be corrected)
    B->>S: POST /api/voice/understand {text}
    S-->>B: Plan: "Task for Kavin, due 14 Dec" + filled form
    Note over S,D: Nothing is saved yet
    B->>E: Reads the plan aloud
    E->>B: Checks the form, presses "Yes, save it"
    B->>S: POST /api/voice/do {intent, fields}
    S->>S: Checks every field again with the same role rules as the normal pages
    S->>D: Saves task / leave / claim / lead / note / ticket + audit log
    S-->>B: "Task saved" (spoken back) + link
```

| Say (Tamil or English) | What happens |
|---|---|
| "வந்துட்டேன்" · "Check me in" | Attendance check-in (Office / Field visit / Work from home). "கிளம்புறேன்" checks out. |
| "நாளைக்கு ரமேஷுக்கு கால் பண்ணணும்" | Task for yourself, due tomorrow |
| "Kavin, deliver rice to Anand Stores tomorrow, urgent" | Task for a team member (heads and team leads only, down the line), high priority, email to Kavin |
| "நாளை லீவு வேணும், காய்ச்சல்" | Sick leave request, sent to People & HR |
| "Petrol 250 rupees customer visit" | Expense claim to your approver |
| "New customer Murugan phone 98765 43210 from Tiruppur" | New contact + lead; the Lead agent scores it |
| "Spoke to Lakshmi, she wants 20 bags next week" | Note on a customer you are allowed to see |
| "சம்பளம் வரல" | Helpdesk request routed to Payroll |

Speech-to-text runs in the browser (Chrome or Edge work best; Chrome may send the audio to Google to convert it). The CRM never stores audio. Every voice action is in the audit log.

---

## The agents

```mermaid
flowchart TB
    MAIN{{Main agent}}
    MAIN --> LEAD[Lead agent<br/>scores 0–100, MQL / SQL]
    MAIN --> REACH[Reach-out agent<br/>email / WhatsApp replies]
    MAIN --> MEET[Meeting agent<br/>books slots, sends invites]
    MAIN --> VOICEA[Voice desk agent<br/>live call replies]
    MAIN --> DEAL[Deal agent<br/>discount guard]
    MAIN --> JOUR[Journey agent<br/>multi-step campaigns]
    ROUTER[Router agent] --> ANSWER[Answer agent]
    ROUTER --> SLA[SLA agent<br/>escalates late requests]
    STOCK[Stock agent<br/>purchase requests]
    COLL[Collections agent<br/>weekly payment reminders]
    TASKR[Task reminder agent]
    PERSON([A person decides]):::human
    DEAL -->|big discount| PERSON
    REACH -->|upset customer| PERSON
    STOCK -->|over limit| PERSON
    classDef human fill:#E9A23B,color:#0B3C49,stroke:#0B3C49
```

Agents never send money, approve their own work, or message a customer who has not given consent. The IT admin can pause all agents with one switch.

---

## Customer journey: contact → lead → deal → cash

```mermaid
flowchart LR
    A[Contact added<br/>form · CSV · WhatsApp · voice] --> B[Lead scored]
    B --> C{Score}
    C -->|cold| N[Nurturing journey]
    C -->|warm| MQL[MQL]
    C -->|hot| SQL[SQL]
    MQL --> SQL --> OPP[Opportunity]
    OPP --> Q[GST quotation<br/>emailed]
    Q -->|accepted| INV[Invoice<br/>CGST+SGST / IGST]
    INV --> PAY[Payments<br/>UPI · NEFT · cheque · cash]
    PAY -->|late| REM[Collections agent<br/>reminder 1→4, then call]
    PAY --> WON[(Revenue on<br/>CEO overview)]
```

---

## Everyday ERP flows

```mermaid
flowchart LR
    subgraph Leave
      L1[Employee asks<br/>page or voice] --> L2[People & HR<br/>approves] --> L3[Balance updated,<br/>payroll knows]
    end
    subgraph Claims
      E1[Expense claim] --> E2[Team lead approves] --> E3[Finance pays]
    end
    subgraph Purchase
      P1[Stock low] --> P2[Stock agent request] --> P3{Amount}
      P3 -->|≤ ₹50,000| P4[Procurement head]
      P3 -->|> ₹50,000| P5[CFO]
      P4 & P5 --> P6[PO emailed to supplier] --> P7[Received → stock + finance]
    end
    subgraph Payroll
      R1[Attendance + leave] --> R2[Payroll run<br/>PF · ESI · PT · TDS] --> R3[Payslips emailed]
    end
```

---

## What's inside

| Area | Like in Salesforce / Dynamics / Zoho | What it does |
|---|---|---|
| Home | Home / Dashboard | Notices, my tasks, check-in, my target, KPIs, "Needs you" approvals, big app tiles |
| CEO overview | Executive dashboard | Revenue, costs, profit/loss, collections, lead temperature, funnel, department heads, strengths and risks, getting-started checklist |
| Leads | Leads | Board and list, explainable score (0–100), New → Nurturing → MQL → SQL → Opportunity |
| Contacts & Accounts | Contacts / Accounts | Consent per channel, timeline, send email / WhatsApp, book meeting, log call, credit limit, payment days, GSTIN |
| Opportunities | Pipeline | Stage board, weighted forecast, discount guard |
| Quotations | CPQ | GST quote from any deal, email it, accept, bill in one click |
| Targets | Sales targets | Monthly target per person, progress on Home and on the CEO overview |
| Import contacts | Data import | CSV from Excel; duplicates skipped; each new person gets a scored lead |
| Inbox | Email + WhatsApp | All conversations; incoming messages go to the Main agent |
| Voice desk | Dialer | Browser speech in Tamil or English with live agent replies and a call summary |
| **Voice assistant** | Copilot voice | Speak to create tasks, leave, claims, leads, notes, helpdesk requests, check in/out |
| Segments, Templates, Journeys | Marketing Cloud | Audiences, templates, multi-step journeys |
| Cases & Helpdesk | Service Cloud / ServiceNow | Customer cases; staff ask any team; Router, Answer and SLA agents |
| Finance | Tally / Zoho Books | GST invoices, payments, ageing, expenses, GST summary, Tally/CA CSV export |
| Payroll | Zoho Payroll | PF, ESI, professional tax, TDS, payslips; bank and PAN encrypted |
| People | Zoho People / SuccessFactors | Employees, logins and roles, departments and heads, org chart tree, leave, attendance register, holidays |
| Tasks, Notice board, Expense claims | ERP everyday | Reminders, company notices, claims approved by team lead and paid by Finance |
| Inventory | Zoho Inventory | Stock, reorder levels, suppliers with ratings, purchase orders emailed, receiving |
| Assets | IT asset register | Laptops, phones, billing machines, two-wheelers, who has what |
| Legal | Contracts | Register with expiry warnings |
| Agent control room | Einstein / Copilot agents | Run log, approvals, pause switch |
| Setup | Settings | Company rules, mail & WhatsApp, audit log, data & storage |

**Quick help** (bottom right) answers from the help pages and from records the signed-in person may see, in English or Tamil. If there's no answer, it opens a helpdesk request for the right team.

---

## Design

"Visiting Cards" look: racing green, brass and oxblood on linen paper, Newsreader headings with Hanken Grotesk text. Customers show up as visiting cards you can call or WhatsApp in one tap. Phones get a bottom tab bar with a big Speak button, and every button is at least 44px tall for fingers. Small touches make it feel alive:
coloured welcome banner on every Home, numbers that count up, bars that grow, cards that ease in as you scroll, a thin loading bar between pages,
**drag & drop** on the lead board, **Ctrl+K quick jump** to any page you can open, clickable table rows, pop-up messages that fade away,
and round Speak / Help buttons that never cover your work. Everything respects "reduce motion" settings and works on phones.

---

## Security

| Risk | Protection |
|---|---|
| One company seeing another | `tenant_id` on every row + PostgreSQL row-level security; app connects as a non-superuser |
| Password guessing | bcrypt, 5 tries → 15-minute lock, per-IP rate limits, same reply for unknown emails |
| Outsiders signing in | Company email domain only; no Google / Gmail sign-in |
| Forged requests | CSRF token on every form and JSON call |
| Script injection | Strict Content-Security-Policy, no inline scripts or styles, auto-escaped pages |
| Seeing too much inside a company | Menus and every query scoped by role, department and reporting line; juniors see masked phone/email |
| Voice misuse | Voice cannot do more than the login can; fields checked again on save; rate-limited; audited |
| Sensitive HR data | Bank account and PAN encrypted (Fernet); salary only for payroll and the employee |
| Traffic | HTTPS with HSTS on the live site; secure cookies |

More: [docs/SECURITY.md](docs/SECURITY.md).

---

## Run it on your Mac (VS Code)

1. Open **VS Code** → **File › Open Folder…** → choose the `SK-MiniMart-CRM` folder.
2. Open the terminal: **Terminal › New Terminal**.
3. Start the app:
   ```bash
   ./start.sh
   ```
   The script creates the virtual environment (`.venv`), activates it with `source .venv/bin/activate`, installs the packages, creates your settings file (`.env`) and starts the server. It restarts by itself whenever code in `app/` changes.
4. **First start only:** the terminal prints the CEO login once and saves the demo team's logins in `data/demo-logins.txt`. That file stays on your computer and is never uploaded.
5. Open **http://localhost:8000** in Chrome and sign in. Allow the microphone when you first use **Speak**.
6. To stop: click in the terminal and press **Ctrl + C**. Next time run `./start.sh` again.

By hand instead of `start.sh`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000 --reload --reload-dir app
```

### Where the keys go

All settings live in `.env` in the project folder (copy `.env.example` if it's missing). Paste values after the `=` sign:

| Setting | What to put |
|---|---|
| `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` | Your mail server. Until set, mails are saved in **System › Mail & WhatsApp** so you can check them. |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` | From your Meta app. Webhook URL: `https://YOUR-DOMAIN/webhooks/whatsapp`. |
| `OLLAMA_MODEL` | Optional: `ollama pull qwen2.5:7b`. Without it, agents use fixed, safe replies. |
| `DATABASE_URL` | Empty = built-in SQLite file. PostgreSQL on the live server. |

Restart after changing `.env`.

---

## Tests

```bash
source .venv/bin/activate
python -m pytest -q
```

87 tests cover company isolation, role limits, CSRF, lockout, the agent flow, discount approvals, journeys, Quick help scoping, seats, access requests, erasure, company-email-only sign-in, leave, payroll maths and privacy, GST invoices, per-department menus, helpdesk routing, encrypted bank changes, purchase limits, quotations, payments and collections, targets, CSV import, tasks, attendance, claims, assets, suppliers, the org chart, clean start, the **voice assistant** (Tamil and English, role checks, forged-field attempts), the **demo company** (one-click logins, locked shared logins, feedback inbox, reset), and **drag & drop** on the lead board. `python tools/qa/sweep.py http://localhost:8000` opens every menu page as six roles on laptop and phone and reports errors, failed requests and sideways scrolling (last run: 230 page views, 0 issues). They pass on SQLite and on PostgreSQL 16 with row-level security.

---

## Live server

```mermaid
flowchart LR
    U[Browser] -->|HTTPS 443| T[Traefik<br/>Let's Encrypt certificate]
    T --> A[app container<br/>Python 3.12 · uvicorn]
    A --> P[(db container<br/>PostgreSQL 16 + RLS)]
    subgraph VPS["Hostinger VPS · Docker"]
      T
      A
      P
    end
```

Step-by-step: [docs/GO_LIVE.md](docs/GO_LIVE.md) and [docs/DEPLOY.md](docs/DEPLOY.md). Secrets live only in the server's environment, never in this repository.

---

## Folder structure

```
SK-MiniMart-CRM/
├─ app/
│  ├─ main.py            app start, security headers, error pages, background agent loop
│  ├─ config.py          settings from .env
│  ├─ db.py, models.py   database and tables (every business row has tenant_id)
│  ├─ security.py        sign-in, roles, menus per role, record scoping, masking, rate limits, audit
│  ├─ seed.py            sample company with a full hierarchy and data in every area
│  ├─ cleanup.py         clear or reload sample data, backups
│  ├─ agents/            Main agent + Lead, Reach-out, Meeting, Voice, Deal, Journey, Router, Answer, SLA, Stock, Collections
│  ├─ services/          voice_commands (voice assistant), mail, WhatsApp, Ollama, scoring, payroll, vault, Quick help
│  ├─ routes/            pages and APIs (crm, sales_extra, erp_extra, finance, people, helpdesk, inventory, insights, setup, api…)
│  ├─ templates/         HTML pages (_voice.html = Speak panel)
│  ├─ static/            CSS, JS, icon
│  └─ knowledge/         Quick help pages (English and Tamil)
├─ db/                   PostgreSQL row-level security
├─ deploy/               live-server compose files (Traefik / Caddy)
├─ docs/                 architecture, data & models, security, going live
├─ tests/                automated tests
├─ .env.example          settings template (your real .env is never uploaded)
├─ start.sh              run locally
└─ Dockerfile, docker-compose.yml
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DATA_AND_MODELS.md](docs/DATA_AND_MODELS.md), [docs/SECURITY.md](docs/SECURITY.md), [docs/DEPLOY.md](docs/DEPLOY.md).

## Contact

SK Mini Mart · No 18, Ambigai Nagar, Ganapathy, Coimbatore · crm.info@skminimart.com · +91-9500130111
