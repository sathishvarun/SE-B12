/* Page behaviour: entrance, scroll moments, filters, the side Ask panel and the ATS resume. */
(() => {
  "use strict";
  const P = window.PROFILE, A = window.AGENTS;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const STATUS = { live: ["Live", "st-live"], built: ["Built", "st-built"], building: ["In progress", "st-building"] };
  document.documentElement.classList.add("js");

  /* ---------- hero entrance (once, on load) ---------- */
  requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add("loaded")));

  /* ---------- nav ---------- */
  const nav = $("#nav");
  const onScrollNav = () => nav.classList.toggle("scrolled", scrollY > 10);
  addEventListener("scroll", onScrollNav, { passive: true }); onScrollNav();

  /* ---------- scroll progress + active-section nav, so people don't have to scroll blind ---------- */
  const bar = $("#scrollbar");
  const onScrollBar = () => { const h = document.documentElement; const d = h.scrollHeight - h.clientHeight; bar.style.width = `${d > 0 ? (h.scrollTop / d) * 100 : 0}%`; };
  addEventListener("scroll", onScrollBar, { passive: true }); onScrollBar();

  /* collapse the floating Ask button to a dot while scrolling; pause off-screen animations */
  (() => {
    const fab = $(".ask-fab"); if (!fab) return;
    let t, last = 0;
    addEventListener("scroll", () => { const y = scrollY; if (Math.abs(y - last) > 8) fab.classList.add("mini"); last = y; clearTimeout(t); t = setTimeout(() => fab.classList.remove("mini"), 900); }, { passive: true });
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((es) => es.forEach((e) => e.target.classList.toggle("paused", !e.isIntersecting)), { rootMargin: "80px" });
      $$(".v-graph,.v-hub,.v-orbit,.v-fan,.v-radar,.v-term,.b-camp,.road,.pitch,.marquee").forEach((el) => io.observe(el));
    }
  })();

  const navLinks = $$("[data-sec]");
  const tracked = $$("main section[id]");
  if ("IntersectionObserver" in window && tracked.length) {
    const spy = new IntersectionObserver((entries) => {
      entries.forEach((en) => { if (en.isIntersecting) navLinks.forEach((l) => l.classList.toggle("active", l.dataset.sec === en.target.id)); });
    }, { rootMargin: "-40% 0px -55% 0px", threshold: 0 });
    tracked.forEach((s) => spy.observe(s));
  }
  const menu = $(".menu"), sheet = $("#sheet");
  const setMenu = (open) => { sheet.classList.toggle("open", open); menu.setAttribute("aria-expanded", String(open)); menu.setAttribute("aria-label", open ? "Close menu" : "Open menu"); };
  menu.addEventListener("click", () => setMenu(!sheet.classList.contains("open")));
  sheet.addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });

  /* ---------- campaign canvas: steps run one by one, the log types along ---------- */
  const steps = $$(".cn"), runLog = $("#run-line"), count = $("#run-count");
  const LOG = ["segment: recruiters, MarOps · 1 audience", "crm: Eloqua + SFDC · 12 yrs loaded", "rag: retrieve → answer with sources", "agents: router → 4 agents → human ok",
    "ui: Streamlit + FastAPI · ready", "deploy: docker compose up · https ok", "automate: n8n + Power Automate · on", "goal: conversation · waiting for you"];
  let k = 0, timer = null;
  function tick() {
    steps.forEach((s2, i) => { s2.classList.toggle("on", i === k); s2.classList.toggle("done", i < k); });
    runLog.textContent = `› ${LOG[k]}`; runLog.classList.remove("flash"); void runLog.offsetWidth; runLog.classList.add("flash");
    count.textContent = `${k + 1} / 8`;
    k = (k + 1) % steps.length;
    if (k === 0) { clearInterval(timer); setTimeout(() => { timer = setInterval(tick, 1300); }, 3000); }
  }
  if (reduced) { steps.forEach((s2) => s2.classList.add("done")); runLog.textContent = "› 8 steps, all ok"; count.textContent = "8 / 8"; }
  else { setTimeout(() => { tick(); timer = setInterval(tick, 1300); }, 900); }
  const TEASE = ["What is AllyHive?", "What did he automate at Visa?", "Which projects are live?", "How strong is he on Eloqua?", "Where has he used RAG?"];
  let tq = 0; if (!reduced) setInterval(() => { tq = (tq + 1) % TEASE.length; const t = $("#ask-teaser"); t.style.opacity = 0; setTimeout(() => { t.textContent = TEASE[tq]; t.style.opacity = 1; }, 250); }, 3200);
  $(".b-ask").addEventListener("click", () => { setTimeout(() => { $("#ask-in").value = $("#ask-teaser").textContent; }, 50); });
  $("#campaign").addEventListener("click", (e) => {
    const a = e.target.closest("a[data-concept]"); if (!a) return;
    const chip = $(`#chips .chip[data-c="${a.dataset.concept}"]`); if (chip) chip.click();
  });

  /* ---------- experience: one role at a time, each drawn as an AI idea ---------- */
  const xtabs = $$(".xtabs button");
  function showRole(btn) {
    xtabs.forEach((t) => t.setAttribute("aria-selected", String(t === btn)));
    $$(".xp").forEach((p) => { const on = p.id === btn.getAttribute("aria-controls"); p.hidden = !on; if (on) { p.style.animation = "none"; void p.offsetWidth; p.style.animation = ""; $$("[style*='--i']", p).forEach((el) => { el.style.animation = "none"; void el.offsetWidth; el.style.animation = ""; }); } });
  }
  xtabs.forEach((t, i) => {
    t.addEventListener("click", () => showRole(t));
    t.addEventListener("keydown", (e) => {
      if (!["ArrowRight", "ArrowLeft"].includes(e.key)) return;
      const n = xtabs[(i + (e.key === "ArrowRight" ? 1 : -1) + xtabs.length) % xtabs.length]; n.focus(); showRole(n);
    });
  });

  /* ---------- AI work: pick an idea, see where it's used ---------- */
  function conceptPane(cid) {
    const c = P.concepts.find((x) => x.id === cid), ps = P.projects.filter((p) => p.concepts.includes(cid));
    return `<p class="cp-def"><b>${esc(c.name)}.</b> ${esc(c.plain)}</p><ul class="cp-list">${ps.map((p) => { const u = p.code || p.live; return `<li><a class="ul" href="${esc(u || "#ai")}"${u ? ' target="_blank" rel="noopener"' : ""}>${esc(p.name.split(": ")[0])}</a><span class="st ${STATUS[p.status][1]}">${STATUS[p.status][0]}</span></li>`; }).join("")}</ul>`;
  }
  $("#chips").addEventListener("click", (e) => {
    const b = e.target.closest(".chip"); if (!b) return;
    $$("#chips .chip").forEach((x) => x.classList.toggle("on", x === b));
    $("#cpane").innerHTML = conceptPane(b.dataset.c);
  });

  /* ---------- beyond work: bike rides and cricket ---------- */
  const HOBBY = {
    ride: "I've toured across India on my motorbike, and while I lived in the UAE I rode through several GCC countries. Long rides teach what good operations need too: plan the route, check the machine, adapt to the road.",
    cricket: "Weekend cricket is where I switch off. Reading the game, playing my role and backing the team: the same habits I bring to a campaign team on a launch day.",
  };
  $$(".hobby-tabs button").forEach((b) => b.addEventListener("click", () => {
    const k = b.id.replace("ht-", "");
    $$(".hobby-tabs button").forEach((x) => x.setAttribute("aria-selected", String(x === b)));
    $$(".hb").forEach((p2) => (p2.hidden = p2.id !== `hb-${k}`));
    const t = $("#hobby-text"); t.classList.remove("swap"); void t.offsetWidth; t.classList.add("swap"); t.textContent = HOBBY[k];
  }));
  $$(".stop").forEach((b) => b.addEventListener("click", () => {
    $$(".stop").forEach((x) => x.classList.toggle("on", x === b));
    const n = $("#ride-note"); n.classList.remove("swap"); void n.offsetWidth; n.classList.add("swap"); n.textContent = b.dataset.note;
  }));
  const SHOTS = [6, 4, 1, 6, 2, 4], runs = $("#runs");
  let over = 0, ball = 0;
  function bowl() {
    const r = SHOTS[ball % SHOTS.length]; ball++; over += r;
    if (ball % 6 === 1) over = r;
    let v = +runs.textContent || 0; if (ball % 6 === 1) v = 0;
    const end = over, step = () => { v = Math.min(end, v + 1); runs.textContent = v; if (v < end) setTimeout(step, 60); };
    setTimeout(step, 900);
    $(".pitch").classList.remove("hit"); void $(".pitch").offsetWidth; $(".pitch").classList.add("hit");
    const m = $("#ballmove"); if (m && m.beginElement) m.beginElement();
  }
  $("#bowl").addEventListener("click", bowl);
  $(".pitch svg").addEventListener("click", bowl);

  /* ---------- side panel: Ask + Role fit ---------- */
  const panel = $("#panel"), scrim = $("#scrim");
  let lastFocus = null;
  function openPanel(tab = "ask") {
    lastFocus = document.activeElement;
    panel.classList.add("open"); scrim.classList.add("open");
    selectTab(tab);
    setTimeout(() => (tab === "ask" ? $("#ask-in") : $("#fit-jd")).focus(), 350);
  }
  function closePanel() { panel.classList.remove("open"); scrim.classList.remove("open"); if (lastFocus) lastFocus.focus(); }
  $$("[data-open-ask]").forEach((b) => b.addEventListener("click", () => openPanel("ask")));
  $("#panel-x").addEventListener("click", closePanel);
  scrim.addEventListener("click", closePanel);
  document.addEventListener("keydown", (e) => {
    if (!panel.classList.contains("open")) return;
    if (e.key === "Escape") closePanel();
    if (e.key === "Tab") { // keep focus inside the panel
      const f = $$("button, input, textarea, a[href], summary", panel).filter((x) => x.offsetParent !== null);
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });
  function selectTab(t) {
    $("#tab-ask").setAttribute("aria-selected", String(t === "ask")); $("#tab-fit").setAttribute("aria-selected", String(t === "fit"));
    $("#pane-ask").hidden = t !== "ask"; $("#pane-fit").hidden = t !== "fit";
  }
  $("#tab-ask").addEventListener("click", () => selectTab("ask"));
  $("#tab-fit").addEventListener("click", () => selectTab("fit"));

  const log = $("#log");
  const bubble = (cls, h) => { const d = document.createElement("div"); d.className = `msg ${cls}`; d.innerHTML = h; log.append(d); log.scrollTop = log.scrollHeight; return d; };
  const traceHtml = (steps, ms) => `<details class="trace"><summary>how this was answered · ${steps.length} steps · ${ms} ms</summary><ol>${steps.map((s) => `<li><b>${esc(s.agent)}</b><span>${esc(s.action)}${s.detail ? `<small>${esc(s.detail)}</small>` : ""}</span></li>`).join("")}</ol></details>`;
  /* ----- language, read-aloud and voice input ----- */
  const TAMIL = /[஀-௿]/;
  const CHIPS = {
    en: ["What did he automate at Visa?", "Which projects are live?", "Where does he work now?", "How do I contact him?"],
    ta: ["விசாவில் என்ன ஆட்டோமேட் செய்தார்?", "எந்த ப்ராஜெக்ட்கள் லைவ்?", "இப்போது எங்கே வேலை செய்கிறார்?", "எப்படி தொடர்பு கொள்வது?"]
  };
  const PLACEHOLDER = { en: "Type or speak a question", ta: "தட்டச்சு செய்யவும் அல்லது பேசவும்" };
  const VOICE = { en: "en-IN", ta: "ta-IN" };
  let lang = "en";
  function setLang(l) {
    lang = l;
    $$(".lg").forEach((b) => { const on = b.dataset.lang === l; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); });
    $("#suggest").innerHTML = CHIPS[l].map((t) => `<button class="chip" type="button">${esc(t)}</button>`).join("");
    $("#ask-in").placeholder = PLACEHOLDER[l];
    if (synth) synth.cancel();
    if (typeof renderTeam === "function" && teamEl) renderTeam();
  }
  $$(".lg").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.lang)));

  const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
  /* prefer voices that run on the device: online voices stutter and stop after ~15 seconds */
  const pickVoice = (code) => {
    const vs = synth.getVoices(), c = code.toLowerCase();
    const exact = vs.filter((v) => v.lang.toLowerCase().replace("_", "-") === c), same = vs.filter((v) => v.lang.toLowerCase().startsWith(c.slice(0, 2)));
    const pool = exact.length ? exact : same;
    return pool.find((v) => v.localService) || pool[0];
  };
  const clearPlaying = () => { $$(".listen.on").forEach((b) => b.classList.remove("on")); clearInterval(keep); };
  let keep = 0, token = 0;

  /* English: make names, numbers and symbols easy for an English voice */
  const EN_SAY = [[/sathishsakthivel/gi, "sathish sakthivel"], [/\bEloqua\b/gi, "Eloquah"], [/\bON24\b/g, "O N twenty four"], [/\bn8n\b/gi, "n eight n"], [/\bB2B\b/g, "B to B"], [/\bB2C\b/g, "B to C"],
    [/\bAI\b/g, "A I"], [/\bKPIs?\b/g, "K P I"], [/\bCRM\b/g, "C R M"], [/\bVPS\b/g, "V P S"], [/\bETL\b/g, "E T L"], [/\bSFDC\b/g, "S F D C"], [/\bJ2EE\b/g, "J two E E"],
    [/\bCvent\b/g, "See vent"], [/\bMarOps\b/g, "Mar Ops"], [/\.NET\b/g, "dot net"], [/\bFY(\d\d)\b/g, "fiscal year $1"], [/\bQ([1-4])\b/g, "quarter $1"]];
  function speechEn(text) {
    let t = String(text);
    t = t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, (m) => m.replace(/@/g, " at ").replace(/\./g, " dot "));
    t = t.replace(/\b(?:https?:\/\/)?((?:[\w-]+\.)+(?:tech|com|in|org|net))(\/[\w\-./]*)?/gi, (_, h) => h.replace(/\./g, " dot "));
    t = t.replace(/\+\s?(\d{2})\s?(\d{5})\s?(\d{5})/g, (_, a, b2, c) => `plus ${a.split("").join(" ")}, ${b2.split("").join(" ")}, ${c.split("").join(" ")}`);
    EN_SAY.forEach(([re, to]) => { t = t.replace(re, to); });
    t = t.replace(/(\d+)\s*%/g, "$1 percent").replace(/(\d+)\+/g, "$1 plus").replace(/(\d+)\s*[–-]\s*(\d+)/g, "$1 to $2").replace(/→/g, " to ").replace(/[·•]/g, ", ").replace(/&/g, " and ").replace(/[()"“”]/g, ", ").replace(/\s*\/\s*/g, " or ");
    return t.replace(/\s*,(\s*,)+/g, ",").replace(/,\s*([.;])/g, "$1").replace(/\s{2,}/g, " ").trim();
  }
  /* split into short, natural chunks; in Tamil, English leftovers get an English voice instead of being mangled */
  function chunksFor(text, tamil) {
    const sents = text.split(/(?<=[.!?।;])\s+|\n+/).map((x) => x.trim()).filter(Boolean), out = [];
    let cur = "";
    for (const st of sents) { if ((cur + " " + st).length > 170 && cur) { out.push(cur); cur = st; } else cur = (cur ? cur + " " : "") + st; }
    if (cur) out.push(cur);
    if (!tamil) return out.map((x) => ({ lang: "en", text: x }));
    const segs = [];
    out.forEach((c) => c.split(/([A-Za-z][A-Za-z0-9'.\-]*(?:\s+[A-Za-z][A-Za-z0-9'.\-]*)*)/).forEach((p2) => { const q = p2.trim(); if (/[A-Za-z]/.test(q)) segs.push({ lang: "en", text: q }); else if (/[஀-௿0-9]/.test(q)) segs.push({ lang: "ta", text: q }); }));
    return segs;
  }
  function speak(btn) {
    if (!synth) return;
    const was = btn.classList.contains("on");
    token++; synth.cancel(); clearPlaying();
    if (was) return;
    const tamil = btn.dataset.lang === "ta", me = token;
    const bubbleEl = btn.closest(".msg");
    const go = () => {
      if (me !== token) return;
      $$(".note.voice", bubbleEl).forEach((n) => n.remove());
      const vTa = tamil ? pickVoice("ta-IN") : null, vEn = pickVoice("en-IN");
      if (tamil && !vTa) {
        const n = document.createElement("p"); n.className = "note voice";
        n.textContent = "This device has no Tamil voice installed. Android: Settings > Text-to-speech > install Tamil. iPhone: Settings > Accessibility > Spoken Content > Voices > Tamil. Windows and Mac: add a Tamil voice in system speech settings.";
        bubbleEl.append(n); return;
      }
      const raw = btn.dataset.say || "";
      const segs = tamil ? chunksFor(A.speakTa(btn.dataset.tid, raw), true) : chunksFor(speechEn(raw), false);
      segs.forEach((sg, i) => {
        const v = sg.lang === "ta" ? vTa : vEn;
        const u = new SpeechSynthesisUtterance(sg.text); u.lang = v ? v.lang : sg.lang === "ta" ? "ta-IN" : "en-IN"; if (v) u.voice = v; u.rate = sg.lang === "ta" ? 0.92 : 0.97;
        if (i === segs.length - 1) u.onend = u.onerror = clearPlaying;
        synth.speak(u);
      });
      btn.classList.add("on");
      const online = [vTa, vEn].some((v) => v && !v.localService);
      if (online) keep = setInterval(() => { if (synth.speaking) { synth.pause(); synth.resume(); } }, 10000);
    };
    setTimeout(() => { if (synth.getVoices().length) go(); else setTimeout(go, 350); }, 80);
  };
  const speaker = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M4 9v6h4l5 4V5L8 9H4Zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4ZM14 3.2v2.1a7 7 0 0 1 0 13.4v2.1a9 9 0 0 0 0-17.6Z"/></svg>';

  /* ----- the agent team strip: one main agent, six specialists ----- */
  const TEAM_TA = { experience: "அனுபவம்", skills: "திறன்கள்", projects: "திட்டங்கள்", credentials: "சான்றுகள்", personal: "தனிப்பட்டவை", writing: "எழுத்து" };
  const teamEl = $("#team");
  const renderTeam = () => {
    teamEl.innerHTML = `<span class="tm main" id="tm-main"><i aria-hidden="true"></i>${lang === "ta" ? "முதன்மை ஏஜென்ட்" : "Main agent"}</span><span class="tm-arrow" aria-hidden="true">→</span>` +
      A.team.map((t) => `<span class="tm" data-agent="${t.id}">${esc(lang === "ta" ? TEAM_TA[t.id] : t.name.replace(" Agent", ""))}</span>`).join("");
  };
  renderTeam();
  const lightTeam = (lead, helper) => {
    $$(".tm", teamEl).forEach((x) => x.classList.remove("on", "help"));
    const m = $("#tm-main"); m.classList.add("on");
    const l = $(`[data-agent="${lead}"]`, teamEl); if (l) l.classList.add("on");
    const h2 = helper && $(`[data-agent="${helper}"]`, teamEl); if (h2) h2.classList.add("help");
  };

  function ask(q, spoken = false) {
    q = q.trim(); if (!q) return;
    if (TAMIL.test(q) && lang !== "ta") setLang("ta");
    bubble("me", esc(q));
    const w = bubble("bot", '<span class="dotty" aria-label="Thinking"><i></i><i></i><i></i></span>');
    setTimeout(() => {
      const r = A.askLang(q, lang);
      const plain = r.answer.replace(/\s*\[\d+\]/g, "");
      const parts = (r.lang === "ta" ? plain.split(/(?<=\.)\s+/) : plain.split(/(?<=\.)\s+(?=[A-Z0-9+])/)).map((x) => x.trim()).filter(Boolean);
      const text = parts.length > 1 ? `<ul class="ans">${parts.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : `<p>${esc(parts[0] || plain)}</p>`;
      const srcs = r.sources.length ? `<div class="srcs"><span>${r.lang === "ta" ? "மூலம்:" : "From:"}</span>${r.sources.map((s2) => `<a href="#${esc(s2.anchor)}" data-close>${esc(s2.title.replace(/^(Article|Skills|Then vs now): /, ""))}</a>`).join("")}</div>` : "";
      const listen = synth ? `<button class="listen" type="button">${speaker}<span>${r.lang === "ta" ? "கேளுங்கள்" : "Listen"}</span></button>` : "";
      const by = r.agent ? `<div class="by"><b>${esc(r.lang === "ta" ? TEAM_TA[r.agent] : r.agentName)}</b>${r.helper ? ` + ${esc(r.lang === "ta" ? TEAM_TA[r.helper] : A.team.find((t) => t.id === r.helper).name)}` : ""} <span>${r.lang === "ta" ? "ஏஜென்ட் பதிலளித்தது" : "answered"}</span></div>` : "";
      if (r.agent) lightTeam(r.agent, r.helper);
      w.innerHTML = `${by}${text}${r.note ? `<p class="note">${esc(r.note)}</p>` : ""}${listen}${srcs}${traceHtml(r.trace, r.ms)}`;
      const lb = $(".listen", w);
      if (lb) { lb.dataset.say = plain; lb.dataset.lang = r.lang; lb.dataset.tid = r.tid || ""; if (spoken) speak(lb); }
      log.scrollTop = log.scrollHeight;
    }, reduced ? 0 : 420);
  }
  log.addEventListener("click", (e) => { const b = e.target.closest(".listen"); if (b) speak(b); });

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    const mic = $("#mic"); mic.hidden = false; $("#vnote").hidden = false;
    let rec = null;
    mic.addEventListener("click", () => {
      if (rec) { rec.stop(); return; }
      if (synth) { synth.cancel(); clearPlaying(); }
      rec = new SR(); rec.lang = VOICE[lang]; rec.interimResults = false; rec.maxAlternatives = 1;
      rec.onresult = (e) => { const t = e.results[0][0].transcript; if (t) { $("#ask-in").value = ""; ask(t, true); } };
      rec.onerror = (e) => { if (e.error === "not-allowed" || e.error === "service-not-allowed") bubble("bot", "<p>The microphone is blocked. Allow it for this site in your browser settings, or type your question instead.</p>"); else if (e.error === "language-not-supported") bubble("bot", "<p>This browser can't recognise that language by voice. Please type your question.</p>"); };
      rec.onend = () => { rec = null; mic.classList.remove("rec"); mic.setAttribute("aria-label", "Speak your question"); };
      mic.classList.add("rec"); mic.setAttribute("aria-label", "Stop listening");
      try { rec.start(); } catch { rec = null; mic.classList.remove("rec"); }
    });
  }
  log.addEventListener("click", (e) => { if (e.target.closest("[data-close]") && !matchMedia("(min-width: 900px)").matches) closePanel(); });
  $("#ask-form").addEventListener("submit", (e) => { e.preventDefault(); const i = $("#ask-in"); ask(i.value); i.value = ""; });
  $("#suggest").addEventListener("click", (e) => { const b = e.target.closest(".chip"); if (b) ask(b.textContent); });

  const SAMPLE = `Senior Marketing Automation Manager (EMEA)
8+ years in marketing operations with hands-on Oracle Eloqua or Marketo.
- Own lead scoring, nurture programs and lifecycle campaigns
- Manage the Salesforce integration and data quality
- Run webinar programs on ON24 and events on Cvent
- Build reporting dashboards in Power BI
- Work with regional stakeholders across EMEA
- 6sense or another ABM platform is a plus
- Interest in generative AI and workflow automation`;
  $("#fit-sample").addEventListener("click", () => { $("#fit-jd").value = SAMPLE; $("#fit-jd").focus(); });
  $("#fit-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const out = $("#fit-out");
    out.innerHTML = '<p class="hint"><span class="dotty"><i></i><i></i><i></i></span> Reading the requirements…</p>';
    setTimeout(() => {
      const r = A.fit($("#fit-jd").value);
      const verdict = r.score >= 75 ? "Strong fit" : r.score >= 50 ? "Good partial fit" : r.items.length ? "Partial fit" : "";
      out.innerHTML = `${r.items.length ? `<div class="score"><div class="ring-s"><span>${r.score}%</span></div><div><b>${verdict}</b><p class="hint">${esc(r.summary)}</p></div></div>` : `<p class="hint">${esc(r.summary)}</p>`}
        <ul class="reqs">${r.items.map((i, n) => `<li style="--i:${n}"><span class="v v-${i.verdict}">${i.verdict}</span><span class="r">${esc(i.requirement)}</span><span class="e">${esc(i.evidence)}</span></li>`).join("")}</ul>
        ${r.items.length ? `${traceHtml(r.trace, r.trace.reduce((a, s) => a + s.ms, 0).toFixed(1))}<p style="margin-top:12px"><a class="btn btn-sm" href="mailto:${esc(P.person.email)}?subject=${encodeURIComponent(`A role that fits (${r.score}% match)`)}">Email Sathish about this role <span class="arr">→</span></a></p>` : ""}`;
      const ring = $(".ring-s", out);
      if (ring) { if (reduced) ring.style.setProperty("--p", r.score); else { let p = 0; const s = () => { p = Math.min(r.score, p + 2); ring.style.setProperty("--p", p); if (p < r.score) requestAnimationFrame(s); }; requestAnimationFrame(s); } }
    }, reduced ? 0 : 650);
  });

  /* ---------- ATS resume: plain text download and a print view ---------- */
  function resumeText() {
    const p = P.person, L = [];
    L.push(p.name.toUpperCase(), p.headline, `${p.location} | ${p.phone} | ${p.email} | ${p.linkedin} | ${p.github}`, "");
    L.push("SUMMARY", `Marketing automation lead with 12 years in Oracle Eloqua, Marketo, Salesforce, Microsoft Dynamics 365, ON24 and Cvent, most recently running global programs for Visa. Runs 50-70 campaigns a month, built automation that cut campaign cycle time by 50% and manual effort by 85%, and now builds AI agents, RAG assistants and n8n automations for marketing operations.`, "");
    L.push("EXPERIENCE");
    [...P.timeline].reverse().filter((t) => t.id !== "ai").forEach((t) => { L.push(`${t.role} | ${t.company} | ${t.place} | ${t.years}`); t.impact.forEach((x) => L.push(`- ${x}`)); L.push(""); });
    L.push("AI AND AUTOMATION PROJECTS");
    P.projects.filter((x) => x.status === "live" || x.featured).forEach((x) => L.push(`- ${x.name}: ${x.summary}${x.live ? ` (${x.live})` : ""}`));
    L.push("", "SKILLS");
    Object.entries(P.skills).forEach(([g, xs]) => L.push(`${g}: ${xs.join(", ")}`));
    L.push("", "CERTIFICATIONS"); P.credentials.certifications.forEach((x) => L.push(`- ${x}`));
    L.push("", "EDUCATION"); P.credentials.education.forEach((x) => L.push(`- ${x}`));
    L.push("", "AWARDS"); P.credentials.awards.forEach((x) => L.push(`- ${x}`));
    return L.join("\n");
  }
  $("#dl-resume").addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([resumeText()], { type: "text/plain;charset=utf-8" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "Sathish_Sakthivel_Resume.txt" });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  function fillPrint() {
    const blocks = resumeText().split("\n"), heads = new Set(["SUMMARY", "EXPERIENCE", "AI AND AUTOMATION PROJECTS", "SKILLS", "CERTIFICATIONS", "EDUCATION", "AWARDS"]);
    let h = `<h1>${esc(blocks[0])}</h1><p>${esc(blocks[1])}</p><p>${esc(blocks[2])}</p>`, inList = false;
    blocks.slice(4).forEach((l) => {
      if (l.startsWith("- ")) { if (!inList) { h += "<ul>"; inList = true; } h += `<li>${esc(l.slice(2))}</li>`; return; }
      if (inList) { h += "</ul>"; inList = false; }
      if (!l) return;
      if (heads.has(l)) h += `<h2>${esc(l)}</h2>`; else if (l.includes(" | ")) h += `<h3>${esc(l)}</h3>`; else h += `<p>${esc(l)}</p>`;
    });
    $("#print-resume").innerHTML = h + (inList ? "</ul>" : "");
  }
  addEventListener("beforeprint", fillPrint);
  addEventListener("afterprint", () => ($("#print-resume").innerHTML = ""));
  $("#print-resume-btn").addEventListener("click", () => { fillPrint(); print(); });
})();
