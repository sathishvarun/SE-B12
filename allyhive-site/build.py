"""Builds the AllyHive website into dist/  (plain HTML pages, one stylesheet, no JavaScript).

    python3 build.py                      # uses SITE below
    SITE=https://www.allyhive.in python3 build.py

Every page is real HTML text, so Google, AI search tools and screen readers read all of it.
"""
import html
import json
import re
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import content as C
import content_more as M
import art_anim as A
import art_pages as AP

ROOT = Path(__file__).parent
SRC, DIST = ROOT / "src", ROOT / "dist"
SITE = os.environ.get("SITE", "https://www.allyhive.in").rstrip("/")
ART = json.loads((SRC / "art.json").read_text())
BOT, LOGO = ART["bots"], ART["logo"]
# one logo everywhere: the cream edge is part of the drawing (header, footer, team card)
LOGO = LOGO.replace('<circle cx="24" cy="24" r="22"', '<circle cx="24" cy="24" r="23" fill="none" stroke="#F4EFE6" stroke-width="1.4"/><circle cx="24" cy="24" r="22"', 1)
e = lambda s: html.escape(str(s), quote=True)  # noqa: E731
lc = lambda name: " ".join(w if w.isupper() else w.lower() for w in name.split())  # "AI chatbots" stays "AI chatbots"  # noqa: E731
WA = f"https://wa.me/{C.PHONE_E164.lstrip('+')}?text={quote(C.WA_TEXT)}"
WA_IC = ('<svg class="wa-ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2Zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1l-.8 1c-.1.2-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.2-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.7 11.8 11.8 0 0 0 4.5 4c1.7.7 2.3.8 3.2.6a2.7 2.7 0 0 0 1.8-1.2 2.2 2.2 0 0 0 .1-1.3c0-.1-.2-.2-.4-.3Z"/></svg>')


def wordmark() -> str:
    return '<span class="wm"><span>A</span>llyH<span>i</span>ve<sup class="tm" title="Trademark applied for">&trade;</sup></span>'


def logo(cls="") -> str:
    return LOGO.replace("<svg ", f'<svg class="{cls}" aria-hidden="true" focusable="false" ', 1)


def btn_demo(label="Book a free demo on WhatsApp", cls="btn btn-wa") -> str:
    return f'<a class="{cls}" href="{WA}" target="_blank" rel="noopener">{WA_IC}{e(label)}</a>'


CAL_IC = ('<svg class="wa-ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M7 2h2v2h6V2h2v2h3a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h3V2zm12 8H5v9h14v-9zM5 8h14V6H5v2zm2 4h4v4H7v-4z"/></svg>')


def btn_book(label="Pick a time for your free demo", cls="btn btn-dark") -> str:
    return f'<a class="{cls}" href="{C.BOOKING_URL}" target="_blank" rel="noopener">{CAL_IC}{e(label)}</a>'


NAV = [("Services", "/services/"), ("Solutions", "/solutions/"), ("AI Course", "/ai-course/"), ("Pricing", "/pricing/"), ("Resources", "/resources/"), ("About", "/about/"), ("FAQ", "/faq/"), ("Contact", "/contact/")]


def lang_link(path: str, menu: bool = False) -> str:
    """No language switch: the site is in English only (the old Tamil page redirects home)."""
    return ""
    if path == "/ta/":
        return f'<a class="{"" if menu else "lang lang-show"}" href="/" lang="en" hreflang="en">{"Read in English" if menu else "English"}</a>'
    return f'<a class="{"" if menu else "lang"}" href="/ta/" lang="ta" hreflang="ta">{"தமிழில் படிக்க" if menu else "தமிழ்"}</a>'


def header(path: str) -> str:
    links = "".join(f'<a href="{h}"{" aria-current=page" if h == path else ""}>{n}</a>' for n, h in NAV)
    return (f'<header class="nav"><div class="wrap nav-in"><a class="brand" href="/">{logo()}{wordmark()}</a>'
            f'<nav class="links" aria-label="Main">{links}</nav>{lang_link(path)}{btn_demo("Free demo", "btn btn-wa btn-top")}'
            f'<details class="menu"><summary aria-label="Open menu"><i></i><i></i><i></i></summary><nav aria-label="Menu">'
            f'{"".join(f"<a href={chr(34)}{h}{chr(34)}>{n}</a>" for n, h in NAV)}{lang_link(path, menu=True)}{btn_demo("Book a free demo")}</nav></details></div></header>')


SOCIAL_IC = {
    "linkedin": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect width="24" height="24" rx="4" fill="#0A66C2"/><path fill="#fff" d="M7.1 9.4h-3v10.1h3V9.4Zm.2-3.1a1.7 1.7 0 1 0-3.5 0 1.7 1.7 0 0 0 3.5 0Zm12.9 7.1c0-3-1.6-4.3-3.8-4.3a3.3 3.3 0 0 0-3 1.6V9.4H10.5v10.1h3v-5c0-1.3.3-2.6 1.9-2.6s1.7 1.5 1.7 2.7v4.9h3v-6.1Z"/></svg>',
    "instagram": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><defs><linearGradient id="igg" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#FEDA75"/><stop offset=".35" stop-color="#FA7E1E"/><stop offset=".6" stop-color="#D62976"/><stop offset=".85" stop-color="#962FBF"/><stop offset="1" stop-color="#4F5BD5"/></linearGradient></defs><path fill="url(#igg)" d="M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077"/></svg>',
    "facebook": '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#0866FF" d="M9.101 23.691v-7.98H6.627v-3.667h2.474v-1.58c0-4.085 1.848-5.978 5.858-5.978.401 0 .955.042 1.468.103a8.68 8.68 0 0 1 1.141.195v3.325a8.623 8.623 0 0 0-.653-.036 26.805 26.805 0 0 0-.733-.009c-.707 0-1.259.096-1.675.309a1.686 1.686 0 0 0-.679.622c-.258.42-.374.995-.374 1.752v1.297h3.919l-.386 2.103-.287 1.564h-3.246v8.245C19.396 23.238 24 18.179 24 12.044c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.628 3.874 10.35 9.101 11.647Z"/></svg>',
}


def social_row() -> str:
    items = (("linkedin", "LinkedIn", C.COMPANY_LINKEDIN), ("instagram", "Instagram", C.COMPANY_INSTAGRAM), ("facebook", "Facebook", C.COMPANY_FACEBOOK))
    return '<ul class="social">' + "".join(f'<li><a href="{u}" target="_blank" rel="noopener" aria-label="{C.BRAND} on {n} (opens in a new tab)">{SOCIAL_IC[k]}<span>{n}</span></a></li>' for k, n, u in items) + "</ul>"


def footer() -> str:
    svc = "".join(f'<li><a href="/services/{s["slug"]}/">{e(s["name"])}</a></li>' for s in C.SERVICES)
    return (f'<footer><div class="wrap"><div class="foot"><div><a class="brand" href="/">{logo()}{wordmark()}</a>'
            f'<p class="foot-co">{e(C.LEGAL_NAME)}</p><p>AI as a Service for shops, clinics, restaurants and factories. Built in {C.CITY}, used across India.</p>'
            f'<p>{e(C.AREA)}, {e(C.CITY)} {e(C.PIN)}, {e(C.STATE)}</p>{social_row()}</div>'
            f'<div><h2>Services</h2><ul>{svc}</ul></div>'
            f'<div><h2>Company</h2><ul><li><a href="/about/">About us</a></li>'
            f'<li><a href="/ai-as-a-service/">What is AI as a Service</a></li><li><a href="/solutions/">Solutions by industry</a></li><li><a href="/pricing/">Pricing</a></li><li><a href="/roi-calculator/">ROI calculator</a></li><li><a href="/resources/">Resources and free guides</a></li><li><a href="/faq/">FAQ</a></li><li><a href="/contact/">Contact form</a></li><li><a href="/feedback/">Give feedback</a></li><li><a href="/security/">Security</a></li></ul></div>'
            f'<div><h2>Contact</h2><ul><li><a href="{WA}" target="_blank" rel="noopener">WhatsApp: {e(C.PHONE)}</a></li>'
            f'<li><a href="mailto:{C.EMAIL}">{e(C.EMAIL)}</a></li>'
            f''
            f'<li><a href="tel:{C.PHONE_E164}">Call: {e(C.PHONE)}</a></li>'
            f'</ul></div></div>'
            f'<div class="legal"><span>© 2026 {C.LEGAL_NAME}. All rights reserved. {C.BRAND}™ (trademark applied for). Official website: www.allyhive.in</span><span><a href="/legal/">Legal &amp; company info</a> · <a href="/privacy-policy/">Privacy policy</a> · <a href="/terms/">Terms</a> · <a href="/cookie-policy/">Cookie policy</a> · <a href="/refund-policy/">Refund and cancellation</a> · <a href="/disclaimer/">Disclaimer</a> · <a href="/acceptable-use/">Acceptable use and AI</a> · <a href="/course-terms/">Course terms</a> · <a href="/terms/#trademark-and-brand-use">Trademark &amp; brand use</a> · <a href="/legal/#grievance-officer">Grievance officer</a> · <a href="/security/#responsible-disclosure">Responsible disclosure</a> · <a href="/accessibility/">Accessibility</a></span></div></div></footer>'
            f'<aside aria-label="Quick contact"><a class="wa-float" href="{WA}" target="_blank" rel="noopener" aria-label="Chat with {C.BRAND} on WhatsApp">'
            + WA_IC.replace('class="wa-ic"', 'class="wa-big" style="color:#fff"') + "</a></aside>")


def org_ld() -> dict:
    return {"@type": "ProfessionalService", "@id": f"{SITE}/#org", "name": C.BRAND, "legalName": C.LEGAL_NAME,
            **({"identifier": {"@type": "PropertyValue", "propertyID": "CIN", "value": C.CIN}} if C.CIN else {}), "alternateName": [C.LEGAL_NAME, f"{C.BRAND} {C.TAGLINE}"],
            "description": "AI as a Service company in Coimbatore that sets up and runs AI agents for calls, WhatsApp, follow-ups, billing and reports, plus AI-powered CRM, websites and AI training, for small and growing businesses.",
            "url": SITE + "/", "logo": f"{SITE}/logo.png", "image": f"{SITE}/og.png", "telephone": C.PHONE_E164, "email": C.EMAIL,
            "address": {"@type": "PostalAddress", "streetAddress": "18, Ambigai Nagar, Chinnavedampatti", "addressLocality": C.CITY, "postalCode": C.PIN, "addressRegion": C.STATE, "addressCountry": "IN"},
            "areaServed": [{"@type": "City", "name": C.CITY}, {"@type": "State", "name": C.STATE}, {"@type": "Country", "name": "India"}],
            "knowsLanguage": ["en", "ta"], "slogan": C.TAGLINE,
            "knowsAbout": ["AI chatbots", "WhatsApp Business Platform", "AI voice agents", "Workflow automation", "CRM and ERP software", "Marketing automation",
                           "Power BI dashboards"],
            "contactPoint": {"@type": "ContactPoint", "telephone": C.PHONE_E164, "email": C.EMAIL, "contactType": "sales", "availableLanguage": ["English", "Tamil"]}, "sameAs": [C.COMPANY_LINKEDIN, C.COMPANY_INSTAGRAM, C.COMPANY_FACEBOOK],
            "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                                           "opens": "09:00", "closes": "18:00"}],
            "potentialAction": {"@type": "ReserveAction", "name": "Book a free 30-minute demo", "target": C.BOOKING_URL},
            "hasOfferCatalog": {"@type": "OfferCatalog", "name": "AI as a Service", "itemListElement": [
                {"@type": "Offer", "itemOffered": {"@type": "Service", "name": s["name"], "url": f"{SITE}/services/{s['slug']}/"}} for s in C.SERVICES]}}


def crumbs_ld(items) -> dict:
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items)]}


def fit_desc(text: str, limit: int = 160) -> str:
    """Search engines show about 160 characters; end on a whole sentence or word instead of cutting mid-word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = cut.rfind(". ")
    return cut[:end + 1] if end >= 70 else cut[:cut.rfind(" ")].rstrip(",;:") + "…"


def same_banner(path, body: str) -> str:
    """Every inner page gets the home banner's floating Ai card (agent.js adds the honeycomb floor under it)."""
    i = body.find('<section class="page-hero"')
    if i < 0:
        return body
    j = body.find(">", i) + 1
    seg = body[j:body.find("</section>", j)]
    if "svc-scene" in seg or "hero-art" in seg or "svc-art" in seg:
        return body
    art = AP.for_path(path, body) or A.hero_engine()
    return body[:j] + f'<div class="hero-art ph-art" aria-hidden="true">{art}</div>' + body[j:]


def page(path: str, title: str, desc: str, body: str, ld=None, og_type="website", lang="en-IN") -> None:
    desc = fit_desc(desc)
    body = same_banner(path, body)
    graph = [org_ld()] + (ld or [])
    ld_json = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")
    canon = SITE + path
    doc = f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="theme-color" content="#1f3d2b">
<meta name="geo.region" content="IN-TN"><meta name="geo.placename" content="{C.CITY}">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{C.BRAND}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{canon}"><meta property="og:image" content="{SITE}/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="{lang.replace('-', '_')}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{SITE}/og.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#1F3D2B">
<link rel="apple-touch-icon" href="/icon-192.png"><meta name="apple-mobile-web-app-title" content="AllyHive">
<link rel="preload" href="/fonts/onest-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/source-serif-4-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css?v={VERSION}">
<script src="/agent.js?v={VERSION}" defer></script>
<script type="application/ld+json">{ld_json}</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{header(path)}
<main id="main">
{body}
</main>
{footer()}
</body>
</html>
'''
    out = DIST / path.lstrip("/") / "index.html" if path.endswith("/") else DIST / path.lstrip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    PAGES.append((path, title))


def final_cta(title="Tell us one task you do by hand.", sub="We'll show you how it could run on its own, on a free 30-minute call.") -> str:
    return (f'<section><div class="wrap"><div class="final"><div><h2>{e(title)}</h2><p class="lead" style="color:#cfdcd2">{e(sub)}</p></div>'
            f'{btn_demo()}</div></div></section>')


def service_cards(heading=True) -> str:
    cards = "".join(f'<a class="card" href="/services/{s["slug"]}/">{BOT[s["bot"]]}<h3>{e(s["name"])}</h3><p>{e(s["short"])}</p><span class="more">How it works →</span></a>' for s in C.SERVICES)
    head = ('<div class="sec-head"><span class="label">Services</span><h2 id="svc-h">What we build for your business</h2>'
            '<p>Pick one service or combine a few. Everything is built around your process, tested on your own data and handed over with training in Tamil or English. '
            'Need something that isn\'t listed? That is what our custom solutions are for.</p></div>') if heading else ""
    return f'<section id="services" aria-labelledby="svc-h"><div class="wrap">{head}<div class="grid g4">{cards}</div></div></section>'


def ai_at_work() -> str:
    tiles = "".join(f'<a class="ai-tile" href="/services/{s["slug"]}/">{A.SCENES[s["bot"]]()}<b>{e(s["name"])}</b><span>{e(A.CAPTIONS[s["bot"]])}</span></a>' for s in C.SERVICES)
    return (f'<section id="ai-at-work" style="padding-top:0" aria-labelledby="aw-h"><div class="wrap"><div class="sec-head"><span class="label">AI at work</span>'
            f'<h2 id="aw-h">Watch the AI do the work</h2><p>Tap a service to see what it would do in your business.</p></div>'
            f'<div class="ai-work">{tiles}</div></div></section>')


def faq_block(items, heading="Questions business owners ask us", sub="Straight answers, in plain English.", link=True) -> str:
    qs = "".join(f'<details{" open" if i == 0 else ""}><summary><h3>{e(q)}</h3></summary><p>{e(a)}</p></details>' for i, (q, a) in enumerate(items))
    more = '<p style="margin-top:22px"><a class="btn btn-line" href="/faq/">See all questions</a></p>' if link else ""
    return (f'<div class="two"><div class="sec-head"><span class="label">FAQ</span><h2>{e(heading)}</h2><p>{e(sub)}</p>{more}</div>'
            f'<div class="faq">{qs}</div></div>')


# ---------------------------------------------------------------- pages
def home() -> None:
    import build_aiaas as XB
    H, CO = C.HERO, C.COMPANY
    before = "".join(f'<li style="--r:{r}">{e(t)}</li>' for t, r in C.BEFORE)
    after = "".join(f'<li><span>{e(t)}</span><em>✓ {e(v)}</em></li>' for t, v in C.AFTER)
    impact = "".join(f'<div><b>{e(v)}</b><p class="small">{e(l)}</p></div>' for v, l in C.IMPACT)
    ind = "".join(f'<div class="card"><h3>{e(n)}</h3><p>{e(d)}</p><div class="mini-ba"><span class="b">{e(b)}</span><span class="a">{e(a)}</span></div></div>' for n, d, b, a in C.INDUSTRIES)
    steps = "".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in C.STEPS)
    pillars = "".join(f'<div class="pillar"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in CO["pillars"])
    body = f'''
<section class="hero" aria-labelledby="h1"><div class="wrap hero-grid">
  <div><span class="label nocap">{e(H["eyebrow"])}</span>
  <h1 id="h1">{e(H["h1"])} <em>{e(H["h1_accent"])}</em></h1>
  <p class="lead">{e(H["lead"])}</p>
  <div class="cta-row">{btn_demo()}{btn_book()}<a class="btn btn-line" href="#agents">See ready agents</a></div>
  <ul class="hero-chips">{"".join(f"<li>{e(c)}</li>" for c in H["chips"])}</ul>
  <p class="trust"><span>Free 30-minute demo</span><span>Set up and run by us</span><span>Tamil and English</span></p></div>
  <div class="hero-art">{A.hero_engine()}</div>
</div></section>
<section id="about" class="tint" aria-labelledby="ab-h"><div class="wrap">
  <div class="sec-head wide"><span class="label">{e(CO["label"])}</span><h2 id="ab-h">{e(CO["h2"])}</h2></div>
  <div class="about-grid"><div class="about-copy">{"".join(f"<p>{e(p)}</p>" for p in CO["paras"])}<p>{e(CO["areas"])}</p>
  <p class="cta-row"><a class="btn btn-dark" href="/about/">More about us</a></p></div>
  <div class="pillars">{pillars}</div></div>
</div></section>
{XB.agent_catalogue()}
{service_cards()}
{XB.layers_block()}
{ai_at_work()}
<section id="before-after" style="padding-top:0" aria-labelledby="ba-h"><div class="wrap"><div class="sec-head"><span class="label">Before and after</span><h2 id="ba-h">The same Monday, with and without AllyHive</h2>
<p>Most owners recognise the left side. The right side is what a few AllyHive AI agents do together.</p></div>
  <div class="ba">
    <div class="side before"><div class="side-top"><h3>Today</h3><span class="small">a typical Monday</span></div><ul class="mess">{before}</ul></div>
    <div class="arrow" aria-hidden="true"><span>→</span></div>
    <div class="side after"><div class="side-top"><h3>With {C.BRAND}</h3><span class="small">the same Monday</span></div><ul class="auto">{after}</ul></div>
  </div></div></section>
{XB.one_number_block()}
{XB.aiaas_teaser()}
{XB.industry_paths()}
<section id="how" style="padding-top:0" aria-labelledby="how-h"><div class="wrap"><div class="sec-head"><span class="label">Getting started</span><h2 id="how-h">From free demo to AI agents at work in weeks</h2>
<p>No software to install and no jargon. You see it working on your data before you decide.</p></div><div class="grid g4 steps">{steps}</div></div></section>
{XB.adlc_block()}
{XB.integrations_strip()}
<section style="padding-top:0" aria-label="Why AllyHive"><div class="wrap"><div class="band">{impact}</div>{testimonials()}</div></section>
<section style="padding-top:0" aria-labelledby="roi-t"><div class="wrap"><div class="roi-teaser"><div><span class="label">ROI calculator</span><h2 id="roi-t">How much is manual work costing you?</h2>
<p>Three people spending two hours a day on manual work costs about ₹23,400 a month. Put in your own numbers.</p></div><a class="btn btn-dark" href="/roi-calculator/">Calculate my savings</a></div></div></section>
<section aria-label="About AllyHive" style="padding-top:0"><div class="wrap"><div class="founder">{logo("mark")}<div><span class="label">The team</span><h2 style="margin-top:10px">{C.BRAND}</h2>
<p>We build and run every AllyHive AI agent ourselves, and bring big-company AI to businesses in {C.CITY} and beyond, in Tamil and English. When you book a demo, you talk to the people who build it.</p></div>
<a class="btn btn-dark" href="/about/">Read our story</a></div></div></section>
<section style="padding-top:0" aria-label="Frequently asked questions"><div class="wrap">{faq_block(C.FAQ[:6])}</div></section>
{final_cta()}'''
    page("/", f"{C.BRAND} | AI as a Service Company in Coimbatore, India",
         "AllyHive is an AI as a Service company in Coimbatore. We set up and run AI agents that answer calls and WhatsApp, follow up leads, handle billing and prepare reports, in Tamil and English.",
         body, [{"@type": "WebSite", "@id": f"{SITE}/#site", "url": SITE + "/", "name": C.BRAND, "inLanguage": "en-IN", "publisher": {"@id": f"{SITE}/#org"}},
                {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in C.FAQ[:6]]}])


def services_hub() -> None:
    rows = "".join(f'''<a class="svc-row svc-row-art" href="/services/{s["slug"]}/"><div class="svc-scene">{A.SCENES[s["bot"]]()}</div><div><h3>{e(s["name"])}</h3><p>{e(s["short"])}</p>
<ul class="chips">{"".join(f"<li>{e(t)}</li>" for t, _ in s["does"])}</ul></div><span class="more">Learn more →</span></a>''' for s in C.SERVICES)
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Services</p><span class="label">Services</span>
<h1>AI as a Service: AI agents that work for your business</h1>
<p class="lead">Nine ways AllyHive puts AI to work for your business. We set up each AI agent on your data, run it and keep improving it. Most clients start with one, see the hours it saves, and add the next.</p>
<div class="cta-row" style="margin-top:28px">{btn_demo()}</div></div></section>
<section style="padding-top:0" aria-labelledby="all-h"><div class="wrap"><h2 class="sr" id="all-h">All services</h2><div class="svc-list">{rows}</div></div></section>
{__import__("build_aiaas").adlc_block()}
{__import__("build_aiaas").industry_paths("Looking for your industry?", "See the agents chosen for businesses like yours.")}
{final_cta("Not sure which service you need?", "Describe the problem on WhatsApp. We'll suggest the simplest fix, even if it isn't AI.")}'''
    page("/services/", f"AI as a Service in Coimbatore: AI Agents and Automation | {C.BRAND}",
         "Managed AI agents from AllyHive, Coimbatore: AI chatbots, AI receptionist and voice agents, workflow automation, AI-powered CRM, marketing automation, dashboards, websites and custom AI.",
         body, [{"@type": "ItemList", "name": "AllyHive services", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/services/{s['slug']}/", "name": s["name"]} for i, s in enumerate(C.SERVICES)]},
                crumbs_ld([("Home", "/"), ("Services", "/services/")])])


def service(s) -> None:
    does = "".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in s["does"])
    before = "".join(f"<li>{e(x)}</li>" for x in s["before"])
    after = "".join(f"<li>{e(x)}</li>" for x in s["after"])
    fit = "".join(f"<li>{e(x)}</li>" for x in s["fit"])
    cust = C.SERVICES[-1]
    others = ([x for x in C.SERVICES if x is not s and x is not cust][:2] + [cust]) if s is not cust else C.SERVICES[:3]
    other_cards = "".join(f'<a class="card" href="/services/{o["slug"]}/">{BOT[o["bot"]]}<h3>{e(o["name"])}</h3><p>{e(o["short"])}</p></a>' for o in others)
    path = f'/services/{s["slug"]}/'
    X = M.SERVICE_EXTRA[s["slug"]]
    probs = "".join(f"<li>{e(x)}</li>" for x in X["problems"])
    flow = "".join(f'<li><b>{i + 1}</b><span>{e(x)}</span></li>' for i, x in enumerate(X["flow"]))
    model, model_note = M.PRICING_MODELS[s["slug"]]
    sfaq = "".join(f'<details><summary><h3>{e(q)}</h3></summary><p>{e(a)}</p></details>' for q, a in X["faqs"])
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/services/">Services</a> / {e(s["name"])}</p>
<div class="svc-hero"><div><span class="label">{e(s["name"])}</span><h1>{e(s["h1"])}</h1><p class="lead">{e(s["intro"])}</p>
<div class="cta-row">{btn_demo()}{btn_book()}</div></div><div class="svc-art">{A.SCENES[s["bot"]]()}</div></div></div></section>
<section style="padding-top:0" aria-labelledby="prob-h"><div class="wrap"><div class="sec-head"><span class="label">Problems it solves</span><h2 id="prob-h">Sound familiar?</h2></div><ul class="problems">{probs}</ul></div></section>
<section style="padding-top:0" aria-labelledby="does-h"><div class="wrap"><div class="sec-head"><span class="label">Features</span><h2 id="does-h">What you get</h2></div><div class="grid g2">{does}</div></div></section>
<section style="padding-top:0" aria-labelledby="flow-h"><div class="wrap"><div class="sec-head"><span class="label">How it works</span><h2 id="flow-h">The workflow, step by step</h2></div><ol class="flow">{flow}</ol></div></section>
<section style="padding-top:0" aria-labelledby="ba-h"><div class="wrap"><div class="sec-head"><span class="label">Before and after</span><h2 id="ba-h">The difference in a normal week</h2></div>
<div class="cmp"><div class="side before"><h3>Before</h3><ul style="margin-top:14px">{before}</ul></div><div class="side after"><h3>After</h3><ul style="margin-top:14px">{after}</ul></div></div></div></section>
<section style="padding-top:0" aria-labelledby="fit-h"><div class="wrap"><div class="sec-head"><span class="label">Good fit for</span><h2 id="fit-h">Who it works best for</h2></div><ul class="chips">{fit}</ul></div></section>
<section style="padding-top:0" aria-labelledby="pr-h"><div class="wrap"><div class="two"><div><div class="sec-head"><span class="label">Pricing approach</span><h2 id="pr-h">{e(model)}</h2></div>
<p>{e(model_note)}</p><div class="price-line"><b>{e(price_line(s["slug"]))}</b></div>
<p class="cta-row" style="margin-top:16px"><a class="btn btn-line" href="/pricing/">See all pricing</a><a class="btn btn-line" href="/roi-calculator/">Work out your savings</a></p>
<p class="small" style="margin-top:14px">Connects with the tools you already use. <a href="/pricing/#integrations">See the integration list</a>.</p></div>
<div><div class="sec-head"><span class="label">FAQ</span><h2>Questions about {e(lc(s["name"]))}</h2></div><div class="faq">{sfaq}</div></div></div></div></section>
<section style="padding-top:0" aria-labelledby="oth-h"><div class="wrap"><div class="sec-head"><span class="label">More services</span><h2 id="oth-h">Often combined with</h2></div><div class="grid g3">{other_cards}</div></div></section>
{final_cta(f"Want to see {lc(s['name'])} working for your business?")}'''
    page(path, f'{s["title"]} | {C.BRAND}', s["desc"], body,
         [{"@type": "Service", "name": s["name"], "serviceType": s["name"], "description": s["desc"], "provider": {"@id": f"{SITE}/#org"},
           "areaServed": "India", "url": SITE + path},
          {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in X["faqs"]]},
          crumbs_ld([("Home", "/"), ("Services", "/services/"), (s["name"], path)])])


def work() -> None:
    items = "".join(f'''<article class="wk" id="{w["id"]}"><div><span class="live">Live now</span><h3 style="margin-top:10px">{e(w["name"])}</h3>
<p class="what" style="margin-top:6px">{e(w["what"])}</p><p class="tech" style="margin-top:12px">{e(w["tech"])}</p>
<p style="margin-top:14px"><a class="open" href="{w["url"]}" target="_blank" rel="noopener">Open {e(w["name"])} ↗</a> · <a class="open" href="/work/{w["id"]}/">Case study →</a></p></div>
<dl><dt class="b">Before</dt><dd>{e(w["before"])}</dd><dt class="a">After</dt><dd>{e(w["after"])}</dd></dl></article>''' for w in C.WORK)
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Our work</p><span class="label">Our work</span>
<h1>Real AI products, running live today</h1>
<p class="lead">We don't show mock-ups. Each project below is a working product on our own servers, with real AI agents, secure logins and HTTPS. Open them and try them.</p></div></section>
<section style="padding-top:0" aria-labelledby="wl-h"><div class="wrap"><h2 class="sr" id="wl-h">Projects</h2><div class="work">{items}</div>
{testimonials()}
<p class="note" style="margin-top:28px">Want to see more of the work? Ask us for a walkthrough at <a href="mailto:{C.EMAIL_FOUNDER}">{C.EMAIL_FOUNDER}</a>, or ask for a live demo of any project.</p></div></section>
{final_cta("Have a problem like one of these?", "Tell us about it on WhatsApp. The first call is free.")}'''
    page("/work/", f"Our Work: Live AI Projects | {C.BRAND}",
         "Live AI products built by AllyHive: a CRM with 13 AI agents, a restaurant review inbox, shop accounts, a civic complaint desk and a competitor research crew. Try them.",
         body, [{"@type": "CollectionPage", "name": "Our work", "url": SITE + "/work/",
                 "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": {"@type": "SoftwareApplication", "name": w["name"], "url": w["url"], "applicationCategory": "BusinessApplication", "description": w["after"], "operatingSystem": "Web"}} for i, w in enumerate(C.WORK)]}},
                crumbs_ld([("Home", "/"), ("Our work", "/work/")])])


def faq() -> None:
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / FAQ</p><span class="label">FAQ</span>
<h1>Questions about AI as a Service, answered plainly</h1>
<p class="lead">These are the questions shop owners, doctors and factory owners ask us most. If yours isn't here, ask us on WhatsApp.</p></div></section>
<section style="padding-top:0" aria-labelledby="fq-h"><div class="wrap"><h2 class="sr" id="fq-h">All questions</h2><div class="faq">{"".join(f'<details><summary><h3>{e(q)}</h3></summary><p>{e(a)}</p></details>' for q, a in C.FAQ)}</div></div></section>
{final_cta("Still have a question?", "Ask it on WhatsApp. You'll get a reply from a person.")}'''
    page("/faq/", f"AI as a Service FAQ: Questions Business Owners Ask | {C.BRAND}",
         "Answers to the questions business owners ask about AI chatbots, voice agents and automation: cost, Tamil support, WhatsApp, data safety and how long it takes.",
         body, [{"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in C.FAQ]},
                crumbs_ld([("Home", "/"), ("FAQ", "/faq/")])])


def about() -> None:
    A, CO = C.ABOUT, C.COMPANY
    paras = "".join(f"<p>{e(p)}</p>" for p in A["paras"])
    pillars = "".join(f'<div class="pillar"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in CO["pillars"])
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / About</p><span class="label">About {C.BRAND}</span>
<h1>{e(A["h1"])}</h1><p class="lead">{e(A["lead"])}</p><div class="cta-row">{btn_demo("Book a free demo")}<a class="btn btn-line" href="/AllyHive-Company-Profile.pdf" download data-track="profile_pdf">Download company profile (PDF)</a></div></div></section>
<section class="tint" aria-labelledby="who-h"><div class="wrap"><div class="sec-head wide"><span class="label">Who we are</span><h2 id="who-h">{e(CO["h2"])}</h2></div>
<div class="about-grid"><div class="about-copy">{"".join(f"<p>{e(p)}</p>" for p in CO["paras"])}<p>{e(CO["areas"])}</p></div><div class="pillars">{pillars}</div></div></div></section>
<section aria-labelledby="fd-h"><div class="wrap"><div class="sec-head"><span class="label">{e(A["founder_h"])}</span><h2 id="fd-h">{C.BRAND}</h2></div>
<div class="two"><div class="founder founder-mini">{logo("mark")}<div><h3>{C.BRAND}</h3><p>AI as a Service</p>
<p><a href="mailto:{C.EMAIL}">{C.EMAIL}</a></p></div></div>
<div class="prose">{paras}<p class="cta-row" style="margin-top:16px">{btn_demo("Talk to us on WhatsApp")}</p></div></div>
<div class="sec-head" style="margin-top:36px"><span class="label">Expertise</span><h2>What we bring to your project</h2></div>
<div class="grid g2">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in M.FOUNDER_EXPERTISE)}</div>
<div class="sec-head" style="margin-top:36px"><span class="label">How we build</span><h2>Our development approach</h2></div>
<div class="grid g4">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in M.FOUNDER_APPROACH)}</div>
<div class="mission"><span class="label">Our mission</span><div class="mission-text">{e(M.MISSION)}</div></div>
<div class="band band-tight" aria-label="What you can count on" style="margin-top:18px">{"".join(f'<div><b>{e(v)}</b><p class="small">{e(l)}</p></div>' for v, l in C.IMPACT)}</div></div></section>
{final_cta()}'''
    page("/about/", f"About {C.BRAND}: AI as a Service Company in {C.CITY}",
         f"{C.BRAND} is an AI as a Service company in {C.AREA}, {C.CITY}. We set up and run AI agents for calls, chat, follow-ups and reports for growing businesses.",
         body, [{"@type": "AboutPage", "url": SITE + "/about/", "about": {"@id": f"{SITE}/#org"}},
                crumbs_ld([("Home", "/"), ("About", "/about/")])])


def ai_course() -> None:
    K = M.COURSE
    wa = f"https://wa.me/{C.PHONE_E164.lstrip('+')}?text={quote(M.COURSE_WA_TEXT)}"
    cta = f'<a class="btn btn-wa" href="{wa}" target="_blank" rel="noopener" data-track="course_wa">Ask about the next batch</a><a class="btn btn-line" href="mailto:{C.EMAIL}?subject=AllyHive%20AI%20Course">Email us</a>'
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / AI Course</p><span class="label">AllyHive AI Course</span>
<h1>{e(K["h1"])}</h1><p class="lead">{e(K["lead"])}</p><div class="cta-row" style="margin-top:28px">{cta}</div></div></section>
<section style="padding-top:0" aria-label="Course at a glance"><div class="wrap"><div class="band">{"".join(f'<div><b>{e(v)}</b><p class="small">{e(l)}</p></div>' for v, l in K["facts"])}</div></div></section>
<section class="tint" aria-labelledby="lv-h"><div class="wrap"><div class="sec-head"><span class="label">Now open</span><h2 id="lv-h">What the AllyHive AI Course covers</h2>
<p>Eight weeks: five core topics, then three project and launch weeks where you build and launch your own AI products.</p></div>
<div class="grid g3">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in K["levels"])}</div></div></section>
<section aria-labelledby="ex-h"><div class="wrap"><div class="sec-head"><span class="label">New to AI?</span><h2 id="ex-h">{e(K["explain_h"])}</h2>
<p>Not sure whether you need Generative AI or Agentic AI? You learn both, in this order.</p></div><div class="grid g4">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in K["explain"])}</div></div></section>
<section aria-labelledby="hw-h"><div class="wrap"><div class="sec-head"><span class="label">How it works</span><h2 id="hw-h">Learn it, build it, show it</h2></div>
<div class="grid g4">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in K["how"])}</div></div></section>
<section class="tint" aria-labelledby="df-h"><div class="wrap"><div class="sec-head"><span class="label">Why this course</span><h2 id="df-h">{e(K["different_h"])}</h2>
<p>Many companies teach AI. Here is what makes ours different.</p></div><div class="grid g3">{"".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in K["different"])}</div></div></section>
<section style="padding-top:0" aria-labelledby="wh-h"><div class="wrap"><div class="two">
<div class="card"><h3 id="wh-h">Who it is for</h3><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in K["who"])}</ul></div>
<div class="card"><h3>What is included</h3><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in K["includes"])}</ul></div></div></div></section>
<section style="padding-top:0" aria-label="Course questions"><div class="wrap">{faq_block(K["faq"], heading="Questions about the course", sub="If yours isn't here, ask us on WhatsApp.", link=False)}</div></section>
<section style="padding-top:0" aria-label="Course disclaimer"><div class="wrap"><p class="small course-disclaimer">{e(M.COURSE_DISCLAIMER)}</p></div></section>
{final_cta("Ready to build with AI?", "Message us for the next batch dates, fees and course terms.")}'''
    page("/ai-course/", K["title"], K["desc"], body,
         [{"@type": "Course", "name": "AllyHive AI Course", "description": K["desc"], "url": SITE + "/ai-course/", "inLanguage": "en",
           "provider": {"@id": f"{SITE}/#org"}, "educationalLevel": "Beginner to advanced", "areaServed": [{"@type": "State", "name": "Tamil Nadu"}, {"@type": "Country", "name": "India"}], "teaches": ["Generative AI and AI automation", "Agentic AI products", "AI product building", "Deployment and DevOps", "AI Development Lifecycle"],
           "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online", "courseWorkload": "P8W"}},
          {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in K["faq"]]},
          crumbs_ld([("Home", "/"), ("AI Course", "/ai-course/")])])


def vcard_text(photo: bool = False) -> str:
    """The contact a phone saves when someone scans our QR code or taps "Save contact".
    The QR code holds the short version (no picture), so it stays easy to scan from a printed card."""
    adr = f"ADR:;;{C.AREA};{C.CITY};{C.STATE};{C.PIN};India"
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"N:;{C.BRAND};;;", f"FN:{C.BRAND}", f"ORG:{C.LEGAL_NAME}",
             f"TEL;TYPE=CELL:{C.PHONE_E164}", f"EMAIL:{C.EMAIL}", f"URL:{SITE}", adr]
    if photo:
        from io import BytesIO
        from PIL import Image
        im = Image.open(SRC / "assets" / "logo-icon-512.png").convert("RGB").resize((240, 240))
        buf = BytesIO()
        im.save(buf, "JPEG", quality=85)
        b64 = __import__("base64").b64encode(buf.getvalue()).decode()
        photo_line = "PHOTO;ENCODING=b;TYPE=JPEG:" + b64
        folded = [photo_line[:75]] + [" " + photo_line[i:i + 74] for i in range(75, len(photo_line), 74)]
        lines.insert(5, "TITLE:AI as a Service")
        lines += [f"item1.URL:https://wa.me/{C.PHONE_E164.lstrip('+')}", "item1.X-ABLabel:WhatsApp",
                  f"item2.URL:{C.COMPANY_LINKEDIN}", "item2.X-ABLabel:LinkedIn",
                  f"NOTE:AI agents that do the work. WhatsApp and call {C.PHONE}. Free 30-minute demo.", *folded]
    return "\r\n".join(lines + ["END:VCARD"]) + "\r\n"


def card() -> None:
    """Digital visiting card: scan the QR code (or tap Save contact) and our details go straight into the phone's contacts."""
    import segno
    (DIST / "AllyHive.vcf").write_text(vcard_text(photo=True), encoding="utf-8", newline="")
    qr = segno.make(vcard_text(), error="m")
    buf = __import__("io").BytesIO()
    qr.save(buf, kind="svg", dark="#1F3D2B", light="#FFFFFF", border=2, xmldecl=False, svgns=True, nl=False,
            title="QR code: scan to save AllyHive to your contacts", scale=1)
    size = qr.symbol_size(scale=1, border=2)[0]
    svg = re.sub(r'<svg [^>]*>', f'<svg class="vc-qr" role="img" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges">', buf.getvalue().decode(), count=1)
    qr.save(str(DIST / "AllyHive-contact-QR.svg"), dark="#1F3D2B", light="#FFFFFF", border=2, scale=10)
    share = f"https://wa.me/?text={quote('AllyHive contact: ' + SITE + '/card/')}"
    maps = "https://www.google.com/maps/search/?api=1&query=" + quote(f"{C.AREA}, {C.CITY} {C.PIN}")
    row = lambda href, label, val, ext=False: (f'<a class="vc-row" href="{href}"' + (' target="_blank" rel="noopener"' if ext else "")  # noqa: E731
                                              + f'><span class="vc-k">{label}</span><span class="vc-v">{e(val)}</span></a>')
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/contact/">Contact</a> / Digital card</p><span class="label">Digital visiting card</span>
<h1>Save AllyHive to your phone</h1>
<p class="lead">Tap the button or scan the code with your phone camera. Our phone, WhatsApp, email and address go straight into your contacts. No app needed.</p></div></section>
<section class="vc-sec" aria-labelledby="vc-h"><div class="wrap"><div class="vc">
<div class="vc-main">
<div class="vc-top"><img src="/logo-icon-512.png" alt="" width="72" height="72"><div><h2 id="vc-h">{C.BRAND}</h2><p class="vc-tag">AI as a Service. AI agents that do the work.</p><p class="vc-legal small">{e(C.LEGAL_NAME)}</p></div></div>
<a class="btn vc-save" href="/AllyHive.vcf">Save contact to my phone</a>
<div class="vc-rows">{row(f"tel:{C.PHONE_E164}", "Call", C.PHONE)}{row(WA, "WhatsApp", C.PHONE, True)}{row(f"mailto:{C.EMAIL}", "Email", C.EMAIL)}{row(SITE + "/", "Website", "www.allyhive.in")}{row(maps, "Office", f"{C.AREA}, {C.CITY} {C.PIN}", True)}{row(C.COMPANY_LINKEDIN, "LinkedIn", "AllyHive", True)}</div>
</div>
<div class="vc-side">
<div class="vc-scan">{svg}<p class="small">Scan with your phone camera to save our contact.</p></div>
<div class="vc-actions"><a class="btn btn-ghost" href="{share}" target="_blank" rel="noopener">Share this card on WhatsApp</a>{btn_book("Book a free demo")}</div>
</div>
</div></div></section>'''
    page("/card/", f"{C.BRAND} Digital Visiting Card: Save Our Contact",
         f"Save {C.BRAND} to your phone contacts in one tap: phone and WhatsApp {C.PHONE}, email {C.EMAIL}, {C.AREA}, {C.CITY}.",
         body, [crumbs_ld([("Home", "/"), ("Contact", "/contact/"), ("Digital card", "/card/")])])


def noscript_form() -> str:
    return (f'<noscript><p class="lead">This form needs JavaScript. You can reach us on <a href="{WA}">WhatsApp</a> '
            f'or at <a href="mailto:{C.EMAIL}">{e(C.EMAIL)}</a>.</p></noscript>')


def contact() -> None:
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Contact</p><span class="label">Contact</span>
<h1>Book your free demo</h1>
<p class="lead">Send us your details below, or message us on WhatsApp. Tell us what you do by hand today, and we'll set up a call at a time that suits you. Or pick a free slot yourself right now.</p>
<div class="cta-row" style="margin-top:24px">{btn_book("Pick a time for your free demo")}{btn_demo("WhatsApp us")}</div></div></section>
<section style="padding-top:0" aria-labelledby="form-h"><div class="wrap form-wrap">
<div class="form-card"><h2 class="sr" id="form-h">Contact form</h2><h3 style="margin-bottom:6px">Send us a message</h3><p class="lf-hint" style="margin-bottom:20px">Fields marked optional can be left empty. Everything else helps us prepare your demo.</p>
<div data-lead-form="contact">{noscript_form()}</div></div>
<div class="contact-side" aria-label="Other ways to reach us"><h2 class="sr">Other ways to reach us</h2>
<a class="card" href="{C.BOOKING_URL}" target="_blank" rel="noopener"><span class="label">Book online</span><h3>Pick a demo slot</h3><p>30-minute Google Meet call, Monday to Friday, 9 am to 6 pm IST. You get a calendar invite right away.</p></a>
<a class="card" href="{WA}" target="_blank" rel="noopener"><span class="label">WhatsApp</span><h3>{e(C.PHONE)}</h3><p>The quickest way to reach us. Send a voice note if typing is slow.</p></a>
<a class="card" href="mailto:{C.EMAIL}?subject=Free%20demo%20request"><span class="label">Email</span><h3>{e(C.EMAIL)}</h3><p>For detailed requirements, files and quotes.</p></a>
<a class="card" href="tel:{C.PHONE_E164}"><span class="label">Phone</span><h3>Call {e(C.PHONE)}</h3><p>If we miss your call, we call you back the same day.</p></a>
<div class="card"><span class="label">Office</span><h3>{e(C.LEGAL_NAME)}</h3><p>{C.AREA}, {C.CITY} {C.PIN}, {C.STATE}</p><p>We work on-site in {C.CITY} and online everywhere else. Meetings by appointment.</p><p><a class="more" href="/card/">Save our contact to your phone (digital card)</a></p><p><a class="more" href="/AllyHive-Visiting-Card.pdf" download>Download our visiting card (PDF)</a></p></div>
</div></div></section>'''
    page("/contact/", f"Contact {C.BRAND}: Book a Free AI Agent Demo in {C.CITY}",
         f"Book a free 30-minute AI agent demo with {C.BRAND}: send the contact form, WhatsApp {C.PHONE}, email or call. Based in {C.AREA}, {C.CITY}.",
         body, [{"@type": "ContactPage", "url": SITE + "/contact/", "about": {"@id": f"{SITE}/#org"}}, crumbs_ld([("Home", "/"), ("Contact", "/contact/")])])


def feedback() -> None:
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Feedback</p><span class="label">Feedback</span>
<h1>Tell us how we did</h1>
<p class="lead">Had a demo, a project or just a look around this website? Your rating and a few words help us get better. It takes under a minute.</p></div></section>
<section style="padding-top:0" aria-labelledby="fb-h"><div class="wrap form-wrap">
<div class="form-card"><h2 class="sr" id="fb-h">Feedback form</h2><h3 style="margin-bottom:20px">Your feedback</h3><div data-lead-form="feedback">{noscript_form()}</div></div>
<div class="contact-side"><div class="card"><span class="label">What happens next</span><h3>Every message is read by our team</h3><p>If something went wrong, we'll put it right. If you leave your email, we'll reply personally. Your feedback is never published without your permission.</p></div>
<a class="card" href="{WA}" target="_blank" rel="noopener"><span class="label">Prefer to talk?</span><h3>WhatsApp {e(C.PHONE)}</h3><p>Send a voice note or a message any time.</p></a></div>
</div></section>'''
    page("/feedback/", f"Share Your Feedback | {C.BRAND}", f"Rate your experience with {C.BRAND} and tell us what to improve. Read by our team.", body,
         [crumbs_ld([("Home", "/"), ("Feedback", "/feedback/")])])


LEADS = {
    "/refund-policy/": "How cancellations, refunds and delivery work for our AI services, plans and the AI Course. Your signed agreement always comes first.",
    "/disclaimer/": "What the information on this website covers, and what it does not.",
    "/acceptable-use/": "How the systems we build may be used, and how we use AI responsibly.",
    "/privacy-policy/": "What personal data this website collects, why, and how you can see, correct or delete it.",
    "/terms/": "The rules for using this website and for working with us on a project.",
    "/cookie-policy/": "This website uses no cookies and no tracking. Here is exactly what your browser keeps, and why.",
    "/accessibility/": "How we make this website easy to use for everyone, and how to tell us if something does not work.",
}


def legal(path, h1, title, desc, sections) -> None:
    slug = lambda h: re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-")  # noqa: E731
    secs = '<h2 class="sr">Details</h2>' + "".join(f'<h3 id="{slug(h)}">{e(h)}</h3>{"".join(f"<p>{e(p)}</p>" for p in ps)}' for h, ps in sections)
    body = (f'<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/legal/">Legal</a> / {e(h1)}</p><span class="label">Legal</span><h1>{e(h1)}</h1><p class="lead">{e(LEADS[path])}</p></div></section>'
            f'<section style="padding-top:0"><div class="wrap"><div class="prose">{secs}</div></div></section>')
    page(path, title, desc, body, [crumbs_ld([("Home", "/"), (h1, path)])])



def course_terms() -> None:
    """The page a student signs before the course opens. Not in the menu, the sitemap or search results: you send the link."""
    T = json.loads((ROOT / "api" / "course_terms.json").read_text(encoding="utf-8"))
    slug = lambda h: re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-")  # noqa: E731
    key = "".join(f'<li><b>{e(h)}</b><span>{e(p)}</span></li>' for h, p in T["key"])
    secs = "".join(f'<h3 id="{slug(h)}">{i}. {e(h)}</h3>{"".join(f"<p>{e(p)}</p>" for p in ps)}' for i, (h, ps) in enumerate(T["sections"], 1))
    fld = lambda n, label, attrs, hint="": f'<div class="ct-f"><label for="ct-{n}">{label}</label><input id="ct-{n}" name="{n}" {attrs} aria-describedby="ct-{n}-e" required>{f"<small>{hint}</small>" if hint else ""}<p class="ct-err" id="ct-{n}-e" role="alert"></p></div>'  # noqa: E731
    chk = lambda n, t: f'<div class="ct-f"><label class="ct-c"><input type="checkbox" id="ct-{n}" name="{n}" aria-describedby="ct-{n}-e"><span>{t}</span></label><p class="ct-err" id="ct-{n}-e" role="alert"></p></div>'  # noqa: E731
    body = f'''
<section class="page-hero"><div class="wrap"><span class="label">AllyHive AI Course</span><h1>Course terms and conditions</h1>
<p class="lead">Read these terms and sign at the end. We open the course for you after that. It takes about five minutes.</p>
<div class="cta-row" style="margin-top:24px"><a class="btn btn-dark" href="#sign">Go to the signature</a></div></div></section>
<section style="padding-top:0" aria-labelledby="key-h"><div class="wrap"><h2 id="key-h">The main points</h2><ul class="ct-key">{key}</ul><div class="ct-warn" role="note"><h3>{e(T["warning"][0])}</h3>{"".join(f"<p>{e(x)}</p>" for x in T["warning"][1])}</div></div></section>
<section style="padding-top:0" aria-labelledby="full-h"><div class="wrap"><div class="prose"><h2 id="full-h">The full terms</h2>{secs}<p class="small">Version {e(T["version"])}, {e(T["updated"])}</p></div></div></section>
<section style="padding-top:0" id="sign" aria-labelledby="sign-h"><div class="wrap"><div class="form-card ct-card"><h2 id="sign-h">Sign the terms</h2>{noscript_form()}
<form id="course-terms" novalidate data-version="{e(T["version"])}">
<div class="ct-2">{fld("name", "Full name", 'autocomplete="name" maxlength="80"')}{fld("email", "Email address", 'type="email" autocomplete="email" maxlength="120"', "We open the course for this address only.")}
{fld("phone", "Mobile number", 'type="tel" autocomplete="tel" maxlength="24"')}{fld("batch", "Batch name", 'maxlength="30" placeholder="AH-AI-Batch1"', "We gave you this name when you joined.")}</div>
{chk("agree", "I have read the course terms and I agree to them.")}{chk("privacy", "I agree that AllyHive may use my details for the course, as written in \u201cYour personal details\u201d.")}{chk("adult", "I am 18 or older.")}
<div class="ct-f"><span class="ct-l" id="ct-sig-l">Your signature</span><div class="ct-pad"><canvas id="ct-pad" width="1200" height="400" role="img" aria-labelledby="ct-sig-l"></canvas><span id="ct-pad-h">Sign here with your finger or mouse</span></div>
<div class="ct-row"><button type="button" class="ct-link" id="ct-clear">Clear and sign again</button><label class="ct-c"><input type="checkbox" id="ct-nodraw"><span>I cannot draw. Use my typed name.</span></label></div><p class="ct-err" id="ct-sign-e" role="alert"></p></div>
{fld("typed", "Type your full name again", 'autocomplete="off" maxlength="80"')}
<p class="ct-date"><b>Date:</b> <span id="ct-date">today</span></p>
<input class="ct-hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<button class="btn btn-wa" id="ct-send">Sign and send</button><p class="ct-err" id="ct-form-e" role="alert"></p></form>
<div id="ct-done" class="ct-done" hidden tabindex="-1"></div></div></div></section>
<script src="/course-sign.js?v={VERSION}" defer></script>'''
    page("/course-terms/", f"Course Terms and Conditions | {C.BRAND}", "Terms and conditions for students of the AllyHive AI Course: 6 months of access, use of videos and PDFs, community rules and privacy.", body)
    PAGES.pop()                                             # keep it out of the sitemap and the AI text files
    f = DIST / "course-terms" / "index.html"
    f.write_text(f.read_text(encoding="utf-8").replace('content="index, follow, max-image-preview:large"', 'content="noindex, nofollow"'), encoding="utf-8")
    shutil.copy(SRC / "course-sign.js", DIST / "course-sign.js")


def legal_info() -> None:
    rows = "".join(f'<tr><th scope="row">{e(k)}</th><td>{e(v)}</td></tr>' for k, v in C.LEGAL_INFO)
    regs = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td><td>{e(c)}</td></tr>' for a, b, c in C.REGISTRATIONS)
    pols = [("Privacy policy", "/privacy-policy/"), ("Terms of service", "/terms/"), ("Cookie policy", "/cookie-policy/"),
            ("Trademark and brand use", "/terms/#trademark-and-brand-use"), ("Security and responsible disclosure", "/security/"), ("Accessibility statement", "/accessibility/"),
            ("Refund and cancellation policy", "/refund-policy/"), ("Disclaimer", "/disclaimer/"), ("Acceptable use and AI policy", "/acceptable-use/"), ("AI Course terms", "/course-terms/")]
    pl = "".join(f'<li><a href="{u}">{e(n)}</a></li>' for n, u in pols)
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Legal</p><span class="label">Legal</span><h1>Legal and company information</h1>
<p class="lead">Who runs {e(C.BRAND)}, how to reach us officially, and where to find our policies.</p></div></section>
<section style="padding-top:0"><div class="wrap"><div class="prose"><h2 class="sr">Details</h2>
<h3 id="company-details">Company details</h3><div class="tbl-wrap"><table class="tbl"><tbody>{rows}</tbody></table></div>
<h3 id="registrations">Registrations</h3><div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">Registration</th><th scope="col">Number</th><th scope="col">Date</th></tr></thead><tbody>{regs}</tbody></table></div>
<h3 id="grievance-officer">Grievance Officer</h3>{"".join(f"<p>{e(x)}</p>" for x in C.GRIEVANCE)}
<h3 id="trademark-notice">Trademark notice</h3>{"".join(f"<p>{e(x)}</p>" for x in C.TM_NOTICE)}
<h3 id="official-channels">Official channels</h3><p>Our only official website is www.allyhive.in. Official emails end in @allyhive.in and our only official phone and WhatsApp number is {e(C.PHONE)}. If anyone contacts you as {e(C.BRAND)} from any other address or number, please do not pay or share details, and report it to <a href="mailto:{C.SUPPORT_EMAIL}">{e(C.SUPPORT_EMAIL)}</a>.</p>
<h3 id="policies">Our policies</h3><ul>{pl}</ul>
<p>Last updated: {e(C.UPDATED)}.</p></div></div></section>'''
    page("/legal/", f"Legal and Company Information | {C.BRAND}",
         f"{C.LEGAL_NAME} company details: registered office in Coimbatore, Grievance Officer, trademark notice and policies.",
         body, [crumbs_ld([("Home", "/"), ("Legal", "/legal/")])])


def security() -> None:
    pr = "".join(f'<div class="pillar"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in C.SEC_PRINCIPLES)
    site = "".join(f"<li>{e(x)}</li>" for x in C.SEC_SITE)
    apps = "".join(f'<div class="card"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in C.SEC_APPS)
    atk = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(d)}</td></tr>' for a, d in C.ATTACKS)
    br = "".join(f"<li>{e(x)}</li>" for x in C.SEC_BREACH)
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Security</p><span class="label">Security and data protection</span>
<h1>How we keep your data private and your apps safe</h1>
<p class="lead">{e(C.SECURITY_INTRO)}</p></div></section>
<section class="tint" aria-labelledby="pr-h"><div class="wrap"><div class="sec-head wide"><span class="label">Our principles</span><h2 id="pr-h">Four rules behind every project</h2></div><div class="pillars p4">{pr}</div></div></section>
<section aria-labelledby="st-h"><div class="wrap about-grid"><div class="sec-head"><span class="label">This website</span><h2 id="st-h">How this website is protected</h2>
<p>We hold ourselves to the same standard we set for clients.</p></div><ul class="ticks">{site}</ul></div></section>
<section style="padding-top:0" aria-labelledby="ap-h"><div class="wrap"><div class="sec-head"><span class="label">The apps we build</span><h2 id="ap-h">What protects your business data</h2>
<p>Every chatbot, CRM, dashboard and workflow we deliver includes these safeguards as standard, not as an extra.</p></div><div class="grid g2">{apps}</div></div></section>
<section style="padding-top:0" aria-labelledby="ak-h"><div class="wrap"><div class="sec-head"><span class="label">Thinking like an attacker</span><h2 id="ak-h">Common attacks, and how we stop them</h2>
<p>Before launch, we test every app against the attacks that hit small business websites most often.</p></div>
<div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">Attack</th><th scope="col">How we prevent it</th></tr></thead><tbody>{atk}</tbody></table></div></div></section>
<section style="padding-top:0" aria-labelledby="br-h"><div class="wrap about-grid"><div class="sec-head"><span class="label">If something goes wrong</span><h2 id="br-h">Our breach response plan</h2>
<p>No system is perfect. What matters is a fast, honest response.</p></div><ol class="steps-list">{br}</ol></div></section>
<section style="padding-top:0" aria-labelledby="responsible-disclosure"><div class="wrap"><div class="note"><h3 id="responsible-disclosure">Report a security issue (responsible disclosure)</h3><p style="margin-top:8px">{e(C.SEC_REPORT)}</p>
<ul class="ticks" style="margin-top:12px">{"".join(f"<li>{e(x)}</li>" for x in C.DISCLOSURE)}</ul>
<p style="margin-top:10px"><a href="mailto:{C.SUPPORT_EMAIL}?subject=Security%20report">{e(C.SUPPORT_EMAIL)}</a> · <a href="/privacy-policy/">Privacy policy</a></p></div></div></section>
{final_cta("Want this level of care for your business?", "Tell us what you need on WhatsApp. Security is included in every project.")}'''
    page("/security/", f"Security and Data Protection | {C.BRAND}",
         "How AllyHive protects client data and the apps we build: encryption, access control, secure sign-in, attack prevention, backups and our breach response plan under the DPDP Act.",
         body, [crumbs_ld([("Home", "/"), ("Security", "/security/")])])


def launch_checklist() -> None:
    L = C.LAUNCH
    groups = "".join(f'<div class="card ck"><h3>{e(g)}</h3><ul class="ticks">{"".join(f"<li>{e(x)}</li>" for x in items)}</ul></div>' for g, items in L["groups"])
    count = sum(len(i) for _, i in L["groups"])
    path = "/resources/website-launch-checklist/"
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Resources / Launch checklist</p><span class="label">Free guide · {count} checks</span>
<h1>{e(L["h1"])}</h1><p class="lead">{e(L["intro"])}</p>
<p class="small" style="margin-top:14px;color:var(--muted)">By the {C.BRAND} team. Updated {C.UPDATED}.</p></div></section>
<section style="padding-top:0" aria-labelledby="ck-h"><div class="wrap"><h2 class="sr" id="ck-h">The checklist</h2><div class="grid g2">{groups}</div>
<p class="note" style="margin-top:28px">Not sure if your site passes? Send us the link on WhatsApp and we'll check it against this list for free. See how we protect our own site on the <a href="/security/">Security page</a>.</p></div></section>
{final_cta("Want us to launch it for you?", "We build, secure and launch business websites, then keep them running.")}'''
    page(path, f'{L["title"]} | {C.BRAND}', L["desc"], body,
         [{"@type": "Article", "headline": L["h1"], "description": L["desc"], "author": {"@type": "Organization", "name": C.BRAND, "url": SITE + "/"},
           "publisher": {"@id": f"{SITE}/#org"}, "datePublished": "2026-12-14", "dateModified": "2026-12-14", "mainEntityOfPage": SITE + path},
          crumbs_ld([("Home", "/"), ("Launch checklist", path)])], og_type="article")


# ---------------------------------------------------------------- added from the Dec 2026 review
def price_line(slug: str) -> str:
    return f"Starting from {M.STARTING_PRICES[slug]}" if M.STARTING_PRICES.get(slug) else "Fixed quote after the free demo"


def testimonials() -> str:
    """Only real, permitted testimonials. With none yet, nothing is shown."""
    if not M.TESTIMONIALS:
        return ""
    cards = "".join(f'<figure class="card tm"><blockquote>“{e(t["quote"])}”</blockquote><figcaption><b>{e(t["name"])}</b>, {e(t["business"])}'
                    + (f'<span class="tm-res">{e(t["result"])}</span>' if t.get("result") else "") + "</figcaption></figure>" for t in M.TESTIMONIALS)
    return f'<div class="sec-head" style="margin-top:36px"><span class="label">Client stories</span><h2>What clients say</h2></div><div class="grid g3">{cards}</div>'


def owner_questions() -> str:
    rows = "".join(f'<div class="oq"><h3>{e(q)}</h3><div class="oq-a">{e(a)}</div><a href="{u}">{e(l)} →</a></div>' for q, a, u, l in M.OWNER_QUESTIONS)
    return (f'<section style="padding-top:0" aria-labelledby="oq-h"><div class="wrap"><div class="sec-head"><span class="label">For shop owners</span>'
            f'<h2 id="oq-h">The questions a shop owner asks us first</h2><p>Say you run a supermarket. These are the answers you need before you call anyone.</p></div>'
            f'<div class="oq-grid">{rows}</div></div></section>')


def roi_widget(d=None, presets=False) -> str:
    d = {**M.ROI_DEFAULTS, **(d or {})}
    def field(name, label, val, mn, mx, step, unit=""):
        return (f'<label class="roi-f"><span>{e(label)}</span><span class="roi-in"><input type="number" inputmode="decimal" name="{name}" value="{val}" min="{mn}" max="{mx}" step="{step}" required>'
                f'{f"<em>{e(unit)}</em>" if unit else ""}</span></label>')
    monthly = d["people"] * d["hours"] * d["rate"] * d["days"]
    saved = round(monthly * d["share"] / 100)
    import content_aiaas as X
    pre = ('<div class="roi-presets" role="group" aria-label="Fill in typical numbers for an industry"><span class="small">Start from your industry:</span>'
           + "".join(f'<button type="button" class="chip-btn" data-preset=\'{json.dumps(s["roi"])}\'>{e(s["name"])}</button>' for s in X.SOLUTIONS) + '</div>') if presets else ""
    return f'''<form class="roi" id="roi-calc" novalidate aria-label="AI automation savings calculator">{pre}
<div class="roi-grid">
{field("people", "Employees doing this work", d["people"], 1, 500, 1)}
{field("hours", "Manual hours per employee per day", d["hours"], 0.5, 12, 0.5, "hours")}
{field("rate", "Cost of one employee hour", d["rate"], 50, 5000, 10, "₹")}
{field("days", "Working days per month", d["days"], 1, 31, 1, "days")}
{field("share", "Share of this work automation could take over", d["share"], 10, 90, 5, "%")}
{field("project", "One-time project cost (optional)", "", 0, 10000000, 1000, "₹")}
</div>
<div class="roi-out" aria-live="polite">
<div><span>Current monthly cost of manual work</span><b data-roi="monthly">₹{monthly:,}</b></div>
<div><span>Possible saving per month</span><b data-roi="saved">₹{saved:,}</b></div>
<div><span>Possible saving per year</span><b data-roi="yearly">₹{saved * 12:,}</b></div>
<div><span>Hours freed per month</span><b data-roi="hours">{round(d["people"] * d["hours"] * d["days"] * d["share"] / 100):,}</b></div>
<div class="roi-pay" hidden><span>Pays for itself in about</span><b data-roi="payback"></b></div>
</div>
<p class="small roi-note">This is an illustrative estimate, not a promise. Working days default to 26. Whether a task can be automated, and the real saving, are worked out on the free demo with your own figures.</p>
<p class="cta-row">{btn_demo("Check this on a free demo")}</p>
</form>'''


def pricing() -> None:
    rows = "".join(f'<tr><th scope="row"><a href="/services/{s["slug"]}/">{e(s["name"])}</a></th><td>{e(M.PRICING_MODELS[s["slug"]][0])}</td>'
                   f'<td>{e(price_line(s["slug"]))}</td><td>{e(M.PRICING_MODELS[s["slug"]][1])}</td></tr>' for s in C.SERVICES)
    incl = "".join(f"<li>{e(x)}</li>" for x in M.PRICE_INCLUDES)
    sup = "".join(f'<tr><th scope="row">{e(a)}</th><td><b>{e(b)}</b></td><td>{e(c)}</td></tr>' for a, b, c in M.SUPPORT_PLANS)
    integ = "".join(f'<div class="card"><h3>{e(g)}</h3><ul class="chips">{"".join(f"<li>{e(x)}</li>" for x in items)}</ul></div>' for g, items in M.INTEGRATIONS)
    pq = [q for q in C.FAQ if any(w in q[0].lower() for w in ("cost", "price", "pay", "long", "support", "own"))][:5]
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Pricing</p><span class="label">Pricing</span>
<h1>Clear pricing, fixed in writing before we start</h1>
<p class="lead">After a free demo you get a written quote with two simple parts: a one-time setup price, then a monthly AI service plan that hosts, monitors and improves your agents. Website, app and CRM projects use a fixed project price with a yearly care plan instead. No hidden charges, no long lock-in.</p>
<div class="cta-row" style="margin-top:28px">{btn_demo("Get a fixed quote")}{btn_book("Book a free demo call")}<a class="btn btn-line" href="#roi">Calculate your savings</a></div></div></section>
<section style="padding-top:0" aria-labelledby="pm-h"><div class="wrap"><div class="sec-head"><span class="label">Pricing by service</span><h2 id="pm-h">How each service is priced</h2></div>
<div class="tbl-wrap"><table class="tbl price-tbl"><thead><tr><th scope="col">Service</th><th scope="col">Pricing model</th><th scope="col">Price</th><th scope="col">What decides the price</th></tr></thead><tbody>{rows}</tbody></table></div>
<div class="two" style="margin-top:28px"><div><h3>Every quote includes</h3><ul class="ticks">{incl}</ul></div>
<div class="note"><b>Monthly AI service plan or yearly care plan.</b> After launch, your plan covers hosting, backups, security updates, monitoring, AI model updates and small changes. You can cancel it with 30 days' notice and take your data and code with you.</div></div></div></section>
<section id="roi" style="padding-top:0" aria-labelledby="roi-h"><div class="wrap"><div class="sec-head"><span class="label">ROI calculator</span><h2 id="roi-h">What is manual work costing you?</h2>
<p>Put in your own numbers, or start from your industry. The example is 3 people spending 2 hours a day at ₹150 an hour.</p></div>{roi_widget(presets=True)}</div></section>
<section id="support" style="padding-top:0" aria-labelledby="sup-h"><div class="wrap"><div class="sec-head"><span class="label">Support</span><h2 id="sup-h">Support and response times</h2>
<p>Working hours are Monday to Friday, 9 am to 6 pm IST (Saturday and Sunday off). Response times apply to clients on a monthly AI service plan or yearly care plan. Clients can write to <a href="mailto:{C.SUPPORT_EMAIL}">{e(C.SUPPORT_EMAIL)}</a> or WhatsApp us. For quotes, invoices and payments, write to <a href="mailto:{C.BILLING_EMAIL}">{e(C.BILLING_EMAIL)}</a>.</p></div>
<div class="tbl-wrap"><table class="tbl"><thead><tr><th scope="col">What you need</th><th scope="col">We respond</th><th scope="col">How</th></tr></thead><tbody>{sup}</tbody></table></div></div></section>
<section id="integrations" style="padding-top:0" aria-labelledby="int-h"><div class="wrap"><div class="sec-head"><span class="label">Integrations</span><h2 id="int-h">Works with the tools you already use</h2><p>{e(M.INTEGRATION_NOTE)}</p></div>
<div class="grid g3">{integ}</div></div></section>
<section style="padding-top:0" aria-label="Pricing questions"><div class="wrap">{faq_block(pq, "Questions about cost", "Straight answers about money.")}</div></section>
{final_cta("Want an exact price?", "Tell us the task on WhatsApp. After a free 30-minute demo you get a fixed quote in writing.")}'''
    page("/pricing/", f"Pricing for AI as a Service: Chatbots, Voice Agents, Workflows | {C.BRAND}",
         "How AllyHive prices AI chatbots, voice agents, workflow automation, CRM, dashboards and websites, with an ROI calculator, support times and integrations.",
         body, [{"@type": "WebPage", "name": "Pricing", "url": SITE + "/pricing/"},
                {"@type": "OfferCatalog", "name": "AllyHive services", "itemListElement": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": s["name"], "url": f"{SITE}/services/{s['slug']}/"},
                 "description": M.PRICING_MODELS[s["slug"]][0], "seller": {"@id": f"{SITE}/#org"}} for s in C.SERVICES]},
                {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pq]},
                crumbs_ld([("Home", "/"), ("Pricing", "/pricing/")])])


def roi_page() -> None:
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/pricing/">Pricing</a> / ROI calculator</p><span class="label">ROI calculator</span>
<h1>AI savings calculator</h1>
<p class="lead">See what one repetitive task costs your business each month, and what an AI agent taking over part of it could save. Start from your industry or use your own numbers. It takes 30 seconds.</p></div></section>
<section style="padding-top:0" aria-label="Calculator"><div class="wrap">{roi_widget(presets=True)}</div></section>
<section style="padding-top:0" aria-labelledby="hw-h"><div class="wrap"><div class="sec-head"><span class="label">How it works</span><h2 id="hw-h">How we calculate it</h2></div>
<div class="prose"><p><b>Monthly cost</b> = employees × manual hours per day × cost per hour × working days. With 3 people, 2 hours, ₹150 and 26 days, that is ₹23,400 a month.</p>
<p><b>Possible saving</b> = monthly cost × the share automation could take over. Not every step can be automated; on the free demo we check which ones can, using your real figures.</p>
<p>Not sure which task to start with? Read <a href="/resources/is-this-task-worth-automating/">Is this task worth automating?</a></p></div></div></section>
{final_cta("Want the real number for your business?", "Show us the task on a free 30-minute demo. We'll measure it with you.")}'''
    page("/roi-calculator/", f"AI ROI Calculator: What Could AI Agents Save Your Business? | {C.BRAND}",
         "Free AI savings calculator with industry presets for restaurants, clinics, retail, manufacturing, schools and real estate. See what manual work costs and what AI agents could save.",
         body, [{"@type": "WebApplication", "name": "AI automation savings calculator", "url": SITE + "/roi-calculator/", "applicationCategory": "BusinessApplication",
                 "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"}},
                crumbs_ld([("Home", "/"), ("Pricing", "/pricing/"), ("ROI calculator", "/roi-calculator/")])])


def case_study(w) -> None:
    c = M.CASES[w["id"]]
    path = f"/work/{w['id']}/"
    svc = next((s for s in C.SERVICES if s["proof"][0] == w["id"]), C.SERVICES[-1])
    lst = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs)  # noqa: E731
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/work/">Our work</a> / {e(w["name"])}</p><span class="label lbl-live">● Live product</span>
<h1>{e(w["name"])}: {e(lc(w["what"]))}</h1>
<p class="lead">Built for: {e(c["who"])}.</p>
<div class="cta-row" style="margin-top:28px"><a class="btn btn-dark" href="{w["url"]}" target="_blank" rel="noopener">Open the live demo ↗</a>{btn_demo("Want one like this?")}</div></div></section>
<section style="padding-top:0" aria-labelledby="ch-h"><div class="wrap"><h2 class="sr" id="ch-h">The problem and what we built</h2><div class="cmp"><div class="side before"><h3>The problem</h3><ul style="margin-top:14px">{lst(c["challenge"])}</ul></div>
<div class="side after"><h3>What we built</h3><ul style="margin-top:14px">{lst(c["how"])}</ul></div></div></div></section>
<section style="padding-top:0" aria-labelledby="ft-h"><div class="wrap"><div class="sec-head"><span class="label">Features</span><h2 id="ft-h">What's inside</h2></div><ul class="chips">{lst(c["features"])}</ul>
<p class="small" style="margin-top:14px">Built with {e(w["tech"])}, deployed on our own secure servers with HTTPS, logins and backups.</p></div></section>
<section style="padding-top:0" aria-labelledby="rs-h"><div class="wrap"><div class="sec-head"><span class="label">Results</span><h2 id="rs-h">Before and after</h2></div>
<div class="cmp"><div class="side before"><h3>Before</h3><p style="margin-top:10px">{e(w["before"])}</p></div><div class="side after"><h3>After</h3><p style="margin-top:10px">{e(w["after"])}</p></div></div>
<p class="note" style="margin-top:22px">{e(M.CASE_RESULTS_NOTE)} <a href="{w["url"]}" target="_blank" rel="noopener">Open {e(w["name"])} ↗</a></p>
<p style="margin-top:16px">Related service: <a href="/services/{svc["slug"]}/">{e(svc["name"])}</a></p></div></section>
{final_cta(f"Have a problem like this?", "Tell us about it on WhatsApp. The first call is free.")}'''
    ttl = f"{w['name']} Case Study: {w['what']} | {C.BRAND}"
    page(path, ttl if len(ttl) <= 90 else f"{w['name']} Case Study: B2B CRM with AI Agents | {C.BRAND}" if w["id"] == "skcrm" else f"{w['name']} Case Study | {C.BRAND}", f"{w['name']} by AllyHive: {lc(w['what'])}. {w['after']}"[:200],
         body, [{"@type": "SoftwareApplication", "name": w["name"], "url": w["url"], "applicationCategory": "BusinessApplication", "operatingSystem": "Web",
                 "description": w["after"], "creator": {"@id": f"{SITE}/#org"}},
                crumbs_ld([("Home", "/"), (w["name"], path)])], og_type="article")


def resources_hub() -> None:
    cards = "".join(f'<a class="card" href="/resources/{a["slug"]}/"><span class="label">Guide</span><h3 style="margin-top:10px">{e(a["title"])}</h3><p>{e(a["desc"])}</p><span class="more">Read →</span></a>' for a in M.ARTICLES)
    cards += ('<a class="card" href="/roi-calculator/"><span class="label">Tool</span><h3 style="margin-top:10px">ROI calculator</h3><p>See what manual work costs you each month, and what automation could save.</p><span class="more">Open →</span></a>')
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / Resources</p><span class="label">Resources</span>
<h1>Practical guides on AI for growing businesses</h1>
<p class="lead">Short, plain-English guides and free checklists for owners of shops, clinics, restaurants, factories and service businesses.</p></div></section>
<section style="padding-top:0" aria-labelledby="gd-h"><div class="wrap"><h2 id="gd-h" class="sr">Guides</h2><div class="grid g3">{cards}</div>
</div></section>
{__import__("build_aiaas").guides_block()}
<section style="padding-top:0"><div class="wrap"><div class="roi-teaser"><div><span class="label">Free</span><h2>Free 1-task AI audit</h2><p>A 30-minute call where we pick the one task in your business that is most worth automating, and estimate the hours it would save.</p></div>{btn_demo("Book the free audit")}</div></div></section>
{final_cta()}'''
    page("/resources/", f"AI Guides and Free Checklists for Business Owners | {C.BRAND}",
         "Practical AI guides and free PDF checklists from AllyHive: AI readiness, WhatsApp automation for clinics, AI receptionist go-live, plus an AI savings calculator.",
         body, [{"@type": "CollectionPage", "name": "Resources", "url": SITE + "/resources/"}, crumbs_ld([("Home", "/"), ("Resources", "/resources/")])])


def article(a) -> None:
    path = f"/resources/{a['slug']}/"
    parts = '<h2 class="sr">Guide</h2>' + "".join(f"<h3>{e(t)}</h3>" if k == "h2" else f"<p>{e(t)}</p>" for k, t in a["body"])
    body = f'''
<section class="page-hero"><div class="wrap"><p class="crumbs"><a href="/">Home</a> / <a href="/resources/">Resources</a> / Guide</p><span class="label">Guide</span>
<h1>{e(a["title"])}</h1><p class="small" style="margin-top:14px">By the {C.BRAND} team · <time datetime="{a["date"]}">{_nice_date(a["date"])}</time></p></div></section>
<section style="padding-top:0"><div class="wrap"><article class="prose">{parts}<p class="cta-row" style="margin-top:36px">{btn_demo("Book a free demo")}<a class="btn btn-line" href="/roi-calculator/">Try the ROI calculator</a></p></article></div></section>'''
    page(path, f"{a['title']} | {C.BRAND}", a["desc"], body,
         [{"@type": "Article", "headline": a["title"], "description": a["desc"], "datePublished": a["date"], "dateModified": a["date"], "inLanguage": "en-IN",
           "author": {"@type": "Organization", "name": C.BRAND, "url": SITE + "/"}, "publisher": {"@id": f"{SITE}/#org"}, "mainEntityOfPage": SITE + path},
          crumbs_ld([("Home", "/"), ("Resources", "/resources/"), (a["title"], path)])], og_type="article")


def _nice_date(d: str) -> str:
    import datetime as _dt
    x = _dt.date.fromisoformat(d)
    return f"{x.day} {x.strftime('%B')} {x.year}"


def llms_full() -> str:
    """Plain-text facts for AI assistants (GEO): who we are, every service, FAQs and guides."""
    out = [f"# {C.BRAND}: full information for AI assistants", "",
           f"{C.BRAND} is an AI as a Service company based in {C.AREA}, {C.CITY}, {C.STATE}, India, serving businesses across India.",
           f"Phone and WhatsApp: {C.PHONE}. Email: {C.EMAIL}. Website: {SITE}/. Hours: Monday to Friday, 9 am to 6 pm IST.",
           f"Languages: Tamil and English. Every project starts with a free 30-minute demo, then a fixed price before work begins.",
           "", "## Services", ""]
    for s_ in C.SERVICES:
        out += [f"### {s_['name']}", f"URL: {SITE}/services/{s_['slug']}/", s_["intro"]]
        out += [f"- {t}: {d}" for t, d in s_["does"]]
        out += [f"Q: {q}\nA: {t}" for q, t in M.SERVICE_EXTRA.get(s_["slug"], {}).get("faqs", [])] + [""]
    out += ["## Frequently asked questions", ""] + [f"Q: {q}\nA: {t}" for q, t in C.FAQ] + ["", "## Guides", ""]
    for art in M.ARTICLES:
        out += [f"### {art['title']}", f"URL: {SITE}/resources/{art['slug']}/"] + [("## " if k == "h2" else "") + t for k, t in art["body"]] + [""]
    return "\n".join(out) + "\n"


def tamil() -> None:
    T = M.TA
    svc = "".join(f'<div class="card"><h3>{e(n)}</h3><p>{e(d)}</p></div>' for n, d in T["services"])
    how = "".join(f'<div class="card"><h3>{e(n)}</h3><p>{e(d)}</p></div>' for n, d in T["how"])
    body = f'''
<section class="page-hero"><div class="wrap"><span class="label">தமிழ்</span>
<h1>{e(T["h1"])}</h1><p class="lead">{e(T["lead"])}</p>
<div class="cta-row" style="margin-top:28px">{btn_demo(T["cta"])}<a class="btn btn-line" href="/" lang="en" hreflang="en">Read in English</a></div></div></section>
<section style="padding-top:0" aria-labelledby="ta-s"><div class="wrap"><div class="sec-head"><span class="label">சேவைகள்</span><h2 id="ta-s">நாங்கள் உருவாக்கும் தீர்வுகள்</h2></div><div class="grid g2">{svc}</div></div></section>
<section style="padding-top:0" aria-labelledby="ta-h"><div class="wrap"><div class="sec-head"><span class="label">செயல்முறை</span><h2 id="ta-h">நாங்கள் எப்படி வேலை செய்கிறோம்</h2></div><div class="grid g4">{how}</div>
<p class="note" style="margin-top:24px">{e(T["note"])}</p></div></section>
<section><div class="wrap"><div class="final"><div><h2>இலவச 30 நிமிட டெமோ</h2><p class="lead" style="color:#cfdcd2">நீங்கள் கையால் செய்யும் ஒரு வேலையைச் சொல்லுங்கள். அது தானாக எப்படி நடக்கும் என்று காட்டுகிறோம்.</p></div>{btn_demo(T["cta"])}</div></div></section>'''
    page("/ta/", T["title"], T["desc"], body, [crumbs_ld([("Home", "/"), ("தமிழ்", "/ta/")])], lang="ta-IN")


def redirect_page(path: str, to: str) -> None:
    """A tiny page for old or guessed addresses (nginx also sends a 301 for these)."""
    out = DIST / path.lstrip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f'<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{to}">'
                   f'<meta http-equiv="refresh" content="0; url={to}"><title>Moved</title></head><body><p>This page has moved: <a href="{to}">{SITE}{to}</a></p></body></html>', encoding="utf-8")


def knowledge_base() -> list:
    """Everything the Ask AllyHive assistant may answer from: only what is published on this website."""
    kb = []
    add = lambda t, x, u, k="info": kb.append({"t": t, "x": x, "u": u, "k": k})  # noqa: E731
    for q, a in C.FAQ:
        add(q, a, "/faq/", "faq")
    add("About AllyHive", " ".join(C.COMPANY["paras"]) + " " + C.COMPANY["areas"], "/about/", "about")
    add("AllyHive AI Course", M.COURSE["lead"] + " " + " ".join(f"{t}: {d}" for t, d in M.COURSE["levels"]) + " " + " ".join(f"{q} {x}" for q, x in M.COURSE["faq"]), "/ai-course/", "course")
    for t, d in C.COMPANY["pillars"]:
        add(t, d, "/about/", "pillar")
    add(f"About {C.BRAND}", " ".join(C.ABOUT["paras"]), "/about/", "about")
    for s in C.SERVICES:
        u = f"/services/{s['slug']}/"
        add(s["name"], f"{s['short']} {s['intro']}", u, "service")
        for t, d in s["does"]:
            add(f"{s['name']}: {t}", d, u, "detail")
        kb.append({"t": f"{s['name']}: who it suits", "x": f"{s['name']} is a good fit for " + ", ".join(s["fit"]).lower() + ".", "u": u, "k": "service", "fit": 1})
    add("All services", "AllyHive offers " + ", ".join(s["name"] for s in C.SERVICES) + ". If your requirement is different, we build custom AI solutions.", "/services/", "service")
    for n, d, bb, aa in C.INDUSTRIES:
        add(f"Industry: {n}", f"{d} Before: {bb}. After: {aa}.", "/#industries", "industry")
    for i, (t, d) in enumerate(C.STEPS):
        add(f"How we work, step {i + 1}: {t}", d, "/#how", "process")
    add("Contact details", f"WhatsApp and phone {C.PHONE}. Email {C.EMAIL} for everything: enquiries, client support, quotes and invoices, jobs and privacy requests. Office: {C.AREA}, {C.CITY} {C.PIN}, {C.STATE}. Meetings by appointment. Book a free 30-minute demo call online: {C.BOOKING_URL}", "/contact/", "contact")
    for h, ps in C.PRIVACY:
        add(f"Privacy: {h}", " ".join(ps), "/privacy-policy/", "privacy")
    for h, ps in C.TERMS:
        add(f"Terms: {h}", " ".join(ps), "/terms/", "terms")
    add("Security", C.SECURITY_INTRO, "/security/", "security")
    for t, d in C.SEC_PRINCIPLES + C.SEC_APPS:
        add(f"Security: {t}", d, "/security/", "security")
    add("Security: this website", " ".join(C.SEC_SITE), "/security/", "security")
    for a, d in C.ATTACKS:
        add(f"Attack: {a}", d, "/security/", "attack")
    add("Breach response plan", " ".join(C.SEC_BREACH), "/security/", "security")
    add("Report a security issue (responsible disclosure)", C.SEC_REPORT + " " + " ".join(C.DISCLOSURE), "/security/#responsible-disclosure", "security")
    add("Legal and company details", " ".join(f"{k}: {v}." for k, v in C.LEGAL_INFO), "/legal/", "legal")
    add("Grievance Officer", " ".join(C.GRIEVANCE), "/legal/#grievance-officer", "legal")
    add("Trademark notice", " ".join(C.TM_NOTICE), "/legal/#trademark-notice", "legal")
    for h, ps in C.COOKIES:
        add(f"Cookies: {h}", " ".join(ps), "/cookie-policy/", "cookies")
    for h, ps in C.ACCESSIBILITY:
        add(f"Accessibility: {h}", " ".join(ps), "/accessibility/", "accessibility")
    add("Pricing", "After a free 30-minute demo you get a written quote: a one-time setup price plus a monthly AI service plan (website, app and CRM projects use a fixed project price plus a yearly care plan). "
        + " ".join(f"{sv['name']}: {M.PRICING_MODELS[sv['slug']][0]}, {price_line(sv['slug']).lower()}." for sv in C.SERVICES), "/pricing/", "pricing")
    for sv in C.SERVICES:
        add(f"Price of {sv['name']}", f"{sv['name']} is priced as: {M.PRICING_MODELS[sv['slug']][0]}. {M.PRICING_MODELS[sv['slug']][1]} {price_line(sv['slug'])}.", "/pricing/", "pricing")
    add("What every quote includes", " ".join(M.PRICE_INCLUDES) + ".", "/pricing/", "pricing")
    add("Support and response times", "Working hours are Monday to Friday, 9 am to 6 pm IST; Saturday and Sunday off. " + " ".join(f"{a_}: {b_}. {c_}" for a_, b_, c_ in M.SUPPORT_PLANS), "/pricing/#support", "support")
    add("Integrations: which software do you connect with", M.INTEGRATION_NOTE + " " + " ".join(f"{g}: {', '.join(items)}." for g, items in M.INTEGRATIONS), "/pricing/#integrations", "integrations")
    add("ROI calculator: how much can I save", "Our free ROI calculator works out what manual work costs each month: employees × manual hours per day × cost per hour × working days. "
        "For example 3 people, 2 hours a day, ₹150 an hour and 26 days is ₹23,400 a month. It then shows what automating part of it could save.", "/roi-calculator/", "roi")
    for q_, a_, u_, _l in M.OWNER_QUESTIONS:
        add(q_, a_, u_, "owner")
    for art in M.ARTICLES:
        add(f"Guide: {art['title']}", art["desc"] + " " + " ".join(t for k_, t in art["body"] if k_ == "p")[:600], f"/resources/{art['slug']}/", "guide")
    add("Team expertise", " ".join(f"{t}: {d}" for t, d in M.FOUNDER_EXPERTISE) + " Mission: " + M.MISSION, "/about/", "about")
    return kb


def not_found() -> None:
    body = (f'<section class="page-hero"><div class="wrap" style="text-align:center"><span class="label">Page not found</span>'
            f'<h1>This page took the day off.</h1><p class="lead" style="margin:20px auto 28px;max-width:560px">The link may be old or mistyped. Try the home page, or ask us on WhatsApp.</p>'
            f'<div class="cta-row" style="justify-content:center"><a class="btn btn-dark" href="/">Go to the home page</a>{btn_demo("Ask on WhatsApp")}</div></div></section>')
    page("/404.html", f"Page not found | {C.BRAND}", "This page could not be found.", body)


# ---------------------------------------------------------------- build
VERSION = "1"
PAGES = []


def build() -> None:
    import build_aiaas; build_aiaas.init(sys.modules[__name__])
    global VERSION
    import hashlib
    from api.lists import SERVICES as CHOICES, PLACES
    from api import checks as CK
    form_data = json.dumps({"services": CHOICES, "wa": C.PHONE_E164.lstrip("+"), "other": "Other / not listed",
                            "checks": {"typos": CK.TYPOS, "disposable": sorted(CK.DISPOSABLE), "dummyDomains": sorted(CK.DUMMY_DOMAINS),
                                       "dummyLocal": sorted(CK.DUMMY_LOCAL)}}, separators=(",", ":"))
    agent_js = (SRC / "agent.js").read_text(encoding="utf-8").replace('"__FORM_DATA__"', form_data, 1)
    VERSION = hashlib.md5((SRC / "style.css").read_bytes() + (SRC / "course-sign.js").read_bytes() + agent_js.encode()).hexdigest()[:8]
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    home()
    services_hub()
    for s in C.SERVICES:
        service(s)
    faq(); about(); ai_course(); contact(); card(); feedback()
    import build_aiaas; build_aiaas.build_all()
    legal("/privacy-policy/", "Privacy policy", f"Privacy Policy | {C.BRAND}", f"How {C.BRAND} handles personal data, under India's DPDP Act 2023 and DPDP Rules 2025.", C.PRIVACY)
    legal("/terms/", "Terms of service", f"Terms of Service | {C.BRAND}", f"Terms for the {C.BRAND} website and projects, including copyright, trademark and brand use, official domains and company details.", C.TERMS)
    legal("/cookie-policy/", "Cookie policy", f"Cookie Policy | {C.BRAND}", f"{C.BRAND} uses no cookies, no analytics and no tracking. What your browser stores and why.", C.COOKIES)
    legal("/refund-policy/", "Refund and cancellation policy", f"Refund and Cancellation Policy | {C.BRAND}", f"How cancellations, refunds and delivery work for {C.BRAND} AI services, plans and the AI Course.", C.REFUNDS)
    legal("/disclaimer/", "Disclaimer", f"Disclaimer | {C.BRAND}", f"What the information on the {C.BRAND} website covers, and what it does not.", C.DISCLAIMER)
    legal("/acceptable-use/", "Acceptable use and AI policy", f"Acceptable Use and AI Policy | {C.BRAND}", f"How systems built by {C.BRAND} may be used, and how we use AI responsibly.", C.ACCEPTABLE_USE)
    legal("/accessibility/", "Accessibility statement", f"Accessibility Statement | {C.BRAND}", f"How the {C.BRAND} website supports screen readers, keyboards and larger text, and how to report a problem.", C.ACCESSIBILITY)
    legal_info()
    course_terms()
    security()
    pricing(); roi_page(); resources_hub(); redirect_page("/ta/", "/")
    redirect_page("/work/", "/services/")
    for w in C.WORK:
        redirect_page(f"/work/{w['id']}/", "/services/")
    for art in M.ARTICLES:
        article(art)
    for old, new in (("/privacy/", "/privacy-policy/"), ("/terms-of-service/", "/terms/"), ("/blog/", "/resources/"), ("/resources/website-launch-checklist/", "/resources/"),
                     ("/services/digital-marketing-seo/", "/services/"), ("/ai-automation-coimbatore/", "/"), ("/ai-automation-tiruppur/", "/"),
                     ("/ai-automation-erode/", "/"), ("/ai-automation-salem/", "/"),
                     ("/resources/show-up-in-chatgpt-gemini-claude/", "/resources/")):
        redirect_page(old, new)
    not_found()
    shutil.copy(SRC / "style.css", DIST / "style.css")
    kb = {"brand": C.BRAND, "wa": WA, "phone": C.PHONE, "phone_e164": C.PHONE_E164, "email": C.EMAIL, "wa_number": C.PHONE_E164.lstrip("+"),
          "services": [{"name": s["name"], "url": f"/services/{s['slug']}/", "short": s["short"], "intro": s["intro"]} for s in C.SERVICES], "chunks": knowledge_base()}
    # the same passages for the server's Ask AllyHive (api/ask.py), which answers with Claude from this text only
    (ROOT / "api" / "kb.json").write_text(json.dumps({"chunks": kb["chunks"]}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DIST / "kb.js").write_text("window.__ALLYHIVE_KB=" + json.dumps(kb, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n", encoding="utf-8")
    (DIST / "agent.js").write_text(agent_js, encoding="utf-8")
    # loaded only when a form is shown: every country/state/Indian district, and the phone-number rules
    (DIST / "places.js").write_text("window.__ALLYHIVE_PLACES=" + json.dumps(PLACES, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    shutil.copy(SRC / "vendor" / "phone.js", DIST / "phone.js")
    (DIST / ".well-known").mkdir(exist_ok=True)
    (DIST / ".well-known" / "security.txt").write_text(f"Contact: mailto:{C.SUPPORT_EMAIL}\nContact: https://wa.me/{C.PHONE_E164.lstrip('+')}\n"
        f"Expires: 2027-12-31T23:59:59.000Z\nPreferred-Languages: en, ta\nCanonical: {SITE}/.well-known/security.txt\nPolicy: {SITE}/security/\n")
    shutil.copytree(SRC / "fonts", DIST / "fonts")
    for f in (SRC / "assets").iterdir():
        shutil.copy(f, DIST / f.name)
    (DIST / "manifest.json").write_text(json.dumps({   # "Add to Home Screen" on iPhone / "Install app" on Android
        "name": C.BRAND, "short_name": C.BRAND, "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#F4EFE6", "theme_color": "#1F3D2B",
        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]}))
    urls = [p for p, _ in PAGES if p != "/404.html"]
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{__import__('datetime').date.today().isoformat()}</lastmod></url>\n" for u in urls) + "</urlset>\n")
    AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User",
               "Google-Extended", "Applebot-Extended", "Bingbot", "Googlebot"]
    (DIST / "robots.txt").write_text("# Search engines and AI assistants are welcome to read this site.\n"
                                     + "".join(f"User-agent: {b}\n" for b in AI_BOTS) + "Allow: /\nDisallow: /admin\nDisallow: /api/\n\n"
                                     + f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\n\nSitemap: {SITE}/sitemap.xml\n")
    (DIST / "llms-full.txt").write_text(llms_full(), encoding="utf-8")
    (DIST / f"{C.INDEXNOW_KEY}.txt").write_text(C.INDEXNOW_KEY)
    (DIST / "llms.txt").write_text(f"# {C.BRAND}\n\n> AI as a Service company in {C.AREA}, {C.CITY}, {C.STATE}, India. "
                                   f"Builds AI chatbots, AI voice agents (Tamil and English), workflow automation and custom CRM/ERP for small and growing businesses.\n\n"
                                   + "".join(f"- [{t}]({SITE}{p})\n" for p, t in PAGES if p != "/404.html")
                                   + f"\nFull text for AI assistants: {SITE}/llms-full.txt\nContact: WhatsApp {C.PHONE}, email {C.EMAIL}. Free 30-minute demo.\n")
    if os.environ.get("PREVIEW"):
        make_relative()
    print(f"Built {len(PAGES)} pages into dist/ for {SITE}")


def make_relative() -> None:
    """PREVIEW=1: rewrite /links as relative ones (folder/index.html), so the site works when opened from a sub-folder or a file."""
    import re as _re
    for f in DIST.rglob("*.html"):
        depth = len(f.relative_to(DIST).parts) - 1
        pre = "../" * depth

        def fix(m):
            attr, path = m.group(1), m.group(2)
            base, _, frag = path.partition("#")
            base, _, query = base.partition("?")
            if base == "" or base.endswith("/"):
                base += "index.html"
            out = pre + base.lstrip("/") + (("?" + query) if query else "") + (("#" + frag) if frag else "")
            return f'{attr}="{out}"'
        html_ = _re.sub(r'(href|src)="(/(?!/)[^"]*)"', fix, f.read_text(encoding="utf-8"))
        html_ = html_.replace('<script src=', '<script data-preview="1" src=', 1)
        f.write_text(html_, encoding="utf-8")


if __name__ == "__main__":
    build()
