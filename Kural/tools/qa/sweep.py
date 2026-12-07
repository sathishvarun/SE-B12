"""Browser sweep: every public page, every officer page and every admin page on desktop, iPhone and Android.
Fails on console errors, failed requests, sideways scrolling, passwords in HTML or tokens in browser storage.

Usage:  python tools/qa/sweep.py http://localhost:8040 ADMIN_EMAIL ADMIN_PASSWORD [--shots docs/screens] [--quick]
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE, ADMIN_EMAIL, ADMIN_PW = sys.argv[1], sys.argv[2], sys.argv[3]
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
QUICK = "--quick" in sys.argv
DEMO = ("demo.officer@kural.demo", "KuralDemo#2026")
IGNORE = ("fonts.googleapis.com", "fonts.gstatic.com")
VIEWPORTS = {"desktop": dict(viewport={"width": 1440, "height": 900}),
             "iphone": dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2),
             "android": dict(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True, device_scale_factor=2)}
PUBLIC = ["", "product", "agents", "cities", "report", "track", "wards", "status", "faq", "contact", "demo", "login"]
OFFICER = ["c/desk", "c/heat", "c/g/all", "c/g/new", "c/g/critical", "c/g/in_progress", "c/g/escalated", "c/g/overdue",
           "c/g/resolved", "c/g/needs_review", "c/g/citizen", "c/counter", "c/upload", "c/log", "c/staff", "c/brief",
           "c/sla", "c/dept", "c/fb", "c/export", "c/agents", "c/runs", "c/settings", "c/help"]
ADMIN = ["c/city", "c/zones", "c/wardstats", "c/heat", "c/g/all", "c/g/escalated", "c/officers", "c/master",
         "c/deptmaster", "c/agents", "c/runs", "c/brief", "c/sla", "c/audit", "c/security", "c/settings"]
issues, views = [], 0


def set_lang(page, v):
    sel = f".snav .acts [data-action=lang][data-v={v}]"
    if page.is_visible(sel):
        page.click(sel); return
    page.click(".snav .burger"); page.click(f".snav .mnav [data-action=lang][data-v={v}]")


def open_help(page):
    """Desktop: floating Help button. Phone: Quick help in the menu."""
    if page.is_visible("#helpFab"):
        page.click("#helpFab"); return
    if page.is_visible(".snav .burger"):
        page.click(".snav .burger"); page.click(".snav .mnav [data-action=openhelp]"); return
    page.evaluate("document.querySelector('#helpPanel').hidden = false")

def watch(page, tag):
    page.on("console", lambda m: m.type in ("error", "warning") and not any(i in m.text for i in IGNORE)
            and issues.append(f"[{tag}] console {m.type}: {m.text[:160]} @ {page.url}"))
    page.on("requestfailed", lambda r: not any(i in r.url for i in IGNORE) and "export.csv" not in r.url and ".mp4" not in r.url  # video preloads are cancelled when the test moves on
            and issues.append(f"[{tag}] request failed: {r.url}"))
    page.on("response", lambda r: r.status >= 400 and not any(i in r.url for i in IGNORE)
            and issues.append(f"[{tag}] HTTP {r.status}: {r.url}"))


def settle(page, sel="#view, main"):
    end = time.time() + 12
    while time.time() < end:
        el = page.query_selector(sel)
        if el and "Loading" not in el.inner_text():
            return
        page.wait_for_timeout(120)
    issues.append(f"did not finish loading: {page.url}")


def check(page, tag, name, secret=None):
    global views
    views += 1
    page.wait_for_timeout(250)
    h = page.evaluate("document.body.scrollHeight")
    for y in range(0, h + 700, 700):
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(60)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(150)
    if page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
        issues.append(f"[{tag}] sideways scroll on {name}")
    if secret and secret in page.content():
        issues.append(f"[{tag}] password visible in HTML on {name}")
    if page.evaluate("Object.keys(localStorage).length + Object.keys(sessionStorage).length"):
        issues.append(f"[{tag}] browser storage used on {name}")
    if "Couldn't load this page" in page.inner_text("body"):
        issues.append(f"[{tag}] page error on {name}")
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOTS / f"{tag}-{name.replace('/', '_')}.png"), full_page=(tag == "desktop"))


def login(page, email, pw, admin=False):
    page.goto(BASE + "/#/login")
    page.wait_for_selector("#loginForm")
    page.fill("#f-email", email)
    page.fill("#f-pw", pw)
    page.click("#loginForm .btn.big")
    page.wait_for_selector(".cshell")
    settle(page)


with sync_playwright() as p:
    browser = p.chromium.launch()
    for tag, opts in (list(VIEWPORTS.items())[:1] if QUICK else VIEWPORTS.items()):
        ctx = browser.new_context(**opts)
        page = ctx.new_page()
        watch(page, tag)
        for i, r in enumerate(PUBLIC):
            page.goto(f"{BASE}/#/{r}")
            settle(page, "main")
            if r == "report":
                page.fill("#l-name", "Kavitha R")
                page.fill("#l-mob", "9876512345")
                page.select_option("#l-zone", label="West")
                page.select_option("#l-ward", index=15)
                page.fill("#l-town", "Selvapuram")
                page.fill("#l-text", "Kuppai vandi 3 naala varala, romba naaram. Pls send vandi seekiram.")
                page.check("#l-consent")
                page.click("#sendBtn")
                page.wait_for_selector(".receipt")
            if r == "track":
                page.fill("#t-no", "KRL-DEMO-045")
                page.fill("#t-l4", "0000")
                page.click("#trackForm .btn")
                page.wait_for_selector("#trackOut .card")
            check(page, tag, f"p{i:02d}-{r or 'home'}")
        # accessibility: text size and high contrast must really change the page
        page.goto(BASE + "/#/"); settle(page, "main")
        before = page.evaluate("getComputedStyle(document.documentElement).fontSize")
        page.click(".sfoot [data-action=fs][data-v=lg]"); page.wait_for_timeout(200)
        after_fs = page.evaluate("getComputedStyle(document.querySelector('.hero2 h1')).fontSize")
        if page.evaluate("getComputedStyle(document.documentElement).fontSize") == before:
            issues.append(f"[{tag}] text size button did nothing")
        page.click(".sfoot [data-action=hc]"); page.wait_for_timeout(200)
        if page.evaluate("getComputedStyle(document.body).backgroundColor") != "rgb(255, 255, 255)":
            issues.append(f"[{tag}] high contrast did not change the page")
        check(page, tag, "p80-contrast-large")
        page.click(".sfoot [data-action=hc]"); page.click(".sfoot [data-action=fs][data-v='']"); page.wait_for_timeout(200)
        page.goto(BASE + "/#/report"); settle(page, "main")
        page.click("[data-action=rmode][data-v=voice]"); page.wait_for_timeout(200)
        check(page, tag, "p81-report-voice")
        open_help(page); page.fill("#helpForm input", "is there a free trial"); page.press("#helpForm input", "Enter")
        page.wait_for_selector(".help-log p.bot >> nth=1"); page.wait_for_selector("#typing", state="detached")
        if "pilot" not in page.inner_text(".help-log"):
            issues.append(f"[{tag}] quick help did not answer from the site")
        page.click("[data-action=help-close]")
        # Tamil + accessibility toggles
        page.goto(BASE + "/#/"); settle(page, "main")
        set_lang(page, "ta"); page.wait_for_timeout(300)
        page.click(".sfoot [data-action=fs][data-v=lg]"); page.wait_for_timeout(300)
        check(page, tag, "p90-home-tamil-large")
        set_lang(page, "en"); page.wait_for_timeout(300); page.click(".sfoot [data-action=fs][data-v='']")
        page.wait_for_timeout(300)
        ctx.close()

        ctx = browser.new_context(**opts)
        page = ctx.new_page()
        watch(page, tag)
        login(page, *DEMO)
        for i, r in enumerate(OFFICER):
            page.goto(f"{BASE}/#/{r}")
            settle(page)
            if r == "c/desk" and i == 0:
                page.select_option("#cw", index=8)  # pick one ward
                settle(page)
            if r == "c/brief":
                page.click("[data-action=write-brief]"); page.wait_for_selector(".memo")
            if r == "c/counter":
                page.fill("#c-t", "Live wire hanging from the pole near the school, children walk here every day.")
                page.click("#cForm .btn"); page.wait_for_selector(".receipt")
            check(page, tag, f"o{i:02d}-{r[2:]}", DEMO[1])
        page.goto(f"{BASE}/#/c/g/critical"); settle(page)
        page.click("#list a.btn"); page.wait_for_selector("#actForm")
        check(page, tag, "o90-grievance-detail", DEMO[1])
        page.goto(f"{BASE}/#/c/desk"); settle(page)
        page.select_option("#cw", index=0); settle(page)
        open_help(page); page.fill("#helpForm input", "how does escalation work")
        page.press("#helpForm input", "Enter"); page.wait_for_selector(".help-log p.bot >> nth=1")
        check(page, tag, "o91-help", DEMO[1])
        ctx.close()

        ctx = browser.new_context(**opts)
        page = ctx.new_page()
        watch(page, tag)
        login(page, ADMIN_EMAIL, ADMIN_PW, admin=True)
        for i, r in enumerate(ADMIN):
            page.goto(f"{BASE}/#/{r}")
            settle(page)
            check(page, tag, f"a{i:02d}-{r[2:]}", ADMIN_PW)
        ctx.close()
    browser.close()

print(f"{views} page views, {len(issues)} issue(s)")
for i in issues[:60]:
    print(" -", i)
sys.exit(1 if issues else 0)
