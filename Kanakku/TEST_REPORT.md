# Test report — 5 December 2026

**Automated tests: 87 of 87 pass** (`python -m pytest -q`, scripted model, no API cost)

- Sign-up rules; weak, common and name-based passwords refused; duplicate email refused
- Same error for unknown email and wrong password; 5 wrong tries lock the account for 15 minutes
- CSRF token required on every change; session cookie HttpOnly + SameSite
- Change password signs out other devices; sign out everywhere; forgot-password request from the sign-in page
- Google sign-in off → clear message; forged OAuth state refused
- Full agent flow as an AutoGen group chat: the Manager decides each step and sits between every handover, the Reviewer approves
- Self-correction: broken code → Executor error → Coder fixes → approved
- User A can't read, delete, re-run or ask about user B's files or answers
- Every admin API refused for normal users; admin can't block another admin
- Bad uploads refused: wrong type, fake .xlsx, empty, binary, macros, zip bomb, too large
- **21 sandbox escape attempts blocked**; infinite loop and memory bomb stopped
- Retention deletes old files from disk; daily question limit; settings validated
- Excel formula injection neutralised; phone/email masking
- OpenAI client plugs into the AutoGen agents (API mocked); no unsupported settings sent

- My money: PhonePe PDF (105), Google Pay PDF (104), bank CSV (60 duplicates found by UPI reference), Paytm Excel (25) imported; re-import adds 0
- Totals match the transaction list exactly; unusual spend, budget alerts and regular payments (rent, EMI, Netflix) detected
- Password-protected PDF: refused without password, refused with the wrong one, imported with the right one
- Category fix "remember for this payee" updates all matching payments; business tag counted
- Money team report: Expense Tracker → Income Tracker → Savings Optimiser, each via the Money Manager
- Privacy: users can't see each other's money; the admin sees "Private money question" with hidden steps; people's names are not sent to the AI
- Admin can switch My money off and on; delete one import, delete all, account export and deletion include money data

- Contact sales: validation, rate limit, admin status changes, Excel export; email alert sent with Reply-To (SMTP mocked)
- Quick help: guide answers in Tamil and English, AI fallback, hand-over to the admin
- Admin source switches block a statement type with a clear message; sample data loads and removes cleanly

- Books: EMI maths matches the bank formula (₹5 lakh, 11%, 36 months → ₹16,369); prepay saves interest; gold loan interest; petty cash opening/closing and locked closed days; credit balances and overdue; chit months, dividends and arrears; bills move to the next date when paid
- Home screen totals, Ask Kanakku over all books, six-agent monthly report, accounts pack Excel, admin book switches, account deletion removes every book

**Browser sweep: 116 page views, 0 issues** (`tools/qa/sweep.py`): visitor, demo user and admin on desktop (1366 px),
iPhone (390 px) and Android (360 px). No console errors, failed requests, sideways scrolling, passwords in HTML or
data in browser storage.

**Not tested here:** real OpenAI answers (needs your API key), real Google sign-in (needs Google keys), and your own real
PhonePe/Google Pay/bank statements. The importers follow the published formats and were tested on realistic sample files; if one of your
statements doesn't import, the admin page lists the reason so the format can be added.
