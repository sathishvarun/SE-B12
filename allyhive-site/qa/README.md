# Website QA checker

Checks every page of the website on desktop and phone and writes one report with screenshots:
fonts, spelling, writing, text sizes, spacing, layout, broken links, errors, SEO, images and Tamil text.

## First-time setup (once)

```bash
cd ~/Downloads/SE-B12/allyhive-site
python3 -m venv .venv-qa
source .venv-qa/bin/activate
pip install -r qa/requirements.txt
playwright install chromium
```

## Run it

```bash
cd ~/Downloads/SE-B12/allyhive-site
source .venv-qa/bin/activate
python qa/site_qa.py --open
```

It checks https://www.allyhive.in and opens `qa/report/index.html` when finished (about 3–5 minutes).
To check a local copy instead: `python qa/site_qa.py http://127.0.0.1:8000 --open`.

If a correct word (a name or brand) is flagged as a spelling mistake, add it to `qa/words.txt`.
