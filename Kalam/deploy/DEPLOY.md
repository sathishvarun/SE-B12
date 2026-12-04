# Deploying Kalam on a VPS

Kalam runs as one Docker container. On a server that already runs Traefik (Hostinger Docker VPS), Traefik routes the domain to Kalam and issues the free Let's Encrypt HTTPS certificate. HTTP is redirected to HTTPS.

## One command

1. Point the domain at the server: a DNS **A record** for `kalam` → the VPS IP.
2. On the VPS (as root):

```bash
curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Kalam/deploy/vps/install.sh | bash
```

For another domain: `curl -fsSL .../install.sh | DOMAIN=kalam.example.com bash`

The first run:
- creates `/opt/kalam/.env` with a fresh secret key and admin and sample-user passwords (saved only on the server, in `/root/kalam-admin.txt`)
- asks for `ANTHROPIC_API_KEY` and `SERPAPI_API_KEY` (typed, not shown)
- builds the image, starts container `kalam` with Traefik labels, and sets a daily database backup

Run the same command again to update to the newest code. `.env` and the database in `/opt/kalam/data` are kept.

## Useful commands

```bash
cat /root/kalam-admin.txt          # the logins
docker logs -f kalam               # live logs
nano /opt/kalam/.env && docker restart kalam   # change a setting or key
docker exec kalam python -m app.cli backup     # backup now
```

## Without Traefik

`docker compose up -d --build` runs Kalam on `127.0.0.1:8010`; put nginx in front with `deploy/nginx-kalam.conf` and `certbot --nginx -d your-domain`. Set `BASE_URL=https://your-domain`, `COOKIE_SECURE=true` and `TRUST_PROXY=true` in `.env`.

Google sign-in (optional): create an OAuth client in Google Cloud Console with the redirect URL `https://your-domain/auth/google/callback`, then add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` to `.env`.
