# AllyHive website

The company website for **AllyHive, AI automation solutions** (Coimbatore): fast plain-HTML pages, one stylesheet, one script of our own, no cookies, no tracking, plus a small secure backend that receives the forms.

## Pages
Home · Services overview + 8 service pages · Our work · FAQ (23 questions) · About · **Contact (with contact form)** · **Feedback (rating + comments)** · Security · Website launch checklist · Privacy policy (DPDP Act 2023 / Rules 2025) · Terms · 404.
Every "Book a free demo" button opens WhatsApp with a ready message.

## Forms and alerts (lead capture)
- **Ask AllyHive** opens with a 3-step demo form: 1) name and email; 2) where they are and their mobile; 3) the services they want, what they do by hand, consent. Visitors can skip it and just ask questions.
- **For visitors from any country**: Country -> State/province -> District (all 772 Indian districts) or City -> Area, and a
  mobile number with its own country-code picker (flag + code, follows the country until changed; a pasted +971 number picks UAE).
  Numbers are checked against each country's real rules (Google libphonenumber) and must be mobiles. Data: `api/places.json`
  (rebuild with `tools/make_places.py`); phone rules: `src/vendor/phone.js` (rebuild from `tools/phone-entry.js`).
- **Contact form** on `/contact/` and **feedback form** on `/feedback/`.
- Every submission goes to `POST /api/leads` (`api/`), is saved in `data/leads.db`, and straight away:
  - an **email** to you (`NOTIFY_EMAIL`) with all details and a "Reply on WhatsApp" button,
  - a **WhatsApp** message to your phone (sent by the CRM over the WhatsApp Cloud API, via `WEBHOOK_URL`),
  - a branded **thank-you email** to the visitor,
  - optionally a copy to your own automation (`WEBHOOK_URL`, for example n8n -> Google Sheets).
- **Checks against wrong or fake details** (as the visitor types, and again on the server):
  email format, common typos with a one-tap fix (gmial.com -> gmail.com), temporary/throw-away and dummy addresses refused,
  and the email's domain must really receive mail. Mobiles checked per country (Indian numbers start 6-9), no 9999999999 or 9876543210-style dummies. Names: letters only (Tamil works). Indian districts from the official list for the chosen state.
- **Confirm my email**: the thank-you email has a button; when the visitor clicks it, the admin page marks the email "confirmed by the visitor".
- If the server can't be reached, the visitor gets a one-tap WhatsApp message with the same details, so no enquiry is lost.
- **Admin page** `/admin/`: every enquiry, counts (demo requests, last 7 days, waiting for reply, average rating), most-asked services, search and filters, status (new / contacted / demo booked / proposal sent / won / not interested), delete (for DPDP erasure requests), download as Excel (CSV). The login is shared privately, never in this file.

## Security

- **Admin sign-in**: password (stored only as a one-way hash) + a 6-digit code from an authenticator app (`ADMIN_TOTP_SECRET`); each code works once. 8 wrong tries lock sign-in for 15 minutes, and every sign-in sends you an email.
- **Sessions**: HttpOnly + SameSite=Strict cookie, tied to the browser that signed in, signs out after `SESSION_MINUTES` idle (max 8 hours). Every form on the admin page carries a per-session token (no cross-site requests).
- **Activity log**: sign-ins, failed tries, exports, status changes and deletes are recorded and shown on the admin page.
- **Optional allow-list**: `ADMIN_ALLOWED_IPS` hides the admin page from every other address (404).
- **Forms**: strict validation, honeypot, timing check, rate limits per address and per hour, duplicates merged, invisible text-direction characters removed, CSV export safe against Excel formula injection; only your own site may post (Origin check), JSON only, 16 KB max.
- **Server**: only GET/HEAD and the two form POSTs are allowed; scanner paths (WordPress, PHP, `.env`, `.git`, backups) get no answer; slow-connection attacks are cut off; strict security headers (HSTS, CSP, no framing); the backend is reachable only through nginx; `/.well-known/security.txt` for researchers.
- **Containers**: nginx runs as a normal user; both containers are read-only, drop all Linux capabilities, can't gain privileges, and have memory/process limits.
- **Backups**: nightly at 2:15 am, kept 14 days, encrypted with AES-256 when `BACKUP_PASSPHRASE` is set; `deploy/pull_backups.sh` copies them off the server.
- Secrets live only in `.env`, which is never committed.

## Change the words
All text lives in **`content.py`** and **`content_more.py`** (pricing, ROI calculator, support times, integrations, case studies, resources, the Tamil page).

- **Prices:** add approved figures to `STARTING_PRICES` in `content_more.py`, e.g. `"ai-chatbots": "₹15,000 + ₹2,000/month"`. Services without one show "Fixed quote after the free demo".
- **Testimonials:** add only real ones, with the client's written permission, to `TESTIMONIALS`. While the list is empty, the section is not shown.
- **Case-study results:** publish only real, permitted figures.

Form choices: services in **`api/lists.py`**, countries/states/districts in **`api/places.json`**. Colours and type scale: top of `src/style.css`.

## Run it on your Mac (first time, step by step)
```bash
cd ~/Downloads/SE-B12/allyhive-site
python3 -m venv .venv                 # 1. create the virtual environment (once)
source .venv/bin/activate             # 2. switch it on (every new Terminal window)
pip install -r api/requirements.txt   # 3. backend packages
cp .env.example .env                  # 4. your settings file: open it in VS Code and fill in the keys (see below)
python3 -m api.hashpw                 # 5. choose the admin password; paste the line it prints into .env
python3 -m api.totp_setup             # 5b. add the key to your authenticator app; paste the ADMIN_TOTP_SECRET line into .env
bash start.sh                         # 6. website + forms at http://localhost:8620, enquiries at /admin/
```

### Where to paste the keys (`.env`)
| What | Setting | Where to get it |
|---|---|---|
| Email alerts + thank-you email | `SMTP_USER`, `SMTP_PASSWORD` | Gmail: turn on 2-Step Verification, then Google Account > Security > App passwords > create one (16 letters). Use that, not your normal password. |
| WhatsApp alerts | `WEBHOOK_URL`, `WEBHOOK_SECRET` | The CRM sends them over the WhatsApp Cloud API; the CRM deploy fills these two in. |
| Admin login | `ADMIN_USER`, `ADMIN_PASSWORD_HASH` | `python3 -m api.hashpw` |
| Admin 6-digit code | `ADMIN_TOTP_SECRET` | `python3 -m api.totp_setup` |
| Backup encryption | `BACKUP_PASSPHRASE` | any long phrase; keep a copy somewhere safe |
| Later: company email | `SMTP_HOST=smtp.hostinger.com`, `SMTP_PORT=465`, `MAIL_FROM=AllyHive <hello@yourdomain>` | Hostinger Business Email for your domain. |

`.env` is never uploaded to GitHub (`.gitignore`).

## Test
```bash
pip install pytest playwright httpx && python -m playwright install chromium
python3 build.py && python3 -m pytest -q    # 185 checks: backend (validation, spam, alerts, admin) + real-browser checks at 6 screen sizes
```

## Make it live
1. Buy the domain and point its **A records** (`@` and `www`) to the VPS IP.
2. Set `DOMAIN` in `deploy/update_live.sh` and `SITE_URL` in `.env`.
3. `bash deploy/update_live.sh` (copies the site, the backend and `.env` over SSH, starts both containers, checks the live page).

## Share image
`python3 make_og.py` regenerates `src/assets/og.png`.
