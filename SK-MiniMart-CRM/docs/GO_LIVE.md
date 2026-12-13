# Put SK Mini Mart CRM online (HTTPS)

You need: your Hostinger VPS (Ubuntu), its IP address, and your domain's DNS (for example `sathishsakthivel.tech`).
The result: **https://crm.sathishsakthivel.tech** with a padlock (free SSL certificate that renews itself).

## 1. DNS (Hostinger hPanel → Domains → DNS / Nameservers)
Add an **A record**: Name `crm` → Points to `YOUR_VPS_IP` → TTL default. Wait 5–30 minutes.

## 2. Copy the project to the VPS (Mac Terminal)
```bash
rsync -avz --exclude '.venv' --exclude '__pycache__' --exclude 'data' --exclude '.env' --exclude '.DS_Store' \
  ~/Downloads/SE-B12/SK-MiniMart-CRM/ root@YOUR_VPS_IP:~/SK-MiniMart-CRM/
```
Your Mac's `.env` and `data/` are **not** copied: the server gets its own settings and its own database.

## 3. Go live (on the VPS)
```bash
ssh root@YOUR_VPS_IP
cd ~/SK-MiniMart-CRM
bash deploy/go_live.sh crm.sathishsakthivel.tech
```
It asks three things: the CEO email, a CEO password (typed hidden, twice), and whether to load the sample company.
Then it:
- installs Docker if needed;
- creates `deploy/.env.live` with a random secret key and database passwords (only on the server, readable only by root);
- runs PostgreSQL (with company-level row security) and the app in Docker;
- HTTPS: if your VPS already runs **Traefik** (Hostinger Docker apps), it joins it and Traefik gets the certificate;
  otherwise it starts **Caddy**, which gets and renews a Let's Encrypt certificate itself;
- sends all http:// visits to https://, sets secure cookies and HSTS;
- checks https://your-domain/healthz and prints the link.

## 4. Update later
Copy the code again (step 2), then run `bash deploy/go_live.sh crm.sathishsakthivel.tech` again. Data is kept.

## Mail (welcome and password emails)
Edit `deploy/.env.live` on the server and fill SMTP_HOST, SMTP_USER, SMTP_PASSWORD, MAIL_FROM (Google Workspace: smtp-relay.gmail.com or smtp.gmail.com with an app password). Then run the script again.

## Backups
`docker exec skcrm-db-1 pg_dump -U postgres crm > ~/crm-backup-$(date +%F).sql` — run it daily (crontab) and keep copies off the server.
