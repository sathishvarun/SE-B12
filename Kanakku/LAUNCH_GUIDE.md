# Going live (only after you approve)

1. On the VPS, copy the folder, then run `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.
2. In `.env`, set `APP_ENV=production`, `APP_URL=https://kanakku.<your-domain>`, a new long `ADMIN_PASSWORD` and `OPENAI_API_KEY`.
   If anything is unsafe, the server refuses to start and tells you what to fix.
3. Run the app as a service (systemd) on 127.0.0.1:8000 and put Caddy or Traefik in front of it for HTTPS.
4. Add `https://kanakku.<your-domain>/auth/google/callback` to the Google OAuth client.
5. Copy `data/` and `backups/` off the server regularly.
