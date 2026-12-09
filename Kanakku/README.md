# Kanakku (கணக்கு)

**Every கணக்கு of a small business owner, for the shop and for home, with an AI agent team that checks the numbers.**

🔗 **Live:** https://kanakku.sathishsakthivel.tech · 🎬 **Demo video:** [docs/Kanakku_Demo.mp4](docs/Kanakku_Demo.mp4)

![Home](docs/screenshots/home.png)

A shop owner in Tamil Nadu runs the shop and the home from the same money: the same GPay account pays suppliers and
school fees, and the cash drawer funds both. Kanakku puts every book in one place and lets you ask questions about it in
Tamil or English. Every number is calculated by code; the AI agents plan, explain and check, and they never make up figures.

## How it works, in pictures

### 1. The big picture
```mermaid
flowchart LR
    U["👤 Shop owner<br/>phone or laptop"] -->|HTTPS| T["🔒 Traefik<br/>free SSL certificate"]
    AD["🛡️ Admin"] -->|HTTPS| T
    T --> A["⚙️ Kanakku app<br/>FastAPI"]
    A --> DB[("🗄️ Database<br/>books, statements,<br/>agent runs")]
    A --> M["🧠 AI agent teams<br/>Microsoft AutoGen"]
    M -->|"names masked<br/>5 sample rows only"| O["☁️ OpenAI"]
    M --> S["🧪 Sandbox<br/>runs the agents' code<br/>no internet, no files"]
```

### 2. Ask a question about your sales file: the self-correcting team
The **Manager** decides who works next. Every hand-over goes back to the Manager, and the Reviewer can send work back.
```mermaid
flowchart TD
    Q["❓ Owner asks:<br/>Which item sold most in Diwali week?"] --> MG{{"🧑‍💼 Manager"}}
    MG -->|"1 make a plan"| PL["📝 Planner"]
    PL --> MG
    MG -->|"2 write the code"| CO["💻 Coder"]
    CO --> MG
    MG -->|"3 run it safely"| EX["🧪 Executor<br/>sandbox"]
    EX --> MG
    MG -->|"4 check the result"| RV["🔍 Reviewer"]
    RV -->|"FIX: try again"| MG
    RV -->|"OK"| ANS["✅ Answer and chart<br/>every number calculated by code"]
```

### 3. My money: from UPI statements to a monthly report
```mermaid
flowchart LR
    ST["📄 GPay / PhonePe PDF<br/>Paytm Excel<br/>Bank CSV / Excel"] --> IM["📥 Importer<br/>reads and removes<br/>duplicate payments"]
    IM --> CA["🏷️ Categoriser<br/>groceries, stock,<br/>fees, EMI ..."]
    CA --> BK[("📒 My books")]
    BK --> MM{{"🧑‍💼 Money Manager"}}
    MM --> E1["💸 Expense Tracker"]
    MM --> E2["💰 Income Tracker"]
    MM --> E3["🧾 Cash Book Keeper"]
    MM --> E4["🤝 Credit Collector"]
    MM --> E5["🏦 Loan Tracker"]
    MM --> E6["🐷 Savings Optimiser"]
    E1 & E2 & E3 & E4 & E5 & E6 --> R["📊 Monthly report<br/>+ Accounts pack Excel"]
```

### 4. Ask Kanakku chat: answers only from your own books (RAG)
```mermaid
sequenceDiagram
    actor O as Owner
    participant K as Kanakku
    participant KB as My private knowledge base
    participant AI as OpenAI
    O->>K: How much did I spend on stock last month?
    K->>KB: Find the matching entries
    KB-->>K: Top matching passages
    K->>K: Swap people's names for Person-1, Person-2
    K->>AI: Question + those passages only
    AI-->>K: Answer
    K-->>O: Answer with the sources it used
```

### 5. Everything the owner keeps in one place
```mermaid
mindmap
  root((Kanakku))
    Shop books
      Sales and stock files
      Petty cash
      Credit book
    Home books
      My money UPI and bank
      Loans and EMIs
      Gold and hand loans
      Chit funds
      Bills and budgets
    Reports
      Home screen
      Monthly report
      Accounts pack for the auditor
```

## What's inside

**🏪 Shop books**
- **Sales and stock data:** upload any CSV/Excel (Tally, Marg, GoFrugal) and ask questions; agents write and run the analysis
- **Petty cash:** cash in/out by category, opening and closing balance, *close the day* with a cash count, locked closed days
- **Credit book:** customers who owe the shop and suppliers the shop owes, with due dates and overdue alerts

**🏠 Home books**
- **My money:** PhonePe and Google Pay PDF statements, Paytm Excel and bank CSV/Excel, merged with duplicates removed by UPI reference; categories that learn from your fixes; personal/business tags; budgets; unusual-spend alerts; regular payments found automatically
- **Loans, EMIs and கைமாத்து:** EMI maths, full EMI schedule, balance left, interest paid, a prepay calculator; gold loans and hand loans with interest running
- **Chit funds (சீட்டு):** monthly payments, dividends, arrears, the month you took the chit
- **Bills and budgets:** bills calendar (EB, rent, school fees, insurance) that moves ahead when paid

**One Home screen**, **one Ask box**, a **monthly report** from the agent team, an **Accounts pack** Excel for the auditor,
and an **Ask Kanakku chat** that answers from your own books.

## AI concepts used

| Concept | Where |
|---|---|
| **Multi-agent (Microsoft AutoGen)** | Real `SelectorGroupChat` teams: the main agent (an LLM) decides who works next; every handover goes through it; guard rules stop unsafe choices |
| **Self-correcting data analyst** | Manager → Planner → Coder → Executor → Reviewer; failed code or a Reviewer "FIX" goes back to the Coder automatically |
| **Money team** | Money Manager leads Importer, Categoriser, Expense Tracker, Income Tracker, Cash Book Keeper, Credit Collector, Loan Tracker and Savings Optimiser |
| **RAG** | Each user gets a private knowledge base (their books, earlier answers, the help guide), retrieved with BM25; the chat answers with sources |
| **Privacy by design** | People's names are swapped for placeholders before anything reaches the LLM; only 5 masked sample rows are ever sent, never full files |
| **Sandboxed code execution** | Agent-written code is inspected (AST allow-list), then run in a separate process with no network, no file access, CPU/memory/time limits |
| **Document parsing** | PDF statement parsing (PhonePe, Google Pay) and header detection for bank/Paytm Excel; an LLM maps unusual columns |

![Loans](docs/screenshots/loans.png)

## Admin side
Today view, users (block, temporary password, delete), sales leads with Excel export, help requests, every agent run with
tokens and cost (personal money questions stay private), AI cost per day/user, security log, switches for every book and
statement source, settings, admin activity log, sample data, and email alerts for new leads.

## Security
Bcrypt passwords, lockout after 5 wrong tries, rate limits, CSRF tokens, HttpOnly cookies, strict CSP/HSTS headers,
per-account data isolation (tested), upload checks (macros, zip bombs, fake files), Excel formula-injection guard, automatic
data deletion, HTTPS everywhere (Let's Encrypt in production, a local certificate with `./start.sh --https`), and a
production start that refuses weak secrets or plain HTTP.

## Legal
Privacy Policy written to India's DPDP Act 2023, Terms of Use and a Security page.

## Tech
Python · FastAPI · Microsoft AutoGen (AgentChat) · OpenAI · pandas · pypdf · SQLite · plain HTML/CSS/JS · Docker · Traefik + Let's Encrypt

## Run it on your computer

```bash
cd Kanakku
cp .env.example .env        # then paste your OPENAI_API_KEY into .env
./start.sh                  # http://localhost:8000
./start.sh --https          # https://localhost:8443 with a local certificate
```

`GETTING_STARTED.md` has every step. Tests: `pip install -r requirements-dev.txt && python -m pytest -q` (93 tests, no API cost).

## Deploy (HTTPS)
`deploy/vps/install.sh` installs or updates the live site on a VPS that runs Traefik, with a free Let's Encrypt certificate.

---
A demo product by Sathish Sakthivel · SK Mini Mart, Coimbatore
