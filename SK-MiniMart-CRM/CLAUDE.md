# SK Mini Mart CRM — notes for Claude

Multi-company CRM by SK Mini Mart (Coimbatore). FastAPI + Jinja2 + SQLAlchemy, SQLite locally, PostgreSQL 16 with row-level security live. Run with `./start.sh`; tests with `python -m pytest -q` (must all pass).

## Rules for changes

- Every business query goes through `security.scoped()` / `get_scoped()`; agent log lines through `scoped_events()`. Never query a tenant table without the tenant filter in a request handler.
- New tenant tables need `tenant_id`, a line in `db/postgres_rls.sql`, and an isolation test.
- Every POST form includes `<input type="hidden" name="csrf" value="{{ csrf }}">`; JSON calls send `X-CSRF-Token`.
- No inline `<script>` or `style=""` (strict CSP). Use classes in `static/css/app.css`; dynamic widths via `data-w`.
- Agents: sub agents never call each other; route through `agents/orchestrator.py` and log each handover with `agents/base.log`.
- AI writes wording only. Scores, prices, amounts and discounts stay rule-based.
- Customer emails: `services/mailer.render_email` (greeting, text, button, "Thank you so much", team sign-off, quote), sent from skminimart.com addresses.
- Owner/admin passwords never go in README, docs or GitHub. `.env` is git-ignored.
- Ask the owner before pushing to GitHub or deploying.
- UI copy: plain, human wording. Design "Visiting Cards" (theme.css v3): racing green #2F4538, brass #B08D57, oxblood #6E2C2C on linen #EFE6D2, cards #F7F1E3; Newsreader headings, Hanken Grotesk text. Buttons and tap targets 44px; phones get the bottom tab bar.
