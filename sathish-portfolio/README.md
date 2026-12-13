# Sathish Sakthivel — portfolio

**Live:** https://sathishsakthivel.tech

A single, self-contained page: marketing automation lead (Oracle Eloqua, Marketo, Salesforce, ON24, Cvent) who also builds AI agents.

`dist/index.html` is the whole site in **one file**. Fonts, styles, scripts and content are all inside it, nothing loads from other websites, so it opens and works anywhere: double-clicked, uploaded to any host, GitHub Pages, Hostinger, or a Docker container.

## What's on the page (in the order recruiters read)
1. **Introduction** with key numbers and quick contact, then the animated **"Campaign: Hire Sathish"** canvas: 8 steps (Segment → Eloqua + Salesforce → RAG → Multi-agent → Streamlit + FastAPI → Docker on my VPS → n8n + Power Automate → Goal), each a real part of my work, with a live run log. Click a step to open it.
2. **Experience**: tabs, newest first, each role drawn as an AI idea (terminal, workflow, dashboard, RAG pipeline, agent graph)
3. **AI work**: 3 live products + pick an AI idea to see the projects that use it
4. **Skills** · 5. **Education & credentials** · 6. **Contact** with an ATS-friendly resume (.txt download or print to PDF)
- Side panel: "Ask about me" and "Check a role fit", running in the browser

One self-contained file (~200 KB), no outside requests, so it loads fast.

## Edit and build
All words live in `src/data.js` (and a few headings in `src/page.html`).
```bash
python3 build.py        # writes dist/index.html, robots.txt, sitemap.xml
./start.sh              # build + preview at http://localhost:8600
```

## Tests
```bash
pytest -q               # 11 real-browser tests on desktop, iPhone and Android
```
