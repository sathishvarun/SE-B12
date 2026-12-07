# Dealora — CRM for small sales teams

Leads, Accounts, Contacts and Opportunities (the Salesforce / Dynamics model), with the routine work automated:

- **New lead** → scored by AI, welcome email from the owner's Gmail, follow-up task created
- **No reply** → polite follow-ups every N days (Gmail is checked for a reply first; stops when they reply)
- **Meetings** → Google Calendar invite with a Google Meet link; paste the transcript → AI summary, mood, action items become tasks, interested leads are qualified
- **Convert** a lead → Account + Contact + Opportunity, history carried over
- **Opportunity path** Prospecting → Qualification → Proposal → Negotiation → Closed (won, or lost with a reason). Board view with drag and drop
- **Email, WhatsApp, Telegram** from any record; every message is logged on the timeline
- **Financial-year report** (Apr–Mar): revenue, expenses, profit/loss, win rate, loss reasons, lead sources, customer feedback mood
- **Admin Setup**: invite users (they join with Google — no password to share), roles, connections, automation rules, activity log, sample data
- **Ask** questions about your sales data in plain English

AI: Anthropic Claude, model `claude-opus-5-5` (change `AI_MODEL` in `.env`). Everything still works without a key; AI buttons say so.

## Live

https://dealora.sathishsakthivel.tech — Docker on the VPS, HTTPS by Traefik, daily database backup (30 days).

Install or update (on the server, as root):

```bash
curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Dealora/deploy/install.sh | bash
```

Only code whose GitHub tests passed is deployed. Add keys on the server: `bash /opt/dealora/deploy/set-keys.sh`.
Google redirect URI for the live site: `https://dealora.sathishsakthivel.tech/auth/google/callback`.

## Run it (Mac)

```bash
cd ~/Downloads/SE-B12/Dealora
./set-keys.sh     # first time: company, admin login, optional keys (secrets are hidden while pasting)
./start.sh        # creates .venv, installs, starts → http://localhost:8640
```

`start.sh` creates and activates the virtual environment (`.venv`) itself. To run it by hand:

```bash
source .venv/bin/activate
uvicorn app.main:app --port 8640
```

Run tests: `source .venv/bin/activate && python -m pytest -q`

## Google sign-in and Gmail (optional but recommended)

1. Go to https://console.cloud.google.com and create a project.
2. APIs & Services → Library → enable **Gmail API** and **Google Calendar API**.
3. OAuth consent screen → External → app name, support email. Add every team member as a **test user** while the app is in Testing.
4. Credentials → Create credentials → OAuth client ID → **Web application**.
5. Authorised redirect URI: `http://localhost:8640/auth/google/callback` (on a server: `https://your-domain/auth/google/callback`, and set `BASE_URL` in `.env` to match).
6. Run `./set-keys.sh`, paste the Client ID and Client secret, restart.

Then each person uses the top-right menu → **Connect Gmail & Calendar**.
Note: reading Gmail for replies uses a restricted Google scope; for public launch Google asks for an app review.

## WhatsApp and Telegram (optional)

- WhatsApp: Meta for Developers → create a Business app → WhatsApp → copy Phone number ID + permanent token → `./set-keys.sh`.
  First messages to new people must use approved templates (Meta rule).
- Telegram: talk to @BotFather → `/newbot` → token → `./set-keys.sh`. Put the customer's chat ID on their record.
- Receiving replies automatically (webhooks) needs the app on a public HTTPS address — planned for go-live.

## Structure

```
app/main.py         API + pages (FastAPI)
app/db.py           SQLite schema; every row has company_id (multi-company ready)
app/automation.py   welcome, scoring, follow-ups, reply detection
app/ai.py           all Claude calls (with plain fallbacks)
app/google.py       Google sign-in, Gmail send/reply check, Calendar + Meet
app/channels.py     WhatsApp Cloud API, Telegram Bot API
app/seed.py         removable sample data
static/             login page and the app (plain JS, no build step)
tests/              end-to-end API tests
```

## Security

- `.env` (keys, admin password) is git-ignored and readable only by you (`chmod 600`)
- Invite-only accounts; Google sign-in rejects emails that were not invited
- Passwords hashed (PBKDF2, 240k rounds); 5 failed logins → 10 minute lock
- Every query is limited to the signed-in user's company; admin-only routes checked on the server
- Money decisions (close won/lost) are always done by a person; lost needs a reason
