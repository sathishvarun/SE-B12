"""Browser sweep: opens every page as visitor, user and admin on desktop, iPhone and Android.
Fails on console errors, failed requests, sideways scrolling, passwords in HTML or tokens in storage.
Run against a running server:  python tools/qa/sweep.py http://localhost:8000 ADMIN_EMAIL ADMIN_PASSWORD
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE, ADMIN_EMAIL, ADMIN_PW = sys.argv[1], sys.argv[2], sys.argv[3]
SHOTS = Path(__file__).parent / "shots"
SHOTS.mkdir(exist_ok=True)
SIZES = {"desktop": (1366, 860), "iphone": (390, 844), "android": (360, 760)}
issues, views = [], 0


def check(page, label, size_name):
    global views
    views += 1
    page.wait_for_timeout(500)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(700)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)
    over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if over > 1:
        issues.append(f"{size_name} {label}: sideways scroll {over}px")
    html = page.content()
    if ADMIN_PW in html:
        issues.append(f"{size_name} {label}: admin password in HTML")
    store = page.evaluate("JSON.stringify(localStorage) + JSON.stringify(sessionStorage)")
    if len(store) > 4:
        issues.append(f"{size_name} {label}: data in browser storage {store[:80]}")
    page.screenshot(path=str(SHOTS / f"{size_name}-{label}.png"), full_page=False)


def wire(page, size_name):
    page.on("console", lambda m: m.type in ("error", "warning") and issues.append(f"{size_name} console {m.type}: {m.text[:160]}"))
    page.on("pageerror", lambda e: issues.append(f"{size_name} page error: {e}"))
    page.on("response", lambda r: r.status >= 400 and issues.append(f"{size_name} HTTP {r.status} {r.url}"))


with sync_playwright() as p:
    br = p.chromium.launch()
    for size_name, (w, h) in SIZES.items():
        mobile = size_name != "desktop"
        # visitor
        ctx = br.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page(); wire(page, size_name)
        for path, label in [("/", "home"), ("/signin", "signin"), ("/privacy", "privacy"), ("/terms", "terms"), ("/security", "security")]:
            page.goto(BASE + path); page.wait_for_load_state("networkidle")
            if path == "/":
                page.wait_for_timeout(4500)
            check(page, label, size_name)
        page.goto(BASE + "/signin#create"); page.wait_for_timeout(300); check(page, "signup", size_name)
        ctx.close()

        # demo user
        ctx = br.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page(); wire(page, size_name)
        page.goto(BASE + "/signin"); page.click("#demoBtn"); page.wait_for_url("**/app**")
        page.wait_for_selector(".kpis"); check(page, "home-first", size_name)
        page.goto(BASE + "/app#ask"); page.reload(); page.wait_for_selector("#askBtn"); check(page, "ask", size_name)
        page.select_option("#fileSel", index=1)
        page.click(".qcard >> nth=0"); page.click("#askBtn")
        page.wait_for_selector(".answer-text, .msg.err", timeout=60000); page.wait_for_timeout(400)
        page.locator("#runArea").scroll_into_view_if_needed(); check(page, "answer", size_name)
        page.screenshot(path=str(SHOTS / f"{size_name}-answer-full.png"), full_page=True)
        for hsh, label in [("upload", "upload"), ("history", "history"), ("account", "account"), ("money", "money"),
                           ("money-import", "money-import"), ("money-tx", "money-tx"), ("money-budgets", "money-budgets"),
                           ("home", "home"), ("cash", "cash"), ("credit", "credit"), ("loans", "loans"), ("chits", "chits"),
                           ("reports", "reports")]:
            page.goto(BASE + "/app#" + hsh); page.reload(); page.wait_for_load_state("networkidle"); page.wait_for_timeout(400)
            check(page, label, size_name)
        page.goto(BASE + "/app#money"); page.reload(); page.wait_for_selector("#repEn"); page.click("#repEn")
        page.wait_for_selector(".report-sec", timeout=60000); page.wait_for_timeout(400); check(page, "money-report", size_name)
        page.goto(BASE + "/app#loans"); page.reload(); page.wait_for_selector("[data-pre]"); page.click("[data-pre] >> nth=0")
        page.click("#fmSave"); page.wait_for_selector(".loan .msg"); check(page, "loans-prepay", size_name)
        page.goto(BASE + "/app#cash"); page.reload(); page.wait_for_selector("#cOut"); page.click("#cOut"); page.wait_for_selector("#fmSave")
        check(page, "cash-modal", size_name); page.click("#fmNo")
        page.goto(BASE + "/app#money-tx"); page.reload(); page.wait_for_selector("[data-tx]"); page.click("[data-tx] td >> nth=1")
        page.wait_for_selector("#eSave"); check(page, "money-edit", size_name); page.click("#eNo")
        page.goto(BASE + "/app#upload"); page.reload(); page.wait_for_selector("[data-prev]"); page.click("[data-prev] >> nth=0")
        page.wait_for_selector("#previewBox table"); check(page, "preview", size_name)
        if mobile:
            page.click("#menuBtn"); page.wait_for_timeout(400); check(page, "menu", size_name); page.click("#menuBtn")
        page.click("#helpFab"); page.fill("#helpInput", "How do I upload my Tally file?"); page.click("#helpForm button")
        page.wait_for_selector(".bubble.bot >> nth=1"); check(page, "help", size_name)
        ctx.close()

        # admin
        ctx = br.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page(); wire(page, size_name)
        page.goto(BASE + "/signin"); page.fill("#inEmail", ADMIN_EMAIL); page.fill("#inPw", ADMIN_PW); page.click("#inBtn")
        page.wait_for_url("**/app**"); page.wait_for_selector(".kpis")
        check(page, "admin-today", size_name)
        for v in ["a-users", "a-leads", "a-help", "a-runs", "a-money", "a-cost", "a-security", "a-settings", "a-audit"]:
            page.goto(BASE + "/app#" + v); page.reload(); page.wait_for_load_state("networkidle"); page.wait_for_timeout(500)
            check(page, v, size_name)
        ctx.close()
    br.close()

print(f"{views} page views, {len(issues)} issues")
for i in issues:
    print(" -", i)
sys.exit(1 if issues else 0)
