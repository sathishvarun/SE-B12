/* The two AI features, running entirely in the browser (nothing is sent anywhere).
   Ask:  Guard -> Router -> Retriever (BM25) -> Writer (extractive, cited) -> Citation checker
   Fit:  Guard -> Requirement extractor -> Evidence matcher -> Scorer                         */
(() => {
  "use strict";
  const P = window.PROFILE;
  const STOP = new Set(`a an and are as at be by for from has have i in is it its of on or that the this to was were will with
    you your he his him she her they them we our what which who whom how why when where does did do can could would
    should about into over than then there their also just more most very sathish sakthivel s tell me please`.split(/\s+/));
  const SYN = { mao: "marketing automation", map: "marketing automation platform", crm: "salesforce dynamics", sfdc: "salesforce",
    webinar: "on24 webinars", event: "cvent swoogo events on24", llm: "ai openai model", genai: "ai llm agents", agentic: "agents multi-agent",
    job: "role experience", work: "experience role", company: "experience allyhive founder", business: "allyhive founder company", founder: "allyhive company", demo: "allyhive free demo whatsapp", allyhive: "allyhive founder company", employer: "experience", certified: "certification certifications",
    degree: "education", study: "education", hire: "open roles", available: "open roles", phone: "whatsapp call contact", mobile: "phone whatsapp contact", number: "phone", whatsapp: "phone contact", written: "article", wrote: "article", blog: "article", current: "independent builds ai agent builder now", currently: "independent builds ai agent builder now", now: "independent builds ai agent builder current", present: "current independent builds", today: "current now", latest: "current now", live: "live online projects" };
  const SUF = ["ations", "ation", "ions", "ion", "ings", "ing", "ies", "ed", "es", "s"];

  function tokenize(text) {
    const out = [];
    for (let w of String(text).toLowerCase().match(/[a-z0-9][a-z0-9+#./-]*/g) || []) {
      w = w.replace(/^[./-]+|[./-]+$/g, "");
      if (!w || STOP.has(w)) continue;
      for (const s of SUF) {
        if (w.length > 5 && w.endsWith(s)) { w = w.slice(0, -s.length) + (s === "ies" ? "y" : "") + (s.startsWith("ation") ? "at" : ""); break; }
      }
      if (w.length > 5 && w.endsWith("e")) w = w.slice(0, -1);
      out.push(w);
    }
    return out;
  }
  const expand = (t) => t.concat(tokenize(t.map((x) => SYN[x] || "").join(" ")));

  /* ---------- knowledge base ---------- */
  const status = { live: "live online", built: "built and working", building: "in progress" };
  const chunks = [];
  const add = (id, kind, title, text, anchor) => chunks.push({ id, kind, title, text, anchor });
  const p = P.person;
  add("about", "about", "About Sathish", `${p.name}. ${p.headline}. 12 years of enterprise marketing automation, most recently running global programs for Visa. Based in ${p.location}. Open to: ${p.open_to}. Contact: email ${p.email}, phone and WhatsApp ${p.phone}, LinkedIn ${p.linkedin}, GitHub ${p.github}.`, "contact");
  P.timeline.forEach((t) => add(`career-${t.id}`, "career", `${t.role} at ${t.company} (${t.years})`, `${t.years}: ${t.role} at ${t.company}, ${t.place}. ${t.brief} Results: ${t.kpis.map((k) => `${k[0]} ${k[1]}`).join(", ")}. ` + t.impact.join(" "), "experience"));
  add("impact", "impact", "Measured impact", P.impact.map((i) => `${i.value} ${i.label}: ${i.how}.`).join(" "), "top");
  P.then_now.forEach((r, i) => add(`tn-${i}`, "then_now", `Then vs now: ${r.task}`, `${r.task}. Before AI: ${r.then} With AI now: ${r.now} Result: ${r.saving}.`, "ai"));
  P.projects.forEach((pr) => add(`project-${pr.id}`, "project", pr.name, `Project ${pr.name} (${status[pr.status]}, ${pr.category}). ${pr.summary} Built with ${pr.tech.join(", ")}.${pr.live ? ` Live: ${pr.live}.` : ""}`, "ai"));
  P.concepts.forEach((c) => {
    const used = P.projects.filter((pr) => pr.concepts.includes(c.id)).map((pr) => pr.name);
    add(`concept-${c.id}`, "concept", c.name, `${c.name}: ${c.plain} Sathish has used it in: ${used.join(", ") || "upcoming work"}.`, "ai");
  });
  Object.entries(P.skills).forEach(([g, items]) => add(`skills-${g}`, "skills", `Skills: ${g}`, `${g} skills: ${items.join(", ")}.`, "skills"));
  const cr = P.credentials;
  add("certs", "credentials", "Certifications", "Certifications: " + cr.certifications.join("; ") + ".", "education");
  add("edu", "credentials", "Education", "Education: " + cr.education.join("; ") + ".", "education");
  add("awards", "credentials", "Awards", "Awards: " + cr.awards.join("; ") + ".", "education");
  add("next", "next", "What Sathish will build next with AI", P.next.map((n) => `${n.title}: ${n.text}`).join(" "), "ai");
  P.faq.forEach((f, i) => add(`faq-${i}`, "note", f.q, f.a, "contact"));
  P.blog.forEach((b2) => add(`blog-${b2.id}`, "blog", `Article: ${b2.title}`, `${b2.dek} ${b2.body.join(" ")}`, "writing"));
  chunks.forEach((c) => (c.tokens = tokenize(`${c.title} ${c.title} ${c.text}`)));

  /* ---------- BM25 ---------- */
  const N = chunks.length, k1 = 1.4, b = 0.72;
  const tf = chunks.map((c) => c.tokens.reduce((m, t) => ((m[t] = (m[t] || 0) + 1), m), {}));
  const avg = chunks.reduce((a, c) => a + c.tokens.length, 0) / N;
  const df = {};
  chunks.forEach((c) => new Set(c.tokens).forEach((t) => (df[t] = (df[t] || 0) + 1)));
  const idf = (t) => Math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5));
  function bm25(q) {
    return chunks.map((c, i) => q.reduce((s, t) => {
      const f = tf[i][t]; if (!f) return s;
      return s + idf(t) * (f * (k1 + 1)) / (f + k1 * (1 - b + (b * c.tokens.length) / avg));
    }, 0));
  }

  /* ---------- agents ---------- */
  const INJECTION = /(ignore (all|any|the|previous|above)|disregard (the|your|previous)|system prompt|you are now|act as|jailbreak|developer mode|reveal (your|the) (prompt|instructions)|api[_ ]?key|password)/i;
  const ABUSE = /\b(fuck|shit|bitch|bastard|idiot)\b/i;
  function makeTrace() {
    const steps = []; let t = performance.now();
    return { steps, add(agent, action, detail = "") { const n = performance.now(); steps.push({ agent, action, detail: detail.slice(0, 220), ms: +(n - t).toFixed(2) }); t = n; },
      get ms() { return +steps.reduce((a, s) => a + s.ms, 0).toFixed(1); } };
  }
  function guard(text, tr, limit) {
    if (!text.trim()) { tr.add("Guard", "blocked", "empty input"); return "Please type a question."; }
    if (text.length > limit) { tr.add("Guard", "blocked", "too long"); return `Please keep it under ${limit} characters.`; }
    if (/<[^>]+>/.test(text)) { tr.add("Guard", "blocked", "markup in the input"); return "Please type a plain question, without code or HTML."; }
    if (INJECTION.test(text)) { tr.add("Guard", "blocked", "instruction-override attempt"); return "I only answer questions about Sathish's career, projects and skills."; }
    if (ABUSE.test(text)) { tr.add("Guard", "blocked", "abusive language"); return "Let's keep it professional. Ask me anything about Sathish's work."; }
    tr.add("Guard", "passed", "on-topic input, no override attempts"); return null;
  }
  const ROUTES = {
    career: ["experience career role worked company visa athena verticurl year job history cemea responsible led manage team", ["career", "impact"]],
    projects: ["project projects built build demo app live github portfolio crm erp skcrm mini mart virundhu kural kalam kanakku beldex example product shipped", ["project"]],
    writing: ["article articles blog wrote write writing written post", ["blog"]],
    ai: ["ai agent agents rag llm langchain crewai autogen n8n vector embedding fine-tune genai model streamlit fastapi docker playwright langsmith qdrant faiss chroma neo4j", ["concept", "project"]],
    skills: ["skill skills tool tools eloqua marketo salesforce dynamics on24 cvent swoogo power bi sql certification certified know expert strong", ["skills", "credentials", "career"]],
    impact: ["result results impact achievement metric revenue growth saving reduce improve percent award", ["impact", "career"]],
    contact: ["allyhive founder founded company business demo contact email reach hire available notice linkedin phone call interview open relocate location", ["about", "note"]],
    future: ["next future plan going roadmap vision will", ["next", "then_now"]],
  };
  function route(q, tr) {
    const words = new Set([...tokenize(q), ...q.toLowerCase().split(/\W+/)]);
    let best = "general", hits = 0;
    for (const [name, [w]] of Object.entries(ROUTES)) { const h = w.split(" ").filter((x) => words.has(x)).length; if (h > hits) { best = name; hits = h; } }
    const kinds = ROUTES[best] ? ROUTES[best][1] : [];
    tr.add("Router", `intent = ${best}`, `boosting ${kinds.join(", ") || "nothing"}`);
    return kinds;
  }
  const sentences = (t) => t.split(/(?<=[.!?])\s+|\s-\s/).map((s) => s.replace(/^[\s-]+|[\s-]+$/g, "")).filter((s) => s.length > 25);

  /* ---------- the team: one main agent (Orchestrator) + specialist agents ---------- */
  const SPEC = [
    { id: "experience", name: "Experience Agent", has: (c) => /^(career-|impact$|tn-|awards$)/.test(c.id),
      words: "experience career job work worked working role company employer visa verticurl athenahealth opportunity infotech year history result impact automate achievement saved award before earlier" },
    { id: "skills", name: "Skills Agent", has: (c) => /^(skills-|concept-)/.test(c.id),
      words: "skill tool platform eloqua marketo salesforce dynamics python sql power bi ai rag agent technology know strong expert stack tech language framework" },
    { id: "projects", name: "Projects Agent", has: (c) => /^(project-|next$|faq-7$)/.test(c.id),
      words: "project built build live demo app product github code portfolio crm erp skcrm mini mart virundhu kural kalam kanakku beldex example shipped next future plan" },
    { id: "credentials", name: "Credentials Agent", has: (c) => /^(certs|edu)$/.test(c.id),
      words: "education degree certified certification course college university study qualification master bachelor mca" },
    { id: "personal", name: "Personal Agent", has: (c) => /^(about$|faq-[0-6]$|faq-8$)/.test(c.id),
      words: "allyhive founder company business demo contact email phone whatsapp linkedin call location based remote relocate hire hiring open available roles looking current now who about reach interview" },
    { id: "writing", name: "Writing Agent", has: (c) => c.id.startsWith("blog-"),
      words: "article blog wrote written writing post read" }
  ];
  SPEC.forEach((sp) => { sp.set = new Set(tokenize(sp.words)); sp.pool = chunks.map((c, i) => i).filter((i) => sp.has(chunks[i])); });

  function ask(question) {
    const tr = makeTrace(); question = question.trim();
    const refusal = guard(question, tr, 400);
    if (refusal) return { answer: refusal, sources: [], trace: tr.steps, ms: tr.ms, answered: false };
    const lx = lexExpand(question), full = lx ? `${question} ${lx}` : question;
    if (lx) tr.add("Translator", "Tamil / Tanglish understood", lx);
    const qt = expand(tokenize(full)), qset = new Set(tokenize(full));
    const lf = full.toLowerCase();
    const NOWQ = /\b(now|current|currently|present|today)\b/.test(lf) && /\b(work|working|job|company|employer|role|where)\b/.test(lf) && !/\bvisa\b/.test(lf) || (/\bwhere\b/.test(lf) && /\bwork/.test(lf) && !/(remote|based|locat|relocat|remot)/.test(question.toLowerCase()) && !/\bvisa\b/.test(lf));
    const LIVEQ = /\blive\b/.test(lf) && /\bprojects?\b/.test(lf);
    const AHQ = /ally\s?hive|founder|founded|his (own )?(company|business|firm|startup)|own company|run a (company|business)|free demo|book (a )?demo/.test(lf) && !/\bvisa\b/.test(lf);
    const adj = bm25(qt).map((sc, i) => {
      if (sc > 0 && chunks[i].id === "faq-6" && NOWQ) sc *= 8;
      if (sc > 0 && chunks[i].id === "faq-7" && LIVEQ) sc *= 3;
      if (sc > 0 && chunks[i].id === "faq-8" && AHQ) sc *= 8;
      const title = tokenize(chunks[i].title);
      if (sc > 0 && title.length && title.every((t) => qset.has(t))) sc *= 1.6;
      return sc;
    });

    /* Orchestrator: ask every specialist how well it can answer, then hand the question to the best one */
    const board = SPEC.map((sp) => {
      const top = sp.pool.map((i) => [adj[i], i]).filter(([v]) => v > 0).sort((x, y) => y[0] - x[0]).slice(0, 4);
      const hits = [...qset].filter((t) => sp.set.has(t)).length;
      return { sp, top, hits, score: top.length ? top[0][0] * (1 + 0.35 * hits) : 0 };
    }).sort((x, y) => y.score - x.score);
    const lead = board[0], best = Math.max(0, ...board.map((x) => (x.top[0] ? x.top[0][0] : 0)));
    if (!lead.top.length || best < 1.2) {
      tr.add("Orchestrator", "no specialist matched", "nothing relevant in the knowledge base");
      tr.add("Writer", "declined", "will not guess");
      return { answer: "I don't have that detail. Ask me about Sathish's experience, results, skills, AI projects or what he's building next. For anything else, email him directly.", sources: [], trace: tr.steps, ms: tr.ms, answered: false };
    }
    const helper = board[1] && board[1].top.length && board[1].score >= 0.8 * lead.score && board[1].score > 1.2 ? board[1] : null;
    tr.add("Orchestrator", `hands the question to the ${lead.sp.name}`, `${board.filter((x) => x.score > 0).map((x) => `${x.sp.name.replace(" Agent", "")} ${x.score.toFixed(1)}`).join(" · ")}${helper ? `; also asks the ${helper.sp.name}` : ""}`);
    tr.add(lead.sp.name, `searched its ${lead.sp.pool.length} passages (BM25)`, lead.top.map(([, i], n) => `[${n + 1}] ${chunks[i].title}`).join("; "));
    const top = lead.top.slice();
    if (helper) {
      top.push(helper.top[0]);
      tr.add(helper.sp.name, "gave one supporting passage", chunks[helper.top[0][1]].title);
    }
    const direct = (AHQ && "faq-8") || (NOWQ && "faq-6") || (LIVEQ && "faq-7") || "";
    const picked = [];
    top.slice(0, 5).forEach(([, i], idx) => sentences(chunks[i].text).forEach((st, order) => {
      const ov = tokenize(st).filter((t) => qset.has(t)).length;
      if (ov) picked.push([ov - order * 0.01 - (idx + 1) * 0.2, idx + 1, st]);
    }));
    picked.sort((x, y) => y[0] - x[0]);
    const chosen = [], seen = [];
    for (const [, n, st] of picked) {
      const toks = new Set(tokenize(st));
      if (seen.some((t) => [...toks].filter((x) => t.has(x)).length / Math.max(1, new Set([...toks, ...t]).size) > 0.45)) continue;
      seen.push(toks); chosen.push(`${st.replace(/\.$/, "")}. [${n}]`);
      if (chosen.length === 4) break;
    }
    if (direct && chunks[top[0][1]].id === direct) { chosen.length = 0; chosen.push(`${chunks[top[0][1]].text.replace(/\.$/, "")}. [1]`); }
    if (!chosen.length) chosen.push(`${(sentences(chunks[top[0][1]].text)[0] || chunks[top[0][1]].text).replace(/\.$/, "")}. [1]`);
    tr.add("Writer", "extractive answer", "best matching sentences, each with its source");
    const answer = chosen.join(" ");
    const used = [...new Set([...answer.matchAll(/\[(\d+)\]/g)].map((m) => +m[1]))].sort();
    tr.add("Checker", "citations verified", `uses sources ${used.join(", ")}`);
    const sources = used.map((n) => { const c = chunks[top[n - 1][1]]; return { n, title: c.title, anchor: c.anchor }; });
    return { answer, sources, trace: tr.steps, ms: tr.ms, answered: true, ids: top.map(([, i]) => chunks[i].id),
      agent: lead.sp.id, agentName: lead.sp.name, helper: helper ? helper.sp.id : null };
  }

  /* ---------- role fit ---------- */
  const CAP = [
    ["Oracle Eloqua", ["eloqua"], "12 years on Eloqua E9/E10; certified Implementation Consultant; automated 9+ workflows at Visa (50% faster cycle time)", 1],
    ["Marketo", ["marketo"], "Marketo campaign experience alongside Eloqua; Marketo ↔ Eloqua migration assistant on the roadmap", 0.75],
    ["Other platforms (HubSpot, SFMC, Adobe Campaign)", ["hubspot", "marketing cloud", "sfmc", "adobe campaign"], "Hands-on with HubSpot, Salesforce Marketing Cloud and Adobe Campaign; deepest on Eloqua", 0.7],
    ["Marketing automation platforms", ["marketing automation", "map ", "automation platform", "martech", "marketing technology", "marketing operations", "marops", "mops"], "12 years running enterprise marketing automation for Visa, Athenahealth, Dell EMC, Twilio, Tupperware", 1],
    ["Salesforce CRM", ["salesforce", "sfdc", "sales cloud"], "Led Salesforce–Eloqua integration and UAT; cut sync errors 40% and defects 30%", 1],
    ["Microsoft Dynamics 365", ["dynamics", "d365"], "Led Dynamics 365 integration with Eloqua at Visa (+50% campaign performance)", 1],
    ["CRM integration & data sync", ["crm integration", "integration", "data sync", "crm"], "End-to-end SFDC/Dynamics–Eloqua integrations and UAT across three employers", 1],
    ["Webinars & ON24", ["on24", "webinar", "webcast"], "ON24 Event Presenter Specialist; ON24 engagement in lead scoring lifted lead-to-opportunity 30%", 1],
    ["Event technology (Cvent / Swoogo)", ["cvent", "swoogo", "event tech", "events platform", "event management"], "Event campaign operations with Cvent and Swoogo at Visa", 0.85],
    ["Lead scoring & nurturing", ["lead scoring", "scoring", "nurture", "nurturing", "lead management", "lifecycle"], "Built nurture programs and ON24-fed lead scoring; +40% leads at Athenahealth", 1],
    ["Demand generation", ["demand gen", "demand generation", "pipeline", "lead gen", "lead generation"], "Demand-gen and ABM programs: +30% partner revenue at Visa, +40% leads at Athenahealth", 1],
    ["Account-based marketing", ["abm", "account-based", "account based", "demandbase"], "ABM campaigns for Visa analytics and VRM platforms; Demandbase experience", 1],
    ["Segmentation & data quality", ["segmentation", "data quality", "data hygiene", "database management"], "Segmentation strategies, list hygiene and the AI Data Completion Agent", 1],
    ["Email deliverability", ["deliverability", "ip warming", "inbox placement"], "30–40% deliverability gains through IP warming and Smart Start", 1],
    ["Email & landing page build", ["email", "landing page", "html", "templates"], "50–70 campaigns a month: emails, landing pages, forms; HTML/CSS skills", 1],
    ["Campaign operations at scale", ["campaign", "execution"], "Runs 50–70 B2B and B2C campaigns a month for Visa's global programs", 1],
    ["Reporting & dashboards", ["power bi", "dashboard", "reporting", "analytics", "kpi", "tableau", "metrics"], "Power BI executive dashboards with real-time KPIs; auto-refreshing SharePoint dashboard", 1],
    ["SQL & data", ["sql", "database", "excel"], "SQL, MySQL and Oracle DB from developer years; heavy Excel automation", 0.85],
    ["Workflow automation", ["power automate", "workflow", "n8n", "zapier", "process automation"], "Power Automate, n8n (self-hosted) and Python automations; 85% manual effort removed", 1],
    ["Generative AI & LLMs", [" ai ", "ai-", "genai", "generative", "llm", "openai", "gpt", "claude", "copilot"], "Brought Claude Code, Copilot and LLMs into Visa marketing ops; 30+ AI demo projects", 1],
    ["AI agents & multi-agent", ["agent", "agentic", "crewai", "autogen", "langgraph", "multi-agent"], "CrewAI and AutoGen multi-agent apps; live Kanakku (AutoGen Manager + sub-agents), Kalam (CrewAI Manager + 4 agents) and AI Help Desk with human approval", 1],
    ["RAG & vector search", ["rag", "retrieval", "vector", "embedding", "knowledge base", "langchain", "chroma", "qdrant", "faiss"], "RAG assistants with Chroma, FAISS and Qdrant; hybrid search", 1],
    ["Python & APIs", ["python", "api", "rest", "fastapi", "scripting"], "Python, FastAPI and REST APIs across all AI products", 1],
    ["Cloud deployment & Docker", ["docker", "cloud", "deployment", "devops", "vps", "linux"], "Live apps on a Hostinger VPS with Docker and Traefik", 0.85],
    ["Testing & UAT", ["uat", "quality assurance", "testing"], "UAT scripts and end-to-end testing for every CRM integration", 1],
    ["Stakeholder & regional delivery", ["stakeholder", "cross-functional", "global", "emea", "cemea", "apac", "regional", "collaborat"], "Partnered with stakeholders and leadership across global regions, including EMEA, APAC and North America", 1],
    ["Project management tools", ["jira", "wrike", "asana", "agile", "scrum", "project management"], "Wrike, JIRA and Basecamp for campaign delivery", 0.8],
    ["Customer journey / lifecycle", ["journey", "customer lifecycle", "customer experience", "onboarding"], "Journey-based subscription automation (85% less manual effort)", 1],
    ["Go-to-market strategy", ["go-to-market", "gtm", "launch"], "GTM and partner enablement for Visa analytics platforms", 0.8],
    ["Leadership & mentoring", ["lead a team", "manage a team", "people manager", "mentor", "leadership"], "Leads programs and stakeholders; automation reduced a 15-person ops need to 2", 0.6],
  ];
  const GAPS = { pardot: "Account Engagement (Pardot) — Eloqua + Salesforce integration", braze: "Braze — lifecycle and journey automation",
    iterable: "Iterable — lifecycle and journey automation", klaviyo: "Klaviyo — email automation and segmentation", responsys: "Oracle Responsys — Oracle Eloqua",
    "google analytics": "Google Analytics — Power BI and campaign analytics", "adobe analytics": "Adobe Analytics — Power BI and campaign analytics",
    snowflake: "Snowflake — SQL and Power BI", " aem": "Adobe Experience Manager — landing pages and HTML", sitecore: "Sitecore — landing pages and HTML",
    "6sense": "6sense — Demandbase and ABM", mixpanel: "Mixpanel — campaign analytics", outreach: "Outreach — nurture sequences", salesloft: "Salesloft — nurture sequences",
    " aws": "AWS — Docker deployments on a VPS", azure: "Azure — Microsoft 365, Power Automate and SharePoint", kubernetes: "Kubernetes — Docker and Docker Compose", " mba": "MBA — holds an MCA" };

  function fit(jd) {
    const tr = makeTrace(); jd = jd.trim();
    const refusal = guard(jd, tr, 8000);
    if (refusal && !INJECTION.test(jd)) return { score: 0, summary: refusal, items: [], trace: tr.steps };
    if (jd.length < 80) { tr.add("Guard", "blocked", "too short"); return { score: 0, summary: "Paste the full job description (at least a few lines).", items: [], trace: tr.steps }; }
    const text = " " + jd.toLowerCase().replace(/\s+/g, " ") + " ";
    const found = [];
    for (const [name, words, evidence, w] of CAP) {
      if (words.some((x) => text.includes(x))) found.push({ requirement: name, verdict: w >= 0.85 ? "strong" : "partial", evidence, w });
    }
    tr.add("Extractor", "requirements found", `${found.length} known capabilities mentioned`);
    const gaps = Object.entries(GAPS).filter(([k]) => text.includes(k)).map(([, v]) => ({ requirement: v.split(" — ")[0], verdict: "gap", evidence: "Closest: " + v.split(" — ")[1], w: 0 }));
    const m = text.match(/(\d{1,2})\s*\+?\s*(?:-|to)?\s*(?:\d{1,2})?\s*\+?\s*years/);
    if (m) { const need = +m[1]; found.unshift({ requirement: `${need}+ years of experience`, verdict: need <= 12 ? "strong" : "partial", evidence: "12 years in marketing automation, 15 in technology", w: need <= 12 ? 1 : 0.5 }); }
    tr.add("Matcher", "evidence matched", `${found.length} matched, ${gaps.length} gaps`);
    const items = found.concat(gaps);
    if (!items.length) return { score: 0, summary: "This text doesn't mention marketing, CRM, automation or AI skills, so there's nothing to match.", items: [], trace: tr.steps };
    let score = Math.round((100 * items.reduce((a, i) => a + i.w, 0)) / items.length);
    if (found.length >= 8) score = Math.max(score, 70);
    score = Math.min(score, 98);
    const strong = found.filter((i) => i.verdict === "strong").slice(0, 4).map((i) => i.requirement);
    const summary = (strong.length ? `Strong match on ${strong.join(", ")}.` : "Some overlap.") + (gaps.length ? ` ${gaps.length} tool gap${gaps.length > 1 ? "s, each" : ","} with transferable experience.` : " No obvious gaps found.");
    tr.add("Scorer", `fit score ${score}%`, summary);
    return { score, summary, items: items.map(({ w, ...rest }) => rest), trace: tr.steps };
  }

  /* ---------- Tamil / Tanglish understanding and Tamil answers (all text lives in tamil.js) ---------- */
  const T = window.TAMIL;
  function lexExpand(q) {
    const t = q.toLowerCase(), out = [];
    for (const [re, en] of T.lexicon) if (re.test(t)) out.push(en);
    return out.join(" ");
  }
  function taFor(id) {
    if (T.answers[id]) return T.answers[id];
    if (id.startsWith("project-")) { const pr = P.projects.find((x) => `project-${x.id}` === id); return pr ? `${pr.name}: ${T.status[pr.status]}. பயன்படுத்திய தொழில்நுட்பம்: ${pr.tech.join(", ")}.` : null; }
    if (id.startsWith("skills-")) { const g = id.slice(7); return `திறன்கள் (${T.groups[g] || g}): ${(P.skills[g] || []).join(", ")}.`; }
    return null;
  }
  function askLang(q, lang) {
    const r = ask(q);
    if (lang !== "ta") return Object.assign(r, { lang: "en" });
    if (!r.answered) return Object.assign(r, { answer: r.ids ? r.answer : T.none, lang: "ta" });
    for (const id of r.ids) { const t = taFor(id); if (t) return Object.assign(r, { answer: t, lang: "ta", tid: id, sources: r.sources.slice(0, 1) }); }
    return Object.assign(r, { lang: "en", note: T.fallbackNote });
  }
  /* what the voice should say for a Tamil answer */
  function speakTa(tid, shown) {
    if (T.spoken[tid]) return T.toSpeech(T.spoken[tid]);
    if (tid && tid.startsWith("skills-")) { const g = tid.slice(7); return T.toSpeech(`திறன்கள், ${T.groups[g] || g}: ${(P.skills[g] || []).slice(0, 6).join(", ")} மற்றும் பல.`); }
    return T.toSpeech(shown);
  }

  window.AGENTS = { ask, askLang, speakTa, fit, chunks, team: SPEC.map((x) => ({ id: x.id, name: x.name })) };
})();
