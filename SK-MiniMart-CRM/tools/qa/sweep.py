"""Open every menu page as several demo roles on desktop and phone; report console errors, failed requests and sideways scrolling.
Sizes: laptop, two tablets, iPhone, small Android. Also flags content spilling out of cards and buttons under 38px.
Usage: python tools/qa/sweep.py http://localhost:8000"""
import asyncio, sys
from playwright.async_api import async_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ROLES = ["ceo", "cfo", "hr", "it", "exec", "saleshead"]
async def main():
    issues, views = [], 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, tag in [(1440, 900, "desktop"), (1024, 768, "tablet-l"), (820, 1180, "tablet"), (390, 844, "phone"), (360, 740, "android")]:
            for role in ROLES:
                pg = await b.new_page(viewport={"width": w, "height": h})
                pg.on("console", lambda m, r=role, t=tag: issues.append(f"{t}/{r} console: {m.text}") if m.type == "error" else None)
                pg.on("response", lambda resp, r=role, t=tag: issues.append(f"{t}/{r} HTTP {resp.status} {resp.url}") if resp.status >= 400 and "favicon" not in resp.url else None)
                await pg.goto(BASE + "/demo")
                await pg.click(f'form[action="/demo/login/{role}"] button'); await pg.wait_for_load_state()
                hrefs = await pg.eval_on_selector_all("nav#mainnav a[href^='/']", "els => [...new Set(els.map(e => e.getAttribute('href')))]")
                for href in ["/"] + hrefs:
                    if href in ("/search",): continue
                    await pg.goto(BASE + href); views += 1
                    wide = await pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                    if wide > 2: issues.append(f"{tag}/{role} sideways scroll {wide}px on {href}")
                    spill = await pg.evaluate("[...document.querySelectorAll('main .card, main section')].filter(c => c.scrollWidth > c.clientWidth + 2 && getComputedStyle(c).overflowX === 'visible').map(c => (c.querySelector('h2,h1')||{}).textContent || c.className).slice(0,3)")
                    if spill: issues.append(f"{tag}/{role} content spills out of a card on {href}: {spill}")
                    small = await pg.evaluate("[...document.querySelectorAll('main .btn, .tabbar a, .tabbar button')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && r.height < 37; }).map(e => e.textContent.trim().slice(0,20)).slice(0,4)")
                    if small and tag != "desktop": issues.append(f"{tag}/{role} small tap targets on {href}: {small}")
                await pg.close()
        await b.close()
    print(f"{views} page views, {len(issues)} issues")
    for i in issues[:60]: print(" -", i)
asyncio.run(main())
