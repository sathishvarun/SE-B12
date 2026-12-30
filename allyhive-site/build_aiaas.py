"""Pages for AI as a Service: pillar page, industry solutions, free guides, plus shared blocks (ADLC, industry paths, integrations strip)."""
import content as C
import content_more as M
import content_aiaas as X
from guides_pdf import make as make_pdf

B = e = page = SITE = crumbs_ld = final_cta = faq_block = btn_demo = btn_book = None


def init(mod) -> None:
    """build.py passes itself in, so pages land in the same sitemap and use the same helpers."""
    global B, e, page, SITE, crumbs_ld, final_cta, faq_block, btn_demo, btn_book
    B = mod
    e, page, SITE, crumbs_ld, final_cta, faq_block, btn_demo, btn_book = mod.e, mod.page, mod.SITE, mod.crumbs_ld, mod.final_cta, mod.faq_block, mod.btn_demo, mod.btn_book


SVC = {s["slug"]: s for s in C.SERVICES}


def faq_ld(items):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}


def adlc_block(head_tag="h2") -> str:
    A = X.ADLC
    li = "".join(f'<li class="adlc-st"><span class="adlc-n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></li>' for i, (t, d) in enumerate(A["stages"], 1))
    return (f'<section id="lifecycle" aria-labelledby="adlc-h"><div class="wrap"><div class="sec-head"><span class="label">{e(A["label"])}</span>'
            f'<{head_tag} id="adlc-h">{e(A["h2"])}</{head_tag}><p>{e(A["sub"])}</p></div><ol class="adlc">{li}</ol>'
            f'<p class="cta-row" style="margin-top:26px"><a class="btn btn-line" href="/ai-as-a-service/">What AI as a Service means</a></p></div></section>')


def industry_paths(heading="Choose your industry", sub="See the AI agents that make the biggest difference in businesses like yours.") -> str:
    cards = "".join(f'<a class="card path" href="/solutions/{s["slug"]}/"><h3>{e(s["name"])}</h3><p>{e(s["short"])}</p><span class="more">See the solution →</span></a>' for s in X.SOLUTIONS)
    return (f'<section id="industries" aria-labelledby="ind-h"><div class="wrap"><div class="sec-head"><span class="label">Solutions by industry</span>'
            f'<h2 id="ind-h">{e(heading)}</h2><p>{e(sub)}</p></div><div class="grid g3">{cards}</div></div></section>')


def integrations_strip() -> str:
    names = ["WhatsApp", "Google Sheets", "Gmail", "Tally", "Zoho", "Razorpay", "Microsoft 365", "Salesforce", "HubSpot", "Shopify", "n8n", "Power Automate", "Google Calendar", "Excel"]
    return (f'<section aria-labelledby="int-s"><div class="wrap"><div class="int-strip"><div><span class="label">Integrations</span><h2 id="int-s">Works with the tools you already use</h2>'
            f'<p>Your AI agents plug into your existing apps, so nobody has to change how they work.</p><p class="cta-row"><a class="btn btn-line" href="/pricing/#integrations">See all integrations</a></p></div>'
            f'<ul class="int-grid">{"".join(f"<li>{e(n)}</li>" for n in names)}</ul></div></div></section>')


def aiaas_teaser() -> str:
    rows = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td><td>{e(c)}</td></tr>' for a, b, c in X.AIAAS["compare"][:4])
    h = X.AIAAS["compare_head"]
    return (f'<section aria-labelledby="aiaas-h"><div class="wrap"><div class="sec-head"><span class="label">Why AI as a Service</span><h2 id="aiaas-h">Software asks your team to do the work. AI agents do it.</h2>'
            f'<p>The difference, in four lines.</p></div><div class="tbl-wrap"><table class="tbl cmp-tbl"><thead><tr><th scope="col"><span class="sr">Question</span></th><th scope="col">{e(h[1])}</th><th scope="col">{e(h[2])}</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="cta-row" style="margin-top:22px"><a class="btn btn-dark" href="/ai-as-a-service/">Read the full guide</a></p></div></section>')


def guides_block(only=None) -> str:
    gs = [g for g in X.GUIDES if not only or g["slug"] in only]
    cards = "".join(f'<a class="card" href="/resources/guides/{g["slug"]}/"><span class="label">Free PDF</span><h3 style="margin-top:10px">{e(g["title"])}</h3><p>{e(g["desc"])}</p><span class="more">Get the guide →</span></a>' for g in gs)
    return (f'<section aria-labelledby="fg-h"><div class="wrap"><div class="sec-head"><span class="label">Free guides</span><h2 id="fg-h">Free checklists for business owners</h2>'
            f'<p>Short, practical PDFs. Download them free and use them with your team.</p></div><div class="grid g3">{cards}</div></div></section>')


def aiaas_page() -> None:
    K = X.AIAAS
    what = "".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in K["what"])
    h = K["compare_head"]
    rows = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td><td>{e(c)}</td></tr>' for a, b, c in K["compare"])
    agents = "".join(f'<li class="adlc-st"><span class="adlc-n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></li>' for i, (t, d) in enumerate(K["agents"], 1))
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / AI as a Service</p><span class="label nocap">AI as a Service</span>
<h1>{e(K["h1"])}</h1><p class="lead">{e(K["lead"])}</p><div class="cta-row" style="margin-top:28px">{btn_demo()}{btn_book()}</div></div></section>
<section style="padding-top:0" aria-labelledby="wh-h"><div class="wrap"><div class="sec-head"><span class="label">The idea</span><h2 id="wh-h">What makes it different</h2></div><div class="grid g4">{what}</div></div></section>
<section class="tint" aria-labelledby="cmp-h"><div class="wrap"><div class="sec-head"><span class="label">Side by side</span><h2 id="cmp-h">AI as a Service compared with traditional software</h2></div>
<div class="tbl-wrap"><table class="tbl cmp-tbl"><thead><tr><th scope="col"><span class="sr">Question</span></th><th scope="col">{e(h[1])}</th><th scope="col">{e(h[2])}</th></tr></thead><tbody>{rows}</tbody></table></div></div></section>
<section aria-labelledby="ag-h"><div class="wrap"><div class="sec-head"><span class="label">Under the hood</span><h2 id="ag-h">{e(K["agents_h"])}</h2>
<p>No jargon needed to use it, but here is what happens behind every answer.</p></div><ol class="adlc adlc-4">{agents}</ol></div></section>
{adlc_block()}
<section style="padding-top:0" aria-labelledby="sf-h"><div class="wrap"><div class="two"><div><span class="label">Safety</span><h2 id="sf-h" style="margin-top:10px">Built to be trusted with real customers</h2>
<p style="margin-top:12px">An AI agent talks to your customers in your name, so it has to be safe by design. These rules apply to every agent we run.</p><p class="cta-row"><a class="btn btn-line" href="/security/">Our security practices</a></p></div>
<div class="card"><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in K["safety"])}</ul></div></div></div></section>
{industry_paths("See it in your industry", "Example solutions for the businesses we work with most.")}
<section style="padding-top:0" aria-label="Questions"><div class="wrap">{faq_block(K["faq"], heading="Questions about AI as a Service", sub="Straight answers, in plain English.", link=False)}</div></section>
{final_cta("See an AI agent do one of your tasks.", "Book a free 30-minute demo. We'll set it up on a real example from your business.")}'''
    page("/ai-as-a-service/", K["title"], K["desc"], body,
         [{"@type": "Article", "headline": K["h1"], "description": K["desc"], "inLanguage": "en-IN", "author": {"@id": f"{SITE}/#org"}, "publisher": {"@id": f"{SITE}/#org"},
           "mainEntityOfPage": SITE + "/ai-as-a-service/", "about": {"@type": "Thing", "name": "AI as a Service"}},
          faq_ld(K["faq"]), crumbs_ld([("Home", "/"), ("AI as a Service", "/ai-as-a-service/")])], og_type="article")


def solutions_hub() -> None:
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Solutions</p><span class="label">Solutions</span>
<h1>AI solutions built for your industry</h1><p class="lead">A clinic loses time on appointment calls, a restaurant on WhatsApp orders, a factory on job cards and a shop on stock and credit. Pick your industry to see the AI agents that take over that work, how each one fits your day, and an estimate of the hours and money you could save. Every solution is set up on your own data and run for you by AllyHive.</p>
<div class="cta-row">{btn_demo("Book a free demo")}<a class="btn btn-line" href="#industries">Pick my industry</a></div></div></section>
{industry_paths("Pick your industry", "Don't see yours? The same agents work in most businesses. Tell us what you do.")}
{guides_block()}
{final_cta("Your industry, your version.", "On a free 30-minute demo, we build your list together.")}'''
    page("/solutions/", f"AI Solutions by Industry: Restaurants, Clinics, Retail, Factories | {C.BRAND}",
         "Example AI agent solutions for restaurants, clinics, retail shops, manufacturing units, schools and real estate, set up and run as a service by AllyHive.",
         body, [{"@type": "ItemList", "name": "AllyHive solutions", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/solutions/{s['slug']}/", "name": s["name"]} for i, s in enumerate(X.SOLUTIONS)]},
                crumbs_ld([("Home", "/"), ("Solutions", "/solutions/")])])


def solution(s) -> None:
    path = f"/solutions/{s['slug']}/"
    agents = "".join(f'<div class="card"><h3>{e(n)}</h3><p>{e(d)}</p></div>' for n, d in s["agents"])
    svcs = "".join(f'<a class="card" href="/services/{k}/"><h3>{e(SVC[k]["name"])}</h3><p>{e(SVC[k]["short"])}</p><span class="more">Learn more →</span></a>' for k in s["services"])
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/solutions/">Solutions</a> / {e(s["name"])}</p><span class="label">Example solution</span>
<h1>{e(s["h1"])}</h1><p class="lead">{e(s["lead"])}</p><div class="cta-row" style="margin-top:28px">{btn_demo("Book a free demo for my business")}<a class="btn btn-line" href="#roi">Estimate my savings</a></div></div></section>
<section style="padding-top:0" aria-labelledby="pb-h"><div class="wrap"><h2 class="sr" id="pb-h">Problem and solution</h2><div class="cmp"><div class="side before"><h3>The problem today</h3><ul style="margin-top:14px">{"".join(f"<li>{e(x)}</li>" for x in s["problems"])}</ul></div>
<div class="side after"><h3>What changes with AI agents</h3><ul style="margin-top:14px">{"".join(f"<li>{e(x)}</li>" for x in s["changes"])}</ul></div></div></div></section>
<section class="tint" aria-labelledby="ag-h"><div class="wrap"><div class="sec-head"><span class="label">The solution</span><h2 id="ag-h">The AI agents that do the work</h2>
<p>Each agent has one job. Start with one, add the next when you're ready.</p></div><div class="grid g2">{agents}</div>
<p class="small" style="margin-top:18px">This is an example solution built from common needs in this industry. Your version is designed around your own work on the free demo.</p></div></section>
<section id="roi" aria-labelledby="roi-h"><div class="wrap"><div class="sec-head"><span class="label">Savings estimate</span><h2 id="roi-h">What could it save you?</h2>
<p>Filled in with typical numbers for this industry. Change them to yours.</p></div>{B.roi_widget(s["roi"])}</div></section>
<section style="padding-top:0" aria-labelledby="sv-h"><div class="wrap"><div class="sec-head"><span class="label">Services used</span><h2 id="sv-h">The services behind this solution</h2></div><div class="grid g3">{svcs}</div></div></section>
<section style="padding-top:0" aria-label="Questions"><div class="wrap">{faq_block(s["faq"], heading="Questions owners ask", sub="Straight answers, in plain English.", link=False)}</div></section>
{final_cta("Want to see it on your own work?", "Book a free 30-minute demo. We'll show one of these agents on a real example from your business.")}'''
    page(path, f'{s["title"]} | {C.BRAND}', s["desc"], body,
         [{"@type": "Service", "name": s["h1"], "description": s["desc"], "provider": {"@id": f"{SITE}/#org"}, "serviceType": "AI as a Service",
           "areaServed": [{"@type": "State", "name": "Tamil Nadu"}, {"@type": "Country", "name": "India"}], "url": SITE + path},
          faq_ld(s["faq"]), crumbs_ld([("Home", "/"), ("Solutions", "/solutions/"), (s["name"], path)])])


def guide(g) -> None:
    path = f"/resources/guides/{g['slug']}/"
    make_pdf(g, B.DIST / "guides" / f"{g['slug']}.pdf", B.SRC / "assets" / "logo-icon-512.png", C.LEGAL_NAME)
    preview = "".join(f'<div class="card"><h3>{e(h)}</h3><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in items[:2])}<li class="more-li">+ {len(items) - 2} more in the PDF</li></ul></div>' if len(items) > 2 else "" for h, items in g["sections"])
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/resources/">Resources</a> / Free guide</p><span class="label">Free PDF guide</span>
<h1>{e(g["title"])}</h1><p class="lead">{e(g["desc"])}</p></div></section>
<section style="padding-top:0" aria-labelledby="gf-h"><div class="wrap"><div class="two">
<div><h2 id="gf-h">What's inside</h2><div class="grid g1" style="margin-top:16px">{preview}</div></div>
<form class="card guide-form lf" data-guide="{e(g['slug'])}" data-title="{e(g['title'])}" novalidate aria-label="Get the free guide">
<h2>Get the free PDF</h2><p class="small">We'll also send you useful AI tips now and then. No spam; unsubscribe any time.</p>
<label class="lf-field"><span>First name</span><input name="first_name" autocomplete="given-name" required maxlength="60"><small class="lf-err" aria-live="polite"></small></label>
<label class="lf-field"><span>Work email</span><input name="email" type="email" autocomplete="email" required maxlength="120"><small class="lf-err" aria-live="polite"></small></label>
<label class="lf-field"><span>WhatsApp number (optional)</span><input name="phone" type="tel" autocomplete="tel" maxlength="24"><small class="lf-err" aria-live="polite"></small></label>
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="lf-consent-row"><input type="checkbox" name="consent"> <span>I agree that {C.BRAND} may email me this guide and related tips.</span></label><small class="lf-err" data-for="consent" aria-live="polite"></small>
<button class="btn btn-wa" type="submit">Send me the guide</button>
<div class="guide-done" hidden><p><b>Thank you.</b> Your guide is ready.</p><a class="btn btn-dark" href="/guides/{e(g['slug'])}.pdf" download>Download the PDF</a></div>
<p class="small form-err" aria-live="polite"></p>
</form></div></div></section>
{final_cta()}'''
    page(path, f'{g["title"]} (Free PDF) | {C.BRAND}', g["desc"], body,
         [{"@type": "CreativeWork", "name": g["title"], "description": g["desc"], "isAccessibleForFree": True, "publisher": {"@id": f"{SITE}/#org"}, "url": SITE + path},
          crumbs_ld([("Home", "/"), ("Resources", "/resources/"), (g["title"], path)])])


def build_all() -> None:
    aiaas_page(); solutions_hub()
    for s in X.SOLUTIONS:
        solution(s)
    for g in X.GUIDES:
        guide(g)


def agent_catalogue() -> str:
    from urllib.parse import quote
    global SOON_WA
    SOON_WA = f"https://wa.me/{C.PHONE_E164.lstrip('+')}?text={quote('Hi AllyHive, please tell me when the Payment Follow-up agent is ready')}"
    K = X.AGENT_CATALOGUE
    cards = ""
    for a in K["agents"]:
        chat = "".join(f'<p class="small"><b>{e(w)}:</b> {e(t)}</p>' for w, t in a["chat"])
        st = "ag-status soon" if a.get("soon") else "ag-status"
        cards += (f'<article class="ag-card"><div class="ag-top"><span class="ag-ic" aria-hidden="true">{e(a["icon"])}</span><h3>{e(a["name"])}</h3>'
                  f'<span class="{st}">{e(a["status"])}</span></div><p class="ag-quote">{e(a["quote"])}</p>'
                  f'<ul class="ag-does">{"".join(f"<li>{e(d)}</li>" for d in a["does"])}</ul><div class="ag-chat">{chat}</div>'
                  + (f'<div class="ag-cta"><a class="btn btn-ghost" href="{SOON_WA}" target="_blank" rel="noopener">Tell me when it is ready</a></div></article>' if a.get("soon") else f'<div class="ag-cta">{btn_demo("Try it free")}<a class="btn btn-ghost" href="{a["href"]}">Details</a></div></article>'))
    return (f'<section class="sec-green" id="agents" aria-labelledby="ag-h"><div class="wrap"><div class="sec-head"><span class="label">{e(K["label"])}</span>'
            f'<h2 id="ag-h">{e(K["h2"])}</h2><p>{e(K["sub"])}</p></div><div class="ag-grid">{cards}</div></div></section>')


def layers_block() -> str:
    K = X.LAYERS
    items = "".join(f'<li><span class="ly-n">{i:02d} · {e(t)}</span><h3>{e(h)}</h3><p>{e(d)}</p></li>' for i, (t, h, d) in enumerate(K["items"], 1))
    return (f'<section class="sec-green" aria-labelledby="ly-h"><div class="wrap"><div class="sec-head"><span class="label">{e(K["label"])}</span>'
            f'<h2 id="ly-h">{e(K["h2"])}</h2><p>{e(K["sub"])}</p></div><ol class="layers">{items}</ol></div></section>')


def one_number_block() -> str:
    K = X.ONE_NUMBER
    msgs = "".join((f'<p class="cb you small">{e(t)}</p>' if who == "you" else f'<p class="cb bot small"><span>{e(tag)}</span>{e(t)}</p>') for who, tag, t in K["chat"])
    return (f'<section class="sec-green" aria-labelledby="on-h"><div class="wrap one-grid"><div><span class="label">{e(K["label"])}</span>'
            f'<h2 id="on-h">{e(K["h2"])}</h2><p class="lead">{e(K["sub"])}</p><p class="cta-row">{btn_demo()}</p></div>'
            f'<div class="chat-phone" role="img" aria-label="Example WhatsApp chat with AllyHive agents">{msgs}</div></div></section>')
