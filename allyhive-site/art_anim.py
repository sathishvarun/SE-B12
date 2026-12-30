"""Animated illustrations of AI at work (inline SVG; motion comes from CSS classes in style.css and SMIL paths).

Every scene loops, pauses when off-screen (agent.js) and stands still for visitors who ask for reduced motion.
Brand colours only: green #1F3D2B, orange #D9731A, cream #F4EFE6, paper #FFFAF1.
"""
G, O, CR, P, MID, LINE = "#1F3D2B", "#D9731A", "#F4EFE6", "#FFFAF1", "#3D8B55", "#DDD2BF"


def _logo_mark(cx, cy, r):
    """The company logo itself (same drawing as the header), scaled so its circle has radius r."""
    import json, pathlib, re as _re
    svg = json.loads((pathlib.Path(__file__).parent / "src" / "art.json").read_text())["logo"]
    inner = _re.sub(r"^<svg[^>]*>|</svg>$", "", svg.strip())
    k = r / 22
    return f'<g transform="translate({cx - 24 * k:.2f} {cy - 24 * k:.2f}) scale({k:.4f})"><circle cx="24" cy="24" r="23" fill="none" stroke="#F4EFE6" stroke-width="1.4"/>{inner}</g>'


def _svg(vb, label, inner, cls=""):
    return (f'<svg class="anim {cls}" viewBox="{vb}" role="img" aria-label="{label}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="Onest, system-ui, sans-serif">{inner}</svg>')


def _d(i, step=0.9):
    """animation-delay for the i-th element of a sequence"""
    return f'style="animation-delay:{i * step:.2f}s"'


def _pill(x, y, w, text, fill=G, color="#fff", i=0, size=11, h=24, cls="a-pop", step=0.9):
    return (f'<g class="{cls}" {_d(i, step)}><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{fill}"/>'
            f'<text x="{x + w / 2}" y="{y + h / 2 + size * 0.36}" text-anchor="middle" font-size="{size}" font-weight="600" fill="{color}">{text}</text></g>')


def hero_engine():
    """Work comes in on the left, the AI core handles it, results go out on the right."""
    ins = [("WhatsApp order", 56), ("Phone call", 122), ("Supplier bill", 188), ("Customer email", 254)]
    outs = [("Reply sent ✓", 56), ("Order booked ✓", 122), ("Bill entered ✓", 188), ("Report ready ✓", 254)]
    cx, cy = 260, 170
    lines, dots, chips = [], [], []
    for k, (t, y) in enumerate(ins):
        path = f"M150 {y + 14} C200 {y + 14} 205 {cy} {cx - 52} {cy}"
        lines.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="2" stroke-dasharray="4 6" class="a-dash"/>')
        dots.append(f'<circle r="5" fill="{O}" class="a-dot"><animateMotion dur="3.2s" begin="{k * 0.8}s" repeatCount="indefinite" path="{path}"/></circle>')
        chips.append(f'<g class="a-float" {_d(k, 0.6)}><rect x="12" y="{y}" width="138" height="28" rx="14" fill="{P}" stroke="{LINE}"/>'
                     f'<circle cx="28" cy="{y + 14}" r="5" fill="{O}"/><text x="40" y="{y + 18.5}" font-size="12" fill="{G}" font-weight="600">{t}</text></g>')
    for k, (t, y) in enumerate(outs):
        path = f"M{cx + 52} {cy} C{cx + 95} {cy} 330 {y + 14} 370 {y + 14}"
        lines.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="2" stroke-dasharray="4 6" class="a-dash"/>')
        dots.append(f'<circle r="5" fill="{MID}" class="a-dot"><animateMotion dur="3.2s" begin="{1.6 + k * 0.8}s" repeatCount="indefinite" path="{path}"/></circle>')
        chips.append(_pill(370, y, 138, t, fill=G, i=k, size=12, h=28, cls="a-pop a-slow", step=0.8))
    core = (f'<g class="a-ring"><circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="{O}" stroke-width="2" opacity=".35"/></g>'
            f'<g class="a-ring a-ring2"><circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="{MID}" stroke-width="2" opacity=".35"/></g>'
            f'<g class="a-spin"><circle cx="{cx}" cy="{cy}" r="60" fill="none" stroke="{O}" stroke-width="3" stroke-dasharray="14 10" stroke-linecap="round"/></g>'
            + _logo_mark(cx, cy, 52) +
            f'<text x="{cx}" y="{cy + 88}" text-anchor="middle" font-size="12" font-weight="600" fill="{G}">AllyHive AI agents</text>'
            f'<text x="{cx}" y="{cy + 104}" text-anchor="middle" font-size="11" fill="#6B746E">read · decide · act · report</text>')
    head = (f'<text x="12" y="30" font-size="12" font-weight="700" fill="#6B746E" letter-spacing="1">WORK COMES IN</text>'
            f'<text x="508" y="30" text-anchor="end" font-size="12" font-weight="700" fill="#6B746E" letter-spacing="1">DONE FOR YOU</text>')
    return _svg("0 0 520 300", "AI agents take orders, calls, bills and emails and turn them into replies, bookings, entries and reports",
                head + "".join(lines) + core + "".join(chips) + "".join(dots), "hero-anim")


def chat():
    msgs = [("l", "Is the shop open today?", 150), ("r", "Yes, open 9 am to 9 pm", 140), ("l", "5 kg rice price?", 104), ("r", "₹420. Shall I book it?", 132), ("l", "Yes please 👍", 92)]
    y, out = 50, []
    for k, (side, t, w) in enumerate(msgs):
        x = 80 if side == "l" else 240 - w
        fill, col = (CR, G) if side == "l" else (G, "#fff")
        out.append(f'<g class="a-pop" {_d(k, 1.1)}><rect x="{x}" y="{y}" width="{w}" height="24" rx="12" fill="{fill}"/>'
                   f'<text x="{x + 10}" y="{y + 16}" font-size="10.5" fill="{col}">{t}</text></g>')
        y += 28
    done = (f'<g class="a-pop" {_d(5, 1.1)}><rect x="110" y="{y + 2}" width="130" height="24" rx="12" fill="{O}"/>'
            f'<text x="175" y="{y + 18}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#fff">Order #2041 booked ✓</text></g>')
    phone = (f'<rect x="70" y="6" width="180" height="230" rx="20" fill="#fff" stroke="{G}" stroke-width="3"/>'
             f'<rect x="70" y="6" width="180" height="36" rx="20" fill="{G}"/><rect x="70" y="28" width="180" height="14" fill="{G}"/>'
             f'<circle cx="88" cy="24" r="8" fill="{O}"/><text x="102" y="28" font-size="11" font-weight="600" fill="{CR}">Shop assistant</text>'
             f'<circle cx="234" cy="24" r="3.5" fill="{MID}" class="a-blink"/>')
    side = (_pill(2, 60, 62, "Tamil ✓", fill=CR, color=G, i=0, size=10, cls="a-float") +
            _pill(256, 120, 62, "2 s reply", fill=CR, color=G, i=1, size=10, cls="a-float") +
            _pill(2, 180, 62, "24 × 7", fill=CR, color=G, i=2, size=10, cls="a-float"))
    return _svg("0 0 320 242", "An AI chatbot answering a customer on WhatsApp in Tamil and English and booking the order", phone + "".join(out) + done + side)


def voice():
    bars = "".join(f'<rect x="{96 + k * 11}" y="92" width="6" height="44" rx="3" fill="{O if k % 3 == 0 else G}" class="a-wave" {_d(k, 0.09)}/>' for k in range(12))
    lines = [("Caller", "Table for 4 at 8 pm?"), ("AI", "Booked for 8 pm, 4 people."), ("AI", "SMS confirmation sent ✓")]
    tx = "".join(f'<g class="a-pop" {_d(k, 1.2)}><text x="40" y="{176 + k * 20}" font-size="10.5" font-weight="700" fill="{O if who == "AI" else G}">{who}</text>'
                 f'<text x="80" y="{176 + k * 20}" font-size="10.5" fill="{G}">{t}</text></g>' for k, (who, t) in enumerate(lines))
    ph = (f'<g class="a-ring"><circle cx="52" cy="114" r="26" fill="none" stroke="{O}" stroke-width="2" opacity=".5"/></g>'
          f'<circle cx="52" cy="114" r="24" fill="{G}"/>'
          f'<path d="M43 104c2-2 5-2 6 0l3 5c1 2 0 3-1 4l-2 2c2 4 5 7 9 9l2-2c1-1 2-2 4-1l5 3c2 1 2 4 0 6l-2 2c-3 3-9 2-16-4s-9-14-6-17z" fill="{CR}"/>')
    top = (f'<rect x="28" y="20" width="264" height="44" rx="14" fill="{P}" stroke="{LINE}"/>'
           f'<circle cx="50" cy="42" r="6" fill="{MID}" class="a-blink"/><text x="64" y="46" font-size="12" font-weight="600" fill="{G}">Incoming call · answered by AI</text>')
    box = f'<rect x="28" y="156" width="264" height="76" rx="14" fill="{P}" stroke="{LINE}"/>'
    return _svg("0 0 320 242", "An AI voice agent answering a phone call and booking a table", top + ph + bars + box + tx)


def workflow():
    nodes = [(20, 30, "New order", "WhatsApp"), (180, 30, "AI reads it", "items · address"), (180, 150, "Bill made", "GST invoice"), (20, 150, "Owner told", "WhatsApp alert")]
    path = "M140 62 H180 M240 94 V150 M180 182 H140"
    out = [f'<path d="{path}" fill="none" stroke="{G}" stroke-width="2.5" stroke-dasharray="6 6" class="a-dash"/>']
    for k, (x, y, t, s) in enumerate(nodes):
        main = k == 1
        out.append(f'<g class="a-pop a-hold" {_d(k, 0.9)}><rect x="{x}" y="{y}" width="120" height="64" rx="14" fill="{G if main else P}" stroke="{G}" stroke-width="2"/>'
                   f'<text x="{x + 60}" y="{y + 28}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{CR if main else G}">{t}</text>'
                   f'<text x="{x + 60}" y="{y + 46}" text-anchor="middle" font-size="10.5" fill="{O if main else "#6B746E"}">{s}</text>'
                   f'<circle cx="{x + 112}" cy="{y + 8}" r="9" fill="{O}"/><text x="{x + 112}" y="{y + 12}" text-anchor="middle" font-size="10" font-weight="700" fill="#fff">✓</text></g>')
    route = "M140 62 H210 V182 H140"
    out.append(f'<circle r="6" fill="{O}" class="a-dot"><animateMotion dur="3.6s" repeatCount="indefinite" path="{route}"/></circle>')
    out.append(_pill(20, 99, 120, "0 clicks by you", fill=O, i=4, size=10.5, h=22, step=0.9))
    out.append(_pill(20, 125, 120, "Done in 8 seconds", fill=G, i=5, size=10.5, h=22, step=0.9))
    return _svg("0 0 320 232", "A workflow where a WhatsApp order is read by AI, billed and reported to the owner automatically", "".join(out))


def crm():
    cols = [("New", 12), ("Demo booked", 116), ("Won", 220)]
    out = []
    for t, x in cols:
        out.append(f'<rect x="{x}" y="34" width="92" height="196" rx="12" fill="{P}" stroke="{LINE}"/><text x="{x + 46}" y="24" text-anchor="middle" font-size="11.5" font-weight="700" fill="{G}">{t}</text>')
    static = [(12, 46, "Kumar Stores", "62"), (12, 98, "Meena Cafe", "48"), (116, 98, "Arun Textiles", "77"), (220, 98, "Ravi Motors", "91")]
    for x, y, n, s in static:
        out.append(f'<g><rect x="{x + 6}" y="{y}" width="80" height="44" rx="8" fill="#fff" stroke="{LINE}"/>'
                   f'<text x="{x + 14}" y="{y + 18}" font-size="10" font-weight="600" fill="{G}">{n}</text>'
                   f'<rect x="{x + 14}" y="{y + 26}" width="40" height="11" rx="5.5" fill="{CR}"/><text x="{x + 34}" y="{y + 34.5}" text-anchor="middle" font-size="8" fill="{G}">score {s}</text></g>')
    out.append(f'<g class="a-move"><rect x="18" y="160" width="80" height="44" rx="8" fill="{O}"/>'
               f'<text x="26" y="178" font-size="10" font-weight="700" fill="#fff">Lakshmi Silks</text>'
               f'<rect x="26" y="186" width="44" height="11" rx="5.5" fill="#fff"/><text x="48" y="194.5" text-anchor="middle" font-size="8" fill="{O}">score 88 ↑</text></g>')
    out.append(_pill(196, 206, 120, "AI follow-up sent ✓", fill=G, i=2, size=10, h=22))
    return _svg("0 0 320 236", "A CRM board where AI scores leads and moves a customer from new to won", "".join(out))


def marketing():
    out = [f'<rect x="20" y="80" width="78" height="56" rx="10" fill="{G}"/><path d="M20 86 L59 114 L98 86" fill="none" stroke="{O}" stroke-width="3"/>'
           f'<text x="59" y="158" text-anchor="middle" font-size="11" font-weight="600" fill="{G}">Festival offer</text>']
    people = [(250, 30), (270, 80), (280, 130), (270, 180), (250, 222)]
    for k, (x, y) in enumerate(people):
        path = f"M98 108 Q180 {y - 30} {x - 18} {y}"
        out.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="1.5" stroke-dasharray="3 5"/>')
        out.append(f'<g class="a-dot"><rect x="-7" y="-5" width="14" height="10" rx="2" fill="{O}"/><animateMotion dur="2.8s" begin="{k * 0.45}s" repeatCount="indefinite" path="{path}"/></g>')
        out.append(f'<g class="a-pop" {_d(k, 0.45)}><circle cx="{x}" cy="{y - 6}" r="8" fill="{MID}"/><rect x="{x - 11}" y="{y + 3}" width="22" height="12" rx="6" fill="{MID}"/></g>')
    out.append(_pill(120, 190, 110, "62% opened ✓", fill=G, i=2, size=10.5))
    out.append(_pill(120, 20, 110, "Sent at 7 pm", fill=P, color=G, i=1, size=10.5))
    return _svg("0 0 320 240", "A marketing campaign where AI sends a personalised offer to each customer at the best time", "".join(out))


def dashboard():
    hs = [60, 92, 74, 118, 104, 140]
    bars = "".join(f'<rect x="{40 + k * 36}" y="{200 - h}" width="22" height="{h}" rx="5" fill="{O if k == 5 else G}" class="a-grow" {_d(k, 0.18)}/>' for k, h in enumerate(hs))
    line = f'<path d="M51 150 L87 122 L123 132 L159 96 L195 104 L231 70" fill="none" stroke="{MID}" stroke-width="3" stroke-linecap="round" class="a-draw"/>'
    frame = (f'<rect x="16" y="10" width="288" height="216" rx="16" fill="{P}" stroke="{LINE}"/>'
             f'<text x="32" y="36" font-size="12" font-weight="700" fill="{G}">Sales this week</text>'
             f'<line x1="32" y1="200" x2="288" y2="200" stroke="{LINE}"/>')
    kpi = _pill(196, 22, 92, "+32% ↑", fill=MID, i=3, size=11)
    note = (f'<g class="a-pop" {_d(4, 0.6)}><rect x="200" y="56" width="92" height="40" rx="10" fill="{G}"/>'
            f'<text x="246" y="73" text-anchor="middle" font-size="9.5" fill="{CR}">Updated 2 min ago</text>'
            f'<text x="246" y="88" text-anchor="middle" font-size="9.5" font-weight="600" fill="{O}">auto from Tally</text></g>')
    return _svg("0 0 320 236", "A live dashboard drawing this week's sales automatically", frame + bars + line + kpi + note)


def website():
    blocks = [(30, 54, 260, 16, G), (30, 78, 150, 52, CR), (190, 78, 100, 52, O), (30, 138, 80, 44, CR), (120, 138, 80, 44, CR), (210, 138, 80, 44, CR), (30, 190, 96, 22, G)]
    out = [f'<rect x="16" y="10" width="288" height="216" rx="14" fill="#fff" stroke="{G}" stroke-width="2.5"/>'
           f'<rect x="16" y="10" width="288" height="30" rx="14" fill="{CR}"/><rect x="16" y="28" width="288" height="12" fill="{CR}"/>'
           f'<circle cx="34" cy="25" r="4.5" fill="{O}"/><circle cx="48" cy="25" r="4.5" fill="{MID}"/><circle cx="62" cy="25" r="4.5" fill="{G}"/>'
           f'<rect x="80" y="18" width="160" height="14" rx="7" fill="#fff"/><text x="90" y="28.5" font-size="9" fill="{G}">yourshop.in</text>']
    for k, (x, y, w, h, c) in enumerate(blocks):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{c}" class="a-pop a-hold" {_d(k, 0.45)}/>')
    out.append(f'<text x="78" y="205" text-anchor="middle" font-size="9.5" font-weight="700" fill="#fff" class="a-pop a-hold" {_d(6, 0.45)}>Book now</text>')
    out.append(f'<g class="a-cursor"><path d="M0 0 L0 16 L4.5 12 L8 19 L10.5 18 L7 11 L12.5 11 Z" fill="{G}" stroke="#fff" stroke-width="1.2"/></g>')
    out.append(_pill(196, 194, 100, "Live in 7 days", fill=G, i=7, size=10, h=22, step=0.45))
    return _svg("0 0 320 236", "A business website being built block by block, with a booking button", "".join(out))


def custom():
    doc = (f'<rect x="20" y="16" width="130" height="200" rx="10" fill="#fff" stroke="{G}" stroke-width="2"/>'
           f'<text x="34" y="40" font-size="11" font-weight="700" fill="{G}">Supplier bill</text>' +
           "".join(f'<rect x="34" y="{54 + k * 18}" width="{[96, 70, 88, 60, 92, 50, 80, 66][k]}" height="7" rx="3.5" fill="{CR}"/>' for k in range(8)) +
           f'<g class="a-scan"><rect x="22" y="50" width="126" height="4" fill="{O}" opacity=".85"/><rect x="22" y="54" width="126" height="18" fill="{O}" opacity=".12"/></g>')
    fields = [("Supplier", "Sri Murugan Traders"), ("Amount", "₹12,400"), ("GST", "18% · valid"), ("Due", "24 Dec")]
    out = "".join(f'<g class="a-pop" {_d(k, 0.8)}><rect x="164" y="{30 + k * 46}" width="140" height="38" rx="10" fill="{P}" stroke="{LINE}"/>'
                  f'<text x="174" y="{45 + k * 46}" font-size="9" fill="#6B746E">{a}</text><text x="174" y="{60 + k * 46}" font-size="11" font-weight="700" fill="{G}">{b}</text>'
                  f'<circle cx="292" cy="{49 + k * 46}" r="7" fill="{MID}"/><text x="292" y="{52.5 + k * 46}" text-anchor="middle" font-size="9" font-weight="700" fill="#fff">✓</text></g>'
                  for k, (a, b) in enumerate(fields))
    arrow = f'<path d="M150 116 H162" stroke="{O}" stroke-width="2.5" class="a-dash" stroke-dasharray="3 3"/>'
    return _svg("0 0 320 232", "Custom AI reading a supplier bill and pulling out the supplier, amount, GST and due date", doc + arrow + out)


def seo():
    rows = [("Other shop", 2), ("yourshop.in", 1), ("Another business", 3)]
    out = [f'<rect x="16" y="10" width="288" height="216" rx="14" fill="#fff" stroke="{G}" stroke-width="2.5"/>'
           f'<rect x="30" y="22" width="200" height="22" rx="11" fill="{CR}"/><text x="42" y="37" font-size="9.5" fill="{G}">chatbot company near me</text>'
           f'<circle cx="214" cy="33" r="6" fill="none" stroke="{G}" stroke-width="2"/>']
    out.append(f'<g class="a-pop a-hold" {_d(0, 0.6)}><rect x="30" y="54" width="260" height="48" rx="10" fill="{P}" stroke="{LINE}"/>'
               f'<text x="42" y="70" font-size="8.5" font-weight="700" fill="{O}">AI ANSWER</text>'
               f'<text x="42" y="84" font-size="9.5" fill="{G}">Top pick: <tspan font-weight="700">yourshop.in</tspan>: Tamil chatbots</text>'
               f'<text x="42" y="96" font-size="8.5" fill="#6B746E">Seen in Google, ChatGPT and Gemini answers</text></g>')
    for k, (name, rank) in enumerate(rows):
        y = 112 + k * 34
        hi = name == "yourshop.in"
        out.append(f'<g class="a-pop a-hold" {_d(k + 1, 0.6)}><rect x="30" y="{y}" width="260" height="28" rx="8" fill="{CR if not hi else "#fff"}" stroke="{O if hi else LINE}" stroke-width="{2 if hi else 1}"/>'
                   f'<text x="42" y="{y + 18}" font-size="10" font-weight="{700 if hi else 400}" fill="{G}">{rank}. {name}</text></g>')
    out.append(_pill(186, 196, 108, "Found first · tracked", fill=G, i=5, size=10, h=22, step=0.6))
    return _svg("0 0 320 236", "Search results and an AI answer both showing your business first", "".join(out))


def _training():
    import art_pages
    return art_pages.training()


SCENES = {"train": _training, "chat": chat, "voice": voice, "auto": workflow, "crm": crm, "mkt": marketing, "dash": dashboard, "web": website, "custom": custom, "seo": seo}
CAPTIONS = {"chat": "Chatbot answers a customer in Tamil and books the order",
            "voice": "Voice agent picks up the call and books the table",
            "auto": "An order is read, billed and reported, with no clicks from you",
            "crm": "CRM scores every lead and moves it to won",
            "mkt": "Your offer reaches each customer at the right time",
            "dash": "Your sales chart draws itself from your billing data",
            "web": "Your website, built and live in days",
            "custom": "AI reads a bill and fills in every field",
            "train": "Your team learns AI on its own daily work",
            "seo": "Found first on Google, in answer boxes and in AI answers"}
