# Kanakku launch checklist

✅ built and tested · ⏳ needs you · ❌ not built (on purpose)

| Area | Item | Status |
|---|---|---|
| Agents | Manager, Planner, Coder, Executor, Reviewer on AutoGen; every handover through the Manager | ✅ |
| Agents | Self-correction loop (up to 3 retries, admin-adjustable) | ✅ |
| Agents | Tamil / English questions, answer in the same language | ✅ |
| Agents | OpenAI (ChatGPT) API key in `.env` | ⏳ paste OPENAI_API_KEY |
| Users | Email sign-up/sign-in, consent tick box with timestamp | ✅ |
| Users | Google sign-in | ⏳ add GOOGLE_CLIENT_ID / SECRET (button appears by itself) |
| Users | Forgot password → request to admin → temporary password (no emails, by design) | ✅ |
| Users | Demo shop with sample sales + pharmacy files | ✅ |
| Users | Upload with preview, ready questions, live agent view, chart, table, "How we calculated" | ✅ |
| Users | History, re-run, delete, Excel download | ✅ |
| Users | Change password, sign out everywhere, export my data, delete account | ✅ |
| Users | Quick help chat with "Talk to a person" | ✅ |
| Agents | Real AutoGen group chats: main agent decides each step, guard rules | ✅ |
| Money | PhonePe / Google Pay PDF, Paytm Excel, bank Excel/CSV imports; duplicates removed | ✅ |
| Money | Categories that learn, budgets, alerts, regular payments, money questions, money report, Excel export | ✅ |
| Money | Test with your own real statements | ⏳ import one of each and tell me if any fails |
| Admin | Today, Users (block / unblock / temp password / delete), Help requests with replies | ✅ |
| Admin | Agent runs, AI cost (day + user), Security log, Settings, Admin activity, users Excel | ✅ |
| Security | Two-layer sandbox, masking, lockout, rate limits, CSRF, HttpOnly cookies, CSP/HSTS headers | ✅ |
| Security | Upload checks (macros, zip bombs, fake files, size, rows), formula-injection guard | ✅ |
| Security | Production start refuses weak secret / http / short admin password | ✅ |
| Security | pip-audit: no known vulnerabilities | ✅ |
| Data | Auto-delete files and questions after 30 days; daily DB backup (keeps 30) | ✅ |
| Sales | Contact sales (website + Quick help), Sales leads page | ✅ |
| Email | Alerts to you for leads and help requests | ⏳ add Gmail App Password to .env, press Send a test email |
| Legal | Privacy Policy (DPDP Act 2023), Terms of Use, Security page | ✅ |
| Legal | Lawyer review of policies; trademark search on "Kanakku" | ⏳ |
| Legal | Confirm grievance contact (info@skminimart.com, +91 95001 30111) | ⏳ |
| Billing / emails / payments | Not part of this demo | ❌ by your choice |
| Launch | GitHub upload, VPS hosting with HTTPS | ⏳ only after your approval |
