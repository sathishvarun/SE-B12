# Going live (only after you approve)

## Option A — your Hostinger VPS with Traefik (same as Virundhu)
1. DNS at Hostinger: `A` records `@` and `www` → your VPS IP.
2. From your Mac:
```bash
cd ~/Downloads/SE-B12
rsync -av --exclude .venv --exclude tests/screens sathish-portfolio root@YOUR_VPS_IP:/opt/
```
3. On the VPS:
```bash
ssh root@YOUR_VPS_IP
cd /opt/sathish-portfolio
bash deploy/connect_domain_traefik.sh sathishsakthivel.tech www.sathishsakthivel.tech
```
4. Updates: edit `src/data.js` on the Mac → `python3 build.py` → repeat steps 2 and 3.

## Option B — any web hosting (no server setup)
Upload the contents of `dist/` (`index.html`, `og.jpg`, `robots.txt`, `sitemap.xml`) to the site's root folder. Done.

## After it's live
- Google Search Console → add `https://sathishsakthivel.tech` → submit `sitemap.xml`
- Test the share card: paste the link into a LinkedIn post draft (don't publish) and check the preview
- Add the link to LinkedIn (Contact info → Website, and Featured), Naukri, Indeed and your email signature
