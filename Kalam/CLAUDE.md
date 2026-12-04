# Kalam: notes for Claude Code

Competitor research app (brief: LaunchScout). CrewAI hierarchical crew: Manager + Market Researcher, Review Analyst, Strategy Analyst, Report Writer, on Claude; SerpApi for search; FastAPI + Jinja UI.

- Run: `./start.sh` · Tests: `./start.sh test` (must all pass before any push)
- Agents and tasks: `app/crew/builder.py`; guardrails: `app/crew/guardrails.py`; tools (SerpApi, cache, firewall): `app/crew/tools.py`
- Live feed: per-agent `step_callback` in `app/crew/runner.py` writes `run_events`; `/api/runs/{id}/events` streams them (SSE)
- Design: ink `#17121F` + saffron `#F2A33A`, Fraunces headings, Inter body, no green. CSS in `app/static/css/kalam.css`. No inline scripts (CSP).
- No email and no payments by design (free demo). Password recovery = one-time recovery code.
- Never put the admin email/password in README or docs. `.env` is git-ignored.
- Never push to GitHub or deploy without the owner's approval.
- Keep it to what the brief asks. User menu: New research, My reports, Profile. Admin menu: Dashboard, Users, All reports, Settings.
