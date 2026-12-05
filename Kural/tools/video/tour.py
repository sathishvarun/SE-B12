"""Record the 'How to use Kural' tour: drives the real app, adds a caption bar, saves 1920x1080 JPEG stills.
Usage: python tools/video/tour.py http://localhost:8040 ADMIN_EMAIL ADMIN_PASSWORD OUTDIR [en|ta|hi]
Captions come from tools/video/narration.py; the Tamil tour also switches the app to Tamil."""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE, AE, AP, OUT = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
LANG = sys.argv[5] if len(sys.argv) > 5 else "en"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from narration import SCENES  # noqa: E402
TEXT = {k: v[LANG] for k, v in SCENES}
OUT.mkdir(parents=True, exist_ok=True)
shots = []

CAPTION_JS = """([step, title, text]) => {
  document.querySelectorAll('.kv-cap').forEach(e => e.remove());
  const d = document.createElement('div'); d.className = 'kv-cap';
  Object.assign(d.style, {position:'fixed', left:'40px', right:'40px', bottom:'28px', zIndex: 99999, display:'flex', gap:'18px',
    alignItems:'center', background:'rgba(20,27,45,.95)', color:'#fff', borderRadius:'22px', padding:'18px 26px',
    boxShadow:'0 20px 50px -20px rgba(0,0,0,.6)', fontFamily:'Manrope, "Noto Sans Tamil", "Noto Sans Devanagari", system-ui, sans-serif'});
  const b = document.createElement('div'); b.textContent = step;
  Object.assign(b.style, {background:'#FF5A4E', borderRadius:'14px', minWidth:'54px', height:'54px', display:'grid', placeItems:'center',
    fontWeight:'800', fontSize:'22px'});
  const t = document.createElement('div');
  const h = document.createElement('div'); h.textContent = title; Object.assign(h.style, {fontWeight:'800', fontSize:'24px'});
  const p = document.createElement('div'); p.textContent = text; Object.assign(p.style, {fontSize:'17px', lineHeight:'1.45', color:'#D3D8E4', marginTop:'4px'});
  t.append(h, p); d.append(b, t); document.body.append(d);
  const hp = document.getElementById('helpPanel'); if (hp && !hp.hidden) { d.style.top = '90px'; d.style.bottom = 'auto'; d.style.right = '420px'; }
  const fab = document.getElementById('helpFab'); if (fab) fab.style.display = 'none';
  const ts = document.getElementById('toast'); if (ts) ts.style.display = 'none';
}"""


def settle(page):
    end = time.time() + 12
    while time.time() < end:
        v = page.query_selector("#view") or page.query_selector("main")
        if v and "Loading" not in v.inner_text():
            break
        page.wait_for_timeout(150)
    page.wait_for_timeout(900)


STEP = [0]


def shot(page, name, step, title, text, secs):
    title, text = TEXT.get(name, (title, text))
    STEP[0] += 1
    step = str(STEP[0])
    page.evaluate(CAPTION_JS, [step, title, text])
    page.wait_for_timeout(250)
    path = OUT / f"{len(shots):02d}-{name}.jpg"
    page.screenshot(path=str(path), type="jpeg", quality=90)
    shots.append({"file": path.name, "name": name, "secs": secs})


def card(page, name, big, small, secs):
    if name in TEXT:
        t = TEXT[name][0]
        big = t.replace("Kural", "<span style='color:#FF5A4E'>Kural</span>").replace("குரலை", "<span style='color:#FF5A4E'>குரலை</span>").replace("कुरल", "<span style='color:#FF5A4E'>कुरल</span>")
    page.goto("about:blank")
    page.set_content(f"""<html><head><link rel="stylesheet" href="{BASE}/assets/fonts/fonts.css"></head><body style="margin:0;height:100vh;display:grid;place-items:center;
      background:radial-gradient(900px 500px at 80% 10%,#2B3A5E,transparent),#141B2D;font-family:Manrope,'Noto Sans Tamil','Noto Sans Devanagari',system-ui,sans-serif;color:#fff">
      <div style="text-align:center;max-width:1000px"><div style="display:inline-grid;place-items:center;width:110px;height:110px;border-radius:30px;
      background:#FAF1EA;margin-bottom:28px"><div style="display:flex;gap:9px;align-items:center">
      <i style="width:12px;height:30px;border-radius:6px;background:#141B2D"></i><i style="width:12px;height:52px;border-radius:6px;background:#FF4F5E"></i>
      <i style="width:12px;height:66px;border-radius:6px;background:#FF5A4E"></i><i style="width:12px;height:40px;border-radius:6px;background:#FF4F5E"></i></div></div>
      <div style="font-size:76px;font-weight:800;line-height:1.05">{big}</div><div style="font-size:30px;color:#E3D5EC;margin-top:22px">{small}</div></div></body></html>""")
    page.wait_for_timeout(900)
    path = OUT / f"{len(shots):02d}-{name}.jpg"
    page.screenshot(path=str(path), type="jpeg", quality=90)
    shots.append({"file": path.name, "name": name, "secs": secs})


with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
    cookie = [{"name": "klang", "value": "ta" if LANG == "ta" else "en", "url": BASE}]
    ctx.add_cookies(cookie)
    page = ctx.new_page()
    card(page, "title", "", {"en": "AI grievance desk for cities", "ta": "நகரங்களுக்கான AI குறைதீர் மேசை", "hi": "शहरों के लिए AI शिकायत डेस्क"}[LANG], 4.0)
    page.goto(BASE + "/#/"); page.wait_for_timeout(2200)
    shot(page, "home", "1", "Meet Kural", "A SaaS desk where AI agents read, route and resolve every civic complaint.", 5.5)
    # citizen report
    page.goto(BASE + "/#/report"); settle(page)
    page.fill("#l-name", "Kavitha R"); page.fill("#l-mob", "9876512345")
    page.select_option("#l-zone", value="4"); page.select_option("#l-ward", label="Ward 45 · Gandhipuram")
    page.fill("#l-town", "Gandhipuram")
    page.fill("#l-text", "Saakadai overflow aagi road full ah naaram near Nehru Street. Innum yaarum vandhu paakala!")
    page.check("#l-consent")
    page.evaluate("window.scrollTo(0, 150)")
    shot(page, "report", "2", "A citizen reports a problem", "In English, Tamil or Tanglish — choose zone and ward, describe it, send. No login.", 6.0)
    page.click("[data-action=rmode][data-v=voice]"); page.wait_for_timeout(300)
    page.evaluate("window.scrollTo(0, 150)")
    shot(page, "voice", "", "", "", 6.0)
    page.click("[data-action=rmode][data-v=type]"); page.wait_for_timeout(200)
    page.click("#sendBtn"); page.wait_for_selector(".receipt"); page.wait_for_timeout(3800)
    ext = page.inner_text(".receipt .no").strip()
    page.evaluate("window.scrollTo(0, 120)")
    shot(page, "receipt", "3", "Instant tracking number", "The agents already picked the team, the priority and a target date.", 5.5)
    page.goto(BASE + "/#/track"); settle(page)
    page.fill("#t-no", ext); page.fill("#t-l4", "2345"); page.click("#trackForm .btn")
    page.wait_for_selector("#trackOut .card"); page.wait_for_timeout(600)
    page.evaluate("window.scrollTo(0, 260)")
    shot(page, "track", "4", "Citizens track every step", "Progress bar, timeline and the reply in their own language.", 5.5)
    # ward team via one-click demo
    page.goto(BASE + "/#/demo"); settle(page)
    page.click(".card [data-action=demo-start]"); page.wait_for_selector(".cshell"); settle(page)
    shot(page, "pulse", "5", "Ward team: the Pulse", "One click into the live demo — open, urgent, overdue and hotspots at a glance.", 6.0)
    page.select_option("#cw", label="Ward 45 · Gandhipuram"); settle(page)
    shot(page, "ward", "6", "Pick a ward", "The Zone → Ward picker scopes every page to the wards you look after.", 5.0)
    page.goto(BASE + "/#/c/g/critical"); settle(page)
    shot(page, "urgent", "7", "Work the queue", "Urgent first. Danger words like sewage-in-homes or live wires are always critical.", 5.5)
    page.goto(BASE + "/#/c/g/citizen"); settle(page)
    page.click("#list a.btn"); page.wait_for_selector("#actForm"); page.wait_for_timeout(700)
    shot(page, "issue", "8", "Open an issue", "AI summary, category, place, masked numbers and reply drafts in English and Tamil.", 6.5)
    page.fill("#a-as", "Ravi P"); page.fill("#a-note", "Manhole desilted with jetting machine; street disinfected.")
    page.select_option("#a-st", "resolved")
    page.evaluate("document.querySelector('#actForm').scrollIntoView({block:'center'})")
    shot(page, "close", "9", "Assign crew and close", "Write what was done — the citizen sees it on Track and can rate the fix.", 5.5)
    page.click("#actForm .btn.kum"); page.wait_for_timeout(1200)
    page.goto(BASE + "/#/c/agents"); settle(page)
    shot(page, "agents", "10", "The agent map", "1 Main Agent hands work to 6 specialists, each with 3 helpers. Every hand-over is counted.", 6.5)
    page.goto(BASE + "/#/c/runs"); settle(page)
    page.click("details.card summary"); page.wait_for_timeout(600)
    shot(page, "runs", "11", "Every agent run is logged", "See Main → Intake → Routing → Triage → Reply → Escalation, with time and tokens.", 6.0)
    page.goto(BASE + "/#/c/brief"); settle(page)
    page.click("[data-action=write-brief]"); page.wait_for_selector(".memo"); page.wait_for_timeout(600)
    shot(page, "brief", "12", "AI weekly brief", "Numbers counted in code, wording written by AI — ready to print.", 5.5)
    page.goto(BASE + "/#/c/sla"); settle(page)
    shot(page, "sla", "13", "SLA tracker", "On-time % per ward. Late items escalate to the zone lead, then the city head.", 5.0)
    # admin
    ctx2 = br.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
    ctx2.add_cookies(cookie)
    page = ctx2.new_page()
    page.goto(BASE + "/#/login"); page.wait_for_selector("#loginForm")
    page.fill("#f-email", AE); page.fill("#f-pw", AP); page.click("#loginForm .btn.big")
    page.wait_for_selector(".cshell"); settle(page)
    shot(page, "city", "14", "Admin: City pulse", "The whole city — all zones, escalations, alerts and coverage.", 6.0)
    page.goto(BASE + "/#/c/officers"); settle(page)
    shot(page, "team", "15", "Team & access", "Create ward teams and zone leads, assign wards, reset or disable access.", 5.5)
    page.goto(BASE + "/#/"); page.wait_for_timeout(1500)
    page.evaluate("document.querySelectorAll('.kv-cap').forEach(e => e.remove()); document.getElementById('helpFab').style.display = ''")
    page.click("#helpFab")
    q = {"en": "How long does a water complaint take?", "ta": "காலக்கெடு எவ்வளவு நாள்?", "hi": "शिकायत कैसे करें"}[LANG]
    page.fill("#helpForm input", q); page.press("#helpForm input", "Enter")
    page.wait_for_selector(".help-log p.bot >> nth=1"); page.wait_for_timeout(500)
    page.evaluate("document.getElementById('helpFab').style.display='none'")
    shot(page, "help", "", "", "", 6.0)
    page.evaluate("document.getElementById('helpPanel').hidden=false")
    card(page, "end", "", {"en": "kural · Live demo → Start live demo", "ta": "குரல் · நேரடி டெமோ → நேரடி டெமோவைத் தொடங்க", "hi": "कुरल · लाइव डेमो → लाइव डेमो शुरू करें"}[LANG], 4.5)
    br.close()

(OUT / "scenes.json").write_text(json.dumps(shots, indent=1))
print(len(shots), "stills")
