# Getting started (Mac, VS Code)

1. **Put the folder in place.** Unzip `Kanakku.zip` into `~/Downloads/SE-B12/` so you have `~/Downloads/SE-B12/Kanakku`.
2. **Open it in VS Code.** File → Open Folder → choose `Kanakku`.
3. **Open the terminal in VS Code:** Terminal → New Terminal. It opens inside the project folder.
4. **First run only, make the start script runnable:**
   ```bash
   chmod +x start.sh
   ```
5. **Add your OpenAI (ChatGPT) API key.** Open `.env` in VS Code and find the line `OPENAI_API_KEY=`.
   Paste your key straight after the `=` (no spaces, no quotes), for example `OPENAI_API_KEY=sk-proj-...`. Save the file (Cmd + S).
   Get a key at https://platform.openai.com → API keys → Create new secret key. The account needs a little credit under Billing.
   `OPENAI_MODEL=gpt-4.1-mini` is the default; change it there if you prefer another OpenAI model.
6. **Start Kanakku:**
   ```bash
   ./start.sh
   ```
   The first run creates the virtual environment (`python3 -m venv .venv`), activates it (`source .venv/bin/activate`) and installs
   the packages. That takes a few minutes once. Later runs start in seconds.
7. **Open** http://localhost:8000 in your browser.
8. **Sign in as admin** with the `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`. Change the password later from My account.
9. **Try the demo shop** from the sign-in page. It has a sample sales file and a pharmacy stock file ready to ask about.

Stop the server with **Ctrl + C** in the terminal.

## Optional: Google sign-in

1. Go to https://console.cloud.google.com → APIs & Services → Credentials → Create credentials → OAuth client ID → Web application.
2. Under Authorised redirect URIs add `http://localhost:8000/auth/google/callback` (and later your live address + `/auth/google/callback`).
3. Paste the Client ID and Client secret into `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, then restart `./start.sh`.
   The "Continue with Google" button appears automatically.

## Run the tests

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium   # only for the browser sweep
python -m pytest -q
```

## Backups

`./start.sh` saves a copy of the database to `backups/` once a day and keeps the last 30.
