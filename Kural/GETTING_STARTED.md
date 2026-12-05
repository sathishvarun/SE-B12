# Getting started (Mac, VS Code)

1. Open VS Code → File → Open Folder → `Downloads/SE-B12/Kural`.
2. Terminal → New Terminal.
3. Create and switch on the virtual environment (first time only):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Open `.env`:
   - `OPENAI_API_KEY=` → your OpenAI key (platform.openai.com → API keys). Empty = demo engine, no cost.
   - `OPENAI_MODEL=gpt-4.1-mini` (change if you like).
   - `ORG_NAME` / `ORG_NAME_TA` → the corporation's name shown in the header.
   - `DEMO_SEED=1` creates the demo officer and sample data on first start. Use 0 for a real customer.
5. Start:
   ```bash
   ./start.sh
   ```
   ("permission denied" → run `chmod +x start.sh` once.)
6. Open http://localhost:8040
   - Home page → Live demo → watch the 90-second tour video, then "Start live demo" (one click, no password shown).
   - Citizen app → Report / Track ("Use a sample report").
   - Sign in → the admin email and password in `.env`.
7. Stop with `Ctrl + C`.

If you change `.env`, stop and start again. To start the demo data fresh, stop the app and move
`data/kural.db` out of the folder, then run `./start.sh` again.
