/* Kural — civic grievance portal front end. Plain JS, strict CSP (no inline scripts or styles). */
(() => {
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const root = $("#root");
const S = { cfg: null, user: null, zones: null, lang: "en", zone: "", ward: "", counts: {}, list: { urgency: "", department: "", q: "", page: 1 } };

const DEPT = { water_supply: ["Water supply", "குடிநீர்"], sewage_drainage: ["Sewage & drainage", "சாக்கடை & வடிகால்"], roads: ["Roads", "சாலைகள்"],
  streetlights: ["Streetlights", "தெருவிளக்கு"], solid_waste: ["Garbage / solid waste", "திடக்கழிவு"], public_health: ["Public health", "பொது சுகாதாரம்"],
  encroachment: ["Encroachment", "ஆக்கிரமிப்பு"], property_tax: ["Property tax", "சொத்து வரி"], other: ["Other", "பிற"] };
const DEPT_EX = { water_supply: "No supply, low pressure, contaminated water, pipe leak", sewage_drainage: "Overflowing manhole, blocked drain, UGD",
  roads: "Potholes, damaged roads, unclosed trenches", streetlights: "Lights not working, hanging wires, damaged poles",
  solid_waste: "Garbage not collected, burning, overflowing bins", public_health: "Mosquitoes, dengue, stray dogs, fogging",
  encroachment: "Footpath shops, illegal parking, blocked roads", property_tax: "Receipts, assessment, name transfer", other: "Anything else" };
const URG = ["critical", "high", "medium", "low"];
const URGC = { critical: "#E4472B", high: "#F08A70", medium: "#F5B41A", low: "#C9CBEF" };
const L = (en, ta) => (S.lang === "ta" && ta ? ta : en);
const dl = k => L(...(DEPT[k] || [k || "—"]));

function esc(v) { return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function toast(msg, bad) { const t = $("#toast"); t.textContent = msg; t.className = "show" + (bad ? " bad" : ""); clearTimeout(t._h); t._h = setTimeout(() => t.className = "", 3400); }
function fd(s) { if (!s) return "—"; const d = new Date(s.length <= 10 ? s + "T00:00:00" : s); return isNaN(d) ? esc(s) : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }); }
function ft(s) { if (!s) return "—"; return new Date(s).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }); }
const today = () => new Date().toISOString().slice(0, 10);
function getCookie(n) { const m = document.cookie.match(new RegExp("(?:^|; )" + n + "=([^;]*)")); return m ? decodeURIComponent(m[1]) : ""; }
function setCookie(n, v) { document.cookie = `${n}=${encodeURIComponent(v)}; path=/; max-age=31536000; samesite=strict`; }

async function api(path, opts = {}) {
  const o = { credentials: "same-origin", headers: {}, ...opts };
  if (o.json !== undefined) { o.body = JSON.stringify(o.json); o.headers["Content-Type"] = "application/json"; delete o.json; }
  const r = await fetch(path, o);
  if (r.status === 401 && !path.startsWith("/api/auth") && !path.startsWith("/api/public")) { S.user = null; location.hash = "#/login"; throw new Error("Please sign in."); }
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) { const m = typeof data === "object" ? (Array.isArray(data.detail) ? "Please check the details you entered." : data.detail) : "Request failed."; throw new Error(m || "Request failed."); }
  return data;
}
function after() {
  $$("[data-w]").forEach(e => requestAnimationFrame(() => { e.style.width = e.dataset.w + "%"; }));
  $$("[data-bg]").forEach(e => { e.style.background = e.dataset.bg; if (e.dataset.fg) e.style.color = e.dataset.fg; });
  $$("[data-h]").forEach(e => e.style.setProperty("--h", e.dataset.h + "px"));
  $$("[data-delay]").forEach(e => e.style.animationDelay = e.dataset.delay + "s");
  $$("[data-c]").forEach(e => e.style.setProperty("--c", e.dataset.c));
  const io = "IntersectionObserver" in window ? new IntersectionObserver(es => es.forEach(x => { if (x.isIntersecting) { x.target.classList.add("in"); io.unobserve(x.target); } }), { threshold: .1 }) : null;
  $$(".reveal").forEach(e => io ? io.observe(e) : e.classList.add("in"));
}
const IC = {
  desk: '<path d="M4 13h6V4H4zm10 7h6V4h-6zM4 20h6v-4H4z"/>', list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  map: '<path d="M4 4h7v7H4zm9 0h7v7h-7zM4 13h7v7H4zm9 0h7v7h-7z"/>', doc: '<path d="M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3"/>',
  up: '<path d="M12 16V4m-5 5 5-5 5 5M4 20h16"/>', bolt: '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>', log: '<path d="M5 4h14v16H5zM8 8h8M8 12h8M8 16h5"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>', help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.7M12 17h.01"/>',
  out: '<path d="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10"/>', chart: '<path d="M4 20V10m6 10V4m6 16v-7m4 7H2"/>', org: '<path d="M4 20V8l8-4 8 4v12M9 20v-6h6v6"/>',
  alert: '<path d="M12 3 2 20h20zM12 10v4m0 3h.01"/>', up2: '<path d="M7 17 17 7M9 7h8v8"/>', clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  check: '<path d="m5 12 5 5 9-10"/>', flag: '<path d="M5 21V4h11l-2 4 2 4H5"/>', users: '<circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0M16 4a3 3 0 0 1 0 6M21 20a6 6 0 0 0-4-5.6"/>',
  bot: '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 4v4M9 14h.01M15 14h.01"/>', star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>', inbox: '<path d="M4 4h16v16H4zM4 14h5l1 2h4l1-2h5"/>', down: '<path d="M12 4v12m-5-5 5 5 5-5M4 20h16"/>',
  phone: '<path d="M5 4h4l2 5-3 2a11 11 0 0 0 5 5l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 6a2 2 0 0 1 2-2"/>', pin: '<path d="M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12z"/><circle cx="12" cy="9" r="2.5"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'
};
const ico = n => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[n] || ""}</svg>`;
const urgChip = u => u ? `<span class="chip u-${esc(u)}">${esc(L(u, { critical: "மிக அவசரம்", high: "அவசரம்", medium: "நடுத்தரம்", low: "குறைவு" }[u]))}</span>` : "";
const statChip = s => `<span class="chip s-${esc(s)}">${esc((s || "").replace("_", " "))}</span>`;
const lvlChip = l => l > 1 ? `<span class="chip l-${l}">L${l} ${l === 2 ? "Zone" : "City"}</span>` : "";

async function loadZones() { if (!S.zones) S.zones = (await api("/api/public/zones")).zones; return S.zones; }
const allWards = () => (S.zones || []).flatMap(z => z.wards.map(w => ({ ...w, zone: z.name })));
const wardName = w => `Ward ${w.number}${w.area ? " · " + w.area : ""}`;

/* ====================================================================== PUBLIC SITE (Kural SaaS + citizen app) */
const NAV = [["product", "Product", "தயாரிப்பு"], ["agents", "AI agents", "AI முகவர்கள்"], ["cities", "For cities", "நகரங்களுக்கு"], ["report", "Citizen app", "குடிமக்கள் செயலி"], ["status", "Live status", "நேரலை நிலை"]];

function a11yBar() {
  const h = document.documentElement, fs = ["sm", "", "lg", "xl"].find(v => v ? h.classList.contains("fs-" + v) : !["sm", "lg", "xl"].some(x => h.classList.contains("fs-" + x)));
  return `<span class="a11ybar" role="group" aria-label="${L("Text size and contrast", "எழுத்து அளவு, மாறுபாடு")}">${[["sm", "A-", "Smaller text"], ["", "A", "Normal text"], ["lg", "A+", "Larger text"], ["xl", "A++", "Largest text"]].map(([v, t, a]) => `<button data-action="fs" data-v="${v}" aria-label="${a}" aria-pressed="${fs === v}" class="${fs === v ? "on" : ""}">${t}</button>`).join("")}<button data-action="hc" aria-label="${L("High contrast", "உயர் மாறுபாடு")}" aria-pressed="${h.classList.contains("hc")}" class="${h.classList.contains("hc") ? "on" : ""}">${L("Contrast", "மாறுபாடு")}</button></span>`;
}
function brandMark() { return `<a class="kbrand" href="#/"><img src="/assets/logo.svg" alt=""><span>Kural<small>AI grievance desk</small></span></a>`; }
function siteNav(route) {
  return `<header class="snav"><div class="in">${brandMark()}
   <nav class="links" aria-label="Main">${NAV.map(([r, en, ta]) => `<a href="#/${r}" class="${route === r ? "on" : ""}">${L(en, ta)}</a>`).join("")}</nav>
   <div class="acts"><button class="pill" data-action="lang" data-v="${S.lang === "en" ? "ta" : "en"}" aria-label="Switch language">${S.lang === "en" ? "தமிழ்" : "EN"}</button>
    <a class="btn ghost small" href="#/login">${L("Sign in", "உள்நுழைக")}</a><a class="btn small hide-s" href="#/demo">${L("Live demo", "நேரடி டெமோ")}</a>
    <button class="burger" data-action="pubmenu" aria-label="Open menu">☰</button></div></div>
   <div class="mnav">${NAV.map(([r, en, ta]) => `<a href="#/${r}">${L(en, ta)}</a>`).join("")}<a href="#/track">${L("Track a report", "புகார் நிலையை அறிய")}</a><a href="#/demo">${L("Live demo", "நேரடி டெமோ")}</a><a href="#/faq" data-action="openhelp">${L("Quick help", "உடனடி உதவி")}</a><button type="button" class="mlang" data-action="lang" data-v="${S.lang === "en" ? "ta" : "en"}">${S.lang === "en" ? "தமிழில் பார்க்க" : "View in English"}</button></div></header>`;
}
function siteFoot() {
  return `<footer class="sfoot"><div class="in">
   <div>${brandMark()}<p class="muted">${L("AI agents that read, route and resolve civic complaints in English, Tamil and Tanglish.", "தமிழ், ஆங்கிலம், Tanglish — எந்த மொழியில் வந்தாலும் குடிமக்களின் புகார்களை AI முகவர்கள் படித்து, சரியான இடத்துக்கு அனுப்பி, தீர்வு காண உதவுகின்றன.")}</p></div>
   <div><h4>${L("Product", "தயாரிப்பு")}</h4><a href="#/product">${L("Features", "அம்சங்கள்")}</a><a href="#/agents">${L("AI agents", "AI முகவர்கள்")}</a><a href="#/cities">${L("For cities", "நகரங்களுக்கு")}</a><a href="#/demo">${L("Live demo", "நேரடி டெமோ")}</a></div>
   <div><h4>${L("Citizen app", "குடிமக்கள் செயலி")}</h4><a href="#/report">${L("Report an issue", "புகார் அளிக்க")}</a><a href="#/track">${L("Track a report", "புகார் நிலையை அறிய")}</a><a href="#/wards">${L("Find my ward", "என் வார்டு எது?")}</a><a href="#/status">${L("Live status", "நேரலை நிலை")}</a></div>
   <div><h4>${L("Company", "நிறுவனம்")}</h4><a href="#/contact">${L("Contact & demo", "தொடர்பு & டெமோ")}</a><a href="/privacy">${L("Privacy", "தனியுரிமை")}</a><a href="/terms">${L("Terms", "விதிமுறைகள்")}</a><a href="#/faq">FAQ</a></div></div>
   <div class="bar"><span>© 2026 Kural · SK Mini Mart, Coimbatore</span><span class="a11y">${L("Accessibility", "அணுகல்தன்மை")} ${a11yBar()}</span></div></footer>`;
}
function site(route, title, body, o = {}) {
  document.title = `${title} — Kural`;
  root.innerHTML = `<a class="skip" href="#main">Skip to main content</a>${siteNav(route)}<main id="main" tabindex="-1" class="${o.full ? "" : "swrap"}">${o.app ? appHead(o.app) : ""}${body}</main>${siteFoot()}`;
  $("#helpFab").hidden = false;
  helpLabels();
  after();
}
function helpLabels() {
  const i = $("#helpForm input"); if (i) i.placeholder = L("Ask anything about Kural", "குரல் பற்றி எதையும் கேளுங்கள்");
  const t = $("#helpPanel header strong"); if (t) t.textContent = L("Quick help", "விரைவு உதவி");
  const first = $("#helpLog .bot"); if (first && !first.dataset.set) { first.textContent = L("Vanakkam! Ask me anything about Kural — reporting, tracking, wards, deadlines, voice complaints, agents, plans or privacy.", "வணக்கம்! குரல் பற்றி எதையும் கேளுங்கள் — புகார், நிலை, வார்டு, காலக்கெடு, குரல் புகார், முகவர்கள், தனியுரிமை."); }
}
function appHead([en, ta, sub]) {
  return `<div class="apphead"><div class="aphead-top"><span class="chip ws">${ico("org")} ${esc(L(S.cfg.org, S.cfg.org_ta))}</span>${a11yBar()}</div><h1>${L(en, ta)}</h1>${sub ? `<p class="muted">${sub}</p>` : ""}
   <div class="tabsbar">${[["report", "Report", "புகாரளி"], ["track", "Track", "நிலை"], ["wards", "Find my ward", "எனது வார்டு"], ["status", "Live status", "நேரலை"]].map(([r, e, t]) => `<a href="#/${r}" class="${location.hash === "#/" + r ? "on" : ""}">${L(e, t)}</a>`).join("")}</div></div>`;
}

async function pHome() {
  const st = await api("/api/public/stats");
  const feed = [["Ward 45", "Sewage overflow near Nehru Street", "critical", "Tanglish"], ["Ward 37", "Streetlights dark on Bharathi Nagar for 4 days", "high", "Tamil"],
    ["Ward 73", "No drinking water supply, tanker needed", "high", "English"], ["Ward 12", "Garbage not cleared near the market", "medium", "Tanglish"]];
  site("", "AI grievance desk for cities", `
  <section class="hero2"><div class="in">
   <div class="copy"><span class="eyebrow">${L("Multi-agent AI · English · தமிழ் · Tanglish", "பல முகவர் AI · தமிழ் · English · Tanglish")}</span>
    <h1>${L("Every complaint, <span class=\"grad\">sorted before</span> anyone reads it.", "ஒவ்வொரு புகாரும், <span class=\"grad\">யாரும் படிக்கும் முன்பே</span> வகைப்படுத்தப்படும்.")}</h1>
    <p class="lead">${L("Kural is a SaaS grievance desk for municipal bodies, panchayats and large townships. Its AI agents read each complaint, find the ward and department, set the deadline, draft a reply in the citizen's language and escalate anything that runs late.", "நகராட்சிகள், பஞ்சாயத்துகள், பெரிய குடியிருப்புகளுக்கான SaaS குறைதீர் மேசை. AI முகவர்கள் வார்டு, துறை, காலக்கெடு, பதில் அனைத்தையும் தானாக செய்கின்றன.")}</p>
    <div class="ctas"><a class="btn big" href="#/demo">${L("Open the live demo", "நேரடி டெமோவைத் திறக்க")}</a><a class="btn ghost big" href="#/report">${L("Try the citizen app", "குடிமக்கள் செயலியை முயற்சிக்க")}</a></div>
    <ul class="ticks"><li>${L("Live in a day — no hardware", "ஒரே நாளில் பயன்பாட்டுக்கு — கூடுதல் கருவிகள் தேவையில்லை")}</li><li>${L("Phone & Aadhaar masked before AI", "AI பார்க்கும் முன்பே தொலைபேசி, ஆதார் எண்கள் மறைக்கப்படும்")}</li><li>${L("Works on any phone", "எந்தக் கைபேசியிலும் இயங்கும்")}</li></ul></div>
   <div class="mock" aria-label="Product preview"><div class="mbar"><span>kural · ${L("Inbox", "உள்பெட்டி")}</span></div>
    <div class="mkpis"><div><b>${st.total}</b><span>${L("reports", "புகார்கள்")}</span></div><div><b>${st.total ? Math.round(100 * st.resolved / st.total) : 0}%</b><span>${L("closed", "தீர்வு")}</span></div><div><b>${st.rating ?? "—"}★</b><span>${L("rating", "மதிப்பீடு")}</span></div></div>
    ${feed.map((f, i) => `<div class="mrow" data-delay="${0.15 + i * 0.15}"><div><b>${f[1]}</b><small>${f[0]} · ${f[3]} · ${L("routed by Triage Agent", "வகைப்படுத்தல் முகவர் அனுப்பியது")}</small></div>${urgChip(f[2])}</div>`).join("")}
    <div class="magent" data-delay="0.8">${ico("bot")} ${L("Main Agent → Reply Agent: Tamil reply drafted", "தலைமை முகவர் → பதில் முகவர்: தமிழில் பதில் தயார்")}</div></div>
  </div></section>
  <section class="band2"><div class="in fit"><span class="muted">${L("Built for", "யாருக்காக")}</span>${["Municipal corporations", "Town & village panchayats", "Gated townships", "Councillor & MLA offices", "Industrial estates"].map(x => `<span class="tag">${x}</span>`).join("")}</div></section>
  <section class="sec reveal"><div class="in split"><div><span class="eyebrow">${L("90-second tour", "90 வினாடி விளக்க வீடியோ")}</span><h2>${L("Watch a complaint go from WhatsApp to closed.", "வாட்ஸ்அப்பில் வந்த புகார் தீர்வு பெறும் வரை — பாருங்கள்.")}</h2><p class="lead">${L("Citizen report, AI triage, ward queue, field crew, escalation and the weekly brief — in one short video.", "குடிமக்கள் புகார், AI வகைப்படுத்தல், வார்டு பணிப்பட்டியல், களக் குழு, மேலனுப்புதல், வார அறிக்கை — எல்லாம் ஒரே சிறிய வீடியோவில்.")}</p><button class="btn" data-action="demo-start">${L("Start live demo", "நேரடி டெமோவைத் தொடங்க")}</button></div>
   ${tourPlayer()}</div></section>
  <section class="sec reveal" id="features"><div class="in"><span class="eyebrow">${L("What it does", "இது என்ன செய்கிறது")}</span><h2>${L("One desk from the first WhatsApp message to the closing photo.", "முதல் வாட்ஸ்அப் செய்தியிலிருந்து, வேலை முடிந்த புகைப்படம் வரை — எல்லாம் ஒரே மேசையில்.")}</h2>
   <div class="feat">${[["bolt", "Multilingual intake", "CSV, counter, phone, WhatsApp and the citizen app — English, Tamil script and Tanglish."], ["pin", "Ward-smart routing", "Understands “Ward 45”, “W45” or “வார்டு 45” and hands it to that ward's team."],
     ["alert", "Safety-first triage", "Live wires, sewage in homes or dengue always jump to critical, even if the AI hesitates."], ["doc", "Reply drafts", "A polite acknowledgement in the citizen's own language, ready to send."],
     ["up2", "Auto-escalation", "Late items climb from ward team to zone lead to city head — no chasing."], ["chart", "Live insight", "Hotspots, SLA tracker, ratings and a weekly AI brief with real numbers."]]
     .map(([i, t, d]) => `<div class="fcard"><span class="fic">${ico(i)}</span><h3>${t}</h3><p>${d}</p></div>`).join("")}</div></div></section>
  <section class="sec dark reveal"><div class="in split"><div><span class="eyebrow">${L("Under the hood", "உள்ளே என்ன நடக்கிறது")}</span><h2>${L("A team of 26 AI agents, managed by one.", "ஒரு தலைமை முகவர் வழிநடத்தும் 26 AI முகவர்களின் குழு.")}</h2>
    <p>${L("The Main Agent plans every job and hands it to six specialists — Intake, Ward Routing, Triage, Reply, Escalation and Insight — each with its own small helpers. Every hand-over is logged, so you can see exactly who did what.", "தலைமை முகவர் ஒவ்வொரு வேலையையும் திட்டமிட்டு, பெறுதல், வார்டு வழிநடத்தல், வகைப்படுத்தல், பதில், மேலனுப்புதல், நுண்ணறிவு என்ற ஆறு நிபுணர் முகவர்களிடம் ஒப்படைக்கிறது. ஒவ்வொன்றுக்கும் தனி உதவியாளர்கள் உண்டு. ஒவ்வொரு ஒப்படைப்பும் பதிவாவதால், யார் என்ன செய்தார்கள் என்று தெளிவாகப் பார்க்கலாம்.")}</p><a class="btn mari" href="#/agents">${L("See the agent map", "முகவர் வரைபடத்தைப் பார்க்க")}</a></div>
    <div class="alist"><div class="arow main"><b>Main Agent</b><span>${L("plans every job", "ஒவ்வொரு வேலையையும் திட்டமிடுகிறது")}</span></div>${["Intake", "Ward Routing", "Triage", "Reply", "Escalation", "Insight"].map((x, i) => `<div class="arow"><b>${x} Agent</b><span>${i === 2 ? L("4 helpers", "4 உதவி முகவர்கள்") : L("3 helpers", "3 உதவி முகவர்கள்")}</span></div>`).join("")}</div></div></section>
  <section class="sec reveal"><div class="in"><span class="eyebrow">${L("How it works", "எப்படி வேலை செய்கிறது")}</span><h2>${L("Four steps. Zero sorting.", "நான்கே படிகள். கையால் பிரிக்கும் வேலையே இல்லை.")}</h2>
   <div class="steps4">${[["Capture", "Citizens report in the app; staff add counter, phone or bulk CSV."], ["Understand", "Agents mask numbers, detect language, find ward, department and urgency."], ["Act", "Ward teams assign field crew, close with a note; citizens track and rate."], ["Improve", "Escalations, SLA tracker and the weekly brief show where to send people."]]
     .map(([t, d], i) => `<div class="st"><b>0${i + 1}</b><h3>${t}</h3><p>${d}</p></div>`).join("")}</div></div></section>
  <section class="sec reveal" id="plans"><div class="in"><span class="eyebrow">${L("Getting started", "தொடங்குவது எப்படி")}</span><h2>${L("Start with a free pilot.", "இலவச சோதனை ஓட்டத்துடன் தொடங்குங்கள்.")}</h2>
   <div class="plans"><div class="plan"><h3>Pilot</h3><p class="price">${L("Free · 30 days", "இலவசம் · 30 நாட்கள்")}</p><ul><li>${L("Up to 10 wards", "10 வார்டுகள் வரை")}</li><li>${L("All 26 agents", "அனைத்து 26 முகவர்கள்")}</li><li>${L("Citizen app on your link", "உங்கள் இணைப்பில் குடிமக்கள் செயலி")}</li></ul><a class="btn ghost" href="#/contact">${L("Request pilot", "சோதனை ஓட்டம் கேட்க")}</a></div>
    <div class="plan hot"><span class="chip">${L("Most chosen", "அதிகம் தேர்வு செய்யப்படுவது")}</span><h3>City</h3><p class="price">${L("Per ward, billed yearly", "வார்டு ஒன்றுக்கு, ஆண்டுக் கட்டணம்")}</p><ul><li>${L("Zones, wards & teams", "மண்டலங்கள், வார்டுகள், குழுக்கள்")}</li><li>${L("Auto-escalation & SLA tracker", "தானியங்கி மேலனுப்புதல் & காலக்கெடு கண்காணிப்பு")}</li><li>${L("Weekly AI brief", "வார AI அறிக்கை")}</li></ul><a class="btn" href="#/contact">${L("Talk to us", "எங்களுடன் பேசுங்கள்")}</a></div>
    <div class="plan"><h3>Enterprise</h3><p class="price">${L("Custom", "தனிப்பயன்")}</p><ul><li>${L("Your own server or cloud", "உங்கள் சொந்த சர்வர் அல்லது கிளவுட்")}</li><li>${L("Integrations & SSO", "பிற மென்பொருள் இணைப்பு & ஒற்றை உள்நுழைவு (SSO)")}</li><li>${L("Dedicated support", "தனிப்பட்ட ஆதரவுக் குழு")}</li></ul><a class="btn ghost" href="#/contact">${L("Contact sales", "விற்பனைக் குழுவைத் தொடர்புகொள்ள")}</a></div></div></div></section>`, { full: true });
}

async function pProduct() {
  site("product", "Product", `<section class="pagehero"><span class="eyebrow">${L("Product", "தயாரிப்பு")}</span><h1>${L("Everything a grievance cell needs, in one workspace.", "குறைதீர் பிரிவுக்குத் தேவையான அனைத்தும், ஒரே பணியிடத்தில்.")}</h1></section>
   <div class="feat">${[["inbox", "Issue queues", "Inbox, Urgent, In progress, Escalated, Overdue, Closed, Needs review and Citizen reports — with live counts."], ["map", "Ward heatmap", "See which streets keep reporting the same problem."],
     ["users", "Field crew", "Assign the right person in the ward and record what was done."], ["clock", "SLA tracker", "On-time % for every ward, with escalations shown."],
     ["doc", "AI weekly brief", "Numbers counted in code, wording written by AI. Print-ready."], ["star", "Citizen ratings", "Citizens rate each closed report; see it by ward and crew."],
     ["shield", "Privacy guard", "Phone, email and Aadhaar masked before AI. Teams see only their wards."], ["down", "Excel exports", "Every view exports to Excel with Tamil intact."]]
     .map(([i, t, d]) => `<div class="fcard"><span class="fic">${ico(i)}</span><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>
   <div class="cta2"><h2>${L("See it with real sample data.", "மாதிரித் தரவுடன் நேரடியாகப் பாருங்கள்.")}</h2><a class="btn big" href="#/demo">${L("Open the live demo", "நேரடி டெமோவைத் திறக்க")}</a></div>`);
}
async function pAgents() {
  const r = await api("/api/public/agents");
  site("agents", "AI agents", `<section class="pagehero"><span class="eyebrow">LangChain · OpenAI</span><h1>${L("1 main agent · 6 specialists · 19 helpers", "1 தலைமை முகவர் · 6 நிபுணர்கள் · 19 உதவியாளர்கள்")}</h1>
   <p class="lead">${L("Every hand-over goes Main → specialist → Main. The Main Agent checks each result before the next step, and every run is logged for audit.", "ஒவ்வொரு ஒப்படைப்பும் தலைமை → நிபுணர் → தலைமை என்றே நடக்கும். அடுத்த படிக்கு முன் தலைமை முகவர் ஒவ்வொரு முடிவையும் சரிபார்க்கிறது; தணிக்கைக்காக ஒவ்வொரு ஓட்டமும் பதிவாகிறது.")}</p></section>${agentTree(r.agents, false)}`);
}
function pCities() {
  site("cities", "For cities", `<section class="pagehero"><span class="eyebrow">${L("For cities", "நகரங்களுக்கு")}</span><h1>${L("Built around how civic bodies actually work.", "உள்ளாட்சி அமைப்புகள் உண்மையில் எப்படி வேலை செய்கின்றனவோ, அப்படியே வடிவமைக்கப்பட்டது.")}</h1></section>
   <div class="roles">${[["users", "Citizens", "Report in any language, track with a number, rate the fix. No login."], ["pin", "Ward teams", "Pick a ward, work the queue, assign crew, close with a note."],
     ["org", "Zone leads", "Receive anything late from their wards automatically."], ["chart", "City head & admin", "Whole-city pulse, team access, zones & wards, agents, audit trail."]]
     .map(([i, t, d]) => `<div class="fcard"><span class="fic">${ico(i)}</span><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>
   <h2 class="mt">${L("Auto-escalation ladder", "தானியங்கி மேலனுப்புதல் படிநிலை")}</h2><div class="ladder2">${[["1", "Ward team", "Gets it instantly with a deadline by urgency."], ["2", "Zone lead", "If the deadline passes."], ["3", "City head", "If it is still open after twice the time."]].map(([n, t, d]) => `<div><b>${n}</b><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>
   <h2 class="mt">${L("Response targets", "பதில் இலக்குகள்")}</h2><div class="sla4">${URG.map(u => `<div>${urgChip(u)}<b>${S.cfg.sla[u]} ${S.cfg.sla[u] === 1 ? "day" : "days"}</b></div>`).join("")}</div>
   <p class="muted fine">${L("Every customer sets its own zones, wards, categories and teams.", "ஒவ்வொரு வாடிக்கையாளரும் தங்கள் மண்டலங்கள், வார்டுகள், வகைகள், குழுக்களைத் தாங்களே அமைத்துக்கொள்ளலாம்.")}</p>`);
}

async function pReport() {
  await loadZones();
  S.rec = { blob: null, mode: "type" };
  site("report", "Report an issue", `<div class="grid two"><form class="card formcard" id="lodgeForm" novalidate>
   <div class="modes" role="tablist"><button type="button" class="pill on" data-action="rmode" data-v="type" role="tab" aria-selected="true">${ico("doc")} ${L("Type it", "எழுதி அனுப்ப")}</button><button type="button" class="pill" data-action="rmode" data-v="voice" role="tab" aria-selected="false">🎙 ${L("Say it", "பேசி அனுப்ப")}</button></div>
   <div id="voiceBox" class="voicebox" hidden><div class="row2"><div class="field"><label for="v-lang">${L("I will speak in", "நான் பேசும் மொழி")}</label><select id="v-lang"><option value="ta">தமிழ்</option><option value="en">English</option><option value="hi">हिन्दी</option></select></div>
     <div class="field"><label>&nbsp;</label><button type="button" class="btn big mic" id="micBtn" data-action="mic">🎙 ${L("Start recording", "பதிவைத் தொடங்கு")}</button></div></div>
     <p class="muted fine" id="micStatus">${L("Tap the button, say what the problem is and where, then tap again to stop. Up to 2 minutes.", "பொத்தானைத் தட்டி, பிரச்சினையும் இடமும் சொல்லுங்கள்; முடிந்ததும் மீண்டும் தட்டுங்கள். அதிகபட்சம் 2 நிமிடம்.")}</p><audio id="micPlay" controls hidden></audio></div>
   <div class="row2"><div class="field"><label for="l-name">${L("Your name", "உங்கள் பெயர்")} <span class="req">*</span></label><input id="l-name" name="name" maxlength="80" required autocomplete="name"></div>
   <div class="field"><label for="l-mob">${L("Mobile number", "கைபேசி எண்")} <span class="req">*</span></label><input id="l-mob" name="mobile" inputmode="numeric" maxlength="10" required placeholder="98XXXXXXXX" autocomplete="tel-national"></div></div>
   <div class="row3"><div class="field"><label for="l-zone">${L("Zone", "மண்டலம்")} <span class="req">*</span></label><select id="l-zone" name="zone"><option value="">${L("Select zone", "மண்டலம்")}</option>${S.zones.map(z => `<option value="${z.id}">${esc(L(z.name, z.name_ta))}</option>`).join("")}</select></div>
   <div class="field"><label for="l-ward">${L("Ward", "வார்டு")} <span class="req">*</span></label><select id="l-ward" name="ward_id" disabled><option value="">${L("Select zone first", "முதலில் மண்டலம்")}</option></select></div>
   <div class="field"><label for="l-town">${L("Town / area", "ஊர் / பகுதி")} <span class="req">*</span></label><input id="l-town" name="town" maxlength="60" required placeholder="${L("e.g. Gandhipuram", "எ.கா. காந்திபுரம்")}"></div></div>
   <div class="field"><label for="l-text" id="l-text-label">${L("What's the problem?", "என்ன பிரச்சினை?")} <span class="req">*</span></label><textarea id="l-text" name="text" maxlength="2000" placeholder="${L("e.g. Streetlight near the bus stop has not worked for 4 days.", "எ.கா. பேருந்து நிறுத்தம் அருகே 4 நாட்களாக விளக்கு எரியவில்லை.")}"></textarea></div>
   <div class="field"><label for="l-addr">${L("Street / landmark (optional)", "தெரு / அடையாளம்")}</label><input id="l-addr" name="address" maxlength="200"></div>
   <div class="field"><label for="l-photo">${L("Photo of the problem (optional)", "பிரச்சினையின் படம் (விருப்பம்)")}</label><input id="l-photo" type="file" accept="image/*" capture="environment"><span class="muted fine">${L("JPG or PNG, up to 8 MB. Location data inside the photo is removed.", "JPG/PNG, 8 MB வரை. படத்தில் உள்ள இருப்பிடத் தகவல் நீக்கப்படும்.")}</span></div>
   <p class="locrow"><button type="button" class="btn ghost small" data-action="geo">📍 ${L("Add my current location", "என் இருப்பிடத்தைச் சேர்")}</button> <span id="geoStatus" class="muted fine">${L("Optional — helps the crew find the spot.", "விருப்பம் — இடத்தைக் கண்டுபிடிக்க உதவும்.")}</span></p>
   <input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
   <label class="check"><input type="checkbox" name="consent" id="l-consent"><span>${L("Share my name, mobile and location only with the team handling this report", "என் பெயர், கைபேசி எண், இருப்பிடம் இந்தப் புகாரைக் கையாளும் குழுவுடன் மட்டுமே பகிரப்படலாம்")} (<a href="/privacy" target="_blank">${L("privacy", "தனியுரிமை")}</a>).</span></label>
   <p class="err" id="lErr"></p><button class="btn big full" id="sendBtn">${L("Send report", "புகாரை அனுப்பு")}</button></form>
   <aside id="lodgeOut"><div class="card soft"><h3>${ico("bot")} ${L("What happens next", "அடுத்து")}</h3><ol><li>${L("You get a tracking number instantly.", "உடனே கண்காணிப்பு எண்.")}</li><li>${L("Kural's agents route it to your ward team with a deadline.", "முகவர்கள் வார்டு குழுவுக்கு அனுப்பும்.")}</li><li>${L("Track it any time and rate the fix.", "நிலை அறிந்து மதிப்பிடுங்கள்.")}</li></ol><p class="notice">${L("Write in English, Tamil or Tanglish. Don't add Aadhaar or bank numbers.", "தமிழ்/ஆங்கிலத்தில் எழுதலாம். ஆதார்/வங்கி எண்கள் வேண்டாம்.")}</p>
   <p class="notice">🎙 ${L("Prefer to speak? Choose 'Say it' and talk in Tamil, English or Hindi. Your recording reaches the ward team with your words written out.", "பேச விருப்பமா? 'பேசி அனுப்ப' தேர்வு செய்து தமிழ், ஆங்கிலம் அல்லது இந்தியில் பேசுங்கள். உங்கள் குரல் பதிவும் எழுத்து வடிவமும் வார்டு குழுவுக்குச் செல்லும்.")}</p></div></aside></div>`,
    { app: ["Report an issue", "புகார் அளிக்க", L("Water, drains, roads, lights, garbage — it reaches the right team in seconds.", "சரியான குழுவை நொடிகளில் சேரும்.")] });
  const z = $("#l-zone"), w = $("#l-ward");
  z.addEventListener("change", () => { const zone = S.zones.find(x => String(x.id) === z.value); w.disabled = !zone;
    w.innerHTML = zone ? `<option value="">${L("Select ward", "வார்டு")}</option>` + zone.wards.map(x => `<option value="${x.id}">${esc(wardName(x))}</option>`).join("") : `<option value="">${L("Select zone first", "முதலில் மண்டலம்")}</option>`; });
  w.addEventListener("change", () => { const wd = allWards().find(x => String(x.id) === w.value); if (wd && wd.area && !$("#l-town").value) $("#l-town").value = wd.area; });
  $("#lodgeForm").addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target, err = $("#lErr"); err.textContent = "";
    const voiceMode = S.rec.mode === "voice";
    const body = { name: f.name.value.trim(), mobile: f.mobile.value.trim(), ward_id: Number(f.ward_id.value), text: f.text.value.trim(), address: f.address.value.trim(), town: f.town.value.trim(), consent: f.consent.checked, website: f.website.value, lat: S.geo?.lat ?? null, lng: S.geo?.lng ?? null };
    if (voiceMode && !S.rec.blob) return err.textContent = L("Please record your complaint first.", "முதலில் உங்கள் புகாரைப் பதிவு செய்யுங்கள்.");
    if (!/^[6-9]\d{9}$/.test(body.mobile)) return err.textContent = L("Enter a valid 10-digit mobile number.", "சரியான 10 இலக்கக் கைபேசி எண்ணை உள்ளிடவும்.");
    if (!body.ward_id) return err.textContent = L("Please choose your zone and ward.", "உங்கள் மண்டலத்தையும் வார்டையும் தேர்வு செய்யவும்.");
    if (!body.town) return err.textContent = L("Please enter your town or area.", "உங்கள் ஊர் / பகுதியை உள்ளிடவும்.");
    if (!voiceMode && body.text.length < 10) return err.textContent = L("Please describe the problem in a sentence or two.", "பிரச்சினையை ஓரிரு வாக்கியங்களில் விவரிக்கவும்.");
    if (!body.consent) return err.textContent = L("Please tick the sharing box.", "பகிர்வுக்கான பெட்டியைத் தேர்வு செய்யவும்.");
    const b = $("#sendBtn"); b.disabled = true; b.textContent = L("Sending…", "அனுப்புகிறது…");
    try {
      let r;
      if (voiceMode) {
        const fd = new FormData(); const ext = (S.rec.blob.type.includes("mp4") ? "m4a" : S.rec.blob.type.includes("ogg") ? "ogg" : "webm");
        fd.append("audio", S.rec.blob, "complaint." + ext);
        [["name", body.name], ["mobile", body.mobile], ["ward_id", body.ward_id], ["town", body.town], ["lang", $("#v-lang").value], ["transcript", body.text], ["consent", body.consent], ["website", body.website]].forEach(([k, v]) => fd.append(k, v));
        if (S.geo) { fd.append("lat", S.geo.lat); fd.append("lng", S.geo.lng); }
        r = await api("/api/public/voice-grievance", { method: "POST", body: fd });
      } else r = await api("/api/public/grievances", { method: "POST", json: body });
      const pic = $("#l-photo").files[0]; let picNote = "";
      if (pic) { const pf = new FormData(); pf.append("photo", pic); pf.append("ext_id", r.ext_id); pf.append("last4", body.mobile.slice(-4));
        try { await api("/api/public/photo", { method: "POST", body: pf }); picNote = L("Photo attached.", "படம் இணைக்கப்பட்டது."); } catch (x) { picNote = L("Report saved, but the photo could not be added: ", "புகார் சேமிக்கப்பட்டது; படம் சேர்க்க முடியவில்லை: ") + x.message; } }
      $("#lodgeOut").innerHTML = `<div class="receipt"><p>${L("Report received", "புகார் பெறப்பட்டது")}</p><div class="no">${esc(r.ext_id)}</div>
        <dl class="kv mt"><dt>${L("Team", "குழு")}</dt><dd>${esc(r.department)}</dd><dt>${L("Priority", "முன்னுரிமை")}</dt><dd>${urgChip(r.urgency) || L("Being checked", "சரிபார்க்கப்படுகிறது")}</dd><dt>${L("Target date", "இலக்கு தேதி")}</dt><dd>${fd(r.due)}</dd>${r.heard ? `<dt>${L("We heard", "நாங்கள் கேட்டது")}</dt><dd>${esc(r.heard)}</dd>` : ""}</dl>
        ${r.same_as ? `<p class="notice">${L(`The same problem was already reported in your ward (${r.same_as}). Your report is linked to it, so the crew sees ${r.others} people waiting and you are updated when it is fixed.`, `இதே பிரச்சினை உங்கள் வார்டில் ஏற்கனவே பதிவாகியுள்ளது (${r.same_as}). உங்கள் புகார் அதனுடன் இணைக்கப்பட்டது; சரிசெய்யப்பட்டதும் உங்களுக்கும் தெரியும்.`)}</p>` : ""}
        ${picNote ? `<p class="fine">${esc(picNote)}</p>` : ""}
        <p class="fine muted">${L("Keep this number. Track it with the last 4 digits of your mobile.", "இந்த எண்ணைப் பத்திரமாக வைத்துக்கொள்ளுங்கள்.")}</p><p class="ctas"><a class="btn" href="#/track">${L("Track it", "நிலையை அறிய")}</a>${shareLink(r.ext_id)}</p></div>`;
      f.reset(); w.disabled = true; S.rec.blob = null; S.geo = null; $("#micPlay").hidden = true; toast(L("Report received: ", "புகார் பெறப்பட்டது: ") + r.ext_id);
    } catch (x) { err.textContent = x.message; } finally { b.disabled = false; b.textContent = L("Send report", "புகாரை அனுப்பு"); }
  });
}
function setReportMode(m) {
  S.rec.mode = m;
  $$("[data-action=rmode]").forEach(b => { const on = b.dataset.v === m; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
  $("#voiceBox").hidden = m !== "voice";
  $("#l-text-label").innerHTML = m === "voice" ? L("What we heard (you can correct it)", "நாங்கள் கேட்டது (திருத்தலாம்)") : `${L("What's the problem?", "என்ன பிரச்சினை?")} <span class="req">*</span>`;
}
async function toggleMic() {
  const btn = $("#micBtn"), st = $("#micStatus");
  if (S.rec.recorder && S.rec.recorder.state === "recording") { S.rec.recorder.stop(); return; }
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) { st.textContent = L("This browser can't record audio. Please type your complaint.", "இந்த உலாவியில் பதிவு செய்ய முடியாது. தயவுசெய்து எழுதுங்கள்."); return; }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { st.textContent = L("Microphone permission was not given. Allow it in the browser, or type instead.", "மைக் அனுமதி கிடைக்கவில்லை. அனுமதி தாருங்கள் அல்லது எழுதுங்கள்."); return; }
  const type = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus", "audio/webm"].find(t => MediaRecorder.isTypeSupported?.(t)) || "";
  const rec = new MediaRecorder(stream, type ? { mimeType: type } : {}); const chunks = []; S.rec.recorder = rec;
  rec.ondataavailable = ev => ev.data.size && chunks.push(ev.data);
  rec.onstop = () => { stream.getTracks().forEach(t => t.stop()); clearInterval(S.rec.timer); try { S.rec.sr?.stop(); } catch {}
    S.rec.blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" }); const pl = $("#micPlay"); pl.src = URL.createObjectURL(S.rec.blob); pl.hidden = false;
    btn.classList.remove("live"); btn.innerHTML = "🎙 " + L("Record again", "மீண்டும் பதிவு செய்"); st.textContent = L("Recorded. Check the text below, fill your details and send.", "பதிவாகிவிட்டது. கீழே உள்ள எழுத்தைச் சரிபார்த்து, விவரங்களை நிரப்பி அனுப்புங்கள்."); };
  rec.start(); const t0 = Date.now(); btn.classList.add("live"); btn.innerHTML = "■ " + L("Stop", "நிறுத்து");
  S.rec.timer = setInterval(() => { const sec = Math.round((Date.now() - t0) / 1000); st.textContent = `● ${L("Recording", "பதிவாகிறது")} ${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`; if (sec >= 120) rec.stop(); }, 500);
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) { try { const sr = new SR(); S.rec.sr = sr; sr.lang = { ta: "ta-IN", en: "en-IN", hi: "hi-IN" }[$("#v-lang").value]; sr.continuous = true; sr.interimResults = false;
    const base = $("#l-text").value ? $("#l-text").value + " " : ""; let heard = "";
    sr.onresult = ev => { for (let i = ev.resultIndex; i < ev.results.length; i++) if (ev.results[i].isFinal) heard += ev.results[i][0].transcript + " "; $("#l-text").value = (base + heard).trim(); };
    sr.start(); } catch {} }
}
function addLocation() {
  const st = $("#geoStatus");
  if (!navigator.geolocation) { st.textContent = L("Location is not available in this browser.", "இந்த உலாவியில் இருப்பிடம் கிடைக்காது."); return; }
  st.textContent = L("Finding your location…", "இருப்பிடம் தேடப்படுகிறது…");
  navigator.geolocation.getCurrentPosition(p => { S.geo = { lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6) }; st.textContent = `✓ ${L("Location added", "இருப்பிடம் சேர்க்கப்பட்டது")} (±${Math.round(p.coords.accuracy)} m)`; },
    () => { st.textContent = L("Location permission was not given — that's fine, the town and ward are enough.", "இருப்பிட அனுமதி இல்லை — பரவாயில்லை, ஊரும் வார்டும் போதும்."); }, { enableHighAccuracy: true, timeout: 10000 });
}
function shareLink(no) {
  const msg = L(`My Kural report number is ${no}. Track it at ${location.origin}/#/track`, `என் குரல் புகார் எண் ${no}. நிலையை அறிய: ${location.origin}/#/track`);
  return `<a class="btn ghost" href="https://wa.me/?text=${encodeURIComponent(msg)}" target="_blank" rel="noopener">${L("Share on WhatsApp", "வாட்ஸ்அப்பில் பகிர")}</a>`;
}
async function trackPhoto(q, kind, el) {
  try { const res = await fetch("/api/public/photo-view", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...q, kind }) });
    if (!res.ok) return; const url = URL.createObjectURL(await res.blob());
    el.innerHTML = `<figure><img src="${url}" alt="${kind === "before" ? L("Photo of the problem", "பிரச்சினையின் படம்") : L("Photo after the fix", "சரிசெய்த பின் படம்")}"><figcaption class="muted fine">${kind === "before" ? L("Before", "முன்") : L("After", "பின்")}</figcaption></figure>`;
  } catch { /* photo is optional */ }
}
async function pTrack() {
  site("track", "Track a report", `<div class="grid two"><form class="card formcard" id="trackForm">
   <div class="field"><label for="t-no">${L("Tracking number", "கண்காணிப்பு எண்")}</label><input id="t-no" name="no" required maxlength="40" placeholder="KRL-261205-AB12CD"></div>
   <div class="field"><label for="t-l4">${L("Last 4 digits of your mobile", "கைபேசியின் கடைசி 4 இலக்கங்கள்")}</label><input id="t-l4" name="l4" inputmode="numeric" maxlength="4" required></div>
   <p class="err" id="tErr"></p><button class="btn big full">${L("Show status", "நிலையைக் காட்டு")}</button>
   ${S.cfg.demo ? `<p class="demo-box">${L("Just exploring?", "சும்மா பார்க்கிறீர்களா?")} <button type="button" class="btn small ghost" data-action="sample-track">${L("Use a sample report", "மாதிரிப் புகாரைப் பயன்படுத்த")}</button></p>` : ""}</form><section id="trackOut"></section></div>`,
    { app: ["Track a report", "புகார் நிலை", L("See every step, and rate the fix once it's closed.", "ஒவ்வொரு படியையும் பாருங்கள்; வேலை முடிந்ததும் தீர்வை மதிப்பிடுங்கள்.")] });
  $("#trackForm").addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target; $("#tErr").textContent = "";
    const q = { ext_id: f.no.value.trim(), last4: f.l4.value.trim() };
    try { showTrack(await api("/api/public/track", { method: "POST", json: q }), q); } catch (x) { $("#tErr").textContent = x.message; }
  });
}
function showTrack(r, q) {
  const st = { new: L("Received", "பெறப்பட்டது"), assigned: L("Crew assigned", "குழு ஒதுக்கப்பட்டது"), in_progress: L("Work in progress", "பணி நடைபெறுகிறது"), resolved: L("Closed", "தீர்க்கப்பட்டது"), needs_review: L("Being checked", "பரிசீலனையில்") }[r.status] || r.status;
  const steps = ["new", "assigned", "in_progress", "resolved"], at = Math.max(0, steps.indexOf(r.status));
  $("#trackOut").innerHTML = `<div class="card"><h3>${esc(r.ext_id)} ${lvlChip(r.level)}</h3>
   <div class="prog">${steps.map((s, i) => `<span class="${i <= at ? "on" : ""}">${[L("Received", "பெறப்பட்டது"), L("Assigned", "ஒதுக்கீடு"), L("Working", "பணி"), L("Closed", "தீர்வு")][i]}</span>`).join("")}</div>
   <dl class="kv"><dt>${L("Status", "நிலை")}</dt><dd><b>${esc(st)}</b></dd><dt>${L("Ward", "வார்டு")}</dt><dd>${esc(r.ward)} · ${esc(r.zone)}</dd><dt>${L("Team", "குழு")}</dt><dd>${esc(r.department)} ${urgChip(r.urgency)}</dd>
   <dt>${L("Reported", "புகார் நாள்")}</dt><dd>${fd(r.date)}</dd><dt>${L("Target date", "இலக்கு")}</dt><dd>${fd(r.due)}</dd>${r.resolution_note ? `<dt>${L("What was done", "செய்யப்பட்ட வேலை")}</dt><dd>${esc(r.resolution_note)}</dd>` : ""}</dl>
   ${r.reply ? `<div class="reply ta">${esc(r.reply)}</div>` : ""}
   ${r.duplicate_of ? `<p class="notice">${L(`Linked to ${r.duplicate_of}: the same problem reported earlier in your ward. When it is fixed, your report closes too.`, `${r.duplicate_of} உடன் இணைக்கப்பட்டது: உங்கள் வார்டில் முன்பே பதிவான அதே பிரச்சினை. அது சரிசெய்யப்பட்டதும் உங்கள் புகாரும் முடிவடையும்.`)}</p>` : ""}
   ${r.me_too ? `<p class="notice">${L(`${r.me_too} other ${r.me_too === 1 ? "person has" : "people have"} reported the same problem.`, `மேலும் ${r.me_too} பேர் இதே பிரச்சினையைப் பதிவு செய்துள்ளனர்.`)}</p>` : ""}
   <div class="photos mt"><div id="phB"></div><div id="phA"></div></div>
   ${!r.has_before && r.status !== "resolved" ? `<form id="addPhoto" class="mt"><label for="tp">${L("Add a photo of the problem", "பிரச்சினையின் படத்தைச் சேர்க்க")}</label><input id="tp" type="file" accept="image/*" capture="environment"> <button class="btn small">${L("Upload photo", "படத்தைப் பதிவேற்று")}</button></form>` : ""}
   <p class="mt">${shareLink(r.ext_id)}</p>
   <h4 class="mt">${L("Timeline", "காலவரிசை")}</h4><ol class="timeline">${r.events.map(e => `<li><b>${esc(e.action)}</b> · ${esc(e.actor)}<br><span class="muted fine">${ft(e.created_at)}</span></li>`).join("")}</ol>
   ${r.status === "resolved" && !r.rating ? `<form id="rateForm" class="mt"><h4>${L("Rate the fix", "தீர்வை மதிப்பிடுங்கள்")}</h4><div class="stars" role="radiogroup">${[1, 2, 3, 4, 5].map(n => `<button type="button" data-action="star" data-v="${n}" aria-label="${n} star">★</button>`).join("")}</div>
     <div class="field"><label for="r-c">${L("Comment (optional)", "கருத்து (விருப்பம்)")}</label><input id="r-c" name="c" maxlength="500"></div><button class="btn">${L("Send rating", "மதிப்பீட்டை அனுப்பு")}</button></form>` : r.rating ? `<p class="notice">${L("Your rating", "உங்கள் மதிப்பீடு")}: ${"★".repeat(r.rating)}</p>` : ""}</div>`;
  if (r.has_before) trackPhoto(q, "before", $("#phB"));
  if (r.has_after) trackPhoto(q, "after", $("#phA"));
  const ap = $("#addPhoto");
  if (ap) ap.addEventListener("submit", async e => { e.preventDefault(); const f = $("#tp").files[0]; if (!f) return toast(L("Choose a photo first.", "முதலில் ஒரு படத்தைத் தேர்வு செய்யவும்."), true);
    const pf = new FormData(); pf.append("photo", f); pf.append("ext_id", q.ext_id); pf.append("last4", q.last4);
    try { await api("/api/public/photo", { method: "POST", body: pf }); toast(L("Photo added.", "படம் சேர்க்கப்பட்டது.")); showTrack(await api("/api/public/track", { method: "POST", json: q }), q); } catch (x) { toast(x.message, true); } });
  const rf = $("#rateForm");
  if (rf) rf.addEventListener("submit", async e => { e.preventDefault(); const n = $$(".stars .on").length; if (!n) return toast(L("Pick 1 to 5 stars.", "1 முதல் 5 நட்சத்திரங்களைத் தேர்வு செய்யவும்."), true);
    try { await api("/api/public/feedback", { method: "POST", json: { ...q, rating: n, comment: rf.c.value } }); toast(L("Thanks for rating.", "மதிப்பிட்டதற்கு நன்றி.")); rf.remove(); } catch (x) { toast(x.message, true); } });
}
async function pWards() {
  await loadZones();
  site("wards", "Find my ward", `<div class="filters"><select id="wz" aria-label="Zone"><option value="">${L("All zones", "அனைத்து மண்டலங்கள்")}</option>${S.zones.map(z => `<option value="${z.id}">${esc(L(z.name, z.name_ta))}</option>`).join("")}</select>
   <input id="wq" type="search" placeholder="${L("Ward number or area", "வார்டு எண் / பகுதி")}" aria-label="Search ward"></div><div class="wgrid" id="wt"></div>`,
    { app: ["Find my ward", "எனது வார்டு", L(`${S.zones.length} zones · ${allWards().length} wards`, `${S.zones.length} மண்டலங்கள் · ${allWards().length} வார்டுகள்`)] });
  const draw = () => { const z = $("#wz").value, q = $("#wq").value.trim().toLowerCase();
    $("#wt").innerHTML = S.zones.filter(x => !z || String(x.id) === z).flatMap(x => x.wards.map(w => ({ ...w, z: x }))).filter(w => !q || String(w.number) === q || (w.area || "").toLowerCase().includes(q))
      .map(w => `<div class="wcard"><b>${w.number}</b><div><strong>${esc(w.area || L("Ward", "வார்டு") + " " + w.number)}</strong><span class="muted fine">${esc(L(w.z.name, w.z.name_ta))} · ${esc(w.officer)}</span></div><a class="btn ghost small" href="#/report">${L("Report", "புகார் அளி")}</a></div>`).join("") || `<p class="muted">${L("No ward found.", "வார்டு எதுவும் கிடைக்கவில்லை.")}</p>`; };
  $("#wz").addEventListener("change", draw); $("#wq").addEventListener("input", draw); draw();
}
async function pStatus() {
  const st = await api("/api/public/stats");
  const max = Math.max(1, ...st.departments.map(d => d.n));
  site("status", "Live status", `<div class="grid kpis">${kpi(st.total, L("reports", "புகார்கள்"), "", "#/status")}${kpi(st.resolved, L("closed", "தீர்வு"), "ok", "#/status")}${kpi((st.total ? Math.round(100 * st.resolved / st.total) : 0) + "%", L("closure rate", "தீர்வு விகிதம்"), "", "#/status")}${kpi(st.citizen, L("from the app", "செயலியிலிருந்து"), "mari", "#/status")}${kpi((st.rating ?? "—") + "★", L("avg rating", "சராசரி மதிப்பீடு"), "", "#/status")}${kpi(st.zones.length, L("zones", "மண்டலங்கள்"), "", "#/wards")}</div>
   <div class="grid two mt"><section class="card scroll"><h3>${L("By zone", "மண்டல வாரியாக")}</h3><table class="t"><thead><tr><th>${L("Zone", "மண்டலம்")}</th><th>${L("Reports", "புகார்கள்")}</th><th>${L("Closed", "தீர்வு")}</th><th>%</th><th>${L("Late", "தாமதம்")}</th><th>★</th></tr></thead><tbody>
   ${st.zones.map(z => `<tr><td><b>${esc(L(z.name, z.name_ta))}</b></td><td>${z.total}</td><td>${z.resolved || 0}</td><td>${z.total ? Math.round(100 * (z.resolved || 0) / z.total) : 0}%</td><td>${z.overdue || 0}</td><td>${z.rating ?? "—"}</td></tr>`).join("")}</tbody></table></section>
   <section class="card"><h3>${L("By category", "வகை வாரியாக")}</h3><div class="bars">${st.departments.map(d => `<div class="b"><span>${dl(d.department)}</span><span class="t"><i data-w="${Math.round(100 * d.n / max)}"></i></span><b>${d.n}</b></div>`).join("")}</div></section></div>
   <section class="mt" id="scorecard"><h3>${L("Ward scorecard", "வார்டு மதிப்பெண் அட்டை")}</h3>
   <p class="muted">${L("Each ward gets a score out of 100: half for how many reports it closed, 30% for closing them on time and 20% for citizens' ratings. Repeat reports of the same problem count once.", "ஒவ்வொரு வார்டுக்கும் 100-க்கு மதிப்பெண்: பாதி தீர்த்த புகார்களுக்கு, 30% நேரத்தில் தீர்த்ததற்கு, 20% மக்கள் மதிப்பீட்டுக்கு. ஒரே பிரச்சினையின் மறு புகார்கள் ஒருமுறை மட்டுமே கணக்கிடப்படும்.")}</p>
   <div class="filters"><select id="sz" aria-label="${L("Zone", "மண்டலம்")}"><option value="">${L("All zones", "அனைத்து மண்டலங்கள்")}</option>${st.zones.map(z => `<option value="${esc(z.name)}">${esc(L(z.name, z.name_ta))}</option>`).join("")}</select>
   <select id="so" aria-label="${L("Sort", "வரிசை")}"><option value="best">${L("Best first", "சிறந்தவை முதலில்")}</option><option value="worst">${L("Needs attention first", "கவனம் தேவையானவை முதலில்")}</option></select>
   <input id="sq" type="search" placeholder="${L("Ward number or area", "வார்டு எண் / பகுதி")}" aria-label="${L("Search ward", "வார்டைத் தேடு")}"></div><div id="scoreT">${loading}</div></section>
   <p class="muted fine">${L("Counts only. No personal details are shown.", "எண்ணிக்கைகள் மட்டுமே; தனிப்பட்ட விவரங்கள் எதுவும் காட்டப்படுவதில்லை.")}</p>`, { app: ["Live status", "நேரலை நிலை", L("How fast your city is closing reports.", "உங்கள் நகரம் புகார்களை எவ்வளவு வேகமாகத் தீர்க்கிறது என்று பாருங்கள்.")] });
  const ws = (await api("/api/public/ward-scores")).wards;
  const draw = () => { const z = $("#sz").value, q = $("#sq").value.trim().toLowerCase(), worst = $("#so").value === "worst";
    const list = ws.filter(w => (!z || w.zone === z) && (!q || String(w.number) === q || (w.area || "").toLowerCase().includes(q)));
    if (worst) list.reverse();
    $("#scoreT").innerHTML = list.length ? `<table class="t"><thead><tr><th>${L("Ward", "வார்டு")}</th><th>${L("Score", "மதிப்பெண்")}</th><th>${L("Reports", "புகார்கள்")}</th><th>${L("Closed", "தீர்வு")}</th><th>${L("On time", "நேரத்தில்")}</th><th>${L("Avg days to fix", "சராசரி நாட்கள்")}</th><th>${L("Late now", "தாமதம்")}</th><th>★</th></tr></thead><tbody>
      ${list.map(w => `<tr><td><b>${w.number}</b> ${esc(w.area || "")}<br><span class="muted fine">${esc(L(w.zone, w.zone_ta))}</span></td><td><b class="${w.score >= 70 ? "c-ok" : w.score < 40 ? "c-red" : ""}">${w.score}</b></td><td>${w.total}</td><td>${w.resolved || 0}</td><td>${w.on_time || 0}</td><td>${w.days ?? "—"}</td><td>${w.overdue || 0}</td><td>${w.rating ?? "—"}</td></tr>`).join("")}</tbody></table>` : `<p class="muted">${L("No ward found.", "வார்டு எதுவும் கிடைக்கவில்லை.")}</p>`; };
  ["#sz", "#so"].forEach(x => $(x).addEventListener("change", draw)); $("#sq").addEventListener("input", draw); draw();
}
function pFaq() {
  const qa = [["What is Kural?", "A SaaS grievance desk with AI agents for municipal bodies, panchayats and townships."], ["Which languages?", "English, Tamil script and Tanglish. Replies go back in the citizen's language."],
    ["Does AI see phone numbers?", "No. Phone, email and Aadhaar-style numbers are masked before any AI reads the text."], ["Which AI?", "OpenAI through LangChain, with a built-in rule engine when no key is set."],
    ["Can we use our own zones and categories?", "Yes. Each workspace sets its zones, wards, teams and access."], ["How do citizens track?", "With the tracking number and the last 4 digits of their mobile — no login."]];
  site("faq", "FAQ", `<section class="pagehero"><h1>${L("Questions, answered.", "உங்கள் கேள்விகளுக்குப் பதில்கள்.")}</h1></section><div class="card">${qa.map(([q, a]) => `<details class="mt"><summary><b>${q}</b></summary><p>${a}</p></details>`).join("")}</div>`);
}
function pContact() {
  site("contact", "Contact", `<section class="pagehero"><span class="eyebrow">${L("Talk to us", "எங்களுடன் பேசுங்கள்")}</span><h1>${L("Book a demo or start a pilot.", "டெமோவுக்கு நேரம் பதிவு செய்யுங்கள் அல்லது சோதனை ஓட்டத்தைத் தொடங்குங்கள்.")}</h1></section>
   <div class="grid half"><div class="card"><h3>${ico("phone")} ${L("Phone / WhatsApp", "தொலைபேசி / வாட்ஸ்அப்")}</h3><p><b>${esc(S.cfg.helpline)}</b><br>${L("Mon–Sat, 10 am – 6 pm IST", "திங்கள்–சனி, காலை 10 – மாலை 6")}</p><p>${L("Email", "மின்னஞ்சல்")}: <a href="mailto:${esc(S.cfg.email)}">${esc(S.cfg.email)}</a></p></div>
   <div class="card"><h3>${ico("shield")} ${L("Grievance officer (privacy)", "குறைதீர் அலுவலர் (தனியுரிமை)")}</h3><p>Sathish Sakthivel · SK Mini Mart, Ganapathy, Coimbatore<br>${esc(S.cfg.email)}</p><p class="muted fine">${L("Acknowledged within 24 hours, resolved within 15 days.", "24 மணி நேரத்தில் ஒப்புதல்; 15 நாட்களுக்குள் தீர்வு.")}</p></div></div>`);
}
function tourPlayer() {
  setTimeout(initTour, 0);
  return `<div class="tour"><div class="vidwrap"><video id="tourVid" controls preload="metadata" playsinline poster="/assets/kural-tour-poster.jpg"></video></div>
   <div class="tourbar"><span class="muted fine">${L("Voice", "குரல்")}:</span><span id="tourLangs" class="tourlangs"></span><span id="tourNote" class="muted fine"></span></div></div>`;
}
async function initTour() {
  const v = $("#tourVid"); if (!v) return;
  try { S.tour = S.tour || (await api("/api/public/tour")).videos; } catch { S.tour = []; }
  if (!S.tour.length) { $("#tourNote").textContent = L("Video coming soon.", "வீடியோ விரைவில்."); return; }
  const want = S.tourLang || S.lang;
  const pick = S.tour.find(t => t.code === want) || S.tour[0];
  $("#tourLangs").innerHTML = S.tour.map(t => `<button class="pill ${t.code === pick.code ? "on" : ""}" data-action="tourlang" data-v="${t.code}" aria-pressed="${t.code === pick.code}">${esc(t.name)}</button>`).join("");
  if (v.dataset.src !== pick.src) { v.src = pick.src; v.dataset.src = pick.src; }
  $("#tourNote").textContent = pick.voiced ? "" : L("Captions only — the voice-over is built when the OpenAI key is set.", "தலைப்புகள் மட்டும் — OpenAI key அமைத்ததும் குரல் சேர்க்கப்படும்.");
}
function pDemo() {
  site("demo", "Live demo", `<section class="pagehero"><span class="eyebrow">${L("Live demo", "நேரடி டெமோ")}</span><h1>${L("See Kural in 90 seconds, then try it yourself.", "90 வினாடிகளில் குரலைப் பாருங்கள்; பிறகு நீங்களே முயற்சி செய்யுங்கள்.")}</h1>
   <p class="lead">${L("A sample city with 5 zones, 100 wards and 280 reports already handled by the agents. No account needed.", "5 மண்டலங்கள், 100 வார்டுகள், முகவர்கள் ஏற்கனவே கையாண்ட 280 புகார்களுடன் ஒரு மாதிரி நகரம். கணக்கு எதுவும் தேவையில்லை.")}</p></section>
   ${tourPlayer()}
   <div class="grid half mt"><div class="card"><h3>${ico("pin")} ${L("Try the ward team workspace", "வார்டு குழுவின் பணியிடத்தை முயற்சிக்க")}</h3><p>${L("Queues, field crew, SLA tracker, AI brief and every agent run — for the 20 wards of the West zone.", "மேற்கு மண்டலத்தின் 20 வார்டுகளுக்கான பணிப்பட்டியல், களக் குழு, காலக்கெடு கண்காணிப்பு, AI அறிக்கை, ஒவ்வொரு முகவர் ஓட்டமும்.")}</p><button class="btn big" data-action="demo-start">${L("Start live demo", "நேரடி டெமோவைத் தொடங்க")}</button><p class="muted fine mt">${L("Opens a shared sample workspace. Please don't enter real personal details.", "இது அனைவரும் பயன்படுத்தும் மாதிரிப் பணியிடம். உண்மையான தனிப்பட்ட விவரங்களை உள்ளிட வேண்டாம்.")}</p></div>
   <div class="card"><h3>${ico("users")} ${L("Try the citizen app", "குடிமக்கள் செயலியை முயற்சிக்க")}</h3><p>${L("Report a problem in Tamil or English and watch it get a tracking number, a team and a target date.", "தமிழிலோ ஆங்கிலத்திலோ புகார் அளியுங்கள் — அதற்குக் கண்காணிப்பு எண், குழு, இலக்குத் தேதி கிடைப்பதைப் பாருங்கள்.")}</p><a class="btn ghost" href="#/report">${L("Report an issue", "புகார் அளிக்க")}</a> <a class="btn ghost" href="#/track">${L("Track a sample report", "மாதிரிப் புகாரின் நிலை")}</a></div></div>
   <h2 class="mt">${L("How to use the platform", "இந்தத் தளத்தை எப்படிப் பயன்படுத்துவது")}</h2>
   <div class="steps4">${[["Pick your ward", "Use the Zone and Ward picker at the top. Every page follows it."], ["Work the queue", "Start with Urgent, then Overdue. Open an issue to see the AI's tags and reply drafts."],
     ["Act and close", "Assign field crew, write what was done, mark it Closed. The citizen sees it on Track."], ["Check the agents", "Agent map and Agent runs show which agent did what, with time and cost."]]
     .map(([t, d], i) => `<div class="st"><b>0${i + 1}</b><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>`);
}
function pLogin() {
  site("login", "Sign in", `<div class="login2"><div class="lside"><h2>${L("Welcome back to <span class=\"grad\">your desk.</span>", "உங்கள் <span class=\"grad\">மேசைக்கு</span> வருக.")}</h2><p>${L("Ward teams see their wards. Workspace admins see the whole city. Accounts are created by your admin.", "வார்டு குழுக்கள் தங்கள் வார்டுகளைப் பார்க்கலாம்; நிர்வாகிகள் முழு நகரத்தையும் பார்க்கலாம். கணக்குகளை உங்கள் நிர்வாகி உருவாக்குவார்.")}</p>
   <ul class="ticks"><li>${L("Locked after 5 wrong tries", "5 முறை தவறினால் கணக்கு பூட்டப்படும்")}</li><li>${L("Secure, HttpOnly session", "பாதுகாப்பான உள்நுழைவு அமர்வு")}</li></ul></div>
  <form id="loginForm" class="card" novalidate><h1>${L("Sign in", "உள்நுழைக")}</h1>
   <div class="field"><label for="f-email">${L("Work email", "பணி மின்னஞ்சல்")}</label><input id="f-email" name="email" type="email" autocomplete="username" required></div>
   <div class="field"><label for="f-pw">${L("Password", "கடவுச்சொல்")}</label><input id="f-pw" name="password" type="password" autocomplete="current-password" required></div>
   <p class="err" id="authErr"></p><button class="btn big full">${L("Sign in", "உள்நுழைக")}</button>
   <p class="muted fine mt">${L("Forgot your password? Ask your workspace admin to reset it.", "கடவுச்சொல் மறந்துவிட்டதா? உங்கள் நிர்வாகியிடம் மீட்டமைக்கச் சொல்லுங்கள்.")}</p>
   ${S.cfg.demo ? `<div class="demo-box"><b>${L("Just looking?", "சும்மா பார்க்கிறீர்களா?")}</b> ${L("Explore a sample city without an account.", "கணக்கு இல்லாமலே ஒரு மாதிரி நகரத்தைச் சுற்றிப் பாருங்கள்.")}<br><button type="button" class="btn small mari mt" data-action="demo-start">${L("Start live demo", "நேரடி டெமோவைத் தொடங்க")}</button></div>` : ""}</form></div>`);
  $("#loginForm").addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target; $("#authErr").textContent = "";
    const b = f.querySelector(".btn.big"); b.disabled = true;
    try { const r = await api("/api/auth/login", { method: "POST", json: { email: f.email.value.trim(), password: f.password.value } });
      f.password.value = ""; S.user = r.user; S.zone = ""; S.ward = ""; location.hash = r.user.role === "admin" ? "#/c/city" : "#/c/desk"; }
    catch (x) { $("#authErr").textContent = x.message; } finally { b.disabled = false; }
  });
}

/* ====================================================================== CONSOLE (officer + admin) */
const G = v => ["g/" + v[0], v[1], v[2], v[3], v[4]];
const GRIEV = [["all", "All issues", "அனைத்து புகார்கள்", "list"], ["new", "Inbox (new)", "புதியவை", "inbox", "new"], ["critical", "Urgent", "அவசரம்", "alert", "critical"],
  ["in_progress", "In progress", "நடைபெறுகிறது", "clock", "in_progress"], ["escalated", "Escalated", "மேலனுப்பப்பட்டவை", "up2", "escalated"], ["overdue", "Overdue", "தாமதம்", "flag", "overdue"],
  ["resolved", "Closed", "தீர்க்கப்பட்டவை", "check", "resolved"], ["needs_review", "Needs review", "பரிசீலனை", "help", "needs_review"], ["citizen", "Citizen app & calls", "செயலி & அழைப்பு புகார்கள்", "users", "citizen"], ["voice", "Voice complaints", "குரல் புகார்கள்", "phone", "voice"], ["duplicates", "Reported again", "மீண்டும் வந்த புகார்கள்", "users", "duplicates"], ["with_photo", "With photo", "படத்துடன்", "doc", "with_photo"]].map(G);
const OFFICER_MENU = [
  ["Overview", "மேலோட்டம்", [["desk", "Pulse", "நிலவரம்", "desk"], ["heat", "Heatmap", "அடர்த்தி வரைபடம்", "map"]]],
  ["Issues", "புகார்கள்", GRIEV],
  ["Capture", "பதிவு", [["counter", "Quick entry", "விரைவு பதிவு", "bolt"], ["upload", "Import CSV", "CSV இறக்குமதி", "up"], ["log", "Import history", "இறக்குமதி வரலாறு", "log"]]],
  ["Team", "குழு", [["staff", "Field crew", "களக் குழு", "users"]]],
  ["Insights", "நுண்ணறிவு", [["brief", "AI brief", "AI அறிக்கை", "doc"], ["sla", "SLA tracker", "காலக்கெடு", "clock"], ["dept", "Category insights", "வகை நுண்ணறிவு", "chart"], ["fb", "Citizen ratings", "மதிப்பீடுகள்", "star"], ["export", "Exports", "ஏற்றுமதி", "down"]]],
  ["Agents", "முகவர்கள்", [["agents", "Agent map", "முகவர் வரைபடம்", "bot"], ["runs", "Agent runs", "முகவர் இயக்கங்கள்", "log"]]],
  ["You", "நீங்கள்", [["settings", "Account", "கணக்கு", "gear"], ["help", "Help", "உதவி", "help"]]]];
const ADMIN_MENU = [
  ["Command center", "கட்டுப்பாட்டு மையம்", [["city", "City pulse", "நகர நிலவரம்", "desk"], ["zones", "Zones", "மண்டலங்கள்", "org"], ["wardstats", "Wards", "வார்டுகள்", "list"], ["heat", "Heatmap", "அடர்த்தி வரைபடம்", "map"]]],
  ["Issues", "புகார்கள்", GRIEV],
  ["Capture", "பதிவு", [["counter", "Quick entry", "விரைவு பதிவு", "bolt"], ["upload", "Import CSV", "CSV இறக்குமதி", "up"], ["log", "Import history", "இறக்குமதி வரலாறு", "log"]]],
  ["Insights", "நுண்ணறிவு", [["brief", "AI brief", "AI அறிக்கை", "doc"], ["sla", "SLA tracker", "காலக்கெடு", "clock"], ["dept", "Category insights", "வகை நுண்ணறிவு", "chart"], ["fb", "Citizen ratings", "மதிப்பீடுகள்", "star"], ["export", "Exports", "ஏற்றுமதி", "down"]]],
  ["Agents", "முகவர்கள்", [["agents", "Agent map", "முகவர் வரைபடம்", "bot"], ["runs", "Agent runs", "முகவர் இயக்கங்கள்", "log"]]],
  ["Workspace", "பணியிடம்", [["officers", "Team & access", "குழு & அணுகல்", "users"], ["staff", "Field crew", "களக் குழு", "users"], ["master", "Zones & wards", "மண்டலம் & வார்டு", "map"], ["deptmaster", "Categories & SLAs", "வகைகள் & காலக்கெடு", "clock"]]],
  ["Trust & security", "நம்பிக்கை & பாதுகாப்பு", [["audit", "Audit trail", "தணிக்கை", "log"], ["security", "Security", "பாதுகாப்பு", "shield"], ["settings", "Account", "கணக்கு", "gear"], ["help", "Help", "உதவி", "help"]]]];

function ctxQS(extra = {}) { const q = new URLSearchParams(); if (S.ward) q.set("ward_id", S.ward); else if (S.zone) q.set("zone_id", S.zone); Object.entries(extra).forEach(([k, v]) => v !== "" && v != null && q.set(k, v)); return q.toString(); }
function scopeZones() {
  if (S.user.role === "admin") return S.zones;
  const ids = new Set(S.user.wards.map(w => w.id));
  return S.zones.map(z => ({ ...z, wards: z.wards.filter(w => ids.has(w.id)) })).filter(z => z.wards.length);
}
function scopeLabel() {
  if (S.ward) { const w = allWards().find(x => String(x.id) === S.ward); return w ? wardName(w) : ""; }
  if (S.zone) { const z = S.zones.find(x => String(x.id) === S.zone); return z ? z.name + " Zone" : ""; }
  return S.user.role === "admin" ? L("Whole city", "முழு நகரம்") : L("All my wards", "எனது அனைத்து வார்டுகள்");
}

async function con(route, en, ta, body, o = {}) {
  document.title = `${en} — Kural`;
  const menu = S.user.role === "admin" ? ADMIN_MENU : OFFICER_MENU;
  try { S.counts = (await api("/api/petitions?" + ctxQS({ page: 1 }))).counts; } catch { S.counts = {}; }
  const zs = scopeZones();
  const wardsInZone = S.zone ? (zs.find(z => String(z.id) === S.zone)?.wards || []) : zs.flatMap(z => z.wards);
  root.innerHTML = `<a class="skip" href="#cmain">Skip to main content</a><div class="cshell">
   <nav class="cside" id="cside" aria-label="Console"><a class="brand" href="#/${S.user.role === "admin" ? "c/city" : "c/desk"}"><img src="/assets/logo.svg" alt=""><span><b>Kural</b><small>${S.user.role === "admin" ? "Admin workspace" : "Ward team"}</small></span></a>
    ${menu.map(([g, gt, items]) => `<div class="grp">${L(g, gt)}</div>${items.map(([r, l, lt, i, cnt]) => `<a href="#/c/${r}" class="${r === route ? "on" : ""}">${ico(i)}${L(l, lt)}${cnt && S.counts[cnt] ? `<span class="n">${S.counts[cnt]}</span>` : ""}</a>`).join("")}`).join("")}
    <div class="grp">${L("Session", "அமர்வு")}</div><a href="#/report">${ico("users")}${L("Citizen app", "குடிமக்கள் செயலி")}</a><a href="#/" data-action="signout">${ico("out")}${L("Sign out", "வெளியேறு")}</a></nav>
   <div class="cmain"><header class="ctop"><button class="btn ghost small cburger" data-action="cmenu" aria-label="Open menu">☰</button>
     <span class="chip ws">${ico("org")} ${esc(L(S.cfg.org, S.cfg.org_ta))}</span>
     <span class="no-print hide-s">${a11yBar()}</span><span class="grp no-print"><button class="btn ghost small" data-action="lang" data-v="${S.lang === "en" ? "ta" : "en"}">${S.lang === "en" ? "தமிழ்" : "English"}</button></span>
     <div class="who"><b>${esc(S.user.name)}</b><small class="muted">${esc(S.user.designation)}${S.user.role === "officer" ? ` · L${S.user.level}` : ""}</small></div></header>
    ${o.noctx ? "" : `<div class="ctx no-print"><label for="cz">${L("Zone", "மண்டலம்")}</label><select id="cz"><option value="">${S.user.role === "admin" ? L("All zones", "அனைத்து மண்டலங்கள்") : L("All my zones", "எனது மண்டலங்கள்")}</option>${zs.map(z => `<option value="${z.id}" ${String(z.id) === S.zone ? "selected" : ""}>${esc(L(z.name, z.name_ta))} (${z.wards.length})</option>`).join("")}</select>
     <label for="cw">${L("Ward", "வார்டு")}</label><select id="cw"><option value="">${L("All wards", "அனைத்து வார்டுகள்")} (${wardsInZone.length})</option>${wardsInZone.map(w => `<option value="${w.id}" ${String(w.id) === S.ward ? "selected" : ""}>${esc(wardName(w))}</option>`).join("")}</select>
     <span class="chip mode ${S.cfg.mode === "live" ? "s-resolved" : "u-medium"}" title="${S.cfg.mode === "live" ? "Triage by OpenAI" : "No OpenAI key: built-in demo engine"}">${S.cfg.mode === "live" ? "OpenAI · " + esc(S.cfg.model) : L("Demo engine", "டெமோ முறை (AI இல்லை)")}</span></div>`}
    ${S.user.is_demo ? `<div class="demobar no-print">${ico("bolt")} ${L("You're in the live demo with sample data. Want this for your city?", "நீங்கள் மாதிரித் தரவுடன் நேரடி டெமோவில் இருக்கிறீர்கள். உங்கள் நகரத்துக்கும் வேண்டுமா?")} <a href="#/contact">${L("Talk to us", "எங்களுடன் பேசுங்கள்")}</a></div>` : ""}
    <main class="cpage" id="cmain" tabindex="-1"><div class="ph"><div><h1>${esc(L(en, ta))}</h1>${S.lang === "en" && ta ? `<div class="ta" lang="ta">${ta}</div>` : ""}${o.noctx ? "" : `<div class="muted fine">${L("Showing", "காட்டுவது")}: <b>${esc(scopeLabel())}</b></div>`}</div>${o.acts ? `<div class="acts no-print">${o.acts}</div>` : ""}</div><div id="view">${body}</div></main></div></div>`;
  const cz = $("#cz"), cw = $("#cw");
  if (cz) cz.addEventListener("change", () => { S.zone = cz.value; S.ward = ""; S.list.page = 1; route_(); });
  if (cw) cw.addEventListener("change", () => { S.ward = cw.value; S.list.page = 1; route_(); });
  $("#helpFab").hidden = false;
  helpLabels();
  after();
}
const loading = `<p class="muted">Loading…</p>`;

async function cDesk(city) {
  if (city) {
    await con("city", "City pulse", "நகர நிலவரம்", loading, { acts: `<button class="btn mari small" data-action="sweep">${ico("up2")} ${L("Run escalation sweep", "தாமதமானவற்றை மேலனுப்பு")}</button>` });
    const o = await api("/api/admin/overview");
    const max = Math.max(1, ...o.daily.map(d => d.n));
    $("#view").innerHTML = `<div class="grid kpis">
     ${kpi(o.total, L("Issues (all time)", "மொத்தப் புகார்கள்"), "", "#/c/g/all")}${kpi(o.critical, L("Critical, open", "மிக அவசரம் — நிலுவையில்"), "kum", "#/c/g/critical")}${kpi(o.overdue, L("Past deadline", "காலக்கெடு தாண்டியவை"), "kum", "#/c/g/overdue")}
     ${kpi(o.level2 + " / " + o.level3, L("Escalated to zone / city", "மண்டலம் / நகரத் தலைமைக்கு மேலனுப்பியவை"), "mari", "#/c/g/escalated")}${kpi(o.total ? Math.round(100 * o.resolved / o.total) + "%" : "0%", L("Resolved", "தீர்க்கப்பட்டவை"), "ok", "#/c/g/resolved")}${kpi(o.rating ?? "—", L("Citizen rating", "மக்கள் மதிப்பீடு"), "", "#/c/fb")}</div>
     <h3 class="mt">${L("Zones", "மண்டலங்கள்")}</h3><div class="cards4 grid zones5">${o.zones.map(z => `<a class="kpi ${z.overdue > 20 ? "kum" : ""}" href="#/c/desk" data-action="setzone" data-z="${z.id}"><b>${z.total}</b><span>${esc(L(z.name, z.name_ta))} · ${z.resolved || 0} ${L("resolved", "தீர்வு")} · ${z.overdue || 0} ${L("late", "தாமதம்")}</span></a>`).join("")}</div>
     <div class="grid two mt"><section class="card"><h3>${L("Grievances received per day", "நாள்தோறும் வந்த புகார்கள்")}</h3><div class="bars">${o.daily.map(d => `<div class="b"><span>${fd(d.d)}</span><span class="t"><i data-w="${Math.round(100 * d.n / max)}"></i></span><b>${d.n}</b></div>`).join("")}</div></section>
     <section class="card"><h3>${ico("alert")} ${L("Alerts", "எச்சரிக்கைகள்")}</h3><ul class="list">${o.alerts.map(a => `<li><b>${esc(a.action.replace(/_/g, " "))}</b> — ${esc(a.detail)}<br><span class="muted fine">${ft(a.created_at)}</span></li>`).join("") || "<li>None</li>"}</ul>
      <h3 class="mt">${L("Coverage", "பொறுப்பு ஒதுக்கீடு")}</h3><p>${o.officers_active} ${L("active team members", "செயலில் உள்ள குழு உறுப்பினர்கள்")} · <b class="${o.uncovered_wards ? "c-red" : ""}">${o.uncovered_wards}</b> ${L("wards without a ward team", "வார்டுகளுக்கு இன்னும் குழு இல்லை")} · ${o.needs_review} ${L("need review", "சரிபார்க்க வேண்டியவை")}</p><a class="btn ghost small" href="#/c/officers">${L("Assign teams", "குழுக்களை ஒதுக்கு")}</a></section></div>`;
    after(); return;
  }
  await con("desk", "Pulse", "நிலவரம்", loading);
  const d = await api("/api/dashboard?" + ctxQS());
  if (!d.total) { $("#view").innerHTML = empty(); return; }
  const max = Math.max(...d.departments.map(x => x.count), 1), tot = d.tagged || 1;
  const crit = await api("/api/petitions?" + ctxQS({ view: "critical" }));
  $("#view").innerHTML = `<div class="grid kpis">
   ${kpi(d.total, L("Issues", "புகார்கள்"), "", "#/c/g/all")}${kpi(d.open, L("Open", "நிலுவையில்"), "", "#/c/g/new")}${kpi(S.counts.critical || 0, L("Critical, open", "மிக அவசரம் — நிலுவையில்"), "kum", "#/c/g/critical")}
   ${kpi(d.overdue, L("Past deadline", "காலக்கெடு தாண்டியவை"), "kum", "#/c/g/overdue")}${kpi(d.escalated, L("Escalated", "மேலனுப்பப்பட்டவை"), "mari", "#/c/g/escalated")}${kpi(Math.round(100 * d.resolved / d.total) + "%", L("Resolved", "தீர்க்கப்பட்டவை"), "ok", "#/c/g/resolved")}</div>
  <div class="grid two mt"><section class="card"><h3>${L("By category", "வகை வாரியாக")}</h3><div class="bars">${d.departments.map(x => `<div class="b"><span>${dl(x.key)}</span><span class="t"><i data-w="${Math.round(100 * x.count / max)}"></i></span><b>${x.count}</b></div>`).join("")}</div>
    <h3 class="mt">${L("Language of petitions", "புகார்களின் மொழி")}</h3><p>${Object.entries(d.languages).map(([k, v]) => `<span class="chip">${k} ${v}</span>`).join(" ")} · <b>${d.tamil_share}%</b> ${L("Tamil/Tanglish", "தமிழ்/Tanglish")}</p></section>
   <section class="card"><h3>${L("Urgency", "அவசர நிலை")}</h3><div class="stack">${URG.map(u => `<i data-w="${(100 * d[u] / tot).toFixed(1)}" data-bg="${URGC[u]}"></i>`).join("")}</div><div class="legend">${URG.map(u => `<span data-c="${URGC[u]}">${u} ${d[u]}</span>`).join("")}</div>
    <h3 class="mt">${L("Hotspots", "அதிகப் புகார் வரும் பகுதிகள்")}</h3>${d.hotspots.length ? `<ul class="list">${d.hotspots.slice(0, 6).map(h => `<li class="hot"><span><b>${esc(h.ward)}</b><br><span class="muted">${dl(h.department)}</span></span><b>${h.count}</b></li>`).join("")}</ul>` : `<p class="muted">${L("No ward has 3+ petitions on one issue.", "எந்த வார்டிலும் ஒரே பிரச்சினைக்கு 3 புகார்கள் இல்லை.")}</p>`}</section></div>
  <section class="card mt"><h3>${ico("alert")} ${L("Critical and open", "மிக அவசரம் — நிலுவையில்")} <span class="chip u-critical">${crit.total}</span></h3>${pTable(crit.items.slice(0, 8))}${crit.total > 8 ? `<a class="btn ghost small mt" href="#/c/g/critical">${L("See all", "அனைத்தையும் பார்க்க")} ${crit.total}</a>` : ""}</section>`;
  after();
}
const kpi = (v, l, cls, href) => `<a class="kpi ${cls}" href="${href}"><b>${esc(v)}</b><span>${esc(l)}</span></a>`;
const empty = () => `<div class="card"><h2>${L("No issues in this selection", "இந்தத் தேர்வில் புகார்கள் இல்லை")}</h2><p class="muted">${L("Pick another ward or zone above, add one with Quick entry, or upload a CSV.", "மேலே வேறு வார்டையோ மண்டலத்தையோ தேர்வு செய்யுங்கள்; அல்லது விரைவுப் பதிவு / CSV இறக்குமதி மூலம் சேருங்கள்.")}</p><p><a class="btn kum" href="#/c/counter">${L("Quick entry", "விரைவு பதிவு")}</a> <a class="btn ghost" href="#/c/upload">${L("Import CSV", "CSV இறக்குமதி")}</a></p></div>`;

function pTable(items) {
  if (!items.length) return `<p class="muted">${L("Nothing here.", "இங்கே எதுவும் இல்லை.")}</p>`;
  return `<div class="scroll"><table class="t"><thead><tr><th>${L("No.", "எண்")}</th><th>${L("Date", "தேதி")}</th><th>${L("Ward", "வார்டு")}</th><th>${L("Category", "வகை")}</th><th>${L("Summary", "சுருக்கம்")}</th><th>${L("Priority", "முன்னுரிமை")}</th><th>${L("Due", "காலக்கெடு")}</th><th>${L("Status", "நிலை")}</th><th></th></tr></thead><tbody>
   ${items.map(p => `<tr class="${p.urgency === "critical" ? "crit" : ""}"><td class="nowrap"><b>${esc(p.ext_id)}</b><br><span class="muted fine">${esc(p.source)} · ${esc(p.channel)}</span></td><td class="nowrap">${fd(p.date)}</td><td class="nowrap">${esc(p.ward || p.ward_raw)}<br><span class="muted fine">${esc(p.zone || "")}</span></td><td>${p.department ? dl(p.department) : "—"}</td>
   <td>${esc(p.summary || L("AI answer invalid twice — please review.", "AI இருமுறை சரியான பதில் தரவில்லை — நீங்கள் சரிபார்க்கவும்."))}${p.me_too ? ` <b class="c-kum">+${p.me_too} ${L("reported again", "மீண்டும்")}</b>` : ""}${p.duplicate_of ? ` <span class="muted fine">${L("(same as an earlier report)", "(முந்தைய புகாரைப் போன்றது)")}</span>` : ""}${p.photo_before ? " 📷" : ""}</td><td>${urgChip(p.urgency)} ${lvlChip(p.level)}</td><td class="nowrap ${p.sla_due && p.sla_due < today() && p.status !== "resolved" ? "c-red" : ""}">${fd(p.sla_due)}</td><td>${statChip(p.status)}${p.assigned_to ? `<br><span class="fine muted">${esc(p.assigned_to)}</span>` : ""}</td><td><a class="btn ghost small" href="#/c/p/${p.id}">${L("Open", "நிலுவையில்")}</a></td></tr>`).join("")}</tbody></table></div>`;
}

async function cGrievances(view) {
  const def = GRIEV.find(g => g[0] === "g/" + view) || GRIEV[0];
  const f = S.list;
  await con("g/" + view, def[1], def[2], `<div class="filters">
   <select id="fu" aria-label="Priority"><option value="">${L("Any priority", "அனைத்து முன்னுரிமை")}</option>${URG.map(u => `<option ${f.urgency === u ? "selected" : ""}>${u}</option>`).join("")}</select>
   <select id="fdpt" aria-label="Department"><option value="">${L("All categories", "அனைத்து வகைகள்")}</option>${Object.keys(DEPT).map(k => `<option value="${k}" ${f.department === k ? "selected" : ""}>${dl(k)}</option>`).join("")}</select>
   <input id="fq" type="search" value="${esc(f.q)}" placeholder="${L("Search number, text or street", "எண், உரை அல்லது தெருவைத் தேடுக")}" aria-label="Search">
   <a class="btn mari small" href="/api/export.csv?${ctxQS()}">${ico("down")} ${L("Export", "ஏற்றுமதி")}</a></div><div id="list">${loading}</div>`);
  const load = async () => {
    const r = await api("/api/petitions?" + ctxQS({ view: view === "all" ? "" : view, urgency: f.urgency, department: f.department, q: f.q, page: f.page }));
    $("#list").innerHTML = `<p class="muted">${r.total} ${L("issue(s) · most urgent first", "புகார்கள் · அவசரமானவை முதலில்")}</p>${pTable(r.items)}
     <div class="pager"><button class="btn ghost small" data-action="page" data-v="-1" ${f.page <= 1 ? "disabled" : ""}>← ${L("Previous", "முந்தைய")}</button><span>${L("Page", "பக்கம்")} ${f.page} / ${r.pages}</span><button class="btn ghost small" data-action="page" data-v="1" ${f.page >= r.pages ? "disabled" : ""}>${L("Next", "அடுத்து")} →</button></div>`;
  };
  S.reloadList = load;
  $("#fu").addEventListener("change", e => { f.urgency = e.target.value; f.page = 1; load(); });
  $("#fdpt").addEventListener("change", e => { f.department = e.target.value; f.page = 1; load(); });
  let t; $("#fq").addEventListener("input", e => { clearTimeout(t); t = setTimeout(() => { f.q = e.target.value; f.page = 1; load(); }, 300); });
  await load();
}

async function cPetition(id) {
  await con("g/all", "Issue", "புகார்", loading, { noctx: true, acts: `<a class="btn ghost small" href="#/c/g/all">← ${L("Back to list", "பட்டியலுக்குத் திரும்ப")}</a>` });
  const r = await api("/api/petitions/" + id); const p = r.petition;
  const local = p.reply_local && p.reply_local !== p.reply_en;
  $("#view").innerHTML = `<div class="grid two"><section class="card"><h3>${esc(p.ext_id)} ${urgChip(p.urgency)} ${statChip(p.status)} ${lvlChip(p.level)}</h3>
    <p class="mt0"><b>${esc(p.summary || "—")}</b></p><div class="orig ${p.language && p.language !== "English" ? "ta" : ""}">${esc(p.text_redacted)}${p.masked_items ? `<br><span class="muted fine">🔒 ${p.masked_items} ${L("personal number(s) masked by the Privacy Guard", "தனிப்பட்ட எண்களைத் தனியுரிமைக் காவலர் மறைத்தது")}</span>` : ""}</div>
    ${p.audio_path ? `<div class="voicecard"><b>🎙 ${L("Voice complaint", "குரல் புகார்")}</b>${p.voice_lang ? ` · ${esc({ ta: "தமிழ்", en: "English", hi: "हिन्दी" }[p.voice_lang] || p.voice_lang)}` : ""}<audio controls preload="none" src="/api/petitions/${p.id}/audio"></audio></div>` : ""}
    ${p.override_note ? `<p class="notice red">${ico("alert")} ${esc(p.override_note)} — Urgency Assessor</p>` : ""}
    ${r.parent ? `<p class="notice">${L("Same problem as", "இதே பிரச்சினை:")} <a href="#/c/p/${r.parent.id}">${esc(r.parent.ext_id)}</a> · ${L("it closes when that one is fixed.", "அது சரிசெய்யப்பட்டதும் இதுவும் முடியும்.")}</p>` : ""}
    ${r.same.length ? `<p class="notice"><b>${r.same.length} ${L("more citizen(s) reported this", "மேலும் பேர் இதைப் பதிவு செய்தனர்")}:</b> ${r.same.map(x => `<a href="#/c/p/${x.id}">${esc(x.ext_id)}</a>`).join(", ")}. ${L("Closing this report closes them too.", "இதை முடித்தால் அவையும் முடியும்.")}</p>` : ""}
    <div class="photos mt">${p.photo_before ? `<figure><img src="/api/petitions/${p.id}/photo/before" alt="${L("Before", "முன்")}"><figcaption class="muted fine">${L("Before · from the citizen", "முன் · குடிமகனிடமிருந்து")}</figcaption></figure>` : ""}${p.photo_after ? `<figure><img src="/api/petitions/${p.id}/photo/after" alt="${L("After", "பின்")}"><figcaption class="muted fine">${L("After · from the crew", "பின் · களக் குழுவிடமிருந்து")}</figcaption></figure>` : ""}</div>
    <dl class="kv mt"><dt>${L("Ward / zone", "வார்டு / மண்டலம்")}</dt><dd>${esc(p.ward)}${p.ward_area ? " · " + esc(p.ward_area) : ""} · ${esc(p.zone || "")}</dd><dt>${L("Category", "வகை")}</dt><dd>${p.department ? dl(p.department) : "—"}</dd><dt>${L("Place", "இடம்")}</dt><dd>${esc(p.location_hint || "—")}</dd>
     <dt>${L("Language / tone", "மொழி / தொனி")}</dt><dd>${esc(p.language || "—")} · ${esc(p.tone || "—")}</dd><dt>${L("Received", "பெறப்பட்டது")}</dt><dd>${fd(p.date)} · ${esc(p.source)} / ${esc(p.channel)}</dd><dt>${L("Due", "காலக்கெடு")}</dt><dd>${fd(p.sla_due)}</dd>
     <dt>${L("Reported by", "புகார் அளித்தவர்")}</dt><dd>${esc(p.petitioner || "—")}${p.contact ? ` · <a href="tel:${esc(p.contact)}">${esc(p.contact)}</a>` : ""}</dd>
     ${p.town ? `<dt>${L("Town / area", "ஊர் / பகுதி")}</dt><dd>${esc(p.town)}</dd>` : ""}
     ${p.lat != null ? `<dt>${L("Location", "இருப்பிடம்")}</dt><dd><a href="https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lng}#map=18/${p.lat}/${p.lng}" target="_blank" rel="noopener">${p.lat}, ${p.lng} ↗</a></dd>` : ""}<dt>${L("Ward team", "வார்டு குழு")}</dt><dd>${esc(p.officer_name || L("Not assigned", "ஒதுக்கப்படவில்லை"))}</dd>
     ${p.rating ? `<dt>${L("Citizen rating", "மதிப்பீடு")}</dt><dd>${"★".repeat(p.rating)} ${esc(p.feedback || "")}</dd>` : ""}</dl>
    ${p.reply_en ? `<h4 class="mt">${L("Reply drafts · Reply Agent", "பதில் வரைவுகள் · பதில் முகவர்")}</h4><div class="reply"><span>${esc(p.reply_en)}</span><button class="btn ghost small" data-action="copy" data-text="${esc(p.reply_en)}">Copy</button></div>${local ? `<div class="reply ta"><span>${esc(p.reply_local)}</span><button class="btn ghost small" data-action="copy" data-text="${esc(p.reply_local)}">நகல்</button></div>` : ""}` : ""}</section>
   <section><form class="card" id="actForm"><h3>${ico("bolt")} ${L("Take action", "நடவடிக்கை எடுக்க")}</h3>
    <div class="field"><label for="a-as">${L("Assign field crew", "களக் குழுவுக்கு ஒதுக்கு")}</label><input id="a-as" name="assigned_to" list="staffList" maxlength="80" value="${esc(p.assigned_to || "")}" placeholder="${L("Name", "பெயர்")}"><datalist id="staffList">${r.staff.map(s => `<option value="${esc(s.name)}">${dl(s.department)} · ${esc(s.phone)}</option>`).join("")}</datalist></div>
    <div class="field"><label for="a-st">${L("Status", "நிலை")}</label><select id="a-st" name="status">${["new", "assigned", "in_progress", "resolved"].map(s => `<option value="${s}" ${p.status === s ? "selected" : ""}>${s.replace("_", " ")}</option>`).join("")}</select></div>
    <div class="field"><label for="a-note">${L("Action taken / resolution note", "செய்யப்பட்ட வேலை / தீர்வுக் குறிப்பு")}</label><textarea id="a-note" name="note" maxlength="500">${esc(p.resolution_note || "")}</textarea></div>
    <details ${p.status === "needs_review" ? "open" : ""}><summary><b>${p.status === "needs_review" ? L("Review: set department and priority", "சரிபார்ப்பு: வகையையும் முன்னுரிமையையும் அமைக்கவும்") : L("Correct the AI tags", "AI வகைப்படுத்தலைத் திருத்து")}</b></summary>
     <div class="row2 mt"><div class="field"><label for="a-d">${L("Category", "வகை")}</label><select id="a-d" name="department"><option value="">—</option>${Object.keys(DEPT).map(k => `<option value="${k}" ${p.department === k ? "selected" : ""}>${dl(k)}</option>`).join("")}</select></div>
     <div class="field"><label for="a-u">${L("Priority", "முன்னுரிமை")}</label><select id="a-u" name="urgency"><option value="">—</option>${URG.map(u => `<option ${p.urgency === u ? "selected" : ""}>${u}</option>`).join("")}</select></div></div></details>
    <div class="field"><label for="a-ph">${L("Photo after the fix (optional)", "சரிசெய்த பின் படம் (விருப்பம்)")}</label><input id="a-ph" type="file" accept="image/*" capture="environment"></div>
    <p class="err" id="aErr"></p><button class="btn kum">${L("Save", "சேமி")}</button></form>
    <div class="card mt"><h3>${ico("clock")} ${L("Timeline", "காலவரிசை")}</h3><ol class="timeline">${r.events.map(e => `<li><b>${esc(e.action)}</b> · ${esc(e.actor)}${e.detail ? `<br><span class="fine">${esc(e.detail)}</span>` : ""}<br><span class="muted fine">${ft(e.created_at)}</span></li>`).join("")}</ol></div></section></div>`;
  $("#actForm").addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target; $("#aErr").textContent = "";
    const body = {}; if (f.assigned_to.value !== (p.assigned_to || "")) body.assigned_to = f.assigned_to.value;
    if (f.status.value !== p.status && p.status !== "needs_review") body.status = f.status.value;
    if (f.note.value !== (p.resolution_note || "")) body.resolution_note = f.note.value;
    if (f.department.value && f.department.value !== p.department) body.department = f.department.value;
    if (f.urgency.value && f.urgency.value !== p.urgency) body.urgency = f.urgency.value;
    if (p.status === "needs_review" && f.department.value && f.urgency.value) { body.department = f.department.value; body.urgency = f.urgency.value; }
    const pic = $("#a-ph").files[0];
    if (!Object.keys(body).length && !pic) return toast(L("Nothing changed.", "மாற்றம் இல்லை."));
    try {
      if (pic) { const pf = new FormData(); pf.append("photo", pic); pf.append("kind", "after"); await api(`/api/petitions/${id}/photo`, { method: "POST", body: pf }); }
      if (Object.keys(body).length) await api("/api/petitions/" + id, { method: "PATCH", json: body });
      toast(L("Saved.", "சேமிக்கப்பட்டது.")); cPetition(id);
    } catch (x) { $("#aErr").textContent = x.message; }
  });
}

async function cHeat() {
  await con("heat", "Heatmap", "அடர்த்தி வரைபடம்", loading);
  const d = await api("/api/dashboard?" + ctxQS());
  if (!d.total) { $("#view").innerHTML = empty(); return; }
  const depts = Object.keys(DEPT).filter(k => d.departments.some(x => x.key === k));
  const cell = {}; let max = 1; d.grid.forEach(g => { cell[g.ward + "|" + g.department] = g.count; max = Math.max(max, g.count); });
  const shade = n => { if (!n) return ["#F6F1E6", "#B9B3A6"]; const a = n / max; return a > .66 ? ["#E4472B", "#fff"] : a > .33 ? ["#F08A70", "#3A0E05"] : a > .15 ? ["#F5B41A", "#3A2600"] : ["#FFE7A6", "#5C4300"]; };
  $("#view").innerHTML = `<section class="card heat"><p class="muted">${L("Darker = more grievances. A red box is usually one street problem many people are reporting.", "நிறம் அடர்த்தியாக இருந்தால் புகார்கள் அதிகம். சிவப்புக் கட்டம் என்றால் பொதுவாக ஒரே தெருப் பிரச்சினையைப் பலர் புகார் செய்கிறார்கள்.")}</p>
   <table><thead><tr><th>${L("Ward", "வார்டு")}</th>${depts.map(k => `<th>${dl(k)}</th>`).join("")}<th>${L("Total", "மொத்தம்")}</th></tr></thead><tbody>
   ${d.wards.sort((a, b) => parseInt(a.ward.slice(5)) - parseInt(b.ward.slice(5))).map(w => `<tr><td class="w">${esc(w.ward)}</td>${depts.map(k => { const n = cell[w.ward + "|" + k] || 0; const [bg, fg] = shade(n); return `<td data-bg="${bg}" data-fg="${fg}" title="${esc(w.ward)} · ${dl(k)}: ${n}">${n || "·"}</td>`; }).join("")}<td><b>${w.count}</b></td></tr>`).join("")}</tbody></table></section>`;
  after();
}

async function cCounter() {
  await con("counter", "Quick entry", "விரைவு பதிவு", "", { noctx: true });
  const zs = scopeZones();
  $("#view").innerHTML = `<div class="grid two"><form class="card" id="cForm"><p class="muted">${L("For reports taken at a counter, on the phone or forwarded on WhatsApp. The Main Agent runs the full pipeline instantly.", "அலுவலகக் கவுண்டர், தொலைபேசி அல்லது வாட்ஸ்அப் வழியாக வரும் புகார்களுக்கு. தலைமை முகவர் முழுச் செயல்முறையையும் உடனே இயக்கும்.")}</p>
    <div class="field"><label for="c-w">${L("Ward", "வார்டு")}</label><select id="c-w" name="ward_id" required>${zs.map(z => `<optgroup label="${esc(z.name)}">${z.wards.map(w => `<option value="${w.id}" ${String(w.id) === S.ward ? "selected" : ""}>${esc(wardName(w))}</option>`).join("")}</optgroup>`).join("")}</select></div>
    <div class="field"><label for="c-t">${L("Report (any language)", "புகார் (எந்த மொழியிலும்)")}</label><textarea id="c-t" name="text" required maxlength="2000" placeholder="Ward 45 la 4 naal aagudhu thanni varala, innum yaarum vandhu paakala."></textarea></div>
    <div class="row3"><div class="field"><label for="c-ch">${L("Channel", "வந்த வழி")}</label><select id="c-ch" name="channel"><option>counter</option><option>phone</option><option>whatsapp</option><option>email</option><option>letter</option></select></div>
    <div class="field"><label for="c-p">${L("Reported by", "புகார் அளித்தவர்")}</label><input id="c-p" name="petitioner" maxlength="80"></div><div class="field"><label for="c-c">${L("Mobile", "கைபேசி")}</label><input id="c-c" name="contact" maxlength="20" inputmode="tel"></div></div>
    <p class="err" id="cErr"></p><button class="btn kum">${L("Save & triage", "சேமித்து வகைப்படுத்து")}</button></form><section id="cOut"><div class="card"><h3>${ico("bot")} ${L("What the agents will do", "முகவர்கள் என்ன செய்யும்")}</h3><ol class="fine"><li>Intake Agent → mask numbers, detect language</li><li>Ward Routing Agent → ward, officer, deadline</li><li>Triage Agent (AI) → department, urgency, summary</li><li>Reply Agent → English + Tamil acknowledgement</li><li>Escalation Agent → critical alert if needed</li></ol></div></section></div>`;
  $("#cForm").addEventListener("submit", async e => {
    e.preventDefault(); const f = e.target; $("#cErr").textContent = ""; const b = f.querySelector(".btn"); b.disabled = true;
    try { const r = await api("/api/petitions/counter", { method: "POST", json: { ward_id: Number(f.ward_id.value), text: f.text.value, channel: f.channel.value, petitioner: f.petitioner.value, contact: f.contact.value } });
      const p = r.petition; $("#cOut").innerHTML = `<div class="receipt"><p>${L("Registered", "பதிவு செய்யப்பட்டது")}</p><div class="no">${esc(p.ext_id)}</div><p><b>${esc(p.summary || "")}</b></p><p>${p.department ? dl(p.department) : ""} ${urgChip(p.urgency)} · ${L("due", "காலக்கெடு")} ${fd(p.sla_due)}</p>${p.reply_local ? `<div class="reply ta">${esc(p.reply_local)}</div>` : ""}<a class="btn" href="#/c/p/${p.id}">${L("Open issue", "புகாரைத் திற")}</a> <a class="btn ghost" href="#/c/runs">${L("See agent run", "முகவர் ஓட்டத்தைப் பார்க்க")}</a></div>`; f.text.value = ""; }
    catch (x) { $("#cErr").textContent = x.message; } finally { b.disabled = false; }
  });
}

async function cUpload() {
  await con("upload", "Import CSV", "CSV இறக்குமதி", `<div class="grid two"><section><label class="drop" id="drop" tabindex="0"><input type="file" id="file" accept=".csv,text/csv" class="sr"><h3>${ico("up")} ${L("Drop the CSV here or click to choose", "CSV கோப்பை இங்கே இழுத்து விடுங்கள் அல்லது கிளிக் செய்து தேர்வு செய்யுங்கள்")}</h3><p class="muted">${L("Up to 2 MB · 2,000 petitions", "அதிகபட்சம் 2 MB · 2,000 புகார்கள்")}</p></label>
    <div class="path" id="path">${["Format Checker", "Privacy Guard", "Ward Matcher", "Triage Agent", "Reply Agent", "Saved"].map(x => `<span>${x}</span>`).join("")}</div><div id="upStatus"></div></section>
   <section class="card"><h3>${L("File format", "கோப்பு வடிவம்")}</h3><table class="t"><thead><tr><th>Column</th><th>Example</th></tr></thead><tbody><tr><td>petition_id</td><td>CBE-49-0001</td></tr><tr><td>date</td><td>2026-12-01</td></tr><tr><td>channel</td><td>whatsapp / email / counter / phone</td></tr><tr><td>ward</td><td>Ward 45, 45, W45, வார்டு 45</td></tr><tr><td>petition_text</td><td>English / தமிழ் / Tanglish</td></tr><tr><td>petitioner, contact</td><td>optional, never sent to AI</td></tr></tbody></table>
    <p class="mt"><a class="btn ghost small" href="/api/sample.csv">${ico("down")} ${L("Download sample", "மாதிரிக் கோப்பைப் பதிவிறக்கு")}</a></p><p class="muted fine">${S.user.role === "officer" ? L("Rows for wards outside your charge are skipped and counted.", "உங்கள் பொறுப்பில் இல்லாத வார்டுகளின் வரிகள் தவிர்க்கப்பட்டு, எண்ணப்படும்.") : L("Admin uploads can cover every ward.", "நிர்வாகி எல்லா வார்டுகளுக்கும் பதிவேற்றலாம்.")} ${L("Petition IDs already in the system are skipped.", "ஏற்கனவே உள்ள புகார் எண்கள் தவிர்க்கப்படும்.")}</p></section></div>`, { noctx: true });
  const drop = $("#drop"), inp = $("#file");
  drop.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inp.click(); } });
  ["dragover", "dragenter"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => e.dataTransfer.files[0] && sendFile(e.dataTransfer.files[0]));
  inp.addEventListener("change", () => inp.files[0] && sendFile(inp.files[0]));
}
const setPath = n => $$("#path span").forEach((s, i) => s.className = i < n ? "done" : i === n ? "now" : "");
async function sendFile(file) {
  const st = $("#upStatus"); setPath(0); st.innerHTML = `<p><b>${esc(file.name)}</b> — uploading…</p>`;
  const fdta = new FormData(); fdta.append("file", file);
  try { const r = await api("/api/batches", { method: "POST", body: fdta }); setPath(3);
    st.innerHTML = `<p><b>${r.rows}</b> ${L("reports accepted", "புகார்கள் ஏற்கப்பட்டன")}${r.dropped ? `, <b>${r.dropped}</b> ${L("skipped (bad or duplicate)", "தவிர்க்கப்பட்டன (தவறானவை அல்லது இரட்டிப்பு)")}` : ""}.</p><div class="progress"><i id="bar"></i></div><p class="muted" id="ptext">${L("Agents working…", "முகவர்கள் வேலை செய்கின்றன…")}</p>`;
    poll(r.batch_id);
  } catch (x) { setPath(-1); st.innerHTML = `<p class="err">${esc(x.message)}</p>`; }
}
async function poll(id) {
  const b = await api(`/api/batches/${id}`); const bar = $("#bar"); if (!bar) return;
  bar.style.width = Math.round(100 * b.processed / Math.max(b.rows, 1)) + "%"; $("#ptext").textContent = `${b.processed} / ${b.rows}`;
  if (b.state === "processing") return setTimeout(() => poll(id), 700);
  if (b.state === "failed") { $("#ptext").textContent = L("Stopped because of an error. Please try again.", "பிழை காரணமாக நின்றுவிட்டது. மீண்டும் முயற்சிக்கவும்."); return; }
  setPath(6);
  $("#ptext").innerHTML = `${L("Done", "முடிந்தது")}: ${b.rows - b.outside - b.needs_review} ${L("tagged", "வகைப்படுத்தப்பட்டன")}${b.outside ? `, ${b.outside} ${L("outside your wards", "உங்கள் வார்டுகளுக்கு வெளியே")}` : ""}${b.needs_review ? `, ${b.needs_review} ${L("need review", "சரிபார்க்க வேண்டியவை")}` : ""}. <a class="btn kum small" href="#/c/g/new">${L("Open issues", "புகார்களைத் திற")}</a> <a class="btn ghost small" href="#/c/runs">${L("See agent run", "முகவர் ஓட்டத்தைப் பார்க்க")}</a>`;
}

async function cLog() {
  await con("log", "Import history", "இறக்குமதி வரலாறு", loading, { noctx: true });
  const [b, a] = await Promise.all([api("/api/batches"), api("/api/activity")]);
  $("#view").innerHTML = `<section class="card"><h3>${L("Uploads", "பதிவேற்றங்கள்")}</h3><p class="muted fine">${L("Where your data went: each file, rows used or skipped, and how it was tagged.", "உங்கள் தரவு எங்கே சென்றது: ஒவ்வொரு கோப்பு, பயன்படுத்திய / தவிர்த்த வரிகள், எப்படி வகைப்படுத்தப்பட்டது.")}</p>
   <div class="scroll"><table class="t"><thead><tr><th>${L("File", "கோப்பு")}</th><th>${L("By", "யார்")}</th><th>${L("When", "எப்போது")}</th><th>Rows</th><th>${L("Skipped", "தவிர்த்தவை")}</th><th>${L("Outside charge", "பொறுப்புக்கு வெளியே")}</th><th>${L("Review", "சரிபார்ப்பு")}</th><th>${L("Engine", "இயந்திரம்")}</th></tr></thead><tbody>
   ${b.batches.map(x => `<tr><td><b>${esc(x.filename)}</b></td><td>${esc(x.by_name || "")}</td><td>${ft(x.created_at)}</td><td>${x.rows}</td><td>${x.dropped}</td><td>${x.outside}</td><td>${x.needs_review}</td><td>${x.mode === "live" ? "OpenAI" : "Demo engine"} · ${esc(x.state)}</td></tr>`).join("") || `<tr><td colspan="8">${L("No uploads yet.", "இன்னும் பதிவேற்றம் இல்லை.")}</td></tr>`}</tbody></table></div></section>
   <section class="card mt"><h3>${L("My activity", "எனது செயல்பாடு")}</h3><ul class="list">${a.items.slice(0, 40).map(x => `<li><b>${esc(x.action.replace(/_/g, " "))}</b> <span class="muted">${esc(x.detail || "")} · ${ft(x.created_at)}</span></li>`).join("") || "<li>—</li>"}</ul></section>`;
}

async function cStaff() {
  await con("staff", "Field crew", "களக் குழு", loading, { noctx: true });
  const r = await api("/api/field-staff"); const zs = scopeZones();
  $("#view").innerHTML = `<div class="grid two"><section class="card scroll"><table class="t"><thead><tr><th>${L("Ward", "வார்டு")}</th><th>${L("Name", "பெயர்")}</th><th>${L("Category", "வகை")}</th><th>${L("Phone", "தொலைபேசி")}</th><th></th></tr></thead><tbody>
   ${r.staff.map(s => `<tr><td>${s.ward_no}</td><td><b>${esc(s.name)}</b></td><td>${dl(s.department)}</td><td>${esc(s.phone)}</td><td><button class="btn ghost small" data-action="del-staff" data-id="${s.id}">${L("Remove", "நீக்கு")}</button></td></tr>`).join("") || `<tr><td colspan="5">${L("No field crew yet.", "இன்னும் களக் குழு இல்லை.")}</td></tr>`}</tbody></table></section>
   <form class="card" id="sForm"><h3>${L("Add crew member", "களக் குழு உறுப்பினரைச் சேர்")}</h3><div class="field"><label for="s-w">${L("Ward", "வார்டு")}</label><select id="s-w" name="ward_id">${zs.map(z => `<optgroup label="${esc(z.name)}">${z.wards.map(w => `<option value="${w.id}">${esc(wardName(w))}</option>`).join("")}</optgroup>`).join("")}</select></div>
    <div class="field"><label for="s-n">${L("Name", "பெயர்")}</label><input id="s-n" name="name" required maxlength="80"></div><div class="row2"><div class="field"><label for="s-p">${L("Phone", "தொலைபேசி")}</label><input id="s-p" name="phone" maxlength="20"></div>
    <div class="field"><label for="s-d">${L("Category", "வகை")}</label><select id="s-d" name="department">${Object.keys(DEPT).map(k => `<option value="${k}">${dl(k)}</option>`).join("")}</select></div></div><p class="err" id="sErr"></p><button class="btn">${L("Add", "சேர்")}</button></form></div>`;
  $("#sForm").addEventListener("submit", async e => { e.preventDefault(); const f = e.target;
    try { await api("/api/field-staff", { method: "POST", json: { ward_id: Number(f.ward_id.value), name: f.name.value, phone: f.phone.value, department: f.department.value } }); toast(L("Added.", "சேர்க்கப்பட்டது.")); cStaff(); } catch (x) { $("#sErr").textContent = x.message; } });
}

async function cBrief() {
  await con("brief", "AI brief", "AI அறிக்கை", loading, { acts: `<button class="btn kum small" data-action="write-brief">${ico("doc")} ${L("Write brief for", "அறிக்கை எழுது —")} ${esc(scopeLabel())}</button><button class="btn ghost small" data-action="print">${L("Print / PDF", "அச்சிடு / PDF")}</button>` });
  const r = await api("/api/brief"); r.brief ? memo(r) : ($("#view").innerHTML = `<div class="card"><h2>${L("No brief yet", "இன்னும் அறிக்கை இல்லை")}</h2><p class="muted">${L("The Insight Agent's Hotspot Finder counts everything in pandas; then the Brief Writer (AI) writes three observations and three actions using only those numbers.", "நுண்ணறிவு முகவரின் பகுதி கண்டறிவான் எல்லாவற்றையும் கணக்கிடுகிறது; பிறகு அறிக்கை எழுத்தாளர் (AI) அந்த எண்களை மட்டுமே வைத்து மூன்று கவனிப்புகளையும் மூன்று செயல்களையும் எழுதுகிறது.")}</p></div>`);
}
function memo(r) {
  const s = r.stats, b = r.brief;
  $("#view").innerHTML = `<article class="card memo"><div class="mh"><b>${L("WEEKLY BRIEF", "வார அறிக்கை")}</b> · ${esc(s.scope)} · ${fd(s.date_from)} – ${fd(s.date_to)}<br><span class="muted fine">${esc(S.cfg.org)} · ${L("prepared", "தயாரிப்பு")} ${ft(r.created_at)}</span></div>
   <h2 class="mt">${esc(b.headline)}</h2><div class="grid kpis">${kpi(s.total, L("grievances", "புகார்கள்"), "", "#/c/g/all")}${kpi(s.critical, L("critical", "மிக அவசரம்"), "kum", "#/c/g/critical")}${kpi(s.high, L("high", "அவசரம்"), "mari", "#/c/g/all")}${kpi(s.overdue, L("past deadline", "தாமதம்"), "kum", "#/c/g/overdue")}</div>
   <h3 class="mt">${L("What we saw", "நாங்கள் கவனித்தவை")}</h3><ul>${b.observations.map(o => `<li>${esc(o)}</li>`).join("")}</ul>
   ${s.hotspots.length ? `<h3>${L("Ward hotspots", "அதிகப் புகார் வரும் வார்டுகள்")}</h3><ul>${s.hotspots.map(h => `<li>${esc(h.ward)}: ${dl(h.department)} — ${h.count}</li>`).join("")}</ul>` : ""}
   <h3>${L("Action items", "செய்ய வேண்டியவை")}</h3><ol>${b.action_items.map(a => `<li>${esc(a)}</li>`).join("")}</ol><p class="muted fine">${L("Numbers counted by the Hotspot Finder (pandas); wording by the Brief Writer", "எண்ணிக்கைகளைக் கணக்கிட்டது மென்பொருள்; சொற்களை எழுதியது AI")}${S.cfg.mode === "demo" ? " (demo engine)" : ""}.</p></article>`;
}

async function cSla() {
  await con("sla", "SLA tracker", "காலக்கெடு", loading);
  const r = await api("/api/reports/sla?" + (S.zone ? "zone_id=" + S.zone : ""));
  const rows = S.ward ? r.wards.filter(w => String(w.id) === S.ward) : r.wards;
  $("#view").innerHTML = `<section class="card scroll"><table class="t"><thead><tr><th>${L("Ward", "வார்டு")}</th><th>${L("Zone", "மண்டலம்")}</th><th>${L("Total", "மொத்தம்")}</th><th>${L("Resolved", "தீர்வு")}</th><th>${L("On time %", "சரியான நேரம் %")}</th><th>${L("Past deadline", "தாமதம்")}</th><th>${L("Escalated", "மேலனுப்பப்பட்டவை")}</th><th>${L("Rating", "மதிப்பீடு")}</th></tr></thead><tbody>
   ${rows.map(w => `<tr><td><b>Ward ${w.number}</b>${w.area ? " · " + esc(w.area) : ""}</td><td>${esc(w.zone)}</td><td>${w.total}</td><td>${w.resolved || 0}</td><td>${w.compliance == null ? "—" : `<span class="chip ${w.compliance >= 80 ? "s-resolved" : w.compliance >= 50 ? "u-medium" : "u-high"}">${w.compliance}%</span>`}</td><td class="${w.overdue ? "c-red" : ""}">${w.overdue || 0}</td><td>${w.escalated || 0}</td><td>${w.rating ?? "—"}</td></tr>`).join("") || `<tr><td colspan="8">—</td></tr>`}</tbody></table></section>`;
}
async function cDept() {
  await con("dept", "Category insights", "வகை நுண்ணறிவு", loading);
  const r = await api("/api/reports/departments?" + ctxQS());
  $("#view").innerHTML = `<section class="card scroll"><table class="t"><thead><tr><th>${L("Category", "வகை")}</th><th>${L("Total", "மொத்தம்")}</th><th>${L("New", "புதியவை")}</th><th>${L("In progress", "நடைபெறுகிறது")}</th><th>${L("Resolved", "தீர்வு")}</th><th>${L("Critical", "மிக அவசரம்")}</th><th>${L("Past deadline", "தாமதம்")}</th></tr></thead><tbody>
   ${r.departments.map(d => `<tr><td><b>${dl(d.department)}</b></td><td>${d.total}</td><td>${d.new}</td><td>${d.working}</td><td>${d.resolved}</td><td>${d.critical}</td><td class="${d.overdue ? "c-red" : ""}">${d.overdue}</td></tr>`).join("") || `<tr><td colspan="7">—</td></tr>`}</tbody></table></section>`;
}
async function cFb() {
  await con("fb", "Citizen ratings", "மதிப்பீடுகள்", loading);
  const r = await api("/api/reports/feedback?" + ctxQS()); const max = Math.max(1, ...Object.values(r.distribution));
  $("#view").innerHTML = `<div class="grid two"><section class="card"><h3>${L("Average rating", "சராசரி மதிப்பீடு")}: <span class="chip u-medium">${r.average ?? "—"} / 5</span></h3><div class="bars">${[5, 4, 3, 2, 1].map(s => `<div class="b"><span>${"★".repeat(s)}</span><span class="t"><i data-w="${Math.round(100 * r.distribution[s] / max)}"></i></span><b>${r.distribution[s]}</b></div>`).join("")}</div></section>
   <section class="card"><h3>${L("Latest ratings", "சமீபத்திய மதிப்பீடுகள்")}</h3><ul class="list">${r.items.slice(0, 15).map(i => `<li>${"★".repeat(i.rating)} <b>${esc(i.ext_id)}</b> · ${esc(i.ward)} · ${esc(i.department)}${i.assigned_to ? " · " + esc(i.assigned_to) : ""}${i.feedback ? `<br>“${esc(i.feedback)}”` : ""}</li>`).join("") || "<li>—</li>"}</ul></section></div>`;
  after();
}
async function cExport() {
  await con("export", "Exports", "ஏற்றுமதி", `<div class="card"><p>${L("Downloads every grievance in the current selection as a CSV that opens in Excel with Tamil letters intact.", "தற்போதைய தேர்வில் உள்ள எல்லாப் புகார்களையும் Excel-ல் தமிழ் எழுத்துகள் சிதையாமல் திறக்கும் CSV கோப்பாகப் பதிவிறக்கும்.")}</p>
   <p><a class="btn mari" href="/api/export.csv?${ctxQS()}">${ico("down")} ${L("Download issues", "புகார்களைப் பதிவிறக்கு")} — ${esc(scopeLabel())}</a></p>${S.user.role === "admin" ? `<p><a class="btn ghost" href="/api/admin/officers.csv">${ico("down")} ${L("Download team list", "குழுப் பட்டியலைப் பதிவிறக்கு")}</a></p>` : ""}</div>`);
}

function agentTree(list, stats) {
  const by = p => list.filter(a => a.parent === p);
  const main = list.find(a => !a.parent);
  const m = a => stats ? `<div class="m"><span class="chip"><span class="dot ${a.calls ? "" : "idle"}"></span>${a.calls} ${L("calls", "அழைப்புகள்")}</span>${a.flagged ? `<span class="chip u-medium">${a.flagged} ${L("flagged", "குறிக்கப்பட்டவை")}</span>` : ""}${a.tokens ? `<span class="chip">${a.tokens} tokens</span>` : ""}${a.ms ? `<span class="chip">${a.ms} ms</span>` : ""}</div>` : "";
  return `<div class="atree"><div class="anode main"><h4>${ico("bot")} ${esc(main.name)}</h4><div class="ta">${esc(main.name_ta)}</div><p>${esc(main.job)}</p>${m(main)}</div>
   <div class="subs">${by("main").map(s => `<div class="anode sub"><h4>${esc(s.name)} ${s.llm ? '<span class="chip u-medium">AI</span>' : ""}</h4><div class="ta">${esc(s.name_ta)}</div><p>${esc(s.job)}</p>${m(s)}
    <div class="kids">${by(s.key).map(k => `<div class="kid"><b>↳ ${esc(k.name)}</b> ${k.llm ? '<span class="chip u-medium">AI</span>' : ""}<div class="ta fine">${esc(k.name_ta)}</div><p class="muted">${esc(k.job)}</p>${m(k)}</div>`).join("")}</div></div>`).join("")}</div></div>`;
}
async function cAgents() {
  await con("agents", "Agent map", "முகவர் வரைபடம்", loading, { noctx: true, acts: S.user.role === "admin" ? `<button class="btn mari small" data-action="sweep">${ico("up2")} ${L("Run escalation sweep now", "தாமதமானவற்றை இப்போதே மேலனுப்பு")}</button>` : "" });
  const r = await api("/api/agents");
  $("#view").innerHTML = `<div class="grid kpis">${kpi(r.runs, L("Agent runs", "முகவர் இயக்கங்கள்"), "", "#/c/runs")}${kpi(r.agents.length, L("Agents (1 main · 6 sub · 19 child)", "முகவர்கள் (1 தலைமை · 6 நிபுணர் · 19 உதவியாளர்)"), "mari", "#/c/agents")}${kpi(r.mode === "live" ? "OpenAI" : "Demo", esc(r.model), "", "#/c/agents")}${kpi(r.tokens.toLocaleString("en-IN"), L("AI tokens used", "பயன்படுத்திய AI டோக்கன்கள்"), "", "#/c/runs")}${kpi("$" + r.cost_usd.toFixed(3), L("Estimated AI cost", "மதிப்பிடப்பட்ட AI செலவு"), "", "#/c/runs")}${kpi(r.agents.filter(a => a.calls).length, L("Agents active", "செயல்பட்ட முகவர்கள்"), "ok", "#/c/runs")}</div>
   <p class="notice mt">${S.user.role === "admin" ? L("Whole-city view of every agent.", "எல்லா முகவர்களின் முழு நகரப் பார்வை.") : L("Counts cover agent runs that touched your wards.", "உங்கள் வார்டுகள் தொடர்பான முகவர் ஓட்டங்கள் மட்டுமே கணக்கில்.")} ${L("Every hand-over goes Main → sub-agent → Main. Child agents do one small job each.", "ஒவ்வொரு ஒப்படைப்பும் தலைமை → நிபுணர் → தலைமை என்றே நடக்கும். ஒவ்வொரு உதவியாளரும் ஒரு சிறு வேலையை மட்டும் செய்கிறது.")}</p><div class="mt">${agentTree(r.agents, true)}</div>`;
}
async function cRuns() {
  S.runPage = S.runPage || 1;
  await con("runs", "Agent runs", "முகவர் இயக்கங்கள்", loading, { noctx: true });
  const r = await api("/api/agents/runs?page=" + S.runPage);
  const nm = Object.fromEntries((await api("/api/public/agents")).agents.map(a => [a.key, a.name]));
  $("#view").innerHTML = `${r.runs.map(x => `<details class="card mt"><summary><b>#${x.id} · ${esc(x.kind.replace(/_/g, " "))}</b> · ${x.items} ${L("item(s)", "உருப்படிகள்")} · ${esc(x.mode)} · ${x.ms ?? "—"} ms · <span class="muted">${ft(x.started_at)}</span> <span class="chip ${x.status === "done" ? "s-resolved" : "u-high"}">${esc(x.status)}</span></summary>
    <div class="grid half mt"><div class="steps" aria-label="Hand-over log">${x.steps.map(s => `<div><span class="muted">${String(s.t).padStart(5)}ms</span> <span class="a">${esc(nm[s.from] || s.from)}</span> → <span class="k">${esc(nm[s.to] || s.to)}</span>: ${esc(s.note)}</div>`).join("")}</div>
    <div class="scroll"><table class="t"><thead><tr><th>Agent</th><th>Calls</th><th>OK</th><th>Flagged</th><th>ms</th><th>Tokens</th></tr></thead><tbody>${x.stats.map(s => `<tr><td>${esc(nm[s.agent] || s.agent)}</td><td>${s.calls}</td><td>${s.ok}</td><td>${s.flagged}</td><td>${s.ms}</td><td>${s.tokens_in + s.tokens_out}</td></tr>`).join("")}</tbody></table></div></div></details>`).join("") || `<div class="card">${L("No agent runs yet.", "இன்னும் முகவர் ஓட்டம் இல்லை.")}</div>`}
   <div class="pager"><button class="btn ghost small" data-action="runpage" data-v="-1" ${S.runPage <= 1 ? "disabled" : ""}>←</button><span>${S.runPage} / ${r.pages}</span><button class="btn ghost small" data-action="runpage" data-v="1" ${S.runPage >= r.pages ? "disabled" : ""}>→</button></div>`;
}

async function cZones() {
  await con("zones", "Zones", "மண்டலங்கள்", loading, { noctx: true });
  const st = await api("/api/public/stats");
  $("#view").innerHTML = `<section class="card scroll"><table class="t"><thead><tr><th>${L("Zone", "மண்டலம்")}</th><th>${L("Wards", "வார்டுகள்")}</th><th>${L("Total", "மொத்தம்")}</th><th>${L("Resolved", "தீர்வு")}</th><th>%</th><th>${L("Past deadline", "தாமதம்")}</th><th>${L("Rating", "மதிப்பீடு")}</th><th></th></tr></thead><tbody>
   ${st.zones.map(z => `<tr><td><b>${esc(L(z.name, z.name_ta))}</b></td><td>${S.zones.find(x => x.id === z.id).wards.length}</td><td>${z.total}</td><td>${z.resolved || 0}</td><td>${z.total ? Math.round(100 * (z.resolved || 0) / z.total) : 0}%</td><td class="${z.overdue ? "c-red" : ""}">${z.overdue || 0}</td><td>${z.rating ?? "—"}</td><td><a class="btn ghost small" href="#/c/desk" data-action="setzone" data-z="${z.id}">${L("Open", "நிலுவையில்")}</a></td></tr>`).join("")}</tbody></table></section>`;
}
async function cWardStats() {
  await con("wardstats", "Wards", "வார்டுகள்", loading, { noctx: true });
  const r = await api("/api/admin/wards");
  $("#view").innerHTML = `<div class="filters"><select id="wsz" aria-label="Zone"><option value="">${L("All zones", "அனைத்து மண்டலங்கள்")}</option>${S.zones.map(z => `<option value="${z.name}">${esc(z.name)}</option>`).join("")}</select><input id="wsq" type="search" placeholder="${L("Ward number or area", "வார்டு எண் / பகுதி")}" aria-label="Search"><label class="check mt0"><input type="checkbox" id="wsu"> ${L("Only wards without a team", "குழு இல்லாத வார்டுகள் மட்டும்")}</label></div>
   <section class="card scroll"><table class="t"><thead><tr><th>${L("Ward", "வார்டு")}</th><th>${L("Zone", "மண்டலம்")}</th><th>${L("Ward team", "வார்டு குழு")}</th><th>${L("Total", "மொத்தம்")}</th><th>${L("Critical", "மிக அவசரம்")}</th><th>${L("Resolved", "தீர்வு")}</th><th>${L("Late", "தாமதம்")}</th><th>★</th><th></th></tr></thead><tbody id="wst"></tbody></table></section>`;
  const draw = () => { const z = $("#wsz").value, q = $("#wsq").value.trim().toLowerCase(), u = $("#wsu").checked;
    $("#wst").innerHTML = r.wards.filter(w => (!z || w.zone === z) && (!q || String(w.number) === q || (w.area || "").toLowerCase().includes(q)) && (!u || !w.officers)).map(w => `<tr><td><b>${w.number}</b> ${esc(w.area)}</td><td>${esc(w.zone)}</td><td>${w.officers ? esc(w.officers) : `<span class="chip u-high">${L("none", "இல்லை")}</span>`}</td><td>${w.total}</td><td>${w.critical || 0}</td><td>${w.resolved || 0}</td><td class="${w.overdue ? "c-red" : ""}">${w.overdue || 0}</td><td>${w.rating ?? "—"}</td><td><a class="btn ghost small" href="#/c/desk" data-action="setward" data-w="${w.id}" data-z="${w.zone_id}">${L("Open", "நிலுவையில்")}</a></td></tr>`).join(""); };
  ["change", "input"].forEach(ev => { $("#wsz").addEventListener(ev, draw); $("#wsq").addEventListener(ev, draw); }); $("#wsu").addEventListener("change", draw); draw();
}
async function cOfficers() {
  await con("officers", "Team & access", "குழு & அணுகல்", loading, { noctx: true });
  const r = await api("/api/admin/officers");
  const wardPicker = (sel = []) => `<div class="kids">${S.zones.map(z => `<details><summary><b>${esc(z.name)}</b> <button type="button" class="btn ghost small" data-action="allzone" data-z="${z.id}">${L("all", "அனைத்தும்")}</button></summary><div class="filters mt">${z.wards.map(w => `<label class="chip"><input type="checkbox" name="w" value="${w.id}" data-z="${z.id}" ${sel.includes(w.id) ? "checked" : ""}> ${w.number}</label>`).join("")}</div></details>`).join("")}</div>`;
  $("#view").innerHTML = `<div id="tempBox"></div><section class="card scroll"><table class="t"><thead><tr><th>${L("Member", "உறுப்பினர்")}</th><th>${L("Level", "நிலை")}</th><th>${L("Wards", "வார்டுகள்")}</th><th>${L("Open", "நிலுவையில்")}</th><th>${L("Last sign-in", "கடைசி உள்நுழைவு")}</th><th>${L("Status", "நிலை")}</th><th></th></tr></thead><tbody>
   ${r.officers.map(o => `<tr><td><b>${esc(o.name)}</b>${o.is_demo ? ' <span class="chip u-medium">demo</span>' : ""}<br><span class="muted fine">${esc(o.email)} · ${esc(o.designation)}</span></td><td>L${o.level} ${o.level === 2 ? L("Zone", "மண்டலம்") : L("Ward", "வார்டு")}</td><td class="fine">${o.wards.length > 12 ? o.wards.slice(0, 12).join(", ") + ` +${o.wards.length - 12}` : o.wards.join(", ") || "—"}</td><td>${o.open}</td><td>${ft(o.last_login)}</td><td>${o.active ? '<span class="chip s-resolved">active</span>' : '<span class="chip u-high">disabled</span>'}</td>
   <td class="nowrap"><button class="btn ghost small" data-action="off-toggle" data-id="${o.id}" data-v="${o.active ? 0 : 1}">${o.active ? L("Disable", "முடக்கு") : L("Enable", "இயக்கு")}</button> ${o.is_demo ? "" : `<button class="btn ghost small" data-action="off-reset" data-id="${o.id}">${L("Reset password", "கடவுச்சொல் மீட்டமை")}</button>`}
   <details><summary class="fine">${L("Edit wards", "வார்டுகளைத் திருத்து")}</summary><form class="offWards" data-id="${o.id}">${wardPicker(o.ward_ids)}<button class="btn small mt">${L("Save wards", "சேமி")}</button></form></details></td></tr>`).join("") || `<tr><td colspan="7">${L("No team members yet.", "இல்லை.")}</td></tr>`}</tbody></table></section>
   <form class="card mt" id="oForm"><h3>${L("Add a team member", "குழு உறுப்பினரைச் சேர்")}</h3><div class="row3"><div class="field"><label for="o-n">${L("Name", "பெயர்")}</label><input id="o-n" name="name" required maxlength="80"></div><div class="field"><label for="o-e">${L("Official email", "அலுவல் மின்னஞ்சல்")}</label><input id="o-e" name="email" type="email" required maxlength="120"></div>
    <div class="field"><label for="o-l">${L("Level", "நிலை")}</label><select id="o-l" name="level"><option value="1">${L("1 — Ward team", "1 — வார்டு குழு")}</option><option value="2">${L("2 — Zone lead", "2 — மண்டலத் தலைவர்")}</option></select></div></div>
    <div class="row2"><div class="field"><label for="o-d">${L("Designation", "பதவி")}</label><input id="o-d" name="designation" maxlength="80" value="Ward Officer"></div><div class="field"><label for="o-p">${L("Phone", "தொலைபேசி")}</label><input id="o-p" name="phone" maxlength="20"></div></div>
    <p><b>${L("Wards in charge", "பொறுப்பு வார்டுகள்")}</b></p>${wardPicker()}<p class="err" id="oErr"></p><button class="btn kum mt">${L("Create account", "கணக்கை உருவாக்கு")}</button></form>`;
  const pick = f => $$("input[name=w]:checked", f).map(x => Number(x.value));
  $("#oForm").addEventListener("submit", async e => { e.preventDefault(); const f = e.target; $("#oErr").textContent = "";
    try { const x = await api("/api/admin/officers", { method: "POST", json: { name: f.name.value, email: f.email.value, level: Number(f.level.value), designation: f.designation.value, phone: f.phone.value, ward_ids: pick(f) } });
      await cOfficers(); $("#tempBox").innerHTML = `<p class="notice">${L("Account created. Share this temporary password privately; they should change it after signing in:", "கணக்கு உருவாக்கப்பட்டது. இந்தத் தற்காலிகக் கடவுச்சொல்லைத் தனிப்பட்ட முறையில் பகிருங்கள்; உள்நுழைந்ததும் மாற்றச் சொல்லுங்கள்:")} <b>${esc(x.temp_password)}</b></p>`; } catch (x) { $("#oErr").textContent = x.message; } });
  $$(".offWards").forEach(f => f.addEventListener("submit", async e => { e.preventDefault(); await api("/api/admin/officers/" + f.dataset.id, { method: "PATCH", json: { ward_ids: pick(f) } }); toast(L("Wards saved.", "சேமிக்கப்பட்டது.")); cOfficers(); }));
}
async function cMaster() {
  await con("master", "Zones & wards", "மண்டலம் & வார்டு", loading, { noctx: true });
  const r = await api("/api/admin/wards");
  $("#view").innerHTML = `<p class="notice">${L("Set each ward's area name and zone. Changes show at once on the public 'Know your ward' page.", "ஒவ்வொரு வார்டின் பகுதிப் பெயரையும் மண்டலத்தையும் அமைக்கவும். மாற்றங்கள் உடனே 'என் வார்டு எது?' பக்கத்தில் தெரியும்.")}</p><div class="filters"><select id="mz" aria-label="Zone"><option value="">${L("All zones", "அனைத்து மண்டலங்கள்")}</option>${S.zones.map(z => `<option value="${z.id}">${esc(z.name)}</option>`).join("")}</select></div>
   <section class="card scroll"><table class="t"><thead><tr><th>${L("Ward", "வார்டு")}</th><th>${L("Area name", "பகுதிப் பெயர்")}</th><th>${L("Zone", "மண்டலம்")}</th><th></th></tr></thead><tbody id="mt"></tbody></table></section>`;
  const draw = () => { const z = $("#mz").value; $("#mt").innerHTML = r.wards.filter(w => !z || String(w.zone_id) === z).map(w => `<tr><td><b>${w.number}</b></td><td><input class="full" aria-label="Area for ward ${w.number}" data-area="${w.id}" maxlength="60" value="${esc(w.area)}"></td><td><select aria-label="Zone for ward ${w.number}" data-zone="${w.id}">${S.zones.map(zz => `<option value="${zz.id}" ${zz.id === w.zone_id ? "selected" : ""}>${esc(zz.name)}</option>`).join("")}</select></td><td><button class="btn ghost small" data-action="save-ward" data-id="${w.id}">${L("Save", "சேமி")}</button></td></tr>`).join(""); };
  $("#mz").addEventListener("change", draw); draw();
}
function cDeptMaster() {
  const s = S.cfg.sla;
  con("deptmaster", "Categories & SLAs", "வகைகள் & காலக்கெடு", `<div class="grid two"><section class="card scroll"><table class="t"><thead><tr><th>Key</th><th>${L("Category", "வகை")}</th><th>தமிழ்</th><th>${L("Typical issues", "வழக்கமான பிரச்சினைகள்")}</th></tr></thead><tbody>${Object.keys(DEPT).map(k => `<tr><td class="fine">${k}</td><td><b>${DEPT[k][0]}</b></td><td class="ta">${DEPT[k][1]}</td><td class="fine">${esc(DEPT_EX[k])}</td></tr>`).join("")}</tbody></table></section>
   <section class="card"><h3>${L("Citizen's Charter deadlines", "பதில் இலக்குகள்")}</h3><table class="t"><thead><tr><th>${L("Priority", "முன்னுரிமை")}</th><th>${L("Days", "நாட்கள்")}</th><th>${L("Escalates to L2 after", "நிலை 2-க்கு மேலனுப்புவது")}</th><th>${L("L3 after", "நிலை 3-க்கு")}</th></tr></thead><tbody>${URG.map(u => `<tr><td>${urgChip(u)}</td><td>${s[u]}</td><td>${s[u]} d</td><td>${2 * s[u]} d</td></tr>`).join("")}</tbody></table><p class="muted fine mt">${L("Defined in app/chains.py (SLA_DAYS). The Urgency Assessor forces 'critical' for danger words.", "app/chains.py-ல் வரையறுக்கப்பட்டுள்ளது.")}</p></section></div>`, { noctx: true });
}
async function cAudit() {
  await con("audit", "Audit trail", "தணிக்கை", loading, { noctx: true });
  const r = await api("/api/admin/activity");
  $("#view").innerHTML = `<section class="card scroll"><table class="t"><thead><tr><th>${L("When", "எப்போது")}</th><th>${L("Who", "யார்")}</th><th>${L("Action", "செயல்")}</th><th>${L("Detail", "விவரம்")}</th><th>IP</th></tr></thead><tbody>${r.items.map(a => `<tr><td class="nowrap">${ft(a.created_at)}</td><td>${esc(a.name || "system / citizen")}</td><td><b>${esc(a.action.replace(/_/g, " "))}</b></td><td>${esc(a.detail || "")}</td><td class="fine">${esc(a.ip || "")}</td></tr>`).join("")}</tbody></table></section>`;
}
async function cSecurity() {
  await con("security", "Security", "பாதுகாப்பு", loading, { noctx: true });
  const r = await api("/api/admin/security");
  $("#view").innerHTML = `<div class="grid two"><section class="card"><h3>${L("Locked accounts", "பூட்டப்பட்ட கணக்குகள்")}</h3><ul class="list">${r.locked.map(l => `<li><b>${esc(l.name)}</b> ${esc(l.email)} · ${L("until", "வரை")} ${ft(l.locked_until)}</li>`).join("") || `<li>${L("None", "இல்லை")}</li>`}</ul>
   <h3 class="mt">${L("Protections on", "இயக்கத்தில் உள்ள பாதுகாப்புகள்")}</h3><ul><li>bcrypt password hashing · HttpOnly SameSite=Strict session cookie</li><li>${L("Lock for 15 min after 5 wrong passwords", "5 தவறுகளுக்குப் பின் 15 நிமிடம் பூட்டு")}</li><li>${L("Officers see only their wards (checked on the server)", "குழுக்கள் தங்கள் வார்டுகளை மட்டுமே பார்க்க முடியும் (சர்வரிலேயே சரிபார்ப்பு)")}</li><li>${L("Rate limits on login, citizen form, tracking, upload", "உள்நுழைவு, புகார் படிவம், நிலை அறிதல், பதிவேற்றத்துக்கு வேக வரம்புகள்")}</li><li>${L("Phone / email / Aadhaar masked before AI", "AI பார்க்கும் முன் தொலைபேசி / மின்னஞ்சல் / ஆதார் எண்கள் மறைப்பு")}</li><li>${r.headers.join(" · ")}</li></ul></section>
   <section class="card scroll"><h3>${L("Failed sign-ins", "தோல்வியுற்ற உள்நுழைவுகள்")}</h3><table class="t"><thead><tr><th>${L("When", "எப்போது")}</th><th>Email</th><th>IP</th></tr></thead><tbody>${r.failed.map(f => `<tr><td>${ft(f.created_at)}</td><td>${esc(f.email)}</td><td>${esc(f.ip)}</td></tr>`).join("") || `<tr><td colspan="3">${L("None", "இல்லை")}</td></tr>`}</tbody></table></section></div>`;
}
function cSettings() {
  con("settings", "Account", "கணக்கு", `<div class="grid two"><section class="card"><dl class="kv"><dt>${L("Name", "பெயர்")}</dt><dd>${esc(S.user.name)}</dd><dt>Email</dt><dd>${esc(S.user.email)}</dd><dt>${L("Designation", "பதவி")}</dt><dd>${esc(S.user.designation)}</dd><dt>${L("Level", "நிலை")}</dt><dd>${S.user.level}</dd>
   ${S.user.role === "officer" ? `<dt>${L("Wards in charge", "பொறுப்பு வார்டுகள்")}</dt><dd>${S.user.wards.map(w => w.number).join(", ")}</dd>` : ""}</dl>
   <h3 class="mt">${L("Sessions", "அமர்வுகள்")}</h3><button class="btn ghost" data-action="logout-all">${L("Sign out on every device", "அனைத்து சாதனங்களிலும் வெளியேறு")}</button></section>
   <form class="card" id="pwForm"><h3>${L("Change password", "கடவுச்சொல்லை மாற்று")}</h3>${S.user.is_demo ? `<p class="notice">${L("The demo account's password can't be changed.", "மாதிரி கணக்கின் கடவுச்சொல்லை மாற்ற முடியாது.")}</p>` : ""}
    <div class="field"><label for="p-cur">${L("Current password", "தற்போதைய கடவுச்சொல்")}</label><input id="p-cur" type="password" name="current" autocomplete="current-password"></div><div class="field"><label for="p-new">${L("New password", "புதிய கடவுச்சொல்")}</label><input id="p-new" type="password" name="new" autocomplete="new-password"></div>
    <p class="err" id="pwErr"></p><button class="btn" ${S.user.is_demo ? "disabled" : ""}>${L("Update password", "மாற்று")}</button></form></div>`, { noctx: true }).then(() => {
    $("#pwForm").addEventListener("submit", async e => { e.preventDefault(); const f = e.target; $("#pwErr").textContent = "";
      try { await api("/api/auth/change-password", { method: "POST", json: { current: f.current.value, new: f.new.value } }); f.reset(); toast(L("Password updated.", "மாற்றப்பட்டது.")); } catch (x) { $("#pwErr").textContent = x.message; } });
  });
}
function cHelp() {
  con("help", "Help", "உதவி", `<div class="grid two"><section class="card"><h3>${L("Daily routine", "தினசரி பணி")}</h3><ol><li>${L("Pick your ward at the top (or All my wards).", "மேலே உங்கள் வார்டைத் தேர்வு செய்யுங்கள் (அல்லது எனது அனைத்து வார்டுகள்).")}</li><li>${L("Open Critical, then Past deadline.", "முதலில் மிக அவசரம், பிறகு காலக்கெடு தாண்டியவை.")}</li><li>${L("Assign field staff, write the action taken, mark resolved.", "களக் குழுவை ஒதுக்கி, செய்த வேலையை எழுதி, தீர்வு என்று குறியுங்கள்.")}</li><li>${L("Check Needs review once a day.", "'சரிபார்க்க வேண்டியவை'யை நாளுக்கு ஒருமுறை பாருங்கள்.")}</li></ol>
   <h3>${L("Escalation", "மேலனுப்புதல்")}</h3><p>${L("The Escalation Agent checks deadlines every 10 minutes: late → zone lead (L2); twice late → city head (L3).", "மேலனுப்பும் முகவர் ஒவ்வொரு 10 நிமிடமும் காலக்கெடுவைச் சரிபார்க்கிறது: தாமதமானால் மண்டலத் தலைவருக்கு (நிலை 2); இரட்டிப்புத் தாமதமானால் நகரத் தலைவருக்கு (நிலை 3).")}</p></section>
   <section class="card"><h3>${L("Support", "ஆதரவு")}</h3><p>☎ ${esc(S.cfg.helpline)}<br><a href="mailto:${esc(S.cfg.email)}">${esc(S.cfg.email)}</a></p><button class="btn mari" data-action="help-open">${L("Open quick help", "விரைவு உதவி")}</button></section></div>`, { noctx: true });
}

/* ====================================================================== ROUTER */
const PUB = { "": pHome, home: pHome, product: pProduct, agents: pAgents, cities: pCities, report: pReport, lodge: pReport, track: pTrack, feedback: pTrack,
  wards: pWards, status: pStatus, stats: pStatus, faq: pFaq, contact: pContact, demo: pDemo, login: pLogin, "login/admin": pLogin };
const CON = { desk: () => cDesk(false), heat: cHeat, counter: cCounter, upload: cUpload, log: cLog, staff: cStaff, brief: cBrief, sla: cSla, dept: cDept, fb: cFb, export: cExport, agents: cAgents, runs: cRuns, settings: cSettings, help: cHelp };
const ADM = { city: () => cDesk(true), zones: cZones, wardstats: cWardStats, officers: cOfficers, master: cMaster, deptmaster: cDeptMaster, audit: cAudit, security: cSecurity };

async function route_() {
  const h = location.hash.replace(/^#\/?/, "");
  $("#helpPanel").hidden = true;
  if (!S.cfg) S.cfg = await api("/api/config");
  await loadZones();
  window.scrollTo(0, 0);
  try {
    if (!h.startsWith("c/")) { return await (PUB[h] || pHome)(); }
    if (!S.user) { try { S.user = (await api("/api/me")).user; } catch { location.hash = "#/login"; return; } }
    const r = h.slice(2);
    if (r.startsWith("g/")) return await cGrievances(r.slice(2));
    if (r.startsWith("p/")) return await cPetition(Number(r.slice(2)));
    if (S.user.role === "admin" && ADM[r]) return await ADM[r]();
    if (CON[r]) return await CON[r]();
    location.hash = S.user.role === "admin" ? "#/c/city" : "#/c/desk";
  } catch (x) { const v = $("#view") || $("main"); if (v) v.innerHTML = `<div class="card"><h2>${L("Couldn't load this page", "பக்கத்தை ஏற்ற முடியவில்லை")}</h2><p class="muted">${esc(x.message)}</p></div>`; }
}
window.addEventListener("hashchange", route_);

function refreshA11y() { $$(".a11ybar").forEach(b => { b.outerHTML = a11yBar(); }); }
document.addEventListener("click", async e => {
  const a = e.target.closest("[data-action]"); if (!a) return;
  const act = a.dataset.action, html = document.documentElement;
  if (act === "fs") { html.classList.remove("fs-sm", "fs-lg", "fs-xl"); if (a.dataset.v) html.classList.add("fs-" + a.dataset.v); setCookie("kfs", a.dataset.v); refreshA11y(); toast(L("Text size changed.", "எழுத்து அளவு மாற்றப்பட்டது.")); return; }
  if (act === "hc") { html.classList.toggle("hc"); setCookie("khc", html.classList.contains("hc") ? "1" : ""); refreshA11y(); toast(html.classList.contains("hc") ? L("High contrast on.", "உயர் மாறுபாடு இயக்கப்பட்டது.") : L("High contrast off.", "உயர் மாறுபாடு நிறுத்தப்பட்டது.")); return; }
  if (act === "lang") { S.lang = a.dataset.v; setCookie("klang", S.lang); html.lang = S.lang; route_(); return; }
  if (act === "openhelp") { e.preventDefault(); $(".snav")?.classList.remove("open"); $("#helpPanel").hidden = false; $("#helpForm input").focus(); return; }
  if (act === "pubmenu") { $(".snav").classList.toggle("open"); return; }
  if (act === "navsub") { const li = a.parentElement; const was = li.classList.contains("open"); $$(".gnav li.open").forEach(x => x.classList.remove("open")); if (!was) li.classList.add("open"); return; }
  if (act === "cmenu") { $("#cside").classList.toggle("open"); return; }
  if (act === "go") { location.hash = a.dataset.v; return; }
  if (act === "rmode") { setReportMode(a.dataset.v); return; }
  if (act === "mic") { toggleMic(); return; }
  if (act === "geo") { addLocation(); return; }
  if (act === "tourlang") { S.tourLang = a.dataset.v; const v = $("#tourVid"); const playing = v && !v.paused; await initTour(); if (playing) $("#tourVid").play().catch(() => {}); return; }
  if (act === "demo-start") { a.disabled = true; try { const r = await api("/api/auth/demo", { method: "POST" }); S.user = r.user; S.zone = S.ward = ""; location.hash = "#/c/desk"; toast(L("Welcome to the live demo.", "நேரடி டெமோவுக்கு வருக.")); } catch (x) { toast(x.message, true); } a.disabled = false; return; }
  if (act === "sample-track") { $("#t-no").value = "KRL-DEMO-045"; $("#t-l4").value = "0000"; $("#trackForm").requestSubmit(); return; }
  if (act === "signout") { e.preventDefault(); await api("/api/auth/logout", { method: "POST" }).catch(() => {}); S.user = null; S.zone = S.ward = ""; location.hash = "#/"; toast(L("Signed out.", "வெளியேறினீர்கள்.")); return; }
  if (act === "copy") { try { await navigator.clipboard.writeText(a.dataset.text); toast(L("Copied.", "நகலெடுக்கப்பட்டது.")); } catch { toast("Copy blocked by the browser.", true); } return; }
  if (act === "page") { S.list.page += Number(a.dataset.v); S.reloadList && S.reloadList(); return; }
  if (act === "runpage") { S.runPage += Number(a.dataset.v); cRuns(); return; }
  if (act === "setzone") { S.zone = a.dataset.z; S.ward = ""; return; }
  if (act === "setward") { S.zone = a.dataset.z; S.ward = a.dataset.w; return; }
  if (act === "star") { const n = Number(a.dataset.v); $$(".stars button").forEach((b, i) => b.classList.toggle("on", i < n)); return; }
  if (act === "write-brief") { a.disabled = true; try { memo(await api("/api/brief?" + ctxQS(), { method: "POST" })); } catch (x) { toast(x.message, true); } a.disabled = false; return; }
  if (act === "print") { window.print(); return; }
  if (act === "sweep") { a.disabled = true; try { const r = await api("/api/admin/escalation-sweep", { method: "POST" }); toast(`${r.overdue} overdue · ${r.to_zone} → zone · ${r.to_commissioner} → city head`); } catch (x) { toast(x.message, true); } a.disabled = false; return; }
  if (act === "del-staff") { if (!confirm("Remove this crew member?")) return; await api("/api/field-staff/" + a.dataset.id, { method: "DELETE" }); cStaff(); return; }
  if (act === "off-toggle") { await api("/api/admin/officers/" + a.dataset.id, { method: "PATCH", json: { active: a.dataset.v === "1" } }); toast(L("Updated.", "புதுப்பிக்கப்பட்டது.")); cOfficers(); return; }
  if (act === "off-reset") { if (!confirm("Reset this member's password?")) return; const r = await api(`/api/admin/officers/${a.dataset.id}/reset`, { method: "POST" }); $("#tempBox").innerHTML = `<p class="notice">${L("New temporary password (share privately):", "புதிய தற்காலிக கடவுச்சொல்:")} <b>${esc(r.temp_password)}</b></p>`; window.scrollTo(0, 0); return; }
  if (act === "allzone") { e.preventDefault(); const box = a.closest("details"); const cbs = $$(`input[data-z="${a.dataset.z}"]`, box); const all = cbs.every(c => c.checked); cbs.forEach(c => c.checked = !all); return; }
  if (act === "save-ward") { const id = a.dataset.id; try { await api("/api/admin/wards/" + id, { method: "PATCH", json: { area: $(`[data-area="${id}"]`).value, zone_id: Number($(`[data-zone="${id}"]`).value) } }); S.zones = null; await loadZones(); toast(L("Ward saved.", "சேமிக்கப்பட்டது.")); } catch (x) { toast(x.message, true); } return; }
  if (act === "logout-all") { await api("/api/auth/logout-all", { method: "POST" }); S.user = null; location.hash = "#/login"; toast(L("Signed out on every device.", "எல்லாச் சாதனங்களிலிருந்தும் வெளியேறிவிட்டீர்கள்.")); return; }
  if (act === "help-open") { $("#helpPanel").hidden = false; $("#helpForm input").focus(); return; }
  if (act === "help-close") { $("#helpPanel").hidden = true; return; }
});
$("#helpFab").addEventListener("click", () => { const p = $("#helpPanel"); p.hidden = !p.hidden; if (!p.hidden) $("#helpForm input").focus(); });
$("#helpForm").addEventListener("submit", async e => {
  e.preventDefault(); const q = e.target.q.value.trim(); if (!q) return; e.target.q.value = "";
  const log = $("#helpLog"); log.insertAdjacentHTML("beforeend", `<p class="me">${esc(q)}</p>`);
  log.insertAdjacentHTML("beforeend", `<p class="bot typing" id="typing">…</p>`); log.scrollTop = log.scrollHeight;
  try { const r = await api("/api/help", { method: "POST", json: { q, lang: S.lang } }); $("#typing")?.remove();
    log.insertAdjacentHTML("beforeend", `<p class="bot">${esc(r.answer)}${r.sources?.length ? `<span class="src">${L("From", "ஆதாரம்")}: ${r.sources.map(x => esc(x.split(" — ")[0])).join(" · ")}</span>` : ""}</p>`); }
  catch (x) { $("#typing")?.remove(); log.insertAdjacentHTML("beforeend", `<p class="bot">${esc(x.message)}</p>`); }
  log.scrollTop = log.scrollHeight;
});
(() => { const fs = getCookie("kfs"); if (fs) document.documentElement.classList.add("fs-" + fs); if (getCookie("khc")) document.documentElement.classList.add("hc"); S.lang = getCookie("klang") === "ta" ? "ta" : "en"; document.documentElement.lang = S.lang; })();
route_();
})();
