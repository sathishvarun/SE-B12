"""Makes src/assets/og.png, the 1200x630 picture shown when the site is shared on WhatsApp, LinkedIn or Facebook.
Run once after changing the brand:  python3 make_og.py   (needs: pip install playwright && python -m playwright install chromium)"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

R = Path(__file__).parent
art = json.loads((R / "src/art.json").read_text())
bots = "".join(f'<div class="b">{art["bots"][k]}</div>' for k in ("chat", "voice", "auto", "crm"))
html = f'''<html><head><style>
@font-face{{font-family:O;src:url({(R/"src/fonts/onest-latin-wght-normal.woff2").as_uri()})}}
@font-face{{font-family:F;src:url({(R/"src/fonts/fraunces-latin-600-normal.woff2").as_uri()});font-weight:600}}
body{{margin:0;width:1200px;height:630px;background:#f4efe6;font-family:O;display:flex;align-items:center;padding:0 70px;box-sizing:border-box;gap:40px}}
.l{{flex:1}} .brand{{display:flex;align-items:center;gap:14px}} .brand svg{{width:64px;height:64px}}
.wm{{font:700 40px O;color:#1c231f;letter-spacing:-1px}} .wm span{{color:#d9731a}}
h1{{font:600 64px/1.05 F;color:#1c231f;margin:34px 0 18px;letter-spacing:-1.5px}} h1 em{{font-style:normal;color:#d9731a}}
p{{font-size:24px;color:#545e58;margin:0}} .bots{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.b{{width:150px;height:170px;background:#fffaf1;border:1px solid #ddd2bf;border-radius:24px;display:grid;place-items:center}} .b svg{{width:96px;height:122px}}
</style></head><body><div class="l"><div class="brand">{art["logo"]}<span class="wm"><span>A</span>llyH<span>i</span>ve</span></div>
<h1>Stop doing it by hand.<br><em>Let AI do it.</em></h1><p>AI chatbots · voice agents · CRM · automation<br>Coimbatore · Tamil and English · Free demo</p></div><div class="bots">{bots}</div></body></html>'''
tmp = R / "og_tmp.html"; tmp.write_text(html)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1200, "height": 630}); pg.goto(tmp.as_uri()); pg.wait_for_timeout(400)
    pg.screenshot(path=str(R / "src/assets/og.png")); b.close()
tmp.unlink(); print("src/assets/og.png written")
