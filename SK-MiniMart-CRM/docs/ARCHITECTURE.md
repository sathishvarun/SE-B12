# Architecture

## Pieces

- **FastAPI** (Python) serves server-rendered pages (Jinja2) plus a few JSON endpoints (Quick help, Voice desk, webhooks).
- **SQLAlchemy** talks to SQLite (local) or PostgreSQL (live).
- **Agents** are plain Python modules called by the Main agent (`app/agents/orchestrator.py`). They run in FastAPI background tasks right after the request, and a small background loop sends due journey steps every minute.
- **Ollama** (optional) writes reply wording and call summaries. Scores, stages, prices and discounts never come from the model.

## Multi-company model

```
Tenant (a company using the CRM)
 ├─ Departments (Sales & leads, Accounts & billing, Marketing, Customer support) — each with a head
 ├─ Users (role + department + manager), limited by seat_limit
 └─ Accounts, Contacts, Leads, Opportunities, Activities, Messages, Templates, Segments, Journeys, Cases, Agent events
```

Every business table has `tenant_id`. Pages never query a table directly: they use `security.scoped()` / `get_scoped()`, which add `tenant_id = <your company>` and then the role filter:

| Role | Owner filter |
|---|---|
| owner (CEO), cxo | none (whole company); the CEO only reaches the Overview and department summaries |
| admin (IT) | own records only: the system admin runs the software, not the customer data |
| dept_head | owners in the same department (Accounts head: all deals; Marketing head: all contacts) |
| manager (team lead), senior | self + everyone below them in the reporting line |
| member (junior) | self |
| viewer | department, read only |

Salaries and payslips: the employee and the Payroll team (and CXOs who look after Payroll). Finance: the Accounts department and the CFO. The CEO sees totals on the Overview, never individual salaries.

A record outside the filter returns 404, the same as a missing one. Agent log lines are filtered the same way (`scoped_events`). On PostgreSQL, `db/postgres_rls.sql` adds row-level security policies; each signed-in request sets `app.tenant_id` so the database refuses other companies' rows even if a query forgot the filter.

## Agent flow

```
event ──▶ Main agent ──▶ Lead agent      (duplicate check, score, stage)
                     ──▶ Reach-out agent (welcome / reply, consent check, language match)
                     ──▶ Meeting agent   (when stage becomes SQL: slot, .ics invite, owner alert)
                     ──▶ Deal agent      (opportunity, discount guard → owner approval)
                     ──▶ Voice agent     (call summary → signals → rescore)
                     ──▶ Journey agent   (marketing steps on their day)
```

Sub agents never call each other; each returns to the Main agent, and each handover is an `agent_events` row (`handover` = "main → lead", "lead → main" …). Things that need a person are events with `status = needs_approval`; they show on Home and in the control room.

Stops: company-wide pause (Owner/Admin), per-contact pause, automatic pause on upset or legal-sounding messages, no messages without consent, discounts over the limit wait for the Owner.

## Quick help

1. Detect language (Tamil script → Tamil answer).
2. Records: the record open on screen and any names in the question, searched only through `scoped()`; "how many / meetings" questions are counted inside the same scope.
3. Help pages: BM25 search over `app/knowledge/*.md`, filtered by audience (public / signed-in / admin).
4. Answer with Ollama from that context only, or from the text itself if Ollama is off.
5. Nothing found → a Case for the department head picked by topic, with an email to them.

## Voice assistant

The **Speak** button (`templates/_voice.html`, `static/js/app.js`) uses the browser's speech-to-text (`ta-IN` or `en-IN`). The text goes to `POST /api/voice/understand`, where `services/voice_commands.py` matches Tamil and English keywords to an action (check in/out, task, leave, expense claim, new lead, customer note, helpdesk request) and fills a small form. Nothing is saved at this step. When the person presses Yes, `POST /api/voice/do` validates every field again with the same rules as the normal pages and saves it, writes an audit entry and speaks the result back.

## Menus compared with Salesforce and Dynamics 365

| SK Mini Mart CRM | Salesforce | Dynamics 365 |
|---|---|---|
| Leads, Contacts, Accounts, Opportunities | Sales Cloud objects of the same names | Sales Hub: Leads, Contacts, Accounts, Opportunities |
| Products & prices | Products / Price Books | Product catalog / Price lists |
| Calls & meetings | Activities, Tasks, Events | Activities |
| Segments, Templates, Journeys | Marketing Cloud Data Extensions, Content Builder, Journey Builder | Customer Insights – Journeys: Segments, Emails, Journeys |
| Cases | Service Cloud Cases | Customer Service: Cases |
| Agent control room | Agentforce / Einstein | Copilot agents |
| Logins & roles, Departments (People & HR), Audit log (System) | Setup: Users, Roles, Profiles, Setup Audit Trail | Settings: Users, Business units, Security roles, Auditing |
