# Checks every page in every state (page, phone menu open, Ask panel steps, form errors) for: light boxes on the green page,
# low-contrast text, fields with no visible edge, hidden tick boxes, any personal name, and emails other than info@.
# Run: python3 -m http.server 8000 -d dist  (in another terminal), then  python3 qa/state_qa.py d   and   python3 qa/state_qa.py m
import glob,os,json
from collections import Counter,defaultdict
from playwright.sync_api import sync_playwright
import pathlib; HERE=pathlib.Path(__file__).parent; D=str(HERE.parent/"dist"); JS=(HERE/"state_checks.js").read_text()
pages=[]
for f in glob.glob(D+"/**/index.html",recursive=True):
    if 'http-equiv="refresh"' in open(f).read()[:800]: continue
    p="/"+os.path.relpath(os.path.dirname(f),D).replace(".","").strip("/")+"/"; pages.append(p.replace("//","/"))
res=defaultdict(set)
with sync_playwright() as pw:
  b=pw.chromium.launch()
  import sys
  VPS={"d":{"width":1366,"height":900},"m":{"width":390,"height":844}}
  for vp in [VPS[sys.argv[1]]]:
    pg=b.new_page(viewport=vp)
    for u in sorted(pages):
      for state in ("page","menu","ask","ask2","errors"):
        pg.goto("http://127.0.0.1:8000"+u,wait_until="networkidle"); pg.evaluate("document.querySelectorAll('.rv').forEach(e=>e.classList.add('in'));document.querySelectorAll('.r3').forEach(e=>e.classList.add('in3'));document.querySelectorAll('main details').forEach(d=>d.open=true)"); pg.wait_for_timeout(900)
        if state=="menu":
          if vp["width"]>800: continue
          pg.evaluate("document.querySelectorAll('.menu').forEach(d=>d.open=true)"); pg.wait_for_timeout(300)
        if state=="errors":
          if u not in ("/contact/","/feedback/"): continue
          try: pg.locator("form.lf button[type=submit], form.lf .lf-send").first.click(timeout=3000); pg.wait_for_timeout(700)
          except Exception: res[("errors","no submit")].add(u); continue
        if state=="ask2":
          if u!="/": continue
          try:
            pg.locator(".ask-launch").first.click(timeout=3000); pg.wait_for_timeout(600)
            pg.fill(".ask-panel input[name=first_name]","Priya"); pg.fill(".ask-panel input[name=email]","priya.raman@gmail.com")
            pg.locator(".ask-panel button:has-text('Next')").first.click(); pg.wait_for_timeout(700)
            for x in pg.evaluate(JS): res[("ask-step2@"+str(vp["width"]),x)].add(u)
            pg.locator(".ask-panel button:has-text('Next')").first.click(); pg.wait_for_timeout(700)
          except Exception as e: res[("ask2","flow stopped: "+str(e)[:80])].add(u)
        if state=="ask":
          if u!="/" : continue
          try: pg.locator(".ask-launch").first.click(timeout=3000); pg.wait_for_timeout(800)
          except Exception as e: res[("ask","could not open")].add(u); continue
        for x in pg.evaluate(JS): res[(state+"@"+str(vp["width"]),x)].add(u)
    pg.close()
  b.close()
for (st,x),us in sorted(res.items(),key=lambda k:-len(k[1])): print(len(us),st,x,sorted(us)[:3])
