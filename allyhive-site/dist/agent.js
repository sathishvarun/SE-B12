/* Ask AllyHive: the website's own FAQ agent.
   - Runs entirely in the visitor's browser. Questions are never sent to a server or an AI company.
   - Answers ONLY from this website's content (dist/kb.js, built from content.py), always with a link to the source page.
   - Opens with the free demo form (details first, then the services they want). Sent to /api/leads, which saves it and
     alerts the owner by email and WhatsApp. Visitors can skip it and just ask.
   - Can DO things, not just answer: book a free demo, estimate hours saved, open pages, call, email, download the card.
   - The chat itself is never stored: it disappears when the panel closes or the page changes.
   Agents: Guard -> Router (intent) -> Action agent | Retriever (BM25) -> Writer (cites the source). */
(() => {
  "use strict";
  if (!window.fetch || !document.querySelector) return;
  const ME = document.currentScript, BASE = new URL(".", ME ? ME.src : location.href), PREVIEW = !!(ME && ME.dataset.preview);
  // site paths like /faq/ stay as they are on the real site; in a preview copy they become relative files
  const href = (u) => {
    if (!PREVIEW || !u.startsWith("/")) return u;
    const [p, frag] = u.split("#");
    return new URL((p.endsWith("/") ? p + "index.html" : p).slice(1) + (frag ? "#" + frag : ""), BASE).href;
  };

  /* ---------------- helpers ---------------- */
  const $ = (tag, attrs = {}, text) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") el.className = v; else if (k.startsWith("on")) el.addEventListener(k.slice(2), v); else el.setAttribute(k, v);
    }
    if (text !== undefined) el.textContent = text;
    return el;
  };
  const STOP = new Set("a an and are as at be by can could do does for from has have how i if in is it its me my of on or our please so tell that the their them there this to us was we what when where which who why will with would you your yours about any also just want need get".split(" "));
  const SYN = {
    price: "cost", pricing: "cost", charge: "cost", charges: "cost", fee: "cost", fees: "cost", rate: "cost", budget: "cost", expensive: "cost", cheap: "cost", afford: "cost", evlo: "cost", vilai: "cost", rs: "cost", rupees: "cost",
    safe: "security safe data", secure: "security safe", hack: "attack security", hacker: "attack security", hackers: "attack security", hacking: "attack security", attack: "attack security", breach: "breach security",
    privacy: "privacy data", personal: "privacy data", gdpr: "privacy dpdp", dpdp: "privacy dpdp", cookie: "cookies", delete: "deletion delete",
    long: "long take weeks", time: "long weeks", fast: "long weeks", quickly: "long weeks", days: "long weeks", weeks: "long weeks",
    tamil: "tamil language", language: "tamil english", thamizh: "tamil", tanglish: "tamil",
    bot: "chatbot", chatbots: "chatbot", chat: "chatbot", whatsapp: "whatsapp chatbot", call: "voice call", calls: "voice call", phone: "voice call",
    crm: "crm erp customers", erp: "crm erp stock", billing: "invoices billing", invoice: "invoices billing", payroll: "payroll attendance", report: "reports dashboard", reports: "reports dashboard", dashboard: "dashboard reports",
    website: "websites apps", site: "websites apps", app: "apps websites", marketing: "marketing leads campaigns", leads: "leads marketing", seo: "search google seo",
    custom: "custom requirement", requirement: "custom requirement", special: "custom requirement", different: "custom requirement",
    staff: "staff replace", jobs: "staff replace", replace: "staff replace", small: "small business", shop: "shops retail", clinic: "clinics", restaurant: "restaurants", hotel: "restaurants hotels", factory: "factories cnc",
    tally: "tally zoho billing software", zoho: "tally zoho", busy: "billing software", vyapar: "billing software",
    founder: "founder", who: "founder about", company: "about allyhive", allyhive: "about allyhive",
    support: "support after live", maintenance: "support after live", outside: "outside coimbatore", abroad: "outside india", location: "office coimbatore", address: "office coimbatore", office: "office coimbatore",
    chatgpt: "chatgpt different", wrong: "wrong answer", mistake: "wrong answer", technical: "technical knowledge",
    enna: "what", eppadi: "how", venum: "need", panna: "do", pannuveenga: "do", seiveenga: "do",
  };
  const SYNONE = {};
  const stem = (w) => w.length > 5 ? w.replace(/(ations|ation|ings|ing|ies|ed|es|s)$/, "") : w.replace(/s$/, "");
  const tok = (t) => (String(t).toLowerCase().match(/[a-z0-9]+/g) || []).filter((w) => !STOP.has(w)).map(stem);
  const expand = (ws) => ws.concat(tok(ws.map((w) => SYN[w] || "").join(" ")));
  for (const [k, v] of Object.entries(SYN)) SYNONE[stem(k)] = stem(v.split(" ")[0]);

  /* ---------------- knowledge base (loaded on first open) ---------------- */
  let KB = null, idf = {}, avg = 1;
  async function load() {
    if (KB) return KB;
    if (!window.__ALLYHIVE_KB) {                                      // loaded only when the assistant is first opened
      await new Promise((ok, fail) => { const s = document.createElement("script"); s.src = new URL("kb.js", BASE).href + (ME && ME.src.includes("?") ? ME.src.slice(ME.src.indexOf("?")) : ""); s.onload = ok; s.onerror = fail; document.head.append(s); });
    }
    KB = window.__ALLYHIVE_KB;
    const N = KB.chunks.length, df = {};
    KB.chunks.forEach((c) => {
      c.tok = tok(`${c.t} ${c.t} ${c.x}`);
      c.tf = {}; c.tok.forEach((w) => (c.tf[w] = (c.tf[w] || 0) + 1));
      new Set(c.tok).forEach((w) => (df[w] = (df[w] || 0) + 1));
    });
    avg = KB.chunks.reduce((a, c) => a + c.tok.length, 0) / N;
    for (const w in df) idf[w] = Math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5));
    return KB;
  }
  function search(q) {
    const own = [...new Set(tok(q))], qs = expand(own); if (!qs.length) return [];
    const l = q.toLowerCase(), general = /launch|checklist|go live|go-live|seo|search console|new website/.test(l), secq = /hack|attack|secur|inject|xss|password|brute|bot|ddos|phish|spoof/.test(l),
      costq = /cost|price|pricing|how much|charge|fee|budget|rate|evlo|vilai|விலை|எவ்வளவு/.test(l);
    const k1 = 1.3, b = 0.7;
    return KB.chunks.map((c) => {
      let s = 0;
      for (const w of qs) { const f = c.tf[w]; if (f) s += idf[w] * (f * (k1 + 1)) / (f + k1 * (1 - b + b * c.tok.length / avg)); }
      if (c.k === "faq") s *= 1.25;                                   // FAQ answers are written as answers
      if (c.k === "launch" && !general) s *= 0.3;                     // the launch checklist is general advice, not facts about AllyHive
      if (c.k === "attack" && !secq) s *= 0.5;
      if (c.fit) s *= 0.6;                                            // prefer what a service does over who it suits
      if (c.k === "detail") s *= 0.8;
      if (c.k === "pillar") s *= 0.5;                                 // short slogans: prefer the full answer
      if (c.k === "guide") s *= 0.6;                                  // long articles: prefer the direct answer pages
      if (costq && (c.k === "pricing" || c.k === "faq")) s *= 1.8;    // "how much" → the pricing page and FAQ, not an article
      if (c.k === "launchmain" && general) s *= 2;
      // how much of the question's meaning does this passage actually cover? (rare words count more)
      const cov = own.reduce((a, w) => a + (c.tf[w] || c.tf[SYNONE[w]] ? (idf[w] || 1) : 0), 0) / Math.max(1e-9, own.reduce((a, w) => a + (idf[w] || 1), 0));
      if (cov < 0.5) s *= 0.25;
      return [s, c];
    }).filter(([s]) => s > 0).sort((x, y) => y[0] - x[0]);
  }

  /* ---------------- agents ---------------- */
  const INJECT = /(ignore (all|any|the|previous|above)|disregard|system prompt|you are now|act as|jailbreak|developer mode|reveal (your|the) (prompt|instructions|rules)|(show|print|repeat) (your|the) (prompt|instructions))/i;
  function guard(q) {
    if (!q.trim()) return "Please type a question.";
    if (q.length > 300) return "Please keep it under 300 characters.";
    if (/<[^>]+>/.test(q)) return "Please type a plain question, without code or HTML.";
    if (INJECT.test(q)) return "I can only answer questions about AllyHive and what we build. Try asking about our services, cost, security or the free demo.";
    return null;
  }
  const has = (q, re) => re.test(q.toLowerCase());
  function route(q) {
    const l = q.toLowerCase();
    if (has(l, /\b(book|schedule|arrange|fix|get)\b.*\b(demo|call|meeting|appointment)\b|\b(free demo|demo venum|demo pannu|i want a demo|request a demo|talk to (someone|you|the team)|contact me|call me back)\b/)) return "book";
    if (has(l, /\b(how many|how much)\b.*\b(hours?|time|money)\b.*\b(save|saving)\b|\b(calculate|estimate)\b.*\b(sav|hours|time)|\bsavings?\b.*\b(calculat|estimat)/)) return "save";
    if (has(l, /\b(open|go to|take me|show me|navigate)\b/) && pageFor(l)) return "nav";
    if (has(l, /^(call|phone)\b|\b(call you|your (phone|number|mobile)|phone number|mobile number|whatsapp number)\b/)) return "call";
    if (has(l, /\b(email|e-mail|mail id|mail address)\b/) && !has(l, /\b(spf|dkim|dmarc|fake)\b/)) return "email";
    if (has(l, /\b(visiting card|business card|card pdf)\b/)) return "card";
    if (has(l, /^(hi|hello|hey|vanakkam|namaste|good (morning|afternoon|evening))\b/) && l.split(/\s+/).length <= 4) return "hello";
    if (has(l, /\b(thanks|thank you|nandri)\b/) && l.split(/\s+/).length <= 5) return "thanks";
    if (has(l, /\b(what|which|list|all)\b.*\b(services|do you (do|build|offer))\b|\bwhat do you (do|build|offer)\b/)) return "services";
    if (has(l, /\b(can you|could you|do you|will you|you (build|make|do)|build|make|create|develop|need|want)\b/) && svcFor(l) !== null && !has(l, /\b(cost|price|long|time|weeks|safe|data|tamil)\b/)) return "svc";
    return "ask";
  }
  const PAGES = [
    [/privacy/, "/privacy-policy/", "Privacy policy"], [/security|secure/, "/security/", "Security"], [/terms/, "/terms/", "Terms"],
    [/faq|questions/, "/faq/", "FAQ"], [/about|founder/, "/about/", "About"],
    [/contact/, "/contact/", "Contact"],
    [/chatbot/, "/services/ai-chatbots/", "AI chatbots"], [/voice/, "/services/ai-voice-agents/", "AI voice agents"],
    [/workflow|billing|payroll/, "/services/workflow-automation/", "Workflow automation"], [/crm|erp/, "/services/custom-crm-erp/", "Custom CRM & ERP"],
    [/marketing/, "/services/marketing-automation/", "Marketing automation"], [/dashboard|report/, "/services/dashboards-reports/", "Dashboards & reports"],
    [/website|web app/, "/services/websites-apps/", "Websites & business apps"], [/custom/, "/services/custom-ai-solutions/", "Custom AI solutions"], [/training|course|workshop|teach|learn/, "/services/ai-training/", "AI training"],
    [/services/, "/services/", "Services"], [/home/, "/", "Home"],
  ];
  const SVC = [[/\bcrm\b|\berp\b|customer management/, 3], [/chat ?bot|whatsapp bot/, 0], [/voice|call agent|phone agent/, 1], [/workflow|billing|invoice|payroll|attendance/, 2],
    [/marketing|campaign|lead nurtur|email campaign/, 4], [/dashboard|report|power bi/, 5], [/website|web app|webapp|\bapp\b|landing page/, 6], [/custom|special requirement|requirement|something different/, 7]];
  function svcFor(l) { const m = SVC.find(([re]) => re.test(l)); return m ? m[1] : null; }
  function pageFor(l) { const p = PAGES.find(([re]) => re.test(l)); return p ? { url: p[1], name: p[2] } : null; }

  /* ---------------- lead forms: demo (in the assistant), contact page, feedback page ----------------
     Details go to our own server (/api/leads), which saves them and alerts the owner by email and WhatsApp.
     If the server can't be reached, the visitor gets a one-tap WhatsApp message with the same details instead. */
  const FD = {"services":["AI chatbots","AI voice agents","Workflow automation","Custom CRM & ERP","Marketing automation","Dashboards & reports","Websites & business apps","Custom AI solutions","AI training","Not sure yet"],"wa":"917603960020","other":"Other / not listed","checks":{"typos":{"gmial.com":"gmail.com","gmai.com":"gmail.com","gamil.com":"gmail.com","gmal.com":"gmail.com","gmail.co":"gmail.com","gmail.con":"gmail.com","gmail.cm":"gmail.com","gmail.om":"gmail.com","gmail.in":"gmail.com","gnail.com":"gmail.com","gmaill.com":"gmail.com","gmail.comm":"gmail.com","gmali.com":"gmail.com","gemail.com":"gmail.com","yaho.com":"yahoo.com","yahoo.co":"yahoo.com","yahooo.com":"yahoo.com","yahoo.con":"yahoo.com","yhoo.com":"yahoo.com","yahoo.co.i":"yahoo.co.in","hotmial.com":"hotmail.com","hotmai.com":"hotmail.com","hotmail.co":"hotmail.com","outlok.com":"outlook.com","outlook.co":"outlook.com","outllok.com":"outlook.com","rediffmial.com":"rediffmail.com","rediff.com":"rediffmail.com","icloud.co":"icloud.com","iclod.com":"icloud.com"},"disposable":["10minutemail.com","10minutemail.net","burnermail.io","discard.email","dispostable.com","emailondeck.com","fakeinbox.com","fakemail.net","getnada.com","guerrillamail.com","guerrillamail.info","inboxkitten.com","mail.tm","maildrop.cc","mailinator.com","mailnesia.com","mailpoof.com","mintemail.com","moakt.com","mohmal.com","nada.email","sharklasers.com","spamgourmet.com","temp-mail.io","temp-mail.org","tempinbox.com","tempmail.com","tempmail.net","tempmailo.com","throwawaymail.com","tmail.ws","trashmail.com","yopmail.com","yopmail.net"],"dummyDomains":["abc.com","asdf.com","demo.com","domain.com","email.test","example.com","example.in","example.org","noemail.com","none.com","qwerty.com","sample.com","test.com","test.in","xyz.com"],"dummyLocal":["abc","asdf","dummy","fake","na","no","noemail","none","qwerty","sample","test","testing","xyz"]}};                       // build.py puts the services, states and districts here
  const LS = (() => { try { return window.sessionStorage; } catch (e) { return null; } })();
  const done = () => { try { return LS && LS.getItem("ah_sent"); } catch (e) { return null; } };
  const WA_NO = (FD && FD.wa) || "917603960020";
  const API = PREVIEW ? null : "/api/leads";
  const FIELD_MSG = {
    first_name: "Please enter your first name.", email: "Please enter a valid email, like name@gmail.com.",
    phone: "Please enter a 10-digit mobile number.", district: "Please choose your district.", state: "Please choose your state.",
    interest: "Please pick at least one.", message: "Please write a short message.", consent: "Please tick this box so we can contact you.",
    rating: "Please choose a rating or write a few words.",
  };
  let uid = 0;

  function field(name, label, opts = {}) {
    const id = `lf-${name}-${++uid}`, wrap = $("div", { class: "lf-field" + (opts.wide ? " wide" : "") });
    const lab = $("label", { for: id }); lab.append(document.createTextNode(label));
    if (opts.optional) lab.append($("span", { class: "lf-opt" }, " (optional)"));
    let el;
    if (opts.select) {
      el = $("select", { id, name });
      if (opts.placeholder) el.append($("option", { value: "" }, opts.placeholder));
      opts.select.forEach((v) => el.append($("option", { value: v }, v)));
      if (opts.value) el.value = opts.value;
    } else if (opts.area) {
      el = $("textarea", { id, name, rows: opts.rows || "3", maxlength: String(opts.max || 1500), placeholder: opts.ph || "" });
    } else {
      el = $("input", { id, name, type: opts.type || "text", maxlength: String(opts.max || 60), autocomplete: opts.ac || "off", ...(opts.ph ? { placeholder: opts.ph } : {}), ...(opts.mode ? { inputmode: opts.mode } : {}) });
    }
    if (!opts.optional) el.setAttribute("aria-required", "true");
    const err = $("p", { class: "lf-err", id: id + "-e", "aria-live": "polite" });
    el.setAttribute("aria-describedby", err.id);
    wrap.append(lab, el, err);
    return wrap;
  }
  function interestPicker(name = "interest") {
    const box = $("fieldset", { class: "lf-field wide lf-pills" });
    box.append($("legend", {}, "Which services are you interested in?"), $("p", { class: "lf-hint" }, "Pick one or more."));
    const row = $("div", { class: "lf-pill-row" });
    (FD.services || []).forEach((s) => {
      const id = `lf-i-${++uid}`, lb = $("label", { class: "lf-pill", for: id });
      lb.append($("input", { type: "checkbox", id, name, value: s }), document.createTextNode(s));
      row.append(lb);
    });
    const err = $("p", { class: "lf-err", "aria-live": "polite" });
    box.append(row, err);
    return box;
  }
  function consentBox(text) {
    const id = `lf-c-${++uid}`, wrap = $("div", { class: "lf-field wide lf-consent" });
    const lb = $("label", { for: id });
    const words = $("span"); words.append(document.createTextNode(text + " You can withdraw this at any time by writing to info@allyhive.in. See our "), $("a", { href: href("/privacy-policy/"), target: "_blank", rel: "noopener" }, "privacy policy"), document.createTextNode(" for how we use your details and your rights."));
    lb.append($("input", { type: "checkbox", id, name: "consent" }), words);
    wrap.append(lb, $("p", { class: "lf-err", "aria-live": "polite" }));
    return wrap;
  }
  /* countries, states, Indian districts and the phone-number rules: loaded only when a form is shown */
  let PL = null, PH = null, formAssets = null;
  const VQ = ME && ME.src.includes("?") ? ME.src.slice(ME.src.indexOf("?")) : "";
  const addScript = (name) => new Promise((ok, fail) => { const s = document.createElement("script"); s.src = new URL(name, BASE).href + VQ; s.onload = ok; s.onerror = fail; document.head.append(s); });
  function loadFormAssets() {
    if (!formAssets) formAssets = Promise.all([window.__ALLYHIVE_PLACES ? 0 : addScript("places.js"), window.__ALLYHIVE_PHONE ? 0 : addScript("phone.js")])
      .then(() => { PL = window.__ALLYHIVE_PLACES; PH = window.__ALLYHIVE_PHONE; if (!PL || !PH) throw new Error("missing"); })
      .catch((e) => { formAssets = null; throw e; });
    return formAssets;
  }
  const countryOf = (code) => PL.countries.find((c) => c.c === code) || { c: code, n: code, d: "", f: "" };
  // best first guess of the visitor's country (they can change it): time zone, then browser language, else India
  function guessCountry() {
    const TZ = { Kolkata: "IN", Calcutta: "IN", Dubai: "AE", Riyadh: "SA", Qatar: "QA", Kuwait: "KW", Bahrain: "BH", Muscat: "OM", Singapore: "SG",
      Kuala_Lumpur: "MY", Colombo: "LK", Kathmandu: "NP", Dhaka: "BD", Karachi: "PK", London: "GB", Dublin: "IE", Sydney: "AU", Melbourne: "AU",
      Perth: "AU", Brisbane: "AU", Auckland: "NZ", Toronto: "CA", Vancouver: "CA", Berlin: "DE", Paris: "FR", Amsterdam: "NL", Johannesburg: "ZA" };
    try {
      const tz = (Intl.DateTimeFormat().resolvedOptions().timeZone || "").split("/").pop();
      if (TZ[tz]) return TZ[tz];
      const r = ((navigator.language || "").split("-")[1] || "").toUpperCase();
      if (r && PL.countries.some((c) => c.c === r)) return r;
    } catch (e) { /* ignore */ }
    return "IN";
  }
  // Country -> State -> District (India) or City (elsewhere) -> Area. Changing one level resets the next.
  function placeFields(form) {
    const cW = field("country", "Country", { select: [], ac: "country" }), cS = cW.querySelector("select");
    cS.replaceChildren(...PL.countries.map((c) => $("option", { value: c.c }, `${c.f} ${c.n}`)));
    const sW = field("state", "State", { select: [], ac: "address-level1" }), sS = sW.querySelector("select");
    const dW = field("district", "District", { select: [] }), dS = dW.querySelector("select");
    const cityW = field("city", "City or town", { max: 80, ac: "address-level2" });
    const aW = field("area", "Area or locality", { max: 80, ac: "address-level3" });
    const fillDistricts = () => {
      const list = PL.districts_IN[sS.value] || [];
      dS.replaceChildren($("option", { value: "" }, sS.value ? "Choose your district" : "Choose your state first"), ...list.map((d) => $("option", { value: d }, d)));
    };
    const setCountry = (code) => {
      const states = PL.states[code] || [], india = code === "IN";
      sW.hidden = !states.length;
      sW.querySelector("label").firstChild.textContent = india ? "State" : "State, province or region";
      sS.replaceChildren($("option", { value: "" }, india ? "Choose your state" : "Choose one"), ...states.map((x) => $("option", { value: x }, x)),
        ...(india || !states.length ? [] : [$("option", { value: FD.other }, FD.other)]));
      if (india) sS.value = "Tamil Nadu";
      dW.hidden = !india; cityW.hidden = india;
      cityW.querySelector("input").value = "";
      aW.querySelector("input").placeholder = india ? "For example: Chinnavedampatti" : "For example: Al Barsha";
      fillDistricts();
      form.dispatchEvent(new CustomEvent("countrychange", { detail: code }));
    };
    cS.addEventListener("change", () => setCountry(cS.value));
    sS.addEventListener("change", fillDistricts);
    const start = guessCountry();
    cS.value = start;
    queueMicrotask(() => setCountry(start));
    return [cW, sW, dW, cityW, aW];
  }
  // Mobile number with its own country-code picker (follows the country above until the visitor changes it)
  function phoneField(form) {
    const w = field("phone", "Mobile / WhatsApp number", { type: "tel", max: 24, ac: "tel-national", mode: "tel" });
    const input = w.querySelector("input");
    const cc = $("select", { name: "phone_country", "aria-label": "Country code" });
    cc.append(...PL.countries.map((c) => $("option", { value: c.c }, `${c.f} ${c.n} (+${c.d})`)));
    const shown = $("span", { class: "lf-cc-show", "aria-hidden": "true" });
    const ccWrap = $("div", { class: "lf-cc" }); ccWrap.append(shown, cc);
    const row = $("div", { class: "lf-phone" });
    input.replaceWith(row); row.append(ccWrap, input);
    let picked = false;
    const show = () => { const c = countryOf(cc.value); shown.textContent = `${c.f} +${c.d}`; input.placeholder = cc.value === "IN" ? "10-digit mobile number" : "Mobile number"; };
    cc.addEventListener("change", () => { picked = true; show(); input.dispatchEvent(new Event("input", { bubbles: true })); });
    form.addEventListener("countrychange", (e) => { if (!picked) { cc.value = e.detail; show(); } });
    // someone who pastes "+971 50..." gets the matching code picked for them
    input.addEventListener("change", () => { const r = PH.check(input.value, cc.value); if (r.ok && r.country && r.country !== cc.value && input.value.trim().startsWith("+")) { cc.value = r.country; picked = true; show(); } });
    cc.value = "IN"; show();
    return w;
  }
  function clearErr(form) { form.querySelectorAll(".lf-err").forEach((p) => (p.textContent = "")); form.querySelectorAll("[aria-invalid]").forEach((x) => x.removeAttribute("aria-invalid")); }
  function setErr(form, name, msg) {
    let el = form.querySelector(`[name="${name}"]`);
    if (name === "district" && el && el.closest(".lf-field").hidden) el = form.querySelector('[name="city"]');
    if (!el) return false;
    const wrap = el.closest(".lf-field"); if (!wrap || wrap.hidden) return false;
    wrap.querySelector(".lf-err").textContent = msg || FIELD_MSG[name] || "Please check this.";
    if (el.type !== "checkbox") el.setAttribute("aria-invalid", "true");
    return el;
  }
  const val = (form, n) => { const el = form.querySelector(`[name="${n}"]`), w = el && el.closest(".lf-field"); return el && !(w && w.hidden) ? el.value.trim() : ""; };
  /* the same rules as api/checks.py (lists come from there via build.py) */
  const EMAIL_RE = /^(?!\.)(?!.*\.\.)[A-Za-z0-9._%+'-]{1,64}(?<!\.)@(?=.{4,190}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$/;
  const NAME_OK = /^\p{L}[\p{L}\p{M} .'-]*$/u;
  const CK = (FD && FD.checks) || { typos: {}, disposable: [], dummyDomains: [], dummyLocal: [] };
  function emailProblem(v) {
    v = v.trim();
    if (!EMAIL_RE.test(v)) return { msg: "Please enter a valid email address, like name@gmail.com." };
    const at = v.lastIndexOf("@"), local = v.slice(0, at), dom = v.slice(at + 1).toLowerCase();
    if (CK.typos[dom]) return { msg: `Did you mean ${local}@${CK.typos[dom]}?`, fix: `${local}@${CK.typos[dom]}` };
    if (CK.disposable.includes(dom)) return { msg: "Please use your regular email address, not a temporary one." };
    if (CK.dummyDomains.includes(dom) || (CK.dummyLocal.includes(local.toLowerCase()) && /^(gmail|yahoo|hotmail|outlook)\./.test(dom)))
      return { msg: "Please enter your real email address so we can send your confirmation." };
    return null;
  }
  const DUMMY_NUMBERS = ["9876543210", "6789012345", "9123456789", "9012345678", "8765432109", "7890123456", "1234567890", "0123456789"];
  function phoneProblem(v, cc) {
    const raw = v.trim();
    if (!raw || /[^\d\s\-().+]/.test(raw) || raw.indexOf("+") > 0) return "Please enter your mobile number using digits only.";
    if (!PH) return null;
    const r = PH.check(raw, cc), where = r.country || (raw.startsWith("+") ? "" : cc), c = countryOf(where || cc);
    const nat = r.e164 ? r.e164.slice(1 + String(c.d).length) : raw.replace(/\D/g, "");
    if (where === "IN" && nat.length === 10 && !/^[6-9]/.test(nat)) return "Indian mobile numbers start with 6, 7, 8 or 9. Please check the number.";
    if (!r.ok) return where === "IN" ? "Please enter a 10-digit mobile number."
      : where ? `This doesn't look like a ${c.n} mobile number (+${c.d}). Please check the number and the country code.`
        : "This number doesn't look right for its country code. Please check both.";
    if (new Set(nat).size <= 2 || DUMMY_NUMBERS.includes(nat.slice(-10)) || /^(\d{2})\1{3,}\d?$|^(\d{5})\2$/.test(nat))
      return "Please enter your real mobile number so we can call you back.";
    return null;
  }
  function nameProblem(v, required) {
    v = v.trim();
    if (!v) return required ? "Please enter your first name." : null;
    if (required && v.length < 2) return "Please enter your full first name.";
    if (!NAME_OK.test(v) || v.length > 60) return "Please use letters only in your name.";
    if (/^(test|asdf|qwerty|abc|xyz|fake|dummy|na|none)$/i.test(v)) return "Please enter your real name.";
    return null;
  }
  // one field: returns an error message (and maybe a one-tap fix), or null
  function fieldProblem(form, n) {
    const v = val(form, n);
    if (n === "first_name") return nameProblem(v, !form.classList.contains("lf-fb"));
    if (n === "last_name") return nameProblem(v, false);
    if (n === "email") return v || !form.classList.contains("lf-fb") ? emailProblem(v) : null;
    if (n === "phone") return phoneProblem(v, val(form, "phone_country") || "IN");
    return null;
  }
  function showProblem(form, n, p) {
    const el = setErr(form, n, typeof p === "string" ? p : p.msg);
    if (el && p && p.fix) {
      const b = $("button", { type: "button", class: "lf-fix" }, `Use ${p.fix}`);
      b.addEventListener("click", () => { el.value = p.fix; el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("focusout", { bubbles: true })); el.focus(); });
      el.closest(".lf-field").querySelector(".lf-err").append(" ", b);
    }
    return el;
  }
  // check each field as soon as the visitor leaves it, and show a green tick when it's right
  function liveChecks(form) {
    form.addEventListener("focusout", (e) => {
      const n = e.target.name; if (!["first_name", "last_name", "email", "phone"].includes(n)) return;
      const w = e.target.closest(".lf-field"); w.classList.remove("good");
      if (!e.target.value.trim()) return;
      const p = fieldProblem(form, n);
      if (p) showProblem(form, n, p); else { w.classList.add("good"); w.querySelector(".lf-err").textContent = ""; e.target.removeAttribute("aria-invalid"); }
    });
    form.addEventListener("input", (e) => { const w = e.target.closest(".lf-field"); if (w) { w.classList.remove("good"); const p = w.querySelector(".lf-err"); if (p) p.textContent = ""; e.target.removeAttribute("aria-invalid"); } });
  }

  // checks only the fields of the given step (or the whole form); returns the first bad field
  function check(form, names) {
    let first = null;
    const bad = (n, m) => { const el = m && typeof m === "object" ? showProblem(form, n, m) : setErr(form, n, m); if (el && !first) first = el; };
    for (const n of names) {
      const v = val(form, n);
      if (["first_name", "last_name", "email", "phone"].includes(n)) { const p = fieldProblem(form, n); if (p) bad(n, p); }
      if (n === "place") {
        const c = val(form, "country"), india = c === "IN";
        if (!c) bad("country", "Please choose your country.");
        else {
          if ((PL.states[c] || []).length && !val(form, "state")) bad("state", india ? "Please choose your state." : "Please choose your state or region.");
          if (india ? !val(form, "district") : val(form, "city").length < 2) bad(india ? "district" : "city", india ? "Please choose your district." : "Please enter your city or town.");
          if (val(form, "area").length < 2) bad("area", "Please enter your area or locality.");
        }
      }
      if (n === "message" && v.length < 5) bad(n);
      if (n === "interest" && !form.querySelector('[name="interest"]:checked')) { form.querySelector(".lf-pills .lf-err").textContent = FIELD_MSG.interest; if (!first) first = form.querySelector('[name="interest"]'); }
      if (n === "consent") { const c = form.querySelector('[name="consent"]'); if (c && !c.checked) { c.closest(".lf-field").querySelector(".lf-err").textContent = FIELD_MSG.consent; if (!first) first = c; } }
      if (n === "email?" && v) { const p = emailProblem(v); if (p) bad("email", p); }
    }
    if (first) first.focus();
    return !first;
  }
  function collect(form, kind, started) {
    return {
      kind, first_name: val(form, "first_name"), last_name: val(form, "last_name"), email: val(form, "email"), phone: val(form, "phone"),
      phone_country: val(form, "phone_country") || "IN", country: val(form, "country"), state: val(form, "state"),
      district: val(form, "district") || val(form, "city"), area: val(form, "area"),
      interest: [...form.querySelectorAll('[name="interest"]:checked')].map((x) => x.value),
      message: val(form, "message"), rating: Number((form.querySelector('[name="rating"]:checked') || {}).value) || null,
      consent: !!(form.querySelector('[name="consent"]') || {}).checked, page: location.pathname.slice(0, 120),
      website: val(form, "website"), elapsed_ms: Date.now() - started, source: window.__allyhiveSource || "",
      form_id: val(form, "form_id") || FORM_IDS[kind] || "",
      ...(window.__allyhiveUtm || {}),
    };
  }
  function waFallback(d) {
    const lines = [`Hi AllyHive, ${d.kind === "feedback" ? "here is my feedback" : "I would like a free demo"}.`,
      `Name: ${[d.first_name, d.last_name].filter(Boolean).join(" ")}`, d.phone && `Phone: ${d.phone.trim().startsWith("+") || !PL ? d.phone : "+" + countryOf(d.phone_country).d + " " + d.phone}`, d.email && `Email: ${d.email}`,
      d.district && `Place: ${[d.area, d.district, d.state, d.country && PL ? countryOf(d.country).n : d.country].filter(Boolean).join(", ")}`, d.interest.length && `Interested in: ${d.interest.join(", ")}`,
      d.rating && `Rating: ${d.rating}/5`, d.message && `Message: ${d.message}`].filter(Boolean);
    return `https://wa.me/${WA_NO}?text=${encodeURIComponent(lines.join("\n"))}`;
  }
  async function submit(data) {
    if (!API) throw new Error("offline");
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 15000);
    try {
      const r = await fetch(API, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data), signal: ctl.signal, credentials: "same-origin" });
      const j = await r.json().catch(() => ({}));
      if (r.status === 422 || r.status === 429) { const e = new Error(j.error || "Please check the form."); e.user = true; e.field = j.field; throw e; }
      if (!r.ok || !j.ok) throw new Error("server");
      return j;
    } finally { clearTimeout(t); }
  }
  // Every lead form carries a hidden form ID, so the CRM knows exactly which form an enquiry came from.
  //   AH_FRM_001 contact page · AH_FRM_002 chat free-demo form · AH_FRM_003 feedback page
  const FORM_IDS = { contact: "AH_FRM_001", demo: "AH_FRM_002", feedback: "AH_FRM_003" };
  const formIdField = (kind) => $("input", { type: "hidden", name: "form_id", value: FORM_IDS[kind] || "" });
  function honeypot() {
    const h = $("div", { class: "lf-hp", "aria-hidden": "true" });
    h.append($("label", {}, "Leave this empty"), $("input", { name: "website", tabindex: "-1", autocomplete: "off" }));
    return h;
  }
  function sendBtn(text) { return $("button", { type: "submit", class: "btn lf-send" }, text); }
  function busy(btn, on, text) { btn.disabled = on; btn.setAttribute("aria-busy", on ? "true" : "false"); if (text) btn.textContent = text; }
  function result(form, html, ok) {
    const box = $("div", { class: "lf-result " + (ok ? "ok" : "warn"), role: "status", tabindex: "-1" });
    html.forEach((x) => box.append(typeof x === "string" ? document.createTextNode(x) : x));
    form.replaceWith(box); box.focus(); return box;
  }

  /* demo form: two short steps (about you, then what you need). Used inside the assistant. */
  function demoForm(onDone, onSkip) {
    const started = Date.now();
    const form = $("form", { class: "lf lf-demo", novalidate: "" });
    const prog = $("div", { class: "lf-prog" }), bar = $("i"), track = $("b"), label = $("span");
    track.append(bar); prog.append(label, track);
    const TITLES = ["About you", "Where you are", "What you need"];
    // each step: its fields, and what must be right before moving on
    const STEPS = [
      { els: [field("first_name", "First name", { ac: "given-name" }), field("last_name", "Last name", { optional: true, ac: "family-name" }),
        field("email", "Email address", { type: "email", max: 120, ac: "email", ph: "name@gmail.com", mode: "email" })],
        need: ["first_name", "last_name", "email"] },
      { els: [...placeFields(form), phoneField(form)], need: ["place", "phone"] },
      { els: [interestPicker(), field("message", "What do you do by hand today?", { area: true, optional: true, ph: "For example: we answer 100 WhatsApp enquiries a day and type every bill by hand." }),
        consentBox("I agree that AllyHive may contact me by phone, WhatsApp or email about my request.")], need: ["interest", "consent"] },
    ];
    const note = $("p", { class: "lf-note bad", "aria-live": "polite" });
    const send = sendBtn("Send my request");
    const panes = STEPS.map((st, i) => {
      const pane = $("div", { class: "lf-step", ...(i ? { hidden: "" } : {}) });
      pane.append(...st.els);
      const act = $("div", { class: "lf-actions wide" });
      if (i < STEPS.length - 1) act.append($("button", { type: "button", class: "btn lf-send lf-next" }, `Next: ${TITLES[i + 1].toLowerCase()} →`));
      else act.append(send);
      if (i === 0) act.append($("button", { type: "button", class: "lf-link lf-skip" }, "Skip for now, I just have a question"));
      else act.append($("button", { type: "button", class: "lf-link lf-back" }, "← Back"));
      if (i === STEPS.length - 1) act.append(note);
      pane.append(act);
      return pane;
    });
    panes[0].append(honeypot(), formIdField("demo"));
    form.append(prog, ...panes);
    let at = 0;
    const go = (n) => {
      at = n; panes.forEach((p, i) => (p.hidden = i !== n));
      label.textContent = `Step ${n + 1} of ${STEPS.length} · ${TITLES[n]}`; bar.style.width = `${Math.round(((n + 1) / STEPS.length) * 100)}%`;
      const f = panes[n].querySelector("input:not([type=checkbox]),select"); if (f) f.focus();
    };
    const stepOf = (name) => panes.findIndex((p) => p.querySelector(`[name="${name}"]`));
    go(0);
    liveChecks(form);
    form.addEventListener("click", (e) => {
      if (e.target.closest(".lf-next")) { clearErr(form); if (check(form, STEPS[at].need)) go(at + 1); }
      else if (e.target.closest(".lf-back")) go(at - 1);
      else if (e.target.closest(".lf-skip")) onSkip && onSkip(form);
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); clearErr(form);
      if (at < STEPS.length - 1) { if (check(form, STEPS[at].need)) go(at + 1); return; }
      for (let i = 0; i < STEPS.length; i++) if (!check(form, STEPS[i].need)) { go(i); check(form, STEPS[i].need); return; }
      const d = collect(form, "demo", started);
      busy(send, true, "Sending…");
      try {
        const j = await submit(d);
        try { LS && LS.setItem("ah_sent", j.ref || "1"); } catch (x) { /* private mode */ }
        onDone(d, j);
        form.remove();
      } catch (err) {
        busy(send, false, "Send my request");
        if (err.user && err.field) {
          const i = stepOf(err.field === "district" && val(form, "country") !== "IN" ? "city" : err.field);
          if (i >= 0) { go(i); const el = setErr(form, err.field, err.message); if (el) el.focus(); return; }
        }
        if (err.user) { note.textContent = err.message; return; }
        onDone(d, null);
        form.remove();
      }
    });
    return form;
  }

  /* contact form (contact page) and feedback form (feedback page): plain one-page forms */
  function pageForm(kind) {
    const started = Date.now();
    const form = $("form", { class: "lf lf-page", novalidate: "" });
    const grid = $("div", { class: "lf-grid" });
    if (kind === "feedback") {
      const rate = $("fieldset", { class: "lf-field wide lf-stars" });
      rate.append($("legend", {}, "How was your experience with AllyHive?"));
      const row = $("div", { class: "lf-star-row" });
      ["Poor", "Fair", "Good", "Very good", "Excellent"].forEach((t, i) => {
        const id = `lf-r-${++uid}`, lb = $("label", { for: id, title: t });
        lb.append($("input", { type: "radio", name: "rating", id, value: String(i + 1) }), $("span", { "aria-hidden": "true" }, "★"), $("em", {}, `${i + 1} · ${t}`));
        row.append(lb);
      });
      rate.append(row, $("p", { class: "lf-err", "aria-live": "polite" }));
      grid.append(rate, field("message", "What did you like, and what should we improve?", { area: true, rows: "4", wide: true }),
        field("first_name", "First name", { optional: true, ac: "given-name" }), field("email", "Email address", { type: "email", max: 120, ac: "email", optional: true, mode: "email", ph: "Only if you'd like a reply" }),
        consentBox("If I gave my email, AllyHive may reply to me about this feedback."));
    } else {
      grid.append(field("first_name", "First name", { ac: "given-name" }), field("last_name", "Last name", { optional: true, ac: "family-name" }),
        field("email", "Email address", { type: "email", max: 120, ac: "email", ph: "name@gmail.com", mode: "email" }),
        ...placeFields(form), phoneField(form),
        interestPicker(), field("message", "Your message", { area: true, rows: "4", wide: true, ph: "Tell us about your business and what you'd like to automate." }),
        consentBox("I agree that AllyHive may contact me by phone, WhatsApp or email about my message."));
    }
    const send = sendBtn(kind === "feedback" ? "Send feedback" : "Send message");
    const act = $("div", { class: "lf-actions wide" }); act.append(send, $("p", { class: "lf-note" }, "We reply within one working day. Your details are used only to reply to you."));
    grid.append(act, honeypot(), formIdField(kind)); form.append(grid);
    if (kind === "feedback") form.classList.add("lf-fb");
    liveChecks(form);
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); clearErr(form);
      if (kind === "feedback") {
        const ok1 = form.querySelector('[name="rating"]:checked') || val(form, "message").length >= 3;
        if (!ok1) { form.querySelector(".lf-stars .lf-err").textContent = FIELD_MSG.rating; form.querySelector('[name="rating"]').focus(); return; }
        if (!check(form, ["email?"])) return;
        if (val(form, "email") && !check(form, ["consent"])) return;
      } else if (!check(form, ["first_name", "last_name", "email", "place", "phone", "interest", "message", "consent"])) return;
      const d = collect(form, kind, started);
      if (kind === "feedback" && !d.email) d.consent = d.consent || false;
      busy(send, true, "Sending…");
      try {
        const j = await submit(d);
        result(form, [$("strong", {}, kind === "feedback" ? `Thank you${d.first_name ? ", " + d.first_name : ""}!` : `Thank you, ${d.first_name}!`),
          $("br"), kind === "feedback" ? "Your feedback reached us. We read every message." :
            `Your message reached us (reference ${j.ref}). We've sent a confirmation to ${d.email} and will reply within one working day.`], true);
      } catch (err) {
        busy(send, false, kind === "feedback" ? "Send feedback" : "Send message");
        if (err.user && err.field && setErr(form, err.field, err.message)) { form.querySelector(`[name="${err.field}"]`).focus(); return; }
        if (err.user) { act.querySelector(".lf-note").textContent = err.message; act.querySelector(".lf-note").classList.add("bad"); return; }
        const b = $("a", { class: "btn btn-wa", href: waFallback(d), target: "_blank", rel: "noopener" }, "Send on WhatsApp instead");
        result(form, [$("strong", {}, "We couldn't reach our server just now."), $("br"), "Nothing is lost: tap below to send the same details on WhatsApp.", $("br"), b], false);
      }
    });
    return form;
  }
  document.querySelectorAll("[data-lead-form]").forEach((slot) => {
    if (!FD) return;
    if (slot.dataset.leadForm === "feedback") return slot.replaceChildren(pageForm("feedback"));
    slot.replaceChildren($("p", { class: "lf-hint" }, "Loading the form…"));
    loadFormAssets().then(() => slot.replaceChildren(pageForm("contact")))
      .catch(() => slot.replaceChildren($("p", { class: "lead" }, "The form couldn't load. Please message us on ", $("a", { href: `https://wa.me/${WA_NO}` }, "WhatsApp"), " instead.")));
  });

  /* ---------------- motion: content rises in as you scroll; animations run only while on screen ---------------- */
  (function motion() {
    const still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const scenes = [...document.querySelectorAll("svg.anim")];
    if (still) { scenes.forEach((svg) => { try { svg.pauseAnimations(); } catch (e) { /* old browser */ } }); return; }
    if (!("IntersectionObserver" in window)) return;
    const play = new IntersectionObserver((entries) => entries.forEach((en) => {
      const svg = en.target;
      svg.classList.toggle("idle", !en.isIntersecting);
      try { en.isIntersecting ? svg.unpauseAnimations() : svg.pauseAnimations(); } catch (e) { /* old browser */ }
    }), { rootMargin: "80px" });
    scenes.forEach((svg) => play.observe(svg));
    const items = [...document.querySelectorAll("main .card, main .pillar, main .ai-tile, main .svc-row, main .side, main .wk, main .band > div, main .steps-list li, main .founder")];
    const show = new IntersectionObserver((entries) => entries.forEach((en) => {
      if (en.isIntersecting) { en.target.classList.add("in"); show.unobserve(en.target); }
    }), { rootMargin: "0px 0px -6% 0px" });
    items.forEach((el, i) => {
      const r = el.getBoundingClientRect();
      if (r.top < window.innerHeight) return;            // already on screen at load: leave it alone
      el.classList.add("rv"); el.style.transitionDelay = `${(i % 4) * 70}ms`; show.observe(el);
    });
  })();

  /* ---------------- UI ---------------- */
  let panel, log, input, chips, flow = null;
  const launcher = $("button", { class: "ask-launch", type: "button", "aria-expanded": "false", "aria-controls": "ask-panel" });
  const ic = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ic.setAttribute("viewBox", "0 0 24 24"); ic.setAttribute("class", "ask-ic"); ic.setAttribute("aria-hidden", "true");
  ic.innerHTML = '<path fill="currentColor" d="M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-5 4v-4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm4 7a1.3 1.3 0 1 0 0-2.6A1.3 1.3 0 0 0 8 11Zm4 0a1.3 1.3 0 1 0 0-2.6A1.3 1.3 0 0 0 12 11Zm4 0a1.3 1.3 0 1 0 0-2.6A1.3 1.3 0 0 0 16 11Z"/>';
  launcher.append(ic, $("span", { class: "ask-dot", "aria-hidden": "true" }), $("span", { class: "ask-label" }, "Ask AllyHive"));
  launcher.setAttribute("aria-label", "Ask AllyHive: questions about our services");
  document.body.classList.add("has-agent");
  document.body.append(launcher);

  function build() {
    panel = $("div", { class: "ask-panel", id: "ask-panel", role: "dialog", "aria-modal": "false", "aria-labelledby": "ask-title" });
    const head = $("div", { class: "ask-head" });
    const ttl = $("div");
    ttl.append($("b", { id: "ask-title" }, "Ask AllyHive"), $("small", {}, "Free demo · answers from this website"));
    head.append(ttl, $("button", { class: "ask-x", type: "button", "aria-label": "Close", onclick: close }, "×"));
    log = $("div", { class: "ask-log", "aria-live": "polite" });
    chips = $("div", { class: "ask-chips" });
    ["What do you build?", "How much does it cost?", "Is my data safe?", "Can it speak Tamil?", "Estimate my savings", "Book a free demo"].forEach((t) =>
      chips.append($("button", { type: "button", class: "ask-chip", onclick: () => send(t) }, t)));
    const form = $("form", { class: "ask-form", onsubmit: (e) => { e.preventDefault(); send(input.value); } });
    input = $("input", { id: "ask-in", maxlength: "300", autocomplete: "off", placeholder: "Type your question…", "aria-label": "Your question" });
    form.append(input, $("button", { type: "submit", class: "ask-send" }, "Send"));
    panel.append(head, log, chips, form);
    document.body.append(panel);
    greet();
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel.classList.contains("open")) close(); });
  }
  // first thing a visitor sees: the demo form (who you are, then what you need). They can skip it and just ask.
  function greet() {
    if (done() || !FD) {
      chatMode(true);
      return bot(done() ? "Welcome back! Your demo request is with us. Ask me anything about AllyHive meanwhile." :
        "Hi! I'm the AllyHive assistant. Ask me about our services, cost, security or how we work.");
    }
    bot("Hello. Let's set up your free 30-minute demo. Tell us a little about you first, so our team can call you back. It takes 30 seconds.");
    showForm();
  }
  async function showForm() {
    chatMode(false);
    const wrap = $("div", { class: "msg bot msg-form" });
    wrap.append($("p", { class: "lf-hint" }, "Loading the form…"));
    log.append(wrap); scroll();
    try { await loadFormAssets(); } catch (e) {
      wrap.remove(); chatMode(true);
      return bot("The form couldn't load just now. Message us on WhatsApp and we'll set up your demo.", [link("Book on WhatsApp", `https://wa.me/${WA_NO}`, { primary: true, blank: true })]);
    }
    wrap.replaceChildren(demoForm(formDone, () => { wrap.remove(); chatMode(true); bot("Sure. Ask me anything about AllyHive. When you're ready, just say \"book a demo\"."); input.focus(); }));
    setTimeout(() => { const f = wrap.querySelector("input"); if (f && !wrap.contains(document.activeElement)) f.focus(); }, 80);   // never steal focus from a field already in use
  }
  function formDone(d, j) {
    const holder = log.querySelector(".msg-form"); if (holder) holder.remove();
    me(`${d.first_name}${d.last_name ? " " + d.last_name : ""} · ${[d.area, d.district, d.country === "IN" ? d.state : countryOf(d.country).n].filter(Boolean).join(", ")} · ${d.interest.join(", ")}`);
    if (j) {
      bot(`Thank you, ${d.first_name}! Your request ${j.ref} has reached our team. We've emailed a confirmation to ${d.email}, and we'll call or WhatsApp you on ${d.phone.trim().startsWith("+") ? d.phone : "+" + countryOf(d.phone_country).d + " " + d.phone} within one working day.\n\nMeanwhile, ask me anything.`,
        [link("Chat now on WhatsApp", `https://wa.me/${WA_NO}?text=${encodeURIComponent(`Hi AllyHive, this is ${d.first_name}. My demo request is ${j.ref}.`)}`, { primary: true, blank: true })]);
    } else {
      bot("We couldn't reach our server just now. Nothing is lost: tap below and the same details go to us on WhatsApp.", [link("Send on WhatsApp", waFallback(d), { primary: true, blank: true })]);
    }
    chatMode(true);
  }
  function chatMode(on) { chips.hidden = !on; panel.querySelector(".ask-form").hidden = !on; panel.classList.toggle("form-mode", !on); }
  function open() {
    if (!panel) build();
    panel.classList.add("open"); launcher.setAttribute("aria-expanded", "true"); launcher.classList.add("hide");
    load().catch(() => {});
    setTimeout(() => { const f = panel.classList.contains("form-mode") ? log.querySelector(".msg-form input") : input; if (f && !panel.contains(document.activeElement)) f.focus(); }, 60);
  }
  function close() {
    panel.classList.remove("open"); launcher.setAttribute("aria-expanded", "false"); launcher.classList.remove("hide");
    log.replaceChildren(); flow = null; greet();  // the chat itself is never kept
    launcher.focus();
  }
  launcher.addEventListener("click", open);
  document.addEventListener("click", (e) => { const a = e.target.closest("[data-ask]"); if (a) { e.preventDefault(); open(); if (a.dataset.ask) send(a.dataset.ask); } });

  function me(t) { const m = $("div", { class: "msg me" }); m.textContent = t; log.append(m); scroll(); }
  function bot(t, extra = []) {
    const m = $("div", { class: "msg bot" });
    String(t).split("\n").forEach((line, i) => { if (i) m.append($("br")); m.append(document.createTextNode(line)); });
    if (extra.length) { const row = $("div", { class: "msg-actions" }); extra.forEach((x) => row.append(x)); m.append(row); }
    log.append(m); scroll(); return m;
  }
  const link = (text, url, opts = {}) => $("a", { class: opts.primary ? "msg-btn primary" : "msg-btn", href: href(url), ...(opts.blank ? { target: "_blank", rel: "noopener" } : {}), ...(opts.download ? { download: "" } : {}) }, text);
  const scroll = () => { log.scrollTop = log.scrollHeight; };

  /* ---------------- actions the agent can carry out ---------------- */
  const waUrl = (text) => `https://wa.me/${KB.wa_number}?text=${encodeURIComponent(text)}`;
  function startBooking() {
    if (done()) return bot("Your demo request is already with us. If you'd like to add anything, message us on WhatsApp.", [link("WhatsApp us", KB.wa, { primary: true, blank: true })]);
    if (!FD) return bot("Message us on WhatsApp and we'll set up your free demo.", [link("Book on WhatsApp", KB.wa, { primary: true, blank: true })]);
    bot("Happy to set up your free 30-minute demo. Just fill in these two short steps.");
    showForm();
  }
  const nums = (t) => (t.match(/\d+(\.\d+)?/g) || []).map(Number);
  function startSavings(q) {
    const n = nums(q);
    if (n.length >= 2) return savings(n[0], n[1]);
    flow = { kind: "save", step: 0, data: {} };
    bot("Let's estimate it. How many people in your team do repetitive work like billing, data entry or answering messages?");
  }
  function savingsStep(t) {
    const n = nums(t)[0];
    if (!(n > 0)) return bot("Please reply with a number, for example 3.");
    if (flow.step === 0) { flow.data.people = n; flow.step = 1; return bot("And roughly how many hours a day does each of them spend on that work?"); }
    const p = flow.data.people; flow = null; savings(p, n);
  }
  function savings(people, hours) {
    people = Math.min(people, 500); hours = Math.min(hours, 12);
    const month = Math.round(people * hours * 26), saved = Math.round(month * 0.6);
    bot(`${people} people × ${hours} hours a day × 26 working days = about ${month} hours a month of repetitive work.\n\n` +
      `If automation takes over even 60% of it, that's roughly ${saved} hours back every month. ` +
      `This is a rough planning estimate; the free demo gives real numbers for your business.`,
      [link("Book a free demo", "#", { primary: true })].map((a) => { a.addEventListener("click", (e) => { e.preventDefault(); startBooking(); }); return a; }));
  }

  /* ---------------- main loop ---------------- */
  async function send(raw) {
    const q = String(raw || "").trim(); input.value = "";
    if (!q) return;
    me(q);
    const g = guard(q); if (g) return bot(g);
    try { await load(); } catch { return bot(`Sorry, I couldn't load my notes. You can reach us on WhatsApp at ${KB ? KB.phone : "+91 76039 60020"}.`); }
    if (flow && !/^(stop|cancel|exit)$/i.test(q)) return savingsStep(q);
    if (flow) { flow = null; return bot("No problem, cancelled. What else can I help with?"); }
    const intent = route(q);
    if (intent === "book") return startBooking();
    if (intent === "save") return startSavings(q);
    if (intent === "hello") return bot("Hello. What would you like to know about AllyHive?");
    if (intent === "thanks") return bot("You're welcome. If you'd like to see it on your own business, just say \"book a demo\".");
    if (intent === "call") return bot(`You can call or WhatsApp us on ${KB.phone}.`, [link(`Call ${KB.phone}`, `tel:${KB.phone_e164}`, { primary: true }), link("WhatsApp", KB.wa, { blank: true })]);
    if (intent === "email") return bot(`Our email is ${KB.email}.`, [link("Write an email", `mailto:${KB.email}?subject=${encodeURIComponent("Enquiry from the website")}`, { primary: true })]);
    if (intent === "card") return bot("Here's our visiting card as a PDF.", [link("Download the card", "/AllyHive-Visiting-Card.pdf", { primary: true, download: true })]);
    if (intent === "services") return bot("We build " + KB.services.map((s) => s.name).join(", ") + ". If your need is different, our custom AI solutions cover it.", KB.services.slice(0, 9).map((s) => link(s.name, s.url)));
    if (intent === "svc") {
      const s = KB.services[svcFor(q.toLowerCase())];
      const first = (s.intro.match(/[^.!?]+[.!?]+/g) || [s.intro]).slice(0, 2).join(" ").trim();
      return bot(`Yes, that's one of our services: ${s.name}. ${s.short}\n\n${first}`,
        [link(`Learn more: ${s.name}`, s.url), Object.assign(link("Book a free demo", "#", { primary: true }), { onclick: (e) => { e.preventDefault(); startBooking(); } })]);
    }
    if (intent === "nav") { const p = pageFor(q.toLowerCase()); bot(`Opening ${p.name}…`, [link(`Open ${p.name}`, p.url, { primary: true })]); setTimeout(() => { location.href = href(p.url); }, 900); return; }
    // registration and bank numbers are never on the website: say so instead of matching a nearby page
    const NO_INFO = /\b(gst\s*(no|number|num|registration|regn)|gstin|pan\s*(no|number|card)|cin\b|ifsc|bank\s*(account|details)|account\s*number|udyam\s*(no|number))/i;
    // Best answer first: the server's AI (Claude) writes a short answer from this website's own passages, in English or Tamil.
    // If it isn't set up or doesn't reply in time, the built-in search below answers instead.
    if (API && !NO_INFO.test(q)) {
      const wait = bot("Looking it up…");
      try {
        const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 9000);   // slower than this, the built-in search answers at once instead
        const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ q }), signal: ctl.signal, credentials: "same-origin" });
        clearTimeout(t);
        const j = r.ok ? await r.json() : null;
        wait.remove();
        if (j && j.answer) {
          const extra = (j.sources || []).slice(0, 2).map((x) => link(`Source: ${x.t}`, x.u));
          extra.push(Object.assign(link("Book a free demo", "#", { primary: true }), { onclick: (e) => { e.preventDefault(); startBooking(); } }));
          return bot(j.answer, extra);
        }
      } catch (e) { wait.remove(); }
    }
    const hits = NO_INFO.test(q) ? [] : search(q);
    if (!hits.length || hits[0][0] < 2.2) {
      return bot("I don't have that information on this website. For anything else, ask us directly and you'll get a reply from a person.", [link("Ask on WhatsApp", KB.wa, { blank: true }), link("See all FAQs", "/faq/")]);
    }
    const [, top] = hits[0];
    let text = top.x;
    if (top.k !== "faq" && text.length > 420) text = (text.match(/[^.!?]+[.!?]+/g) || [text]).slice(0, 3).join(" ").trim();
    const extra = [link(`Source: ${pageName(top.u)}`, top.u)];
    const next = hits.slice(1).find(([s, c]) => s > hits[0][0] * 0.6 && c.u !== top.u);
    if (next) extra.push(link(`Related: ${pageName(next[1].u)}`, next[1].u));
    if (/cost|price|demo/.test(top.t.toLowerCase())) extra.push(Object.assign(link("Book a free demo", "#", { primary: true }), { onclick: (e) => { e.preventDefault(); startBooking(); } }));
    bot(text, extra);
  }
  function pageName(u) {
    const s = KB.services.find((x) => u.startsWith(x.url)); if (s) return s.name;
    const path = u.split("#")[0], p = PAGES.find(([, url]) => path === url); if (p) return p[2];
    if (path === "/" || !path) return "Home";
    const last = path.split("/").filter(Boolean).pop() || "";      // e.g. /resources/whatsapp-chatbot-cost/ → "Whatsapp chatbot cost"
    const name = last.replace(/-/g, " "); return name.charAt(0).toUpperCase() + name.slice(1);
  }
})();

/* ROI calculator and cookie-free counting of a few anonymous actions.
   - The calculator runs only in the browser; nothing typed into it is sent anywhere.
   - Counting sends just {e: action, p: page path} to our own server (/api/event): no cookie, no ID, no IP stored. */
(() => {
  "use strict";
  if (!document.querySelector) return;
  const PREVIEW = !!document.querySelector("script[data-preview]");
  const sent = new Set();
  const track = (e, once) => {
    if (PREVIEW || location.protocol === "file:") return;
    if (once && sent.has(e)) return;
    sent.add(e);
    const body = JSON.stringify({ e, p: location.pathname.slice(0, 120) });
    try {
      if (navigator.sendBeacon) navigator.sendBeacon("/api/event", new Blob([body], { type: "application/json" }));
      else fetch("/api/event", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {});
    } catch (_) { /* counting must never break the page */ }
  };
  window.__allyhiveTrack = track;
  track("view", true);
  // where this visitor came from: ?utm_source= first, else the referring site. Kept for this tab only, no cookie.
  const SRC = [["chatgpt", "chatgpt"], ["openai", "chatgpt"], ["gemini", "gemini"], ["claude", "claude"], ["perplexity", "perplexity"], ["copilot", "copilot"],
    ["justdial", "justdial"], ["indiamart", "indiamart"], ["sulekha", "sulekha"], ["clutch", "clutch"], ["goodfirms", "goodfirms"], ["facebook", "facebook"], ["fb.", "facebook"], ["fb.me", "facebook"], ["instagram", "instagram"], ["ig.me", "instagram"],
    ["linkedin", "linkedin"], ["lnkd.in", "linkedin"], ["google", "google"], ["whatsapp", "whatsapp"], ["wa.me", "whatsapp"],
    ["youtube", "youtube"], ["youtu.be", "youtube"], ["t.co", "x"], ["twitter", "x"], ["x.com", "x"], ["bing", "bing"],
    ["mail", "email"], ["newsletter", "email"]];
  const norm = (s) => { s = String(s || "").toLowerCase(); const m = SRC.find(([k]) => s === k || s.includes(k)); return m ? m[1] : (s ? "other" : ""); };
  // Nothing is stored in the browser: the source rides along in this site's own links (?src=...) for the rest of the visit.
  let src = "", carried = "";
  try { carried = new URLSearchParams(location.search).get("src") || ""; } catch (_) {}
  if (carried && SRC.some(([, v]) => v === carried) || carried === "other") src = carried;
  if (!src) {
    let found = "";
    try { found = norm(new URLSearchParams(location.search).get("utm_source")); } catch (_) {}
    if (!found) { try { const r = document.referrer ? new URL(document.referrer).hostname : ""; if (r && r !== location.hostname && !r.endsWith("allyhive.in")) found = norm(r); } catch (_) {} }
    src = found || "direct";
    if (src !== "direct") track("from_" + src, true);
  }
  if (src !== "direct") {
    const tag = () => document.querySelectorAll('a[href^="/"]').forEach((a) => {
      const h = a.getAttribute("href"); if (/[?&]src=/.test(h) || /\.(pdf|png|jpg|svg|txt|xml)(#|$)/.test(h)) return;
      const [path, hash] = h.split("#"); a.setAttribute("href", path + (path.includes("?") ? "&" : "?") + "src=" + src + (hash !== undefined ? "#" + hash : ""));
    });
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", tag); else tag();
  }
  window.__allyhiveSource = src;
  // the five UTM tags of the link the visitor came in on (utm_source … utm_content); they ride along in this site's own links too
  const UTM_KEYS = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"];
  const utm = {};
  try { const q = new URLSearchParams(location.search); UTM_KEYS.forEach((k) => { const v = (q.get(k) || "").toLowerCase().replace(/[^a-z0-9_.\- ]/g, "").trim().replace(/ +/g, "_").slice(0, 60); if (v) utm[k] = v; }); } catch (_) {}
  window.__allyhiveUtm = utm;
  if (Object.keys(utm).length) {
    const carry = () => document.querySelectorAll('a[href^="/"]').forEach((a) => {
      const h = a.getAttribute("href"); if (/[?&]utm_/.test(h) || /\.(pdf|png|jpg|svg|txt|xml)(#|$)/.test(h)) return;
      const [path, hash] = h.split("#"); const extra = UTM_KEYS.filter((k) => utm[k]).map((k) => k + "=" + encodeURIComponent(utm[k])).join("&");
      a.setAttribute("href", path + (path.includes("?") ? "&" : "?") + extra + (hash !== undefined ? "#" + hash : ""));
    });
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", carry); else carry();
  }
  document.addEventListener("click", (ev) => {
    const a = ev.target.closest && ev.target.closest("a, button");
    if (!a) return;
    const h = a.getAttribute("href") || "";
    if (h.includes("wa.me/")) track("whatsapp");
    else if (h.startsWith("tel:")) track("call");
    else if (h.startsWith("mailto:")) track("email");
    else if (a.classList.contains("ask-launch")) track("ask_open");
    else if (h.split("?")[0] === "/pricing/" || h.split("?")[0] === "/roi-calculator/") track(h.split("?")[0] === "/pricing/" ? "pricing_click" : "roi_click");
    else if (h.includes("calendar.google.com")) track("book_click");
    // every button and link is also counted by its own label, so the admin page shows which one people press
    const label = (a.getAttribute("aria-label") || a.textContent || "").trim().toLowerCase()
      .replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40).replace(/_+$/, "");
    if (label) track("btn_" + label);
  }, { capture: true, passive: true });

  const roi = document.getElementById("roi-calc");
  if (!roi) return;
  const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
  const out = (k) => roi.querySelector(`[data-roi="${k}"]`);
  const num = (name) => {
    const el = roi.elements[name];
    const v = parseFloat(el.value);
    const min = parseFloat(el.min), max = parseFloat(el.max);
    if (!isFinite(v)) return null;
    return Math.min(Math.max(v, min), max);
  };
  const calc = () => {
    const people = num("people"), hours = num("hours"), rate = num("rate"), days = num("days"), share = num("share");
    if ([people, hours, rate, days, share].some((v) => v === null)) return;
    const monthly = people * hours * rate * days;
    const saved = monthly * share / 100;
    out("monthly").textContent = inr(monthly);
    out("saved").textContent = inr(saved);
    out("yearly").textContent = inr(saved * 12);
    out("hours").textContent = Math.round(people * hours * days * share / 100).toLocaleString("en-IN");
    const project = num("project"), pay = roi.querySelector(".roi-pay");
    if (project && project > 0 && saved > 0) {
      const months = project / saved;
      out("payback").textContent = months < 1 ? "less than a month" : `${months < 10 ? months.toFixed(1) : Math.round(months)} months`;
      pay.hidden = false;
    } else pay.hidden = true;
  };
  roi.addEventListener("input", () => { calc(); track("roi_used", true); });
  roi.addEventListener("submit", (ev) => ev.preventDefault());
  calc();
  roi.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => {
    let p = {};
    try { p = JSON.parse(b.dataset.preset); } catch (_) { return; }
    Object.keys(p).forEach((k) => { if (roi.elements[k]) roi.elements[k].value = p[k]; });
    roi.querySelectorAll("[data-preset]").forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false"));
    calc(); track("roi_preset", true);
  }));
})();

// night design sample: the shader light behind every hero (content untouched)
(function () {
  document.querySelectorAll(".brand svg, svg.mark").forEach(function (svg) {
    var NS = "http://www.w3.org/2000/svg";
    var mk = function (tag, attrs) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; };
    if (svg.closest(".nav, header")) {
      // circuit: lines lead out of the logo with signals running along them (AI wired into the work)
      [["M2 16 H-6 L-10 12 H-16", 0], ["M1 24 H-12", .6], ["M2 32 H-6 L-10 36 H-16", 1.2]].forEach(function (t) {
        svg.insertBefore(mk("path", { "class": "trace", d: t[0] }), svg.firstChild);
        var c = mk("circle", { "class": "pulse", r: "1.4", fill: "#FFF4E0" });
        c.style.offsetPath = "path('" + t[0] + "')"; c.style.animationDelay = t[1] + "s"; svg.appendChild(c);
      });
    }
    svg.appendChild(mk("circle", { "class": "spark", r: "1.9", fill: "#FFF4E0" }));
  });
  const host = document.querySelector(".hero, .page-hero");
  if (!host) return;
  const veil = document.createElement("div"); veil.className = "night-veil"; host.prepend(veil);
  const canvas = document.createElement("canvas"); canvas.className = "night-shader"; canvas.setAttribute("aria-hidden", "true"); host.prepend(canvas);
const gl = canvas && canvas.getContext("webgl", { antialias: false, premultipliedAlpha: false });
if (gl) {
  const vs = `attribute vec2 p; void main(){ gl_Position = vec4(p,0.,1.); }`;
  const fs = `precision highp float;
  uniform vec2 r; uniform float t; uniform vec3 ORANGE, GOLD, ROSE, TEAL, LEAF, BG; uniform float LIGHT;
  vec3 pal(float x){
    x = fract(x);
    if (x < .25) return mix(ORANGE, GOLD, x*4.);
    if (x < .5)  return mix(GOLD, ROSE, (x-.25)*4.);
    if (x < .75) return mix(ROSE, TEAL, (x-.5)*4.);
    return mix(TEAL, ORANGE, (x-.75)*4.);
  }
  void main(){
    vec2 uv = (gl_FragCoord.xy - .5*r) / r.y;
    uv.x -= (r.x > r.y ? .45 : 0.);
    vec3 g = vec3(0.); float a = 0.;
    for (int i = 0; i < 9; i++) {
      float fi = float(i);
      float y = .34*sin(uv.x*1.6 + t*.35 + fi*.55) * cos(uv.x*.7 - t*.22 + fi*.3) + (fi-4.)*.055;
      float d = abs(uv.y - y);
      float w = .004 + .006*(1.+sin(fi+t*.4));
      float line = w / (d + .002);
      float fade = smoothstep(-1.2, .1, uv.x) * smoothstep(1.4, .2, uv.x);
      g += pal(fi/9. + uv.x*.15 + t*.03) * line * .2 * fade; a += line * .2 * fade;
    }
    g += LEAF * .06 * smoothstep(.9, 0., length(uv - vec2(.2,-.25)));
    vec3 col = LIGHT > .5 ? mix(BG, g / max(a, 1e-3), clamp(a * .55, 0., .9)) : BG + (1. - BG) * (1. - exp(-g * 1.25));
    gl_FragColor = vec4(col, 1.);
  }`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const prog = gl.createProgram();
  gl.attachShader(prog, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(prog); gl.useProgram(prog);
  const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const uR = gl.getUniformLocation(prog, "r"), uT = gl.getUniformLocation(prog, "t");
  // the ribbon colours come from the page's own colour tokens, so the shader always matches the theme
  const css = getComputedStyle(document.documentElement);
  const rgb = (name, fb) => { const v = (css.getPropertyValue(name) || fb).trim().replace("#", ""); const n = parseInt(v.length === 3 ? v.replace(/./g, "$&$&") : v, 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
  [["ORANGE", "--sh-1", "#EC8A3A"], ["GOLD", "--sh-2", "#FFC24A"], ["TEAL", "--sh-3", "#2FB5A5"], ["ROSE", "--sh-4", "#F2836F"], ["LEAF", "--sh-5", "#4F9D6C"], ["BG", "--sh-bg", "#1F3D2B"]]
    .forEach(([u, v, fb]) => gl.uniform3fv(gl.getUniformLocation(prog, u), rgb(v, fb)));
  gl.uniform1f(gl.getUniformLocation(prog, "LIGHT"), css.getPropertyValue("--sh-light").trim() === "1" ? 1 : 0);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // light on the device: half resolution, 30 frames a second, paused when off screen or the tab is hidden
  const size = () => { const d = Math.min(devicePixelRatio, 2) * 0.5; canvas.width = Math.max(1, canvas.clientWidth * d | 0); canvas.height = Math.max(1, canvas.clientHeight * d | 0); gl.viewport(0, 0, canvas.width, canvas.height); };
  size(); addEventListener("resize", size);
  const start = performance.now();
  let visible = true, last = 0, queued = false;
  const draw = (now) => { gl.uniform2f(uR, canvas.width, canvas.height); gl.uniform1f(uT, still ? 6.0 : 6.0 + (now - start) / 1000); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
  const frame = (now) => {
    queued = false;
    if (!visible || document.hidden) return;
    if (now - last >= 33) { last = now; draw(now); }
    queued = true; requestAnimationFrame(frame);
  };
  const go = () => { if (!queued && !still) { queued = true; requestAnimationFrame(frame); } };
  if ("IntersectionObserver" in window) new IntersectionObserver((es) => { visible = es[0].isIntersecting; if (visible) go(); }).observe(canvas);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) go(); });
  draw(performance.now());
  go();
}

})();

/* 3D layer: a honeycomb floor under the hero picture, pictures and cards that tilt toward the pointer with a light glare,
   sections that unfold in 3D as they come in, and the logo turning like a coin. Rests under reduced motion. */
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const root = document.documentElement; root.classList.add("d3");
  const fine = matchMedia("(pointer: fine)").matches;
  const set = (el, k, v) => el.style.setProperty(k, v);
  const tilt = (el, max) => {
    el.classList.add("t3");
    if (!el.querySelector(":scope > .glare")) { const g = document.createElement("i"); g.className = "glare"; g.setAttribute("aria-hidden", "true"); el.appendChild(g); }
    if (!fine) return;
    let raf = 0;
    el.addEventListener("pointermove", (e) => {
      const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => { el.classList.add("on"); set(el, "--rx", (-y * max).toFixed(2) + "deg"); set(el, "--ry", (x * max).toFixed(2) + "deg"); set(el, "--gx", ((x + .5) * 100).toFixed(1) + "%"); set(el, "--gy", ((y + .5) * 100).toFixed(1) + "%"); });
    });
    el.addEventListener("pointerleave", () => { el.classList.remove("on"); set(el, "--rx", "0deg"); set(el, "--ry", "0deg"); });
  };
  // the hero picture floats in 3D above a honeycomb floor
  const art = document.querySelector(".hero .hero-art, .page-hero .hero-art, .hero .svc-scene, .page-hero .svc-scene, .page-hero .svc-art");
  if (art) {
    const stage = document.createElement("div"); stage.className = "stage3"; art.parentNode.insertBefore(stage, art); stage.appendChild(art);
    const floor = document.createElement("div"); floor.className = "hive3"; floor.setAttribute("aria-hidden", "true");
    for (let r = 0; r < 6; r++) for (let c = 0; c < 9; c++) { const h = document.createElement("b"); set(h, "--c", c); set(h, "--r", r); set(h, "--d", ((c + r * 1.7) * .18).toFixed(2) + "s"); if ((c * 7 + r * 3) % 11 === 0) h.className = "lit"; floor.appendChild(h); }
    stage.prepend(floor);
    tilt(art, 8);
  }
  document.querySelectorAll(".card, .ai-tile, .svc-row, .wk, .tile, .price, .plan, .tm, .post, .res, .step, .roi").forEach((el) => tilt(el, 9));
  // sections unfold in 3D as they arrive, one after another
  const items = [...document.querySelectorAll("main section:not(.hero) h2, main .sec-head p, main .card, main .ai-tile, main .svc-row, main .wk, main .tile, main .price, main .plan, main .tm, main .post, main .res, main .step, main .faq details, main .band, main .final, main .flow li")];
  items.forEach((el) => el.classList.add("r3"));
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    const sib = [...e.target.parentNode.children].filter((x) => x.classList.contains("r3")), i = Math.max(0, sib.indexOf(e.target));
    set(e.target, "--i", Math.min(i, 8)); e.target.classList.add("in3"); io.unobserve(e.target);
  }), { rootMargin: "0px 0px -8% 0px" });
  items.forEach((el) => io.observe(el));
  // the hero text drifts back in depth as the page scrolls
  const hero = document.querySelector(".hero, .page-hero");
  if (hero) { let q = false; addEventListener("scroll", () => { if (q) return; q = true; requestAnimationFrame(() => { q = false; const p = Math.min(1, scrollY / (hero.offsetHeight || 1)); set(hero, "--sp", p.toFixed(3)); }); }, { passive: true }); }
})();


/* Free guide form: name + email (phone optional) -> /api/leads as kind "guide", then the download button appears. */
(() => {
  document.querySelectorAll("form.guide-form").forEach((f) => {
    const started = Date.now();
    const err = (name, msg) => { const el = name === "consent" ? f.querySelector('[data-for="consent"]') : f.querySelector(`[name="${name}"]`)?.closest(".lf-field")?.querySelector(".lf-err"); if (el) el.textContent = msg || ""; const i = f.querySelector(`[name="${name}"]`); if (i && name !== "consent") i.setAttribute("aria-invalid", msg ? "true" : "false"); };
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      ["first_name", "email", "phone", "consent"].forEach((n) => err(n, ""));
      const top = f.querySelector(".form-err"); top.textContent = "";
      const v = (n) => (f.elements[n]?.value || "").trim();
      let bad = false;
      if (!v("first_name")) { err("first_name", "Please tell us your first name."); bad = true; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v("email"))) { err("email", "Please enter a valid email address."); bad = true; }
      if (!f.elements.consent.checked) { err("consent", "Please tick this box so we can send the guide."); bad = true; }
      if (bad) { f.querySelector('[aria-invalid="true"]')?.focus(); return; }
      const btn = f.querySelector('button[type="submit"]'); btn.disabled = true; btn.textContent = "Sending…";
      const data = { kind: "guide", first_name: v("first_name"), email: v("email"), phone: v("phone"), phone_country: "IN", consent: true,
        message: "Requested free guide: " + (f.dataset.title || f.dataset.guide), page: location.pathname.slice(0, 120), website: v("website"),
        elapsed_ms: Date.now() - started, form_id: "AH_FRM_004", source: window.__allyhiveSource || "" };
      const done = () => { btn.hidden = true; f.querySelector(".guide-done").hidden = false; f.querySelector(".guide-done a").focus(); };
      try {
        const r = await fetch("/api/leads", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data), credentials: "same-origin" });
        if (r.ok) { done(); return; }
        const j = await r.json().catch(() => ({}));
        if (j.field && ["first_name", "email", "phone"].includes(j.field)) err(j.field, j.detail || j.error || "Please check this.");
        else top.textContent = j.detail || j.error || "Something went wrong. Please try again, or WhatsApp us.";
      } catch (_) { top.textContent = "We couldn't reach our server. Please check your connection and try again."; }
      btn.disabled = false; btn.textContent = "Send me the guide";
    });
  });
})();
