"""One animated banner picture per kind of page, so no two sections of the site share the same picture.

Same drawing rules as art_anim: brand colours, a 520x300 card, motion from the a-* CSS classes and SMIL paths.
"""
import html
import re

from art_anim import G, O, CR, P, MID, LINE, _logo_mark, _svg, _d, _pill

GREY = "#6B746E"


def _t(s):
    return html.escape(s, quote=False)


def _head(left, right=""):
    out = f'<text x="14" y="28" font-size="12" font-weight="700" fill="{GREY}" letter-spacing="1">{_t(left.upper())}</text>'
    if right:
        out += f'<text x="506" y="28" text-anchor="end" font-size="12" font-weight="700" fill="{GREY}" letter-spacing="1">{_t(right.upper())}</text>'
    return out


def _core(cx, cy, r=40, label=None):
    out = (f'<g class="a-ring"><circle cx="{cx}" cy="{cy}" r="{r + 18}" fill="none" stroke="{O}" stroke-width="2" opacity=".35"/></g>'
           f'<g class="a-spin"><circle cx="{cx}" cy="{cy}" r="{r + 8}" fill="none" stroke="{O}" stroke-width="2.5" stroke-dasharray="12 9" stroke-linecap="round"/></g>'
           + _logo_mark(cx, cy, r))
    if label:
        out += f'<text x="{cx}" y="{cy + r + 34}" text-anchor="middle" font-size="12" font-weight="700" fill="{G}">{_t(label)}</text>'
    return out


def _tick(x, y, i=0, step=0.8):
    return (f'<g class="a-pop" {_d(i, step)}><circle cx="{x}" cy="{y}" r="9" fill="{MID}"/>'
            f'<path d="M{x - 4} {y} l3 3 l5 -6" stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round"/></g>')


# ---------------------------------------------------------------- services hub
def services():
    names = ["AI chatbots", "Voice agents", "Workflows", "CRM & ERP", "Marketing", "Dashboards", "Websites", "Custom AI", "AI training"]
    out = [_head("Nine AI services", "Run for you")]
    for k, n in enumerate(names):
        col, row = k % 3, k // 3
        x, y = 22 + col * 164, 50 + row * 80
        out.append(f'<g class="a-pop" {_d(k, 0.45)}><rect x="{x}" y="{y}" width="150" height="66" rx="14" fill="{P}" stroke="{LINE}"/>'
                   f'<rect x="{x + 12}" y="{y + 14}" width="26" height="26" rx="8" fill="{G}"/>'
                   f'<text x="{x + 25}" y="{y + 31}" text-anchor="middle" font-size="11" font-weight="700" fill="{CR}">{k + 1}</text>'
                   f'<text x="{x + 46}" y="{y + 32}" font-size="12.5" font-weight="700" fill="{G}">{_t(n)}</text>'
                   f'<rect x="{x + 12}" y="{y + 48}" width="{60 + (k * 13) % 60}" height="5" rx="2.5" fill="{O}" opacity=".55"/></g>')
    out.append(f'<circle r="6" fill="{O}" class="a-dot"><animateMotion dur="6s" repeatCount="indefinite" path="M24 123 H496 M496 203 H24"/></circle>')
    return _svg("0 0 520 300", "Nine AllyHive AI services lighting up one after another", "".join(out))


# ---------------------------------------------------------------- industries
INDUSTRIES = [("restaurants", "Restaurants", ["Table booked on WhatsApp", "Phone order taken", "Review answered"]),
              ("clinics", "Clinics", ["Appointment booked", "Reminder sent", "Report shared"]),
              ("retail", "Retail", ["Low stock alert", "Supplier order placed", "Credit reminder sent"]),
              ("manufacturing", "Factories", ["Machine hours logged", "Job card updated", "Daily report sent"]),
              ("real-estate", "Real estate", ["Enquiry answered", "Site visit booked", "Lead followed up"]),
              ("education", "Schools", ["Admission enquiry answered", "Fee reminder sent", "Parent update sent"])]


def industries(focus=None):
    cx, cy = 150, 160
    out = [_head("Industries", "Done by AI" if focus else "")]
    for k, (slug, name, _) in enumerate(INDUSTRIES):
        import math
        a = -math.pi / 2 + k * math.pi / 3
        x, y = cx + 108 * math.cos(a), cy + 100 * math.sin(a)
        on = slug == focus
        out.append(f'<path d="M{cx} {cy} L{x:.0f} {y:.0f}" stroke="{O if on else LINE}" stroke-width="{2.5 if on else 1.5}" stroke-dasharray="4 5" class="a-dash"/>')
        out.append(f'<g class="{"a-float" if not on else "a-pop a-hold"}" {_d(k, 0.5)}><rect x="{x - 46:.0f}" y="{y - 14:.0f}" width="92" height="28" rx="14" '
                   f'fill="{O if on else P}" stroke="{O if on else LINE}"/><text x="{x:.0f}" y="{y + 4.5:.0f}" text-anchor="middle" font-size="11.5" font-weight="700" '
                   f'fill="{"#fff" if on else G}">{_t(name)}</text></g>')
    out.append(_core(cx, cy, 34))
    tasks = next((t for s, _, t in INDUSTRIES if s == focus), ["Calls and chats answered", "Orders and bookings taken", "Reports every morning"])
    for k, t in enumerate(tasks):
        y = 70 + k * 64
        out.append(f'<g class="a-pop" {_d(k + 1, 0.9)}><rect x="300" y="{y}" width="206" height="46" rx="12" fill="{P}" stroke="{LINE}"/>'
                   f'<text x="316" y="{y + 28}" font-size="12" font-weight="700" fill="{G}">{_t(t)}</text></g>')
        out.append(_tick(492, y + 23, k + 1, 0.9))
    return _svg("0 0 520 300", "AllyHive AI agents at work across industries" + (f", with {focus.replace('-', ' ')} highlighted" if focus else ""), "".join(out))


# ---------------------------------------------------------------- AI Course
def course():
    mods = ["Generative AI and automation", "Agentic AI products", "AI product building", "Deployment and DevOps", "Launch and lifecycle"]
    out = [_head("8-week AI Course", "Build and launch"),
           f'<rect x="14" y="42" width="320" height="214" rx="14" fill="#fff" stroke="{G}" stroke-width="2"/>']
    for k, m in enumerate(mods):
        y = 58 + k * 34
        out.append(f'<g class="a-pop" {_d(k, 0.7)}><rect x="28" y="{y}" width="292" height="26" rx="8" fill="{P}" stroke="{LINE}"/>'
                   f'<text x="40" y="{y + 17.5}" font-size="11.5" font-weight="700" fill="{O}">{k + 1}</text>'
                   f'<text x="58" y="{y + 17.5}" font-size="11.5" font-weight="600" fill="{G}">{_t(m)}</text></g>')
        out.append(_tick(306, y + 13, k, 0.7))
    out.append(f'<rect x="28" y="232" width="292" height="10" rx="5" fill="{CR}"/>'
               f'<rect x="28" y="232" width="292" height="10" rx="5" fill="{O}" class="a-grow" style="transform-origin:left;transform-box:fill-box"/>')
    for k, n in enumerate(["Product 1", "Product 2", "Product 3"]):
        y = 60 + k * 64
        out.append(f'<g class="a-pop" {_d(k + 5, 0.6)}><rect x="352" y="{y}" width="154" height="48" rx="12" fill="{G}"/>'
                   f'<text x="368" y="{y + 21}" font-size="11" fill="{CR}">{n}</text><text x="368" y="{y + 37}" font-size="12" font-weight="700" fill="#FFB36B">Live with a demo</text></g>')
    out.append(_pill(352, 252, 154, "Weeks 6 to 8: launch", fill=O, i=8, size=11, h=26, step=0.6))
    return _svg("0 0 520 300", "Five course topics ticking off one by one, then three AI products going live", "".join(out))


# ---------------------------------------------------------------- AI training service
def training():
    out = [f'<rect x="0" y="0" width="520" height="300" rx="18" fill="{CR}"/>', _head("Team AI training", "Skills in use"),
           f'<rect x="150" y="44" width="220" height="120" rx="12" fill="{G}"/>'
           f'<text x="166" y="70" font-size="12" font-weight="700" fill="#FFB36B">Today&#39;s session</text>']
    for k, t in enumerate(["Prompts that work", "Automate a report", "Use AI safely"]):
        out.append(f'<g class="a-pop" {_d(k, 0.8)}><text x="166" y="{96 + k * 22}" font-size="12" fill="{CR}">{k + 1}. {_t(t)}</text></g>')
    for k, x in enumerate([96, 182, 268, 354, 440]):
        out.append(f'<g class="a-float" {_d(k, 0.5)}><circle cx="{x - 10}" cy="212" r="16" fill="{P}" stroke="{LINE}"/>'
                   f'<circle cx="{x - 10}" cy="207" r="6" fill="{G}"/><path d="M{x - 21} 222 q11 -10 22 0" fill="{G}"/>'
                   f'<rect x="{x - 38}" y="236" width="56" height="8" rx="4" fill="{O if k % 2 == 0 else MID}" class="a-grow" style="transform-origin:left;transform-box:fill-box"/></g>')
    out.append(f'<path d="M260 164 V190" stroke="{O}" stroke-width="2" stroke-dasharray="3 4" class="a-dash"/>')
    out.append(_pill(392, 60, 116, "Hands-on ✓", fill=MID, i=3, size=11, h=26, step=0.8))
    out.append(_pill(392, 98, 116, "Your own work ✓", fill=MID, i=4, size=11, h=26, step=0.8))
    out.append(_pill(14, 60, 120, "Online or on site", fill=P, color=G, i=1, size=11, h=26, step=0.8))
    return _svg("0 0 520 300", "A trainer leads a hands-on AI session while each team member's skill bar grows", "".join(out))


# ---------------------------------------------------------------- pricing
def pricing():
    out = [_head("Your written quote", "Before any work"),
           f'<g class="a-float"><rect x="70" y="42" width="300" height="230" rx="14" fill="#fff" stroke="{G}" stroke-width="2"/></g>',
           f'<text x="92" y="72" font-size="14" font-weight="700" fill="{G}">Quote for your business</text>'
           f'<rect x="92" y="82" width="120" height="6" rx="3" fill="{CR}"/>']
    rows = [("One-time setup", "Fixed"), ("Monthly AI service plan", "Ongoing"), ("Usage at cost", "Actuals")]
    for k, (a, b) in enumerate(rows):
        y = 104 + k * 44
        out.append(f'<g class="a-pop" {_d(k, 0.8)}><rect x="92" y="{y}" width="256" height="34" rx="9" fill="{P}" stroke="{LINE}"/>'
                   f'<text x="106" y="{y + 21}" font-size="12" font-weight="700" fill="{G}">{_t(a)}</text>'
                   f'<text x="334" y="{y + 21}" text-anchor="end" font-size="11" fill="{GREY}">{_t(b)}</text></g>')
    out.append(f'<g class="a-pop" {_d(3, 0.8)}><g transform="rotate(-10 462 160)"><circle cx="462" cy="160" r="40" fill="{P}" stroke="{O}" stroke-width="3"/>'
               f'<text x="462" y="157" text-anchor="middle" font-size="10.5" font-weight="700" fill="{O}">NO HIDDEN</text>'
               f'<text x="462" y="171" text-anchor="middle" font-size="10.5" font-weight="700" fill="{O}">CHARGES</text></g></g>')
    out.append(_pill(92, 242, 150, "Free demo first ✓", fill=MID, i=4, size=11, h=26, step=0.8))
    return _svg("0 0 520 300", "A written quote filling in: one-time setup, monthly plan and usage at cost, stamped no hidden charges", "".join(out))


# ---------------------------------------------------------------- resources and guides
def guides(title=None):
    out = [_head("Free guides", "Read in minutes")]
    for k, (dx, rot) in enumerate([(-40, -8), (-20, -4)]):
        out.append(f'<rect x="{150 + dx}" y="56" width="220" height="200" rx="12" fill="{P}" stroke="{LINE}" transform="rotate({rot} 260 156)"/>')
    out.append(f'<g class="a-float"><rect x="150" y="50" width="220" height="210" rx="12" fill="#fff" stroke="{G}" stroke-width="2"/>'
               f'<rect x="150" y="50" width="220" height="40" rx="12" fill="{G}"/><rect x="150" y="76" width="220" height="14" fill="{G}"/>'
               f'<text x="166" y="76" font-size="12" font-weight="700" fill="#FFB36B">AllyHive guide</text></g>')
    words = (title or "Is this task worth automating?").split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) > 26 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    for k, ln in enumerate(lines[:3]):
        out.append(f'<text x="166" y="{114 + k * 18}" font-size="13" font-weight="700" fill="{G}">{_t(ln)}</text>')
    for k in range(4):
        out.append(f'<rect x="166" y="{176 + k * 14}" width="{[170, 150, 176, 110][k]}" height="6" rx="3" fill="{CR}"/>')
    out.append(f'<g class="a-scan"><rect x="152" y="172" width="216" height="3" fill="{O}" opacity=".8"/></g>')
    out.append(_pill(392, 70, 116, "Checklist ✓", fill=MID, i=1, size=11, h=26))
    out.append(_pill(392, 110, 116, "Real examples ✓", fill=MID, i=2, size=11, h=26))
    out.append(_pill(392, 150, 116, "Free PDF", fill=O, i=3, size=11, h=26))
    out.append(_pill(14, 70, 112, "No sign-up", fill=P, color=G, i=0, size=11, h=26))
    return _svg("0 0 520 300", "An AllyHive guide being read" + (f": {title}" if title else ""), "".join(out))


# ---------------------------------------------------------------- about
def about():
    import math
    steps = ["Plan", "Build", "Test", "Launch", "Run", "Improve"]
    cx, cy = 260, 164
    out = [_head("How we work", "Every project")]

    def hexp(x, y, r):
        return " ".join(f"{x + r * math.cos(math.pi / 6 + i * math.pi / 3):.1f},{y + r * math.sin(math.pi / 6 + i * math.pi / 3):.1f}" for i in range(6))
    for k, s in enumerate(steps):
        a = -math.pi / 2 + k * math.pi / 3
        x, y = cx + 118 * math.cos(a), cy + 104 * math.sin(a)
        out.append(f'<g class="a-pop a-hold" {_d(k, 0.7)}><polygon points="{hexp(x, y, 40)}" fill="{P}" stroke="{O}" stroke-width="2"/>'
                   f'<text x="{x:.0f}" y="{y - 2:.0f}" text-anchor="middle" font-size="10" font-weight="700" fill="{O}">0{k + 1}</text>'
                   f'<text x="{x:.0f}" y="{y + 13:.0f}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{G}">{s}</text></g>')
    out.append(f'<circle r="6" fill="{O}" class="a-dot"><animateMotion dur="8.4s" repeatCount="indefinite" '
               f'path="M{cx} {cy - 104} L{cx + 102} {cy - 52} L{cx + 102} {cy + 52} L{cx} {cy + 104} L{cx - 102} {cy + 52} L{cx - 102} {cy - 52} Z"/></circle>')
    out.append(f'<polygon points="{hexp(cx, cy, 48)}" fill="{G}"/>' + _logo_mark(cx, cy, 34))
    return _svg("0 0 520 300", "The AllyHive way of working: plan, build, test, launch, run and improve, in a honeycomb", "".join(out))


# ---------------------------------------------------------------- FAQ
def faq():
    qa = [("How long does setup take?", "Most AI agents go live in 1 to 3 weeks."),
          ("Is my data safe?", "It stays on secure servers, only for you."),
          ("Can it speak Tamil?", "Yes, Tamil and English, typed or spoken.")]
    out = [_head("Your questions", "Answered")]
    for k, (q, a) in enumerate(qa):
        y = 46 + k * 84
        out.append(f'<g class="a-pop" {_d(k * 2, 0.6)}><rect x="14" y="{y}" width="250" height="32" rx="16" fill="{P}" stroke="{LINE}"/>'
                   f'<circle cx="34" cy="{y + 16}" r="10" fill="{O}"/><text x="34" y="{y + 20.5}" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">?</text>'
                   f'<text x="52" y="{y + 20.5}" font-size="12" font-weight="600" fill="{G}">{_t(q)}</text></g>')
        out.append(f'<g class="a-pop" {_d(k * 2 + 1, 0.6)}><rect x="200" y="{y + 38}" width="306" height="32" rx="16" fill="{G}"/>'
                   f'<text x="220" y="{y + 58.5}" font-size="12" fill="{CR}">{_t(a)}</text></g>')
    return _svg("0 0 520 300", "Common questions about AllyHive AI agents appearing with their answers", "".join(out))


# ---------------------------------------------------------------- contact
def contact():
    cx, cy = 340, 160
    chans = [("WhatsApp", "+91 76039 60020", 54), ("Call", "Mon to Fri, 9 to 6", 118), ("Email", "info@allyhive.in", 182), ("Office", "Coimbatore", 246)]
    out = [_head("Reach us", "")]
    for k, (a, b, y) in enumerate(chans):
        path = f"M228 {y + 14} C270 {y + 14} 270 {cy} {cx - 50} {cy}"
        out.append(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="2" stroke-dasharray="4 6" class="a-dash"/>')
        out.append(f'<circle r="5" fill="{O}"><animateMotion dur="3s" begin="{k * 0.75}s" repeatCount="indefinite" path="{path}"/></circle>')
        out.append(f'<g class="a-float" {_d(k, 0.6)}><rect x="14" y="{y}" width="214" height="30" rx="15" fill="{P}" stroke="{LINE}"/>'
                   f'<circle cx="32" cy="{y + 15}" r="7" fill="{MID if k == 0 else O}"/>'
                   f'<text x="46" y="{y + 19.5}" font-size="12" font-weight="700" fill="{G}">{a}</text>'
                   f'<text x="218" y="{y + 19.5}" text-anchor="end" font-size="10.5" fill="{GREY}">{_t(b)}</text></g>')
    out.append(_core(cx, cy, 38, "AllyHive team"))
    out.append(_pill(400, 56, 108, "Free demo", fill=O, i=1, size=11.5, h=26))
    out.append(_pill(400, 246, 108, "Reply on WhatsApp", fill=MID, i=2, size=10.5, h=26))
    return _svg("0 0 520 300", "WhatsApp, phone, email and office all reaching the AllyHive team", "".join(out))


# ---------------------------------------------------------------- legal and policy pages
LEGAL_ITEMS = {
    "/privacy-policy/": ("Privacy policy", ["DPDP Act 2023", "Only what is needed", "Your rights", "Grievance contact"]),
    "/terms/": ("Terms of service", ["Fixed written quote", "You own your data", "Trademark and brand use", "Indian law"]),
    "/cookie-policy/": ("Cookie policy", ["No tracking cookies", "No ads", "Only what the site needs", "Your browser, your choice"]),
    "/refund-policy/": ("Refunds and cancellation", ["Agreement comes first", "Cancel before work", "30 days' notice", "Clear timeline"]),
    "/disclaimer/": ("Disclaimer", ["General information", "Results vary by business", "Agreement decides scope", "Third-party names"]),
    "/acceptable-use/": ("Acceptable use and AI", ["Lawful business use", "No spam", "People check hard cases", "Data kept private"]),
    "/accessibility/": ("Accessibility", ["Keyboard friendly", "Screen readers", "Readable contrast", "Report a problem"]),
    "/course-terms/": ("AI Course terms", ["Fees in writing", "Class schedule", "Classroom access", "Signed online"]),
    "/legal/": ("Company information", ["Registered company", "Grievance officer", "Trademark notice", "All policies"]),
}


def legal(path):
    title, items = LEGAL_ITEMS.get(path, LEGAL_ITEMS["/legal/"])
    out = [_head("Clear and fair", ""),
           f'<rect x="40" y="44" width="250" height="230" rx="14" fill="#fff" stroke="{G}" stroke-width="2"/>'
           f'<text x="60" y="76" font-size="14" font-weight="700" fill="{G}">{_t(title)}</text><rect x="60" y="86" width="90" height="5" rx="2.5" fill="{O}"/>']
    for k, it in enumerate(items):
        y = 108 + k * 40
        out.append(f'<g class="a-pop" {_d(k, 0.8)}><rect x="60" y="{y}" width="210" height="30" rx="8" fill="{P}" stroke="{LINE}"/>'
                   f'<text x="96" y="{y + 19.5}" font-size="12" font-weight="600" fill="{G}">{_t(it)}</text></g>')
        out.append(_tick(78, y + 15, k, 0.8))
    out.append(f'<g class="a-float"><path d="M400 70 L460 92 V150 C460 196 430 222 400 236 C370 222 340 196 340 150 V92 Z" fill="{G}"/>'
               f'<path d="M378 150 l16 16 l30 -34" stroke="#FFB36B" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round" class="a-draw"/></g>')
    out.append(_pill(336, 252, 128, "Plain language", fill=P, color=G, i=4, size=11, h=24))
    return _svg("0 0 520 300", f"{title}: the main points ticked off beside a shield", "".join(out))


# ---------------------------------------------------------------- ROI calculator
def roi():
    out = [_head("Hours each week", "Saved by AI")]
    tasks = [("Replies", 88, 18), ("Billing", 70, 12), ("Reports", 60, 8), ("Follow-ups", 76, 14)]
    for k, (n, before, after) in enumerate(tasks):
        x = 40 + k * 70
        out.append(f'<rect x="{x}" y="{250 - before * 2}" width="22" height="{before * 2}" rx="5" fill="{LINE}"/>'
                   f'<rect x="{x + 26}" y="{250 - after * 2}" width="22" height="{after * 2}" rx="5" fill="{O}" class="a-grow" {_d(k, 0.5)}/>'
                   f'<text x="{x + 24}" y="270" text-anchor="middle" font-size="11" font-weight="600" fill="{G}">{n}</text>')
    out.append(f'<line x1="30" y1="250" x2="320" y2="250" stroke="{G}" stroke-width="1.5"/>')
    out.append(f'<g class="a-pop a-hold" {_d(1, 0.8)}><rect x="344" y="62" width="162" height="96" rx="14" fill="{G}"/>'
               f'<text x="362" y="90" font-size="11" fill="{CR}">Your estimate</text>'
               f'<text x="362" y="124" font-size="26" font-weight="700" fill="#FFB36B">Hours back</text>'
               f'<text x="362" y="144" font-size="11" fill="{CR}">every week</text></g>')
    out.append(f'<g class="a-pop" {_d(2, 0.8)}><rect x="344" y="172" width="78" height="22" rx="11" fill="{LINE}"/><text x="383" y="187" text-anchor="middle" font-size="10.5" fill="{G}">Before</text></g>'
               f'<g class="a-pop" {_d(3, 0.8)}><rect x="428" y="172" width="78" height="22" rx="11" fill="{O}"/><text x="467" y="187" text-anchor="middle" font-size="10.5" font-weight="700" fill="#fff">With AI</text></g>')
    return _svg("0 0 520 300", "Bar chart of weekly hours before and after AI agents take over replies, billing, reports and follow-ups", "".join(out))


# ---------------------------------------------------------------- security
def security():
    cx, cy = 260, 160
    out = [_head("Your data", "Protected")]
    for k, (t, x, y) in enumerate([("Fake login", 40, 70), ("Spam bot", 70, 230), ("Data leak", 420, 74), ("Password guess", 400, 236)]):
        tx, ty = (cx - 90 if x < cx else cx + 90), cy
        out.append(f'<g class="a-pop" {_d(k, 0.8)}><rect x="{x - 10}" y="{y - 16}" width="{len(t) * 7 + 24}" height="26" rx="13" fill="{P}" stroke="{LINE}"/>'
                   f'<text x="{x + 2}" y="{y + 1}" font-size="11" font-weight="600" fill="{GREY}">{t}</text></g>')
        out.append(f'<circle r="5" fill="{O}"><animate attributeName="opacity" values="1;1;0" dur="2.4s" begin="{k * 0.6}s" repeatCount="indefinite"/>'
                   f'<animateMotion dur="2.4s" begin="{k * 0.6}s" repeatCount="indefinite" path="M{x + 30} {y} L{tx} {ty}"/></circle>')
    out.append(f'<g class="a-ring"><circle cx="{cx}" cy="{cy}" r="96" fill="none" stroke="{MID}" stroke-width="3" opacity=".5"/></g>'
               f'<path d="M{cx} {cy - 86} L{cx + 70} {cy - 60} V{cy} C{cx + 70} {cy + 54} {cx + 34} {cy + 84} {cx} {cy + 98} C{cx - 34} {cy + 84} {cx - 70} {cy + 54} {cx - 70} {cy} V{cy - 60} Z" fill="{G}"/>'
               f'<rect x="{cx - 24}" y="{cy - 6}" width="48" height="40" rx="7" fill="#FFB36B"/>'
               f'<path d="M{cx - 15} {cy - 6} V{cy - 20} a15 15 0 0 1 30 0 V{cy - 6}" fill="none" stroke="#FFB36B" stroke-width="6"/>'
               f'<circle cx="{cx}" cy="{cy + 12}" r="5" fill="{G}"/>')
    return _svg("0 0 520 300", "A shield with a lock blocking fake logins, spam bots, leaks and password guessing", "".join(out))


# ---------------------------------------------------------------- feedback
def feedback():
    out = [_head("Your feedback", "Read by our team")]
    for k in range(5):
        x = 86 + k * 72
        out.append(f'<g class="a-pop a-hold" {_d(k, 0.5)}><path transform="translate({x} 92)" d="M0 -26 L7.6 -8 L27 -8 L11.5 4 L17 23 L0 12 L-17 23 L-11.5 4 L-27 -8 L-7.6 -8 Z" fill="{O}"/></g>')
    out.append(f'<g class="a-pop" {_d(5, 0.5)}><rect x="70" y="142" width="380" height="64" rx="16" fill="{P}" stroke="{LINE}"/>'
               f'<text x="90" y="170" font-size="13" font-weight="600" fill="{G}">What worked, and what should we improve?</text>'
               f'<text x="90" y="190" font-size="11" fill="{GREY}">Your words go straight to our team</text></g>')
    out.append(_pill(186, 226, 148, "Signed and saved ✓", fill=MID, i=6, size=11, h=28, step=0.5))
    return _svg("0 0 520 300", "Five stars filling in and a feedback comment being saved", "".join(out))


# ---------------------------------------------------------------- what is AI as a Service
def aiaas():
    out = [_head("The old way", "AI as a Service"),
           f'<rect x="14" y="44" width="230" height="228" rx="14" fill="{P}" stroke="{LINE}"/>',
           f'<rect x="276" y="44" width="230" height="228" rx="14" fill="{G}"/>']
    old = ["Buy software", "Train the team", "Type it in by hand", "Hope they use it"]
    new = ["Tell us the outcome", "AI agents set up", "Work done for you", "Improved every month"]
    for k, t in enumerate(old):
        y = 72 + k * 50
        out.append(f'<g class="a-pop" {_d(k, 0.7)}><text x="34" y="{y + 18}" font-size="12.5" font-weight="600" fill="{GREY}">{t}</text>'
                   f'<line x1="32" y1="{y + 14}" x2="{40 + len(t) * 7}" y2="{y + 14}" stroke="{O}" stroke-width="2" class="a-draw"/></g>')
    for k, t in enumerate(new):
        y = 72 + k * 50
        out.append(f'<g class="a-pop" {_d(k + 4, 0.7)}><text x="322" y="{y + 18}" font-size="12.5" font-weight="700" fill="{CR}">{t}</text></g>')
        out.append(f'<g class="a-pop" {_d(k + 4, 0.7)}><circle cx="300" cy="{y + 14}" r="9" fill="#FFB36B"/>'
                   f'<path d="M296 {y + 14} l3 3 l5 -6" stroke="{G}" stroke-width="2" fill="none" stroke-linecap="round"/></g>')
    out.append(f'<path d="M248 158 H272" stroke="{O}" stroke-width="3" stroke-dasharray="4 4" class="a-dash"/><path d="M266 150 l8 8 l-8 8" stroke="{O}" stroke-width="3" fill="none"/>')
    return _svg("0 0 520 300", "The old way of buying software crossed out, next to AI as a Service: you name the outcome and AI agents do the work", "".join(out))


def for_path(path, body):
    """Pick the banner picture for a page."""
    if path.startswith("/services/"):
        return services()
    if path.startswith("/solutions/"):
        slug = path.strip("/").split("/")[-1]
        return industries(slug if slug != "solutions" else None)
    if path == "/ai-course/":
        return course()
    if path == "/pricing/":
        return pricing()
    if path.startswith("/resources/"):
        if path == "/resources/":
            return guides()
        m = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
        return guides(html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else None)
    if path == "/about/":
        return about()
    if path == "/faq/":
        return faq()
    if path == "/contact/":
        return contact()
    if path in LEGAL_ITEMS:
        return legal(path)
    if path == "/roi-calculator/":
        return roi()
    if path == "/security/":
        return security()
    if path == "/feedback/":
        return feedback()
    if path == "/ai-as-a-service/":
        return aiaas()
    return None
