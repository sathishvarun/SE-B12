# Sathish Sakthivel — portfolio

**Live:** https://sathishsakthivel.tech

A single, self-contained page: marketing automation lead (Oracle Eloqua, Marketo, Salesforce, ON24, Cvent) who also builds AI agents.

`dist/index.html` is the whole site in **one file**. Fonts, styles, scripts and content are all inside it, nothing loads from other websites, so it opens and works anywhere: double-clicked, uploaded to any host, GitHub Pages, Hostinger, or a Docker container.

## What's on the page (in this order)
1. **Introduction** with key numbers and quick contact, a "Founder, AllyHive" badge, and the animated **"Campaign: Hire Sathish"** canvas (8 steps, each a real part of my work).
2. **AllyHive**: my AI automation company. Services, a **Book a free demo on WhatsApp** button, the visiting card (front and back) and a PDF download of it.
3. **AI work**: live products + pick an AI idea to see the projects that use it
4. **Experience**: tabs, newest first, each role drawn as an AI idea
5. **Skills** · 6. **Education & credentials** · 7. **Contact** with an ATS-friendly resume (.txt download or print to PDF)
- Side panel: "Ask about me" and "Check a role fit", running in the browser

One self-contained page, no outside requests, so it loads fast. The only extra files are the AllyHive card images and PDF (`src/assets/`, copied into `dist/` by the build).

## Edit and build
All words live in `src/data.js` (and a few headings in `src/page.html`).
```bash
python3 build.py        # writes dist/index.html, robots.txt, sitemap.xml
./start.sh              # build + preview at http://localhost:8600
```

## Tests
```bash
pytest -q               # 17 real-browser tests on desktop, iPhone and Android
```
