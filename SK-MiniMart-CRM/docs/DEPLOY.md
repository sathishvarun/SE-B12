# Going live on the Hostinger VPS (Ubuntu)

Do these only after you've tested locally and approved. Replace `crm.sathishsakthivel.tech` with the domain you choose.

1. **DNS**: in hPanel add an `A` record `crm` → your VPS IP.
2. **Sign in to the VPS** from the Mac terminal: `ssh root@YOUR_VPS_IP`
3. **Install Docker** (once):
   ```bash
   curl -fsSL https://get.docker.com | sh
   ```
4. **Copy the project** to `/opt/sk-minimart-crm` (from GitHub after approval, or `scp -r` from the Mac).
5. **Settings**: `cd /opt/sk-minimart-crm && cp .env.example .env && nano .env`
   - `BASE_URL=https://crm.sathishsakthivel.tech`, `COOKIE_SECURE=true`
   - `SECRET_KEY`, `POSTGRES_PASSWORD`, `APP_DB_PASSWORD`: three different long random values (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`)
   - `OWNER_EMAIL`, `OWNER_PASSWORD`, `SEED_DEMO=false`
   - `SMTP_HOST=smtp-relay.gmail.com` after allowing the VPS IP in Google Workspace SMTP relay
6. **Start**: `docker compose up -d --build`
7. **AI models** (needs ~10 GB free RAM+disk): `docker compose exec ollama ollama pull qwen2.5:7b && docker compose exec ollama ollama pull qwen2.5:1.5b`
8. **HTTPS with Nginx**:
   ```bash
   apt install -y nginx certbot python3-certbot-nginx
   cat >/etc/nginx/sites-available/crm <<'NGINX'
   server {
     server_name crm.sathishsakthivel.tech;
     client_max_body_size 5m;
     location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host;
                  proxy_set_header X-Forwarded-For $remote_addr; proxy_set_header X-Forwarded-Proto $scheme; }
   }
   NGINX
   ln -s /etc/nginx/sites-available/crm /etc/nginx/sites-enabled/crm && nginx -t && systemctl reload nginx
   certbot --nginx -d crm.sathishsakthivel.tech
   ```
9. **WhatsApp**: in the Meta app set the webhook to `https://crm.sathishsakthivel.tech/webhooks/whatsapp` with your verify token; subscribe to `messages`.
10. **Backups**: daily `docker compose exec -T db pg_dump -U postgres crm > /root/backups/crm-$(date +%F).sql` (add to `crontab -e`).
11. **Update later**: `git pull && docker compose up -d --build`
