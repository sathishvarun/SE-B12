#!/usr/bin/env python3
"""AllyHive website QA checker.

Opens every page of a website in a real browser (desktop and phone size), checks it, and writes
one HTML report with screenshots.

    python qa/site_qa.py                         # checks https://www.allyhive.in
    python qa/site_qa.py http://127.0.0.1:8000   # checks a local copy
    python qa/site_qa.py --open                  # opens the report when done

Checks on every page:
  fonts        text drawn with a system fallback font instead of the site's own fonts
  spelling     unknown English words (add real names to qa/words.txt)
  writing      repeated words ("the the"), double spaces, space before punctuation
  typography   h1 / h2 / h3 / body text sizes must be the same on every page
  spacing      a heading pressed against the text above it
  layout       sideways scrolling, text cut off, tap targets smaller than 44 px (phone)
  links        internal links and images that do not load
  console      JavaScript errors and failed requests
  seo          title, description, one h1, canonical link, page language
  images       pictures without alt text
  tamil        Tamil text with letter-spacing (splits Tamil letters) or a non-Tamil font
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.parse
import webbrowser
from collections import defaultdict
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("Playwright is missing. Run:  pip install -r qa/requirements.txt  and then  playwright install chromium")
try:
    from spellchecker import SpellChecker
except ImportError:
    SpellChecker = None

HERE = Path(__file__).resolve().parent
SIZES = {"desktop": {"width": 1280, "height": 800}, "phone": {"width": 390, "height": 844}}
SITE_FONTS = {"Onest", "Source Serif 4", "Noto Sans Tamil", "Noto Serif Tamil"}
# characters that are fine in a system font (emoji flags, symbols drawn by the OS)
SYMBOLS = re.compile(r"[\u2190-\u21FF\u2500-\u27BF\u2B00-\u2BFF\U0001F000-\U0001FFFF\u2600-\u26FF\u2713\u2714\u2605\u2606\u25CF\u00B7\u2022\uFE0F]")

PAGE_JS = r"""
() => {
  const out = {issues: [], sizes: {}, links: [], images: [], text: ""};
  const add = (kind, msg, el) => out.issues.push({kind, msg, where: el ? (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + ': ' + (el.innerText || el.alt || '').trim().slice(0, 70)) : ''});
  const vis = e => e.offsetParent !== null && getComputedStyle(e).visibility !== 'hidden';
  const main = document.querySelector('main') || document.body;
  out.text = main.innerText;
  // sizes
  const sizes = sel => [...new Set([...main.querySelectorAll(sel)].filter(e => vis(e) && !e.classList.contains('sr')).map(e => getComputedStyle(e).fontSize))];
  out.sizes = {h1: sizes('h1'), h2: sizes('h2:not(.sr)'), h3: sizes('h3'), body: sizes('p:not([class])')};
  // seo
  const h1s = [...document.querySelectorAll('h1')].filter(vis);
  if (h1s.length !== 1) add('seo', `page has ${h1s.length} visible h1 headings (should be 1)`);
  const t = document.title || '';
  if (t.length < 10 || t.length > 70) add('seo', `title is ${t.length} characters (aim for 10-70): "${t}"`);
  const d = (document.querySelector('meta[name=description]') || {}).content || '';
  if (d.length < 50 || d.length > 170) add('seo', `meta description is ${d.length} characters (aim for 50-170)`);
  if (!document.querySelector('link[rel=canonical]')) add('seo', 'no canonical link');
  if (!document.documentElement.lang) add('seo', 'html has no lang attribute');
  // spacing: heading pressed against the text above it
  main.querySelectorAll('h2:not(.sr), h3').forEach(h => {
    const p = h.previousElementSibling;
    if (!p || !vis(h) || !vis(p) || !/^(P|UL|OL|TABLE)$/.test(p.tagName)) return;
    const gap = h.getBoundingClientRect().top - p.getBoundingClientRect().bottom;
    if (gap < 18) add('spacing', `heading only ${Math.round(gap)} px below the text above it`, h);
  });
  // layout
  if (document.documentElement.scrollWidth > innerWidth + 1) add('layout', `page scrolls sideways (${document.documentElement.scrollWidth}px wide on a ${innerWidth}px screen)`);
  main.querySelectorAll('h1,h2,h3,p,li,a,button,td,th,label').forEach(e => {
    if (!vis(e) || e.classList.contains('sr') || e.getBoundingClientRect().width <= 2) return;
    const cs = getComputedStyle(e);
    if (cs.display === 'inline' || cs.overflowX === 'auto' || cs.overflowX === 'scroll') return;
    const r = document.createRange(); r.selectNodeContents(e);
    const box = e.getBoundingClientRect(), txt = r.getBoundingClientRect();   // the text itself, not decorations like arrows
    if (txt.width && (txt.right > box.right + 2 || txt.left < box.left - 2))
      add('layout', 'text is wider than its box (cut off or spilling out)', e);
  });
  if (innerWidth < 500) document.querySelectorAll('a.btn, button, .menu summary, input[type=submit]').forEach(e => {
    if (vis(e) && e.getBoundingClientRect().height < 44) add('layout', `tap target only ${Math.round(e.getBoundingClientRect().height)} px tall (needs 44)`, e);
  });
  // tamil
  main.querySelectorAll('*').forEach(e => {
    if (!vis(e) || e.children.length) return;
    if (/[\u0B80-\u0BFF]/.test(e.textContent)) {
      const ls = parseFloat(getComputedStyle(e).letterSpacing);
      if (ls > 0.3) add('tamil', `Tamil text has letter-spacing ${ls.toFixed(1)} px (splits Tamil letters)`, e);
    }
  });
  // images + links
  document.querySelectorAll('img').forEach(i => {
    if (!i.hasAttribute('alt')) add('images', 'image has no alt text', i);
    out.images.push(i.currentSrc || i.src);
    if (i.complete && i.naturalWidth === 0 && vis(i)) add('links', 'image did not load: ' + i.src, i);
  });
  document.querySelectorAll('a[href]').forEach(a => out.links.push(a.href));
  return out;
}
"""


def load_words() -> set[str]:
    f = HERE / "words.txt"
    return {w.strip().lower() for w in f.read_text(encoding="utf-8").split() if w.strip() and not w.startswith("#")} if f.exists() else set()


def writing_issues(text: str) -> list[dict]:
    found = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        for m in re.finditer(r"\b([A-Za-z]+)\s+\1\b", line, re.I):
            if m.group(1).lower() not in {"that", "had", "very", "bye", "is"} and not m.group(1).isdigit():
                found.append({"kind": "writing", "msg": f'repeated word "{m.group(0)}"', "where": line[:90]})
        if re.search(r"\S  +\S", line):
            found.append({"kind": "writing", "msg": "double space", "where": line[:90]})
        if re.search(r"[A-Za-z] [,.;:!?](?=\s|$)", line):
            found.append({"kind": "writing", "msg": "space before punctuation", "where": line[:90]})
    return found


def spelling_issues(text: str, checker, allowed: set[str]) -> list[dict]:
    if checker is None:
        return []
    words = {w for w in re.findall(r"[A-Za-z][a-z']{2,}", text)}
    words = {w for w in words if w[0].islower()}            # capitalised words are usually names
    unknown = checker.unknown([w.strip("'").lower() for w in words]) - allowed
    return [{"kind": "spelling", "msg": f'unknown word "{w}" (if correct, add it to qa/words.txt)', "where": ""} for w in sorted(unknown)]


def font_issues(page) -> list[dict]:
    """Ask the browser which font actually drew each text block; flag system fallbacks."""
    found, seen = [], set()
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    for sel in ["main h1", "main h2", "main h3", "main p", "main li", "main a", "main button", "main td", "main th", "main label", "main span", "footer a"]:
        for nid in cdp.send("DOM.querySelectorAll", {"nodeId": root, "selector": sel})["nodeIds"][:200]:
            try:
                fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": nid})["fonts"]
            except Exception:
                continue
            badf = [f for f in fonts if not f.get("isCustomFont") and f["familyName"] not in SITE_FONTS]
            if not badf:
                continue
            text = cdp.send("DOM.getOuterHTML", {"nodeId": nid})["outerHTML"]
            text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
            if sum(f.get("glyphCount", 0) for f in badf) <= len(SYMBOLS.findall(text)) + text.count(" "):
                continue          # only symbols (arrows, ticks, dots) came from the system font: that is normal
            bad = [f["familyName"] for f in badf]
            if not text or not SYMBOLS.sub("", text).strip() or not re.search(r"[A-Za-z0-9\u0B80-\u0BFF₹]", SYMBOLS.sub("", text)):
                continue
            key = (tuple(bad), text[:40])
            if key in seen:
                continue
            seen.add(key)
            found.append({"kind": "fonts", "msg": f"drawn with system font {', '.join(sorted(set(bad)))} instead of the site font", "where": f"{sel.split()[-1]}: {text[:70]}"})
    cdp.detach()
    return found


def crawl_list(page, base: str) -> list[str]:
    urls = []
    try:
        r = page.request.get(base + "/sitemap.xml", timeout=15000)
        if r.ok:
            urls = re.findall(r"<loc>([^<]+)</loc>", r.text())
    except Exception:
        pass
    if not urls:
        urls = [base + "/"]
    host = urllib.parse.urlparse(base).netloc
    return sorted({u.replace(urllib.parse.urlparse(u).scheme + "://" + urllib.parse.urlparse(u).netloc, base) for u in urls if urllib.parse.urlparse(u).netloc in (host, "www.allyhive.in", "allyhive.in")})


def main() -> None:
    ap = argparse.ArgumentParser(description="Check every page of a website and write an HTML report.")
    ap.add_argument("site", nargs="?", default="https://www.allyhive.in")
    ap.add_argument("--out", default=str(HERE / "report"))
    ap.add_argument("--open", action="store_true", help="open the report in your browser when done")
    ap.add_argument("--no-screens", action="store_true", help="skip screenshots (faster)")
    a = ap.parse_args()
    base = a.site.rstrip("/")
    out = Path(a.out)
    (out / "shots").mkdir(parents=True, exist_ok=True)
    checker = SpellChecker() if SpellChecker else None
    allowed = load_words()
    results, sizes_seen = [], defaultdict(lambda: defaultdict(set))
    all_links = set()

    with sync_playwright() as p:
        browser = p.chromium.launch()
        probe = browser.new_page()
        pages = crawl_list(probe, base)
        probe.close()
        print(f"Checking {len(pages)} pages on {base} …")
        for n, url in enumerate(pages, 1):
            path = urllib.parse.urlparse(url).path or "/"
            row = {"path": path, "issues": [], "shots": {}}
            for size, vp in SIZES.items():
                ctx = browser.new_context(viewport=vp, device_scale_factor=1)
                page = ctx.new_page()
                console = []
                local = urllib.parse.urlparse(base).hostname in ("127.0.0.1", "localhost")
                skip = lambda t: local and ("/api/" in t or "status of 501" in t)  # noqa: E731
                page.on("console", lambda m: m.type == "error" and not skip(m.text) and console.append(m.text))
                page.on("pageerror", lambda e: console.append(str(e)))
                page.on("requestfailed", lambda r: console.append(f"request failed: {r.url} ({r.failure})"))
                page.on("response", lambda r: r.status >= 400 and not skip(r.url) and console.append(f"HTTP {r.status}: {r.url}"))
                try:
                    page.goto(url, wait_until="networkidle", timeout=45000)
                except Exception as ex:
                    row["issues"].append({"kind": "links", "msg": f"page did not load ({size}): {ex}", "where": ""})
                    ctx.close()
                    continue
                page.evaluate("document.fonts.ready")
                page.add_style_tag(content="*,*::before,*::after{transition:none!important;animation:none!important} .reveal,[data-reveal]{opacity:1!important;transform:none!important}")
                page.evaluate("document.querySelectorAll('.rv').forEach(e=>e.classList.add('in'));document.querySelectorAll('.r3').forEach(e=>e.classList.add('in3'))")
                page.wait_for_timeout(1600)  # let the 3D section reveals finish before measuring
                data = page.evaluate(PAGE_JS)
                for i in data["issues"]:
                    i["msg"] = f"[{size}] {i['msg']}" if i["kind"] in ("layout", "spacing") else i["msg"]
                row["issues"] += data["issues"]
                for k, v in data["sizes"].items():
                    for s in v:
                        sizes_seen[size][k].add((s, path))
                if size == "desktop":
                    row["issues"] += writing_issues(data["text"]) + spelling_issues(data["text"], checker, allowed) + font_issues(page)
                    all_links.update(l for l in data["links"] + data["images"] if l.startswith(base))
                row["issues"] += [{"kind": "console", "msg": f"[{size}] {c[:200]}", "where": ""} for c in console]
                if not a.no_screens:
                    f = f"shots/{re.sub(r'[^a-z0-9]+', '-', path.strip('/') or 'home')}-{size}.jpg"
                    page.screenshot(path=str(out / f), full_page=True, type="jpeg", quality=60)
                    row["shots"][size] = f
                ctx.close()
            # de-duplicate
            uniq, seen = [], set()
            for i in row["issues"]:
                k = (i["kind"], i["msg"], i.get("where", ""))
                if k not in seen:
                    seen.add(k)
                    uniq.append(i)
            row["issues"] = uniq
            results.append(row)
            print(f"  {n:>2}/{len(pages)} {path:<45} {len(uniq)} issue(s)")

        # broken internal links
        req = browser.new_context().request
        for link in sorted(all_links):
            u = link.split("#")[0]
            try:
                r = req.get(u, timeout=20000, max_redirects=5)
                if r.status >= 400:
                    results.append({"path": "(links)", "issues": [{"kind": "links", "msg": f"HTTP {r.status}", "where": u}], "shots": {}})
            except Exception as ex:
                results.append({"path": "(links)", "issues": [{"kind": "links", "msg": f"could not open: {ex}", "where": u}], "shots": {}})
        browser.close()

    # typography consistency across pages
    site_issues = []
    for size, kinds in sizes_seen.items():
        for k, vals in kinds.items():
            by_size = defaultdict(list)
            for s, path in vals:
                by_size[s].append(path)
            if len(by_size) > 1:
                common = max(by_size, key=lambda s: len(by_size[s]))
                for s, paths in by_size.items():
                    if s != common:
                        site_issues.append({"kind": "typography", "msg": f"[{size}] {k} is {s} here but {common} on most pages", "where": ", ".join(sorted(paths)[:6])})
    if site_issues:
        results.insert(0, {"path": "(whole site)", "issues": site_issues, "shots": {}})

    write_report(out, base, results)
    total = sum(len(r["issues"]) for r in results)
    print(f"\nDone: {total} issue(s). Report: {out / 'index.html'}")
    (out / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.open:
        webbrowser.open((out / "index.html").as_uri())
    sys.exit(1 if total else 0)


KIND_LABEL = {"fonts": "Fonts", "spelling": "Spelling", "writing": "Writing", "typography": "Text sizes", "spacing": "Spacing",
              "layout": "Layout", "links": "Broken links", "console": "Errors", "seo": "SEO", "images": "Images", "tamil": "Tamil"}


def write_report(out: Path, base: str, results: list[dict]) -> None:
    counts = defaultdict(int)
    for r in results:
        for i in r["issues"]:
            counts[i["kind"]] += 1
    total = sum(counts.values())
    pages_ok = sum(1 for r in results if not r["issues"] and not r["path"].startswith("("))
    pages_n = sum(1 for r in results if not r["path"].startswith("("))
    e = html.escape
    tiles = "".join(f'<div class="tile {"bad" if counts[k] else "ok"}"><b>{counts[k]}</b><span>{v}</span></div>' for k, v in KIND_LABEL.items())
    rows = []
    for r in results:
        badge = f'<span class="pill {"bad" if r["issues"] else "ok"}">{len(r["issues"]) or "OK"}</span>'
        lis = "".join(f'<li><span class="k k-{i["kind"]}">{KIND_LABEL.get(i["kind"], i["kind"])}</span> {e(i["msg"])}' + (f'<div class="w">{e(i["where"])}</div>' if i.get("where") else "") + "</li>" for i in r["issues"])
        shots = "".join(f'<a href="{s}" target="_blank"><img loading="lazy" src="{s}" alt="{e(r["path"])} on {sz}"><small>{sz}</small></a>' for sz, s in r["shots"].items())
        link = f'<a href="{e(base + r["path"])}" target="_blank">{e(r["path"])}</a>' if not r["path"].startswith("(") else e(r["path"])
        rows.append(f'<details {"open" if r["issues"] else ""}><summary>{badge} {link}</summary><div class="body"><ul>{lis or "<li class=okline>No issues found.</li>"}</ul><div class="shots">{shots}</div></div></details>')
    when = dt.datetime.now().strftime("%d %b %Y, %I:%M %p")
    (out / "index.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Website QA report · {e(base)}</title><style>
:root{{--g:#1F3D2B;--o:#D9731A;--c:#F4EFE6;--r:#B3261E;--ok:#2E7D4F}}
body{{margin:0;font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--c);color:#1d2420}}
header{{background:var(--g);color:#fff;padding:28px 40px}} header h1{{margin:0;font-size:26px}} header p{{margin:6px 0 0;color:#cfdcd2}}
main{{max-width:1180px;margin:0 auto;padding:28px 24px 60px}}
.score{{font-size:20px;margin:0 0 18px}} .tiles{{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;margin-bottom:28px}}
.tile{{background:#fff;border-radius:12px;padding:12px 14px;border:1px solid #e6dfd2}} .tile b{{display:block;font-size:26px}} .tile.bad b{{color:var(--r)}} .tile.ok b{{color:var(--ok)}} .tile span{{font-size:13px;color:#5b6660}}
details{{background:#fff;border:1px solid #e6dfd2;border-radius:12px;margin:10px 0}} summary{{cursor:pointer;padding:12px 16px;font-weight:600}} summary a{{color:var(--g)}}
.body{{padding:0 16px 14px}} ul{{margin:0;padding-left:0;list-style:none}} li{{padding:7px 0;border-top:1px solid #f0ebe1}} .w{{color:#6b746f;font-size:13px;margin:2px 0 0 92px;word-break:break-word}}
.k{{display:inline-block;min-width:84px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--o)}}
.pill{{display:inline-block;min-width:34px;text-align:center;border-radius:99px;padding:1px 9px;font-size:13px;margin-right:8px;color:#fff}} .pill.bad{{background:var(--r)}} .pill.ok{{background:var(--ok)}}
.shots{{display:flex;gap:12px;margin-top:12px;align-items:flex-start}} .shots a{{display:block;text-align:center;color:#555}} .shots img{{display:block;max-height:260px;border:1px solid #ddd;border-radius:6px}}
.okline{{color:var(--ok)}}
</style></head><body><header><h1>Website QA report</h1><p>{e(base)} · {when} · {pages_n} pages checked on desktop and phone</p></header><main>
<p class="score"><b>{pages_ok} of {pages_n}</b> pages have no issues · <b>{total}</b> issue(s) in total</p>
<div class="tiles">{tiles}</div>{''.join(rows)}
<p style="color:#6b746f;font-size:13px;margin-top:30px">Click a screenshot to see the full page. Spelling: if a flagged word is correct (a name or brand), add it to qa/words.txt.</p>
</main></body></html>""", encoding="utf-8")


if __name__ == "__main__":
    main()
