// Kanakku app — user and admin screens. All user text is escaped before it is shown.
(function () {
  "use strict";
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const view = $("#view");
  let ME = null;
  let FILES = [];
  let pollTimer = null;

  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const inr = (n) => (typeof n === "number" ? n.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : esc(n));
  const when = (ts) => (ts ? new Date(ts * 1000).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");
  const size = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");

  async function api(url, opts) {
    opts = opts || {};
    const headers = opts.body instanceof FormData ? {} : { "Content-Type": "application/json" };
    if (opts.method && opts.method !== "GET") headers["X-CSRF-Token"] = ME ? ME.csrf : "";
    const r = await fetch(url, { credentials: "same-origin", ...opts, headers,
      body: opts.body instanceof FormData ? opts.body : opts.body ? JSON.stringify(opts.body) : undefined });
    if (r.status === 401) { location.href = "/signin"; throw new Error("Please sign in."); }
    let j = null; try { j = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error((j && j.error) || "Something went wrong.");
    return j;
  }
  const post = (u, b) => api(u, { method: "POST", body: b || {} });

  function toast(text, ok) {
    const t = document.createElement("div");
    t.className = "msg " + (ok ? "ok" : "err");
    t.setAttribute("role", "status");
    t.textContent = text;
    t.style.position = "fixed"; t.style.left = "50%"; t.style.top = "14px"; t.style.transform = "translateX(-50%)";
    t.style.zIndex = "70"; t.style.maxWidth = "90vw"; t.style.boxShadow = "0 8px 24px -10px rgba(0,0,0,.4)";
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 4200);
  }

  function confirmBox(title, text, typed) {
    return new Promise((resolve) => {
      const bg = document.createElement("div");
      bg.className = "modal-bg";
      bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><h3>${esc(title)}</h3><p>${esc(text)}</p>
        ${typed ? `<label>Type <b>${esc(typed)}</b> to confirm</label><input type="text" id="cfType">` : ""}
        <div class="cta-row"><button class="btn danger" id="cfYes">Yes, continue</button><button class="btn ghost" id="cfNo">Cancel</button></div></div>`;
      document.body.appendChild(bg);
      const done = (v) => { bg.remove(); resolve(v); };
      $("#cfNo", bg).onclick = () => done(null);
      $("#cfYes", bg).onclick = () => { if (typed && $("#cfType", bg).value.trim() !== typed) { $("#cfType", bg).focus(); return; } done(typed ? $("#cfType", bg).value.trim() : true); };
      (typed ? $("#cfType", bg) : $("#cfYes", bg)).focus();
    });
  }

  // ---------- router ----------
  const VIEWS = {};
  function go(name, arg) {
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    if (name.startsWith("a-") && (!ME || ME.role !== "admin")) name = "ask";
    if (!VIEWS[name]) name = "home";
    $$(".nav-btn[data-view]").forEach((b) => b.classList.toggle("on", b.dataset.view === name));
    $("#side").classList.remove("open"); $("#menuBtn").textContent = "☰";
    history.replaceState(null, "", "#" + name + (arg ? "/" + arg : ""));
    view.innerHTML = '<p class="hint"><span class="spinner"></span> Loading…</p>';
    VIEWS[name](arg).catch((e) => { view.innerHTML = `<div class="msg err">${esc(e.message)}</div>`; });
    view.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  $$(".nav-btn[data-view]").forEach((b) => (b.onclick = () => go(b.dataset.view)));
  $("#menuBtn").onclick = () => { const o = $("#side").classList.toggle("open"); $("#menuBtn").textContent = o ? "×" : "☰"; $("#menuBtn").setAttribute("aria-label", o ? "Close menu" : "Open menu"); };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { $("#side").classList.remove("open"); $("#menuBtn").textContent = "☰"; $("#helpPanel").classList.add("hidden"); } });
  async function signOut() { try { await post("/api/auth/logout"); } catch (e) {} location.href = "/"; }
  $("#signOut").onclick = signOut; $("#topOut").onclick = signOut;

  function flow(step) {
    const names = ["Upload", "Ask", "Answer", "History"];
    return `<div class="flow" aria-label="Steps">${names.map((n, i) => `<span class="${i === step ? "on" : ""}">${i + 1}. ${n}</span>`).join("")}</div>`;
  }
  function head(title, sub, right) {
    return `<div class="page-head"><div><h1>${esc(title)}</h1>${sub ? `<p>${esc(sub)}</p>` : ""}</div>${right || ""}</div>`;
  }
  async function loadFiles() { FILES = await api("/api/files"); return FILES; }

  // ---------- question cards ----------
  function cardsFor(file) {
    const cols = (file ? file.columns : []).map((c) => c.name.toLowerCase());
    const has = (k) => cols.some((c) => c.includes(k));
    if (has("expiry")) return [
      "Which medicines expire in the next 60 days, and what is their stock value at MRP?",
      "அடுத்த 60 நாளில் காலாவதியாகும் மருந்துகளின் மொத்த மதிப்பு என்ன?",
      "Which items have not sold in the last 90 days?",
      "Stock value by distributor, highest first",
    ];
    if (has("amount") || has("sales") || has("total")) return [
      "Top 5 items by sales amount in the last month of data",
      "Monthly sales total with a chart",
      "What share of sales came from each payment mode?",
      "கடந்த மாதம் அதிகம் விற்ற 5 பொருட்கள் எவை?",
      "Which items stopped selling in the last 90 days?",
    ];
    return ["How many rows are there, and what do the columns contain?", "Show the 10 largest values in the main number column"];
  }

  // ---------- ASK ----------
  VIEWS.ask = async (fileArg) => {
    await loadFiles();
    if (false) {
      view.innerHTML = head("Ask a question") + flow(0) + `<div class="card empty"><b>Upload a file first</b>
        <p>Kanakku answers questions about your own sales, stock or accounts file.</p>
        <button class="btn brick" id="goUp">Upload a file</button></div>`;
      $("#goUp").onclick = () => go("upload");
      return;
    }
    const sel = FILES.find((f) => String(f.id) === String(fileArg)) || (fileArg === "books" || !FILES.length ? { id: "books" } : FILES[0]);
    view.innerHTML = head("Ask Kanakku", "Ask about all your books or about an uploaded file, in Tamil or English.") +
      (ME.ai_ready ? "" : `<div class="banner">The OpenAI API key hasn't been added yet, so questions can't run. ${ME.role === "admin" ? "Add OPENAI_API_KEY to .env and restart." : "Please tell the admin."}</div>`) +
      `<div class="card ask-box">
        <div><label for="fileSel">Which file?</label>
        <select id="fileSel"><option value="books" ${sel.id === "books" ? "selected" : ""}>All my books (UPI, petty cash, credit, loans, chits)</option>${FILES.map((f) => `<option value="${f.id}" ${f.id === sel.id ? "selected" : ""}>${esc(f.name)} · ${f.rows.toLocaleString("en-IN")} rows</option>`).join("")}</select></div>
        <div><label for="qText">Your question</label>
        <textarea id="qText" maxlength="500" placeholder="e.g. Top 5 items by sales last month"></textarea>
        <div class="qcards" id="qcards"></div></div>
        <div><button class="btn brick" id="askBtn">Ask the team</button> <span class="hint">Usually 20–60 seconds.</span></div>
        <p class="hint">Only column names and 5 sample rows (phone numbers and emails masked) are sent to the AI. The full file stays on our server.</p>
      </div><div id="runArea"></div>`;
    const drawCards = () => {
      const f = FILES.find((x) => String(x.id) === $("#fileSel").value);
      $("#qcards").innerHTML = ($("#fileSel").value === "books" ? BOOK_Q : cardsFor(f)).map((q) => `<button type="button" class="qcard">${esc(q)}</button>`).join("");
      $$(".qcard").forEach((b) => (b.onclick = () => { $("#qText").value = b.textContent; $("#qText").focus(); }));
    };
    $("#fileSel").onchange = drawCards; drawCards();
    $("#askBtn").onclick = async () => {
      const q = $("#qText").value.trim();
      if (q.length < 4) { toast("Please type a question."); return; }
      $("#askBtn").disabled = true;
      try {
        if ($("#fileSel").value === "books") { const r = await post("/api/money/ask", { question: q }); go("history", r.id); return; }
        const r = await post("/api/ask", { file_id: Number($("#fileSel").value), question: q });
        watchRun(r.id, $("#runArea"), () => { $("#askBtn").disabled = false; });
      } catch (e) { toast(e.message); $("#askBtn").disabled = false; }
    };
  };

  function watchRun(id, area, onEnd) {
    async function tick() {
      let r;
      try { r = await api("/api/runs/" + id); } catch (e) { area.innerHTML = `<div class="msg err">${esc(e.message)}</div>`; onEnd && onEnd(); return; }
      renderRun(r, area);
      if (r.status === "queued" || r.status === "running") pollTimer = setTimeout(tick, 1200);
      else { onEnd && onEnd(); area.scrollIntoView({ behavior: "smooth", block: "start" }); }
    }
    tick();
  }

  function stepsHtml(steps) {
    return `<div class="progress">${steps.map((s) => `<div class="pstep ${esc(s.kind)}"><span class="ag">${esc(s.agent)}</span><span>${esc(s.text)}</span></div>`).join("")}</div>`;
  }

  function tableHtml(res) {
    if (!res) return "";
    if (res.kind === "value") return "";
    const numCols = res.columns.map((_, i) => res.rows.length && res.rows.every((r) => r[i] == null || typeof r[i] === "number"));
    return `<div class="table-wrap"><table><thead><tr>${res.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>
      ${res.rows.map((r) => `<tr>${r.map((v, i) => `<td class="${numCols[i] ? "num" : ""}">${typeof v === "number" ? inr(v) : esc(v)}</td>`).join("")}</tr>`).join("")}
      </tbody></table></div>${res.total_rows > res.rows.length ? `<p class="hint">Showing ${res.rows.length} of ${res.total_rows} rows. Download Excel for all.</p>` : ""}`;
  }

  function chartSvg(ch) {
    if (!ch || !ch.labels || !ch.labels.length) return null;
    const NS = "http://www.w3.org/2000/svg";
    const n = ch.labels.length, rowH = 30, labelW = 150, w = 640, h = n * rowH + 30;
    const max = Math.max(...ch.values.map((v) => Math.abs(v)), 1);
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", ch.title || "Bar chart");
    const colors = ["#5B4632", "#C8792C", "#171717"];
    ch.labels.forEach((lab, i) => {
      const y = 10 + i * rowH, bw = Math.max(2, (Math.abs(ch.values[i]) / max) * (w - labelW - 110));
      const t = document.createElementNS(NS, "text");
      t.setAttribute("x", labelW - 8); t.setAttribute("y", y + 18); t.setAttribute("text-anchor", "end");
      t.textContent = lab.length > 22 ? lab.slice(0, 21) + "…" : lab; svg.appendChild(t);
      const r = document.createElementNS(NS, "rect");
      r.setAttribute("x", labelW); r.setAttribute("y", y + 4); r.setAttribute("width", bw); r.setAttribute("height", rowH - 10);
      r.setAttribute("rx", 4); r.setAttribute("fill", colors[i % 3]); svg.appendChild(r);
      const v = document.createElementNS(NS, "text");
      v.setAttribute("x", labelW + bw + 6); v.setAttribute("y", y + 18); v.textContent = ch.values[i].toLocaleString("en-IN", { maximumFractionDigits: 1 });
      svg.appendChild(v);
    });
    return svg;
  }

  function renderRun(r, area) {
    const running = r.status === "queued" || r.status === "running";
    const a = r.answer;
    let html = `<div class="card"><div class="page-head"><div><p class="hint">${esc(r.file_name || "file deleted")} · ${when(r.created_at)}</p>
      <h2>${esc(r.question)}</h2></div><div>${badge(r)}</div></div>`;
    if (running) html += `<p><span class="spinner"></span> The team is working on it…</p>` + stepsHtml(r.steps);
    else if (r.status === "failed") html += `<div class="msg err">${esc(r.error || "This question couldn't be answered.")}</div>
      <details class="how"><summary>What the agents tried</summary>${stepsHtml(r.steps)}</details>`;
    else if (a && a.kind === "money_report") {
      const sec = (t, list) => (list && list.length ? `<div class="report-sec"><h4>${esc(t)}</h4><ul>${list.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : "");
      html += `<p class="answer-text">${esc(a.text)}</p>` + sec("Where your money went", a.spending) + sec("Money in", a.income) + sec("Petty cash", a.cash) + sec("Credit book", a.credit) + sec("Loans and chits", a.loans) +
        sec("Ways to save next month", a.save) + sec("Watch out", a.watch) + `<div class="chart" id="chartBox"></div>` +
        `<details class="how"><summary>How this report was made</summary><ol>${(a.how || []).map((s) => `<li>${esc(s)}</li>`).join("")}</ol></details>
        <details class="how"><summary>Agent conversation</summary>${stepsHtml(r.steps)}</details>
        <div class="cta-row"><button class="btn ghost small" id="again">Back to My money</button></div>`;
    }
    else if (a) {
      const res = a.result || {};
      html += `<p class="answer-text">${esc(a.text)}</p>`;
      if (res.kind === "value") html += `<p class="big-num">${typeof res.value === "number" ? inr(res.value) : esc(res.value)}</p>`;
      html += `<div class="chart" id="chartBox"></div>` + tableHtml(res);
      html += `<details class="how" open><summary>How we calculated this</summary><ol>${(a.how || []).map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
        <p class="hint">${a.self_corrections ? `The team found and fixed ${a.self_corrections} problem${a.self_corrections > 1 ? "s" : ""} before answering.` : "Correct on the first try."} The Reviewer approved the result.</p></details>
        <details class="how"><summary>Agent conversation</summary>${stepsHtml(r.steps)}</details>`;
      html += `<div class="cta-row"><a class="btn small" href="/api/runs/${r.id}/excel">Download Excel</a>
        <button class="btn ghost small" id="again">Ask another question</button></div>`;
    }
    html += "</div>";
    area.innerHTML = html;
    if (a && a.chart) { const s = chartSvg(a.chart); if (s) $("#chartBox", area).appendChild(s); }
    const again = $("#again", area); if (again) again.onclick = () => (r.kind && r.kind !== "question" ? go("money") : go("ask", r.file_id || ""));
  }

  function badge(r) {
    if (r.status === "done" && r.kind === "money_report") return `<span class="badge rev">Money report ✔</span>`;
    if (r.status === "done") return `<span class="badge rev">Reviewed ✔</span>${r.retries ? ` <span class="badge fix">${r.retries} self-fix${r.retries > 1 ? "es" : ""}</span>` : ""}`;
    if (r.status === "failed") return `<span class="badge fail">Couldn't answer</span>`;
    return `<span class="badge run">Working…</span>`;
  }

  // ---------- UPLOAD ----------
  VIEWS.upload = async () => {
    await loadFiles();
    view.innerHTML = head("Upload data", `CSV or Excel (.xlsx), up to ${ME.settings.max_upload_mb} MB. Files are deleted automatically after ${ME.settings.retention_days} days.`) + flow(0) +
      `<div class="card"><label class="drop" id="drop" for="fileIn"><b>Drop your file here or tap to choose</b>
        <span class="hint">Exports from Tally, Marg, GoFrugal or any spreadsheet. The first row should have column names.</span></label>
        <input id="fileIn" type="file" accept=".csv,.xlsx" class="sr"><div id="upMsg"></div></div>
        <div class="card"><h3>Your files</h3><div class="rowlist" id="fileList"></div><div id="previewBox"></div></div>`;
    drawFiles();
    const drop = $("#drop");
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); });
    $("#fileIn").onchange = (e) => { if (e.target.files[0]) send(e.target.files[0]); };
    async function send(file) {
      $("#upMsg").innerHTML = `<p><span class="spinner"></span> Checking ${esc(file.name)}…</p>`;
      const fd = new FormData(); fd.append("file", file);
      try {
        const f = await api("/api/files", { method: "POST", body: fd });
        $("#upMsg").innerHTML = `<div class="msg ok">${esc(f.name)} is ready: ${f.rows.toLocaleString("en-IN")} rows, ${f.cols} columns. Check the preview, then ask.</div>`;
        await loadFiles(); drawFiles(); preview(f.id);
      } catch (e) { $("#upMsg").innerHTML = `<div class="msg err">${esc(e.message)}</div>`; }
      $("#fileIn").value = "";
    }
  };
  function drawFiles() {
    const list = $("#fileList");
    if (!FILES.length) { list.innerHTML = `<div class="empty"><b>No files yet</b>Upload your first file above.</div>`; return; }
    list.innerHTML = FILES.map((f) => `<div class="lrow"><div><div class="t">${esc(f.name)}</div>
      <div class="m">${f.rows.toLocaleString("en-IN")} rows · ${f.cols} columns · ${size(f.size)} · added ${when(f.created_at)}</div></div>
      <div class="acts"><button class="btn small brick" data-ask="${f.id}">Ask about this</button><button class="btn small ghost" data-prev="${f.id}">Preview</button>
      <button class="btn small danger" data-del="${f.id}">Delete</button></div></div>`).join("");
    $$("[data-ask]").forEach((b) => (b.onclick = () => go("ask", b.dataset.ask)));
    $$("[data-prev]").forEach((b) => (b.onclick = () => preview(b.dataset.prev)));
    $$("[data-del]").forEach((b) => (b.onclick = async () => {
      if (!(await confirmBox("Delete this file?", "The file is removed from our server for good. Past answers stay in History."))) return;
      try { await api("/api/files/" + b.dataset.del, { method: "DELETE" }); toast("File deleted.", true); await loadFiles(); drawFiles(); $("#previewBox").innerHTML = ""; }
      catch (e) { toast(e.message); }
    }));
  }
  async function preview(id) {
    const box = $("#previewBox");
    box.innerHTML = `<p class="hint"><span class="spinner"></span> Loading preview…</p>`;
    try {
      const p = await api(`/api/files/${id}/preview`);
      const f = FILES.find((x) => String(x.id) === String(id));
      box.innerHTML = `<h3 class="mt">Preview: first ${p.rows.length} rows</h3>` +
        tableHtml({ kind: "table", columns: p.columns, rows: p.rows, total_rows: p.rows.length }) +
        (f ? `<p class="hint">Columns: ${f.columns.map((c) => `${esc(c.name)} (${esc(c.type)})`).join(", ")}</p>` : "");
    } catch (e) { box.innerHTML = `<div class="msg err">${esc(e.message)}</div>`; }
  }

  // ---------- HISTORY ----------
  VIEWS.history = async (runId) => {
    if (runId) {
      view.innerHTML = head("Answer") + flow(2) + `<div id="runArea"></div><button class="btn ghost small" id="back">← All questions</button>`;
      $("#back").onclick = () => go("history");
      watchRun(runId, $("#runArea"));
      return;
    }
    const runs = await api("/api/runs");
    view.innerHTML = head("History", "Every question you asked, newest first.") + flow(3) + `<div class="card"><div class="rowlist" id="runList"></div></div>`;
    const list = $("#runList");
    if (!runs.length) { list.innerHTML = `<div class="empty"><b>No questions yet</b>Your questions and answers will be listed here.</div>`; return; }
    list.innerHTML = runs.map((r) => `<div class="lrow"><div><div class="t">${esc(r.question)}</div>
      <div class="m">${esc(r.kind && r.kind !== "question" ? "My money" : r.file_name || "file deleted")} · ${when(r.created_at)}</div></div>
      <div class="acts">${badge(r)} <button class="btn small" data-open="${r.id}">Open</button>
      ${r.file_id || (r.kind && r.kind !== "question") ? `<button class="btn small ghost" data-rerun="${r.id}">Re-run</button>` : ""}
      <button class="btn small danger" data-delrun="${r.id}" aria-label="Delete">Delete</button></div></div>`).join("");
    $$("[data-open]").forEach((b) => (b.onclick = () => go("history", b.dataset.open)));
    $$("[data-rerun]").forEach((b) => (b.onclick = async () => { try { const r = await post(`/api/runs/${b.dataset.rerun}/rerun`); go("history", r.id); } catch (e) { toast(e.message); } }));
    $$("[data-delrun]").forEach((b) => (b.onclick = async () => {
      if (!(await confirmBox("Delete this question?", "The question and its answer are removed for good."))) return;
      try { await api("/api/runs/" + b.dataset.delrun, { method: "DELETE" }); go("history"); } catch (e) { toast(e.message); }
    }));
  };

  // ---------- ACCOUNT ----------
  VIEWS.account = async () => {
    const helps = await api("/api/help/mine");
    view.innerHTML = head("My account", ME.email) +
      (ME.must_change_pw ? `<div class="banner">The admin set a temporary password for you. Please choose a new one below.</div>` : "") +
      `<div class="grid2"><div class="card"><h3>Profile</h3>
        <label for="pName">Name</label><input id="pName" type="text" maxlength="80" value="${esc(ME.name)}">
        <label for="pBiz">Business</label><input id="pBiz" type="text" maxlength="120" value="${esc(ME.business)}">
        <label for="pCity">City</label><input id="pCity" type="text" maxlength="80" value="${esc(ME.city)}">
        <p class="mt"><button class="btn small" id="saveProfile">Save profile</button></p></div>
      <div class="card"><h3>Password</h3>
        ${ME.demo ? `<p class="hint">The demo account's password can't be changed.</p>` : `
        <label for="cur">Current password ${ME.google ? '<span class="hint">(leave empty if you only use Google)</span>' : ""}</label><input id="cur" type="password" autocomplete="current-password">
        <label for="nw">New password</label><input id="nw" type="password" autocomplete="new-password">
        <p class="hint">At least 10 characters with a number.</p><button class="btn small" id="changePw">Change password</button>`}
        <hr class="rule">
        <button class="btn small ghost" id="outAll">Sign out on all devices</button></div></div>
      <div class="card"><h3>Your data</h3><p>Download everything we hold about you, or delete your account. Deleting removes your files, questions and help messages for good.</p>
        <div class="cta-row"><a class="btn small" href="/api/account/export">Download my data</a>
        ${ME.demo || ME.role === "admin" ? "" : `<button class="btn small danger" id="delAcc">Delete my account</button>`}</div></div>
      <div class="card"><h3>Help messages</h3>${helps.length ? `<div class="rowlist">${helps.map((h) => `<div class="lrow"><div><div class="t">${esc(h.message)}</div>
        <div class="m">${when(h.ts)} · ${h.reply ? "Admin replied: " + esc(h.reply) : "Waiting for a reply"}</div></div></div>`).join("")}</div>` : `<p class="hint">Messages you send through Quick help appear here with the admin's reply.</p>`}</div>`;
    $("#saveProfile").onclick = async () => {
      try { await post("/api/account/profile", { name: $("#pName").value, business: $("#pBiz").value, city: $("#pCity").value }); await loadMe(); toast("Profile saved.", true); }
      catch (e) { toast(e.message); }
    };
    if ($("#changePw")) $("#changePw").onclick = async () => {
      try { await post("/api/auth/change-password", { current: $("#cur").value, new: $("#nw").value }); await loadMe(); toast("Password changed. Other devices were signed out.", true); go("account"); }
      catch (e) { toast(e.message); }
    };
    $("#outAll").onclick = async () => { try { await post("/api/auth/logout-all"); } catch (e) {} location.href = "/signin"; };
    if ($("#delAcc")) $("#delAcc").onclick = async () => {
      const v = await confirmBox("Delete your account?", "All your files, questions and messages are deleted for good. This can't be undone.", "DELETE");
      if (!v) return;
      try { await post("/api/account/delete", { confirm: "DELETE" }); location.href = "/?deleted=1"; } catch (e) { toast(e.message); }
    };
  };

  // ---------- HOME AND THE OTHER BOOKS ----------
  const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  function formModal(title, fields, onSave, saveLabel) {
    const bg = document.createElement("div"); bg.className = "modal-bg";
    bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><h3>${esc(title)}</h3>${fields.map((f) => {
      const id = "fm_" + f.name;
      if (f.type === "select") return `<label for="${id}">${esc(f.label)}</label><select id="${id}">${f.options.map((o) => { const v = Array.isArray(o) ? o[0] : o, l = Array.isArray(o) ? o[1] : o; return `<option value="${esc(v)}" ${String(v) === String(f.value || "") ? "selected" : ""}>${esc(l)}</option>`; }).join("")}</select>`;
      return `<label for="${id}">${esc(f.label)}${f.hint ? ` <span class="hint">${esc(f.hint)}</span>` : ""}</label><input id="${id}" type="${f.type || "text"}" ${f.type === "number" ? 'step="any" min="0"' : ""} value="${esc(f.value == null ? "" : f.value)}" ${f.placeholder ? `placeholder="${esc(f.placeholder)}"` : ""}>`;
    }).join("")}<div class="cta-row mt"><button class="btn brick" id="fmSave">${esc(saveLabel || "Save")}</button><button class="btn ghost" id="fmNo">Cancel</button></div></div>`;
    document.body.appendChild(bg);
    const get = () => Object.fromEntries(fields.map((f) => [f.name, $("#fm_" + f.name, bg).value]));
    fields.forEach((f) => f.onchange && ($("#fm_" + f.name, bg).onchange = () => f.onchange(bg, get())));
    $("#fmNo", bg).onclick = () => bg.remove();
    $("#fmSave", bg).onclick = async () => { try { await onSave(get()); bg.remove(); } catch (e) { toast(e.message); } };
    const first = $("input,select", bg); if (first) first.focus();
    return bg;
  }
  const bookOff = (k) => { if (ME.books && ME.books[k] === false) { view.innerHTML = head("Switched off") + `<div class="card empty"><b>This book is switched off</b>The admin has turned it off for now.</div>`; return true; } return false; };

  VIEWS.home = async () => {
    const h = await api("/api/home");
    view.innerHTML = head(`வணக்கம், ${ME.name.split(" ")[0]}`, `${ME.business ? ME.business + " · " : ""}every கணக்கு, shop and home, on one page.`,
      `<div class="cta-row"><button class="btn small" id="hAsk">Ask Kanakku</button><a class="btn small ghost" href="/api/books/pack.xlsx">Accounts pack (Excel)</a></div>`) +
      `<div class="kpis">${h.cash_in_hand != null ? kpi(rs(h.cash_in_hand), "cash in hand (petty cash)") : ""}${kpi(rs(h.owed_to_me), "owed to you")}${kpi(rs(h.i_owe), "you owe (loans + suppliers)")}${kpi(rs(h.monthly_emi), "EMIs every month")}</div>` +
      (h.alerts.length ? `<div class="alert-list">${h.alerts.map((a) => `<div class="alert ${esc(a.level)}">${esc(a.text)}</div>`).join("")}</div>` : "") +
      `<div class="grid2"><div class="card"><h3>Due in the next 7 days</h3>${h.upcoming.length ? tableHtml({ kind: "table", columns: ["Date", "What", "Amount"], rows: h.upcoming.map((x) => [x.date, x.what, rs(x.amount)]), total_rows: h.upcoming.length }) : '<p class="hint">Nothing due this week.</p>'}</div>
      <div class="card"><h3>This month ${h.month ? "(" + esc(h.month) + ")" : ""}</h3>${h.spent != null ? `<div class="bars" id="hBars"></div><p class="hint mt">From your UPI and bank statements. Business-tagged spending: ${rs(h.business_spent)}.</p>` : '<p class="hint">Import a GPay, PhonePe, Paytm or bank statement to see spending here.</p>'}
      <div class="cta-row mt"><button class="btn small ghost" data-go="cash">Petty cash</button><button class="btn small ghost" data-go="credit">Credit book</button><button class="btn small ghost" data-go="loans">Loans</button><button class="btn small ghost" data-go="chits">Chits</button></div></div></div>`;
    if (h.spent != null) $("#hBars").replaceWith(bars([{ label: "Spent", value: h.spent, cls: "" }, { label: "Received", value: h.received, cls: "g" }]));
    $("#hAsk").onclick = () => go("ask", "books");
    $$("[data-go]").forEach((b) => (b.onclick = () => go(b.dataset.go)));
  };

  VIEWS.cash = async (day) => {
    if (bookOff("cash")) return;
    const c = await api("/api/books/cash" + (day ? "?day=" + day : ""));
    const closed = c.closed;
    view.innerHTML = head("Petty cash", "The shop's cash drawer: every rupee in and out, closed day by day.",
      `<div class="cta-row"><input type="date" id="cDay" value="${esc(c.day)}" aria-label="Day"><button class="btn small brick" id="cIn">+ Cash in</button><button class="btn small" id="cOut">− Cash out</button></div>`) +
      `<div class="kpis">${kpi(rs(c.opening), "opening balance")}${kpi(rs(c.in), "cash in")}${kpi(rs(c.out), "cash out")}${kpi(rs(c.closing), "closing balance")}</div>
      <div class="card"><div class="page-head"><h3>Entries on ${esc(c.day)}</h3>${closed ? `<span class="badge rev">Closed ✔ counted ${rs(closed.counted)}${Math.abs(closed.counted - closed.book_balance) >= 1 ? " (off by " + rs(closed.counted - closed.book_balance) + ")" : ""}</span>` : `<button class="btn small ghost" id="cClose">Close the day</button>`}</div>
      ${c.entries.length ? `<div class="table-wrap"><table><thead><tr><th>In / out</th><th>Category</th><th class="hide-sm">Person</th><th class="hide-sm">Note</th><th class="num">Amount</th><th></th></tr></thead><tbody>${c.entries.map((e) => `<tr><td>${e.kind === "in" ? "In" : "Out"}</td><td>${esc(e.category)}</td><td class="hide-sm">${esc(e.person)}</td><td class="hide-sm">${esc(e.note)}</td><td class="num ${e.kind === "in" ? "tx-in" : ""}">${e.kind === "in" ? "+" : "−"}${rs(e.amount)}</td><td>${closed ? "" : `<button class="btn small danger" data-delc="${e.id}" aria-label="Delete">×</button>`}</td></tr>`).join("")}</tbody></table></div>` : '<div class="empty"><b>No entries on this day</b>Add cash in or cash out above.</div>'}</div>
      <div class="grid2"><div class="card"><h3>This month (${esc(c.month)})</h3><p>In ${rs(c.month_in)} · Out ${rs(c.month_out)} · Owner took home ${rs(c.owner_took_home)}</p><div id="cCats"></div></div>
      <div class="card"><h3>Last days</h3>${tableHtml({ kind: "table", columns: ["Date", "In", "Out", "Closing"], rows: c.days.slice(0, 14).map((x) => [x.date, rs(x.in), rs(x.out), rs(x.closing)]), total_rows: Math.min(14, c.days.length) })}</div></div>`;
    if (c.month_by_category.length) $("#cCats").appendChild(bars(c.month_by_category.map((x) => ({ label: x.category, value: x.amount }))));
    $("#cDay").onchange = () => go("cash", $("#cDay").value);
    const add = (kind) => formModal(kind === "in" ? "Cash in" : "Cash out", [
      { name: "date", label: "Date", type: "date", value: c.day },
      { name: "category", label: "Category", type: "select", options: kind === "in" ? c.categories.in : c.categories.out },
      { name: "amount", label: "Amount (₹)", type: "number" },
      { name: "person", label: "Person", hint: "(optional, e.g. who took it)" },
      { name: "note", label: "Note", hint: "(optional)" }],
      async (v) => { await post("/api/books/cash", { ...v, kind }); toast("Saved.", true); go("cash", v.date); });
    $("#cIn").onclick = () => add("in"); $("#cOut").onclick = () => add("out");
    if ($("#cClose")) $("#cClose").onclick = () => formModal(`Close ${c.day}`, [{ name: "counted", label: `Count the cash in the drawer. The book says ${rs(c.closing)}.`, type: "number", value: c.closing }, { name: "note", label: "Note", hint: "(optional)" }],
      async (v) => { const r = await post("/api/books/cash/close", { ...v, date: c.day }); toast(r.difference ? `Closed. Off by ${rs(r.difference)}.` : "Closed. Cash matches ✔", !r.difference); go("cash", c.day); }, "Close the day");
    $$("[data-delc]").forEach((b) => (b.onclick = async () => { try { await api("/api/books/cash/" + b.dataset.delc, { method: "DELETE" }); go("cash", c.day); } catch (e) { toast(e.message); } }));
  };

  VIEWS.credit = async () => {
    if (bookOff("credit")) return;
    const c = await api("/api/books/credit");
    const card = (p) => `<div class="lrow"><div class="grow"><div class="t">${esc(p.name)} ${p.overdue ? '<span class="badge fail">Overdue</span>' : ""}</div>
      <div class="m">${p.kind === "customer" ? "Customer" : "Supplier"}${p.phone ? ` · <a href="tel:${esc(p.phone.replace(/[^\d+]/g, ""))}">${esc(p.phone)}</a>` : ""}${p.next_due && p.balance > 0 ? " · due " + esc(p.next_due) : ""}${p.last_payment ? " · last paid " + esc(p.last_payment) : ""}</div></div>
      <div class="acts"><b class="${p.balance > 0 ? "" : "hint"}">${p.balance > 0 ? (p.kind === "customer" ? "owes you " : "you owe ") + rs(p.balance) : "settled"}</b>
      <button class="btn small brick" data-cbill="${p.id}">${p.kind === "customer" ? "+ Credit sale" : "+ Bill"}</button><button class="btn small" data-cpay="${p.id}">Payment</button><button class="btn small ghost" data-cview="${p.id}">History</button></div></div>`;
    const cust = c.parties.filter((p) => p.kind === "customer"), sup = c.parties.filter((p) => p.kind === "supplier");
    view.innerHTML = head("Credit book", "Who owes the shop, and whom the shop owes.", `<button class="btn small brick" id="cpAdd">+ Add person</button>`) +
      `<div class="kpis">${kpi(rs(c.owed_to_me), "customers owe you")}${kpi(rs(c.i_owe), "you owe suppliers")}${kpi(c.overdue.length, "overdue accounts")}${kpi(c.parties.length, "people in the book")}</div>
      <div class="card"><h3>Customers</h3><div class="rowlist">${cust.map(card).join("") || '<p class="hint">No customers yet.</p>'}</div></div>
      <div class="card"><h3>Suppliers</h3><div class="rowlist">${sup.map(card).join("") || '<p class="hint">No suppliers yet.</p>'}</div></div><div id="cpHist"></div>`;
    $("#cpAdd").onclick = () => formModal("Add a person", [{ name: "name", label: "Name" }, { name: "kind", label: "Type", type: "select", options: [["customer", "Customer (they owe me)"], ["supplier", "Supplier (I owe them)"]] }, { name: "phone", label: "Phone", hint: "(optional)" }],
      async (v) => { await post("/api/books/credit/party", v); toast("Added.", true); go("credit"); });
    const entry = (pid, kind) => { const p = c.parties.find((x) => String(x.id) === String(pid));
      formModal(`${kind === "bill" ? (p.kind === "customer" ? "Credit sale to " : "Bill from ") : "Payment " + (p.kind === "customer" ? "from " : "to ")}${p.name}`,
        [{ name: "date", label: "Date", type: "date", value: today() }, { name: "amount", label: "Amount (₹)", type: "number" }].concat(kind === "bill" ? [{ name: "due_date", label: "Due date", type: "date", hint: "(optional)" }] : []).concat([{ name: "note", label: "Note", hint: "(optional)" }]),
        async (v) => { await post("/api/books/credit/entry", { ...v, party_id: pid, kind }); toast("Saved.", true); go("credit"); }); };
    $$("[data-cbill]").forEach((b) => (b.onclick = () => entry(b.dataset.cbill, "bill")));
    $$("[data-cpay]").forEach((b) => (b.onclick = () => entry(b.dataset.cpay, "payment")));
    $$("[data-cview]").forEach((b) => (b.onclick = () => { const p = c.parties.find((x) => String(x.id) === b.dataset.cview);
      $("#cpHist").innerHTML = `<div class="card"><div class="page-head"><h3>${esc(p.name)}: history</h3><button class="btn small danger" id="cpDel">Delete person</button></div>${tableHtml({ kind: "table", columns: ["Date", "Type", "Amount", "Due", "Note"], rows: p.entries.slice().reverse().map((e) => [e.date, e.kind === "bill" ? (p.kind === "customer" ? "Credit sale" : "Bill") : "Payment", rs(e.amount), e.due_date || "", e.note || ""]), total_rows: p.entries.length })}</div>`;
      $("#cpDel").onclick = async () => { if (!(await confirmBox("Delete " + p.name + "?", "Their whole credit history is deleted."))) return; await api("/api/books/credit/party/" + p.id, { method: "DELETE" }); go("credit"); };
      $("#cpHist").scrollIntoView({ behavior: "smooth" }); }));
  };

  VIEWS.loans = async () => {
    if (bookOff("loans")) return;
    const b = await api("/api/books/loans");
    const open = b.loans.filter((l) => l.status === "open"), closed = b.loans.filter((l) => l.status !== "open");
    const card = (l) => `<div class="card loan"><div class="page-head"><div><p class="hint">${esc(l.kind_label)}${l.lender ? " · " + esc(l.lender) : ""}</p><h3>${esc(l.name)}</h3></div>
      <div class="cta-row">${l.type === "emi" ? `<button class="btn small ghost" data-sch="${l.id}">EMI schedule</button><button class="btn small ghost" data-pre="${l.id}">Prepay calculator</button>` : ""}<button class="btn small" data-lpay="${l.id}">${l.kind === "lent" ? "Got money back" : "Record payment"}</button>
      ${l.status === "open" ? `<button class="btn small ghost" data-lclose="${l.id}">Mark closed</button>` : ""}<button class="btn small danger" data-ldel="${l.id}" aria-label="Delete">×</button></div></div>
      <div class="kpis">${l.type === "emi" ? kpi(rs(l.emi), "EMI per month") + kpi(rs(l.outstanding), "balance left") + kpi(`${l.emis_paid} / ${l.emis_total}`, "EMIs done") + kpi(rs(l.interest_paid), "interest paid so far")
        : kpi(rs(l.principal), l.kind === "lent" ? "lent" : "taken") + kpi(rs(l.interest_so_far), `interest so far (${l.rate}% per ${l.rate_basis === "month" ? "month" : "year"})`) + kpi(rs(l.outstanding), l.kind === "lent" ? "they owe you now" : "to repay now") + kpi(l.grams ? l.grams + " g" : (l.next_due || "—"), l.grams ? "gold pledged" : "due date")}</div>
      ${l.type === "emi" ? `<p class="hint">${l.next_due ? "Next EMI " + esc(l.next_due) + " · " : ""}${l.months_left} months left${l.end_date ? ", ends about " + esc(l.end_date) : ""} · total interest over the loan ${rs(l.total_interest)}${l.prepaid ? " · prepaid " + rs(l.prepaid) : ""}</p>` : `<p class="hint">Started ${esc(l.start_date)} (${l.days} days)${l.next_due ? " · due " + esc(l.next_due) : ""}${l.overdue ? ' · <b>overdue</b>' : ""}${l.paid ? " · paid back " + rs(l.paid) : ""}</p>`}
      <div data-lout="${l.id}"></div></div>`;
    view.innerHTML = head("Loans, EMIs and கைமாத்து", "Bank loans with EMI maths, gold loans with interest running, and money lent or borrowed by hand.", `<button class="btn small brick" id="lAdd">+ Add a loan</button>`) +
      `<div class="kpis">${kpi(rs(b.you_owe), "you owe in total")}${kpi(rs(b.monthly_emi), "EMIs every month")}${kpi(rs(b.interest_this_year), "EMI interest paid this year")}${kpi(rs(b.lent_out), "you lent out")}</div>` +
      (open.map(card).join("") || `<div class="card empty"><b>No loans yet</b>Add a bank loan, gold loan, or money you lent or borrowed.</div>`) +
      (closed.length ? `<details class="how"><summary>Closed loans (${closed.length})</summary>${closed.map(card).join("")}</details>` : "");
    const kinds = Object.entries(b.kinds);
    $("#lAdd").onclick = () => { const m = formModal("Add a loan", [
      { name: "kind", label: "Type", type: "select", options: kinds, onchange: (bg, v) => { const simple = ["gold", "lent", "borrowed"].includes(v.kind);
        $("#fm_tenure_months", bg).parentElement; $("#fm_tenure_months", bg).disabled = simple; $("#fm_rate_basis", bg).disabled = !simple; $("#fm_grams", bg).disabled = v.kind !== "gold"; } },
      { name: "name", label: "Name", placeholder: "Shop expansion loan" }, { name: "lender", label: "Lender or person", placeholder: "Canara Bank / Arun" },
      { name: "principal", label: "Amount (₹)", type: "number" }, { name: "rate", label: "Interest rate (%)", type: "number" },
      { name: "rate_basis", label: "Rate is per", type: "select", options: [["year", "year"], ["month", "month (வட்டி, e.g. 1.5%)"]] },
      { name: "tenure_months", label: "Tenure (months)", type: "number", hint: "(EMI loans)" }, { name: "start_date", label: "Start date", type: "date", value: today() },
      { name: "due_date", label: "Due date", type: "date", hint: "(gold and hand loans, optional)" }, { name: "grams", label: "Gold pledged (grams)", type: "number", hint: "(gold loans)" }],
      async (v) => { await post("/api/books/loans", v); toast("Loan added.", true); go("loans"); });
      $("#fm_rate_basis", m).disabled = true; $("#fm_grams", m).disabled = true; };
    $$("[data-lpay]").forEach((x) => (x.onclick = () => formModal("Record a payment", [{ name: "date", label: "Date", type: "date", value: today() }, { name: "amount", label: "Amount (₹)", type: "number" },
      { name: "kind", label: "Type", type: "select", options: [["payment", "Normal payment"], ["prepay", "Extra / prepayment (reduces the balance)"]] }, { name: "note", label: "Note", hint: "(optional)" }],
      async (v) => { await post(`/api/books/loans/${x.dataset.lpay}/payment`, v); toast("Saved.", true); go("loans"); })));
    $$("[data-lclose]").forEach((x) => (x.onclick = async () => { if (await confirmBox("Mark this loan closed?", "It moves to Closed loans.")) { await post(`/api/books/loans/${x.dataset.lclose}/close`); go("loans"); } }));
    $$("[data-ldel]").forEach((x) => (x.onclick = async () => { if (await confirmBox("Delete this loan?", "The loan and its payments are deleted for good.")) { await api(`/api/books/loans/${x.dataset.ldel}`, { method: "DELETE" }); go("loans"); } }));
    $$("[data-sch]").forEach((x) => (x.onclick = async () => { const rows = await api(`/api/books/loans/${x.dataset.sch}/schedule`); const t = today();
      $(`[data-lout="${x.dataset.sch}"]`).innerHTML = tableHtml({ kind: "table", columns: ["No", "Date", "EMI", "Interest", "Principal", "Balance", ""], rows: rows.map((r) => [r.no, r.date, rs(r.emi), rs(r.interest), rs(r.principal), rs(r.balance), r.date <= t ? "paid" : ""]), total_rows: rows.length }); }));
    $$("[data-pre]").forEach((x) => (x.onclick = () => formModal("Prepay calculator", [{ name: "amount", label: "If I prepay today (₹)", type: "number", value: 50000 }],
      async (v) => { const r = await api(`/api/books/loans/${x.dataset.pre}/prepay?amount=${encodeURIComponent(v.amount)}`);
        $(`[data-lout="${x.dataset.pre}"]`).innerHTML = r.ok ? `<div class="msg ok">Prepaying ${rs(r.amount)} today saves about <b>${rs(r.interest_saved)}</b> in interest and finishes the loan <b>${r.months_saved} months</b> earlier (same EMI). This is a calculation, not financial advice.</div>` : `<div class="msg err">Nothing left to prepay.</div>`; }, "Calculate")));
  };

  VIEWS.chits = async () => {
    if (bookOff("chits")) return;
    const b = await api("/api/books/chits");
    view.innerHTML = head("Chit funds (சீட்டு)", "Monthly payments, dividends, the auction month and what's left to pay.", `<button class="btn small brick" id="chAdd">+ Add a chit</button>`) +
      `<div class="kpis">${kpi(b.chits.length, "chits")}${kpi(rs(b.monthly_total), "to pay every month")}${kpi(rs(b.remaining_total), "still to pay in total")}${kpi(rs(b.chits.reduce((a, c) => a + c.dividend, 0)), "dividends received")}</div>` +
      (b.chits.map((c) => `<div class="card"><div class="page-head"><div><p class="hint">${esc(c.organiser || "")}</p><h3>${esc(c.name)}</h3></div>
        <div class="cta-row"><button class="btn small" data-chpay="${c.id}">Record month ${c.months_paid + 1}</button>${c.prize_taken ? "" : `<button class="btn small ghost" data-chprize="${c.id}">I took the chit</button>`}<button class="btn small danger" data-chdel="${c.id}" aria-label="Delete">×</button></div></div>
        <div class="kpis">${kpi(rs(c.chit_value), `value · ${c.months} months`)}${kpi(`${c.months_paid} / ${c.months}`, "months paid")}${kpi(rs(c.total_paid), "paid so far")}${kpi(rs(c.remaining_to_pay), "still to pay")}</div>
        <p class="hint">${c.behind ? `<b>${c.behind} month(s) behind.</b> ` : ""}${c.next_due ? "Next payment due " + esc(c.next_due) + " · " : ""}Dividends ${rs(c.dividend)}${c.prize_taken ? ` · Took the chit in month ${c.prize_month} for ${rs(c.prize_amount)} (net ${c.net_gain >= 0 ? "+" : "−"}${rs(Math.abs(c.net_gain))} so far)` : " · Not taken yet"}</p>
        <div class="bars" data-chbar="${c.id}"></div></div>`).join("") || `<div class="card empty"><b>No chits yet</b>Add the chits you're paying into.</div>`);
    b.chits.forEach((c) => $(`[data-chbar="${c.id}"]`).replaceWith(bars([{ label: "Months paid", value: c.months_paid, text: `${c.months_paid} of ${c.months}`, cls: "t" }], { max: c.months })));
    $("#chAdd").onclick = () => formModal("Add a chit", [{ name: "name", label: "Name", placeholder: "Sri Vinayaga 1 lakh" }, { name: "organiser", label: "Chit company", hint: "(optional)" },
      { name: "chit_value", label: "Chit value (₹)", type: "number" }, { name: "months", label: "Months (members)", type: "number", value: 20 },
      { name: "monthly_amount", label: "Monthly amount (₹)", type: "number", hint: "(leave empty = value ÷ months)" }, { name: "start_date", label: "First month", type: "date", value: today() }],
      async (v) => { await post("/api/books/chits", v); toast("Chit added.", true); go("chits"); });
    $$("[data-chpay]").forEach((x) => { const c = b.chits.find((y) => String(y.id) === x.dataset.chpay); x.onclick = () => formModal(`${c.name}: month ${c.months_paid + 1}`,
      [{ name: "date", label: "Date paid", type: "date", value: today() }, { name: "paid", label: "Amount paid (₹)", type: "number", value: c.monthly_amount }, { name: "dividend", label: "Dividend this month (₹)", type: "number", value: 0, hint: "(discount you got)" }],
      async (v) => { await post(`/api/books/chits/${c.id}/payment`, { ...v, month_no: c.months_paid + 1 }); toast("Saved.", true); go("chits"); }); });
    $$("[data-chprize]").forEach((x) => (x.onclick = () => formModal("I took the chit", [{ name: "month", label: "Month number", type: "number" }, { name: "amount", label: "Amount received (₹)", type: "number" }],
      async (v) => { await post(`/api/books/chits/${x.dataset.chprize}/prize`, v); toast("Saved.", true); go("chits"); })));
    $$("[data-chdel]").forEach((x) => (x.onclick = async () => { if (await confirmBox("Delete this chit?", "The chit and its payments are deleted.")) { await api(`/api/books/chits/${x.dataset.chdel}`, { method: "DELETE" }); go("chits"); } }));
  };

  VIEWS.reports = async () => {
    const runs = (await api("/api/runs")).filter((r) => r.kind === "money_report");
    const month = new Date().toISOString().slice(0, 7);
    view.innerHTML = head("Monthly report", "Your money team reads every book and tells you what happened and how to save.") +
      `<div class="card"><h3>Your Kanakku team</h3><p>The <b>Money Manager</b> (main agent) asks the Expense Tracker, Income Tracker, Cash Book Keeper, Credit Collector, Loan Tracker and Savings Optimiser in turn, then writes one report. All numbers are added up by Kanakku first; the agents only explain them.</p>
        <div class="cta-row"><button class="btn brick" id="rEn">Get this month's report</button><button class="btn ghost" id="rTa">தமிழில் அறிக்கை</button><a class="btn ghost" href="/api/books/pack.xlsx?month=${month}">Accounts pack for ${month} (Excel)</a></div>
        <p class="hint mt">The accounts pack has every book on its own sheet (petty cash, credit, loans, chits, bills, business UPI) for you or your auditor.</p></div>
      <div class="card"><h3>Past reports</h3><div class="rowlist">${runs.map((r) => `<div class="lrow"><div><div class="t">${esc(r.question)}</div><div class="m">${when(r.created_at)}</div></div><div class="acts">${badge(r)} <button class="btn small" data-open="${r.id}">Open</button></div></div>`).join("") || '<p class="hint">No reports yet.</p>'}</div></div>`;
    const go1 = async (lang) => { try { const r = await post("/api/money/insights", { lang }); go("history", r.id); } catch (e) { toast(e.message); } };
    $("#rEn").onclick = () => go1("en"); $("#rTa").onclick = () => go1("ta");
    $$("[data-open]").forEach((b) => (b.onclick = () => go("history", b.dataset.open)));
  };

  async function billsCard(box) {
    if (ME.books && ME.books.bills === false) return;
    const b = await api("/api/books/bills");
    box.innerHTML = `<div class="card"><div class="page-head"><div><h3>Bills calendar</h3><p class="hint">About ${rs(b.monthly_total)} a month. Mark a bill paid and its next date moves ahead.</p></div><button class="btn small brick" id="bAdd">+ Add bill</button></div>
      ${b.bills.length ? `<div class="table-wrap"><table><thead><tr><th>Due</th><th>Bill</th><th class="hide-sm">Repeats</th><th class="num">Amount</th><th></th></tr></thead><tbody>${b.bills.map((x) => `<tr><td>${esc(x.next_due)} <span class="hint">${x.overdue ? "overdue" : x.days_left === 0 ? "today" : "in " + x.days_left + " d"}</span></td><td>${esc(x.name)} <span class="hint hide-sm">${esc(x.category)}</span></td><td class="hide-sm">${esc(x.repeat)}</td><td class="num">${rs(x.amount)}</td><td><button class="btn small" data-bpaid="${x.id}">Paid</button> <button class="btn small danger" data-bdel="${x.id}" aria-label="Delete">×</button></td></tr>`).join("")}</tbody></table></div>` : '<p class="hint">No bills yet. Add EB, rent, school fees, insurance…</p>'}</div>`;
    $("#bAdd").onclick = () => formModal("Add a bill", [{ name: "name", label: "Name", placeholder: "TNEB electricity" }, { name: "category", label: "Category", type: "select", options: b.categories },
      { name: "amount", label: "Amount (₹)", type: "number" }, { name: "repeat", label: "Repeats", type: "select", options: b.repeats }, { name: "next_due", label: "Next due date", type: "date", value: today() },
      { name: "book", label: "Book", type: "select", options: [["home", "Home"], ["shop", "Shop"]] }],
      async (v) => { await post("/api/books/bills", v); toast("Bill added.", true); go("money-budgets"); });
    $$("[data-bpaid]").forEach((x) => (x.onclick = async () => { const r = await post(`/api/books/bills/${x.dataset.bpaid}/paid`); toast(r.next_due ? "Paid. Next due " + r.next_due : "Paid.", true); go("money-budgets"); }));
    $$("[data-bdel]").forEach((x) => (x.onclick = async () => { if (await confirmBox("Delete this bill?", "It's removed from the calendar.")) { await api(`/api/books/bills/${x.dataset.bdel}`, { method: "DELETE" }); go("money-budgets"); } }));
  }

  // ---------- MY MONEY ----------
  const rs = (n) => "₹" + Math.round(n || 0).toLocaleString("en-IN");
  let MONEY_META = null;
  async function moneyMeta() { if (!MONEY_META) MONEY_META = await api("/api/money/meta"); return MONEY_META; }
  function moneyOff() {
    if (ME.money_enabled) return false;
    view.innerHTML = head("My money") + `<div class="card empty"><b>My money is switched off</b>The admin has turned this section off for now.</div>`;
    return true;
  }
  function bars(rows, opts) {
    opts = opts || {};
    const max = Math.max(...rows.map((r) => r.value), 1);
    const box = document.createElement("div"); box.className = "bars";
    rows.forEach((r, i) => {
      const row = document.createElement("div"); row.className = "bar-row";
      const lab = document.createElement("span"); lab.className = "lab"; lab.textContent = r.label; lab.title = r.label;
      const tr = document.createElement("div"); tr.className = "bar-track";
      const f = document.createElement("div"); f.className = "bar-fill " + (r.cls || ["", "t", "c"][i % 3]);
      f.style.width = Math.max(2, Math.round((r.value / (opts.max || max)) * 100)) + "%"; tr.appendChild(f);
      const v = document.createElement("span"); v.className = "val"; v.textContent = r.text || rs(r.value);
      if (r.sub) { const p = document.createElement("span"); p.className = "prev"; p.textContent = r.sub; v.appendChild(p); }
      row.append(lab, tr, v); box.appendChild(row);
    });
    return box;
  }
  function columnChart(points) {
    const NS = "http://www.w3.org/2000/svg", w = 640, h = 170, n = points.length;
    if (!n) return null;
    const max = Math.max(...points.map((p) => p.amount), 1), bw = Math.max(3, (w - 40) / n - 3);
    const svg = document.createElementNS(NS, "svg"); svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Spending per day");
    points.forEach((p, i) => {
      const bh = Math.max(2, (p.amount / max) * (h - 40)), x = 20 + i * (bw + 3), y = h - 22 - bh;
      const r = document.createElementNS(NS, "rect"); r.setAttribute("x", x); r.setAttribute("y", y); r.setAttribute("width", bw);
      r.setAttribute("height", bh); r.setAttribute("rx", 2); r.setAttribute("fill", p.amount === max ? "#5B4632" : "#C8792C");
      const t = document.createElementNS(NS, "title"); t.textContent = `${p.date}: ${rs(p.amount)}`; r.appendChild(t); svg.appendChild(r);
      if (i % Math.ceil(n / 8) === 0) { const l = document.createElementNS(NS, "text"); l.setAttribute("x", x); l.setAttribute("y", h - 6); l.textContent = p.date.slice(8) + "/" + p.date.slice(5, 7); svg.appendChild(l); }
    });
    return svg;
  }
  const BOOK_Q = ["How much interest have I paid on loans this year?", "Who owes me money, and how much?", "How much cash did I take home this month?",
    "இந்த மாதம் கடை செலவு எவ்வளவு?", "Total paid into chits so far", "Business vs personal spending this month"];
  const MONEY_Q = ["How much did I spend on Swiggy and Zomato each month?", "கடந்த மாதம் எதற்கு அதிகம் செலவு செய்தேன்?",
    "Who did I send the most money to?", "Compare my spending by category: last month vs the month before",
    "Which days of the week do I spend the most?", "How much did I spend on fuel in total?"];

  VIEWS.money = async (month) => {
    if (moneyOff()) return;
    const s = await api("/api/money/summary" + (month ? "?month=" + encodeURIComponent(month) : ""));
    if (s.empty) {
      view.innerHTML = head("My money", "Track every UPI and bank payment in one place.") +
        `<div class="card empty"><b>Import your first statement</b><p>Download a statement from PhonePe, Google Pay, Paytm or your bank, then import it here. Kanakku merges them and removes duplicates.</p>
        <button class="btn brick" id="goImp">Import a statement</button></div>`;
      $("#goImp").onclick = () => go("money-import"); return;
    }
    const saved = s.received - s.spent;
    view.innerHTML = head("My money", `${s.count} transactions in ${s.month}. Numbers are added up by Kanakku, not guessed by AI.`,
      `<div class="cta-row"><select id="mSel" aria-label="Month">${s.months.map((m) => `<option ${m === s.month ? "selected" : ""}>${esc(m)}</option>`).join("")}</select>
       <a class="btn small ghost" href="/api/money/export.xlsx?month=${esc(s.month)}">Download Excel</a>
       <button class="btn small" id="toImp">Import</button></div>`) +
      `<div class="kpis">${kpi(rs(s.spent), "spent in " + s.month)}${kpi(rs(s.received), "received")}${kpi((saved < 0 ? "−" : "") + rs(Math.abs(saved)), saved < 0 ? "overspent" : "saved")}${kpi(rs(s.spent_today), "spent today")}</div>` +
      (s.alerts.length ? `<div class="alert-list">${s.alerts.map((a) => `<div class="alert ${esc(a.level)}">${esc(a.text)}</div>`).join("")}</div>` : "") +
      `<div class="card"><div class="page-head"><div><h3>Your money team</h3><p class="hint">The Money Manager (main agent) asks the Expense Tracker, Income Tracker and Savings Optimiser, then writes your report.</p></div>
        <div class="cta-row"><button class="btn brick small" id="repEn">Get my report</button><button class="btn ghost small" id="repTa">தமிழில் அறிக்கை</button></div></div></div>
      <div class="grid2"><div class="card"><h3>Where it went</h3><div id="catBox"></div></div>
      <div class="card"><h3>Money in</h3><div id="inBox"></div><h3 class="mt">By app</h3><div id="appBox"></div></div></div>
      <div class="card"><h3>Spending per day</h3><div class="cols-chart" id="dayBox"></div></div>
      <div class="grid2"><div class="card"><h3>Top payees</h3><div id="payBox"></div></div>
      <div class="card"><h3>Ask about your money</h3><textarea id="mQ" maxlength="500" placeholder="How much did I spend on petrol last month?"></textarea>
        <div class="qcards">${MONEY_Q.map((q) => `<button type="button" class="qcard">${esc(q)}</button>`).join("")}</div>
        <p class="mt"><button class="btn brick" id="mAsk">Ask the team</button></p></div></div>
      <div class="card"><h3>Regular payments</h3>${s.recurring.length ? tableHtml({ kind: "table", columns: ["Payee", "Category", "Amount", "Every", "Next due"],
        rows: s.recurring.map((r) => [r.payee, r.category, rs(r.amount), r.every_days + " days", r.next_due]), total_rows: s.recurring.length }) : '<p class="hint">None found yet. Import at least two months.</p>'}</div>`;
    $("#catBox").appendChild(bars(s.by_category.map((r) => ({ label: r.category, value: r.amount, sub: r.prev ? "last month " + rs(r.prev) : "" }))));
    $("#inBox").appendChild(s.income_by_category.length ? bars(s.income_by_category.map((r) => ({ label: r.category, value: r.amount, cls: "g" }))) : Object.assign(document.createElement("p"), { className: "hint", textContent: "No money came in this month." }));
    $("#appBox").appendChild(bars(s.by_app.map((r) => ({ label: r.app, value: r.amount, cls: "t" }))));
    $("#payBox").appendChild(bars(s.top_payees.map((r) => ({ label: r.payee, value: r.amount, sub: r.times + " payments" }))));
    const cc = columnChart(s.daily); if (cc) $("#dayBox").appendChild(cc);
    $("#mSel").onchange = () => go("money", $("#mSel").value);
    $("#toImp").onclick = () => go("money-import");
    $$(".qcard").forEach((b) => (b.onclick = () => { $("#mQ").value = b.textContent; $("#mQ").focus(); }));
    $("#mAsk").onclick = async () => {
      const q = $("#mQ").value.trim(); if (q.length < 4) { toast("Please type a question."); return; }
      try { const r = await post("/api/money/ask", { question: q }); go("history", r.id); } catch (e) { toast(e.message); }
    };
    const report = async (lang) => { try { const r = await post("/api/money/insights", { month: s.month, lang }); go("history", r.id); } catch (e) { toast(e.message); } };
    $("#repEn").onclick = () => report("en"); $("#repTa").onclick = () => report("ta");
  };

  VIEWS["money-import"] = async () => {
    if (moneyOff()) return;
    const s = await api("/api/money/summary");
    view.innerHTML = head("Import statements", "PhonePe, Google Pay, Paytm or any bank. Duplicates across apps and bank are removed automatically.") +
      `<div class="card"><h3>How to download your statement</h3><div class="guide">
        <div class="${ME.money_sources.phonepe ? "" : "hidden"}"><b>PhonePe</b><ol><li>Open History</li><li>Tap Download Statement</li><li>Pick the months, tap Proceed</li><li>Import the PDF here</li></ol></div>
        <div class="${ME.money_sources.gpay ? "" : "hidden"}"><b>Google Pay</b><ol><li>Open your transaction history</li><li>Download the statement (PDF)</li><li>Choose the period</li><li>Import the PDF here</li></ol></div>
        <div class="${ME.money_sources.paytm ? "" : "hidden"}"><b>Paytm</b><ol><li>Balance and History</li><li>⋮ → Download UPI Statement</li><li>Choose Excel</li><li>Import the .xlsx here</li></ol></div>
        <div class="${ME.money_sources.bank ? "" : "hidden"}"><b>Your bank</b><ol><li>Net banking → Account statement</li><li>Download as Excel or CSV</li><li>It covers every UPI app</li><li>Import it here</li></ol></div>
      </div></div>
      <div class="card"><label class="drop" id="drop" for="mFile"><b>Drop a statement here or tap to choose</b>
        <span class="hint">PDF, Excel (.xlsx) or CSV. The file is read once and not kept; only the transactions are saved.</span></label>
        <input id="mFile" type="file" accept=".pdf,.xlsx,.csv" class="sr">
        <label for="mPw">PDF password <span class="hint">(only if the PDF asks for one; used once, never saved)</span></label>
        <input id="mPw" type="password" autocomplete="off" maxlength="64">
        <div id="impOut"></div></div>
      <div class="card"><h3>Imported so far</h3><div class="rowlist" id="impList"></div></div>`;
    const drawImports = (list) => {
      $("#impList").innerHTML = list.length ? list.map((i) => `<div class="lrow"><div><div class="t">${esc(i.source || "Unknown")} · ${esc(i.file_kind)}</div>
        <div class="m">${when(i.ts)} · ${i.status === "done" ? `${i.added} added, ${i.dupes} duplicates skipped` : "Failed"}</div></div>
        <div class="acts">${i.status === "done" ? `<button class="btn small danger" data-delimp="${i.id}">Remove these transactions</button>` : ""}</div></div>`).join("")
        : `<div class="empty"><b>Nothing imported yet</b>Your imports will be listed here.</div>`;
      $$("[data-delimp]").forEach((b) => (b.onclick = async () => {
        if (!(await confirmBox("Remove this import?", "All transactions that came from this statement are deleted."))) return;
        try { await api("/api/money/imports/" + b.dataset.delimp, { method: "DELETE" }); toast("Removed.", true); go("money-import"); } catch (e) { toast(e.message); }
      }));
    };
    drawImports(s.imports || []);
    const drop = $("#drop");
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
    drop.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) send(e.dataTransfer.files[0]); });
    $("#mFile").onchange = (e) => { if (e.target.files[0]) send(e.target.files[0]); };
    async function send(file) {
      $("#impOut").innerHTML = `<p class="mt"><span class="spinner"></span> The Money Manager is reading ${esc(file.name)}…</p>`;
      const fd = new FormData(); fd.append("file", file); fd.append("password", $("#mPw").value);
      try {
        const r = await api("/api/money/import", { method: "POST", body: fd });
        $("#mPw").value = ""; $("#mFile").value = "";
        $("#impOut").innerHTML = (r.ok ? `<div class="msg ok">${esc(r.source)} statement: ${r.added} new transactions, ${r.dupes} duplicates skipped.</div>`
          : `<div class="msg err">${esc(r.error)}</div>`) + stepsHtml(r.steps) +
          (r.ok ? `<div class="cta-row mt"><button class="btn brick small" id="seeMoney">See my money</button></div>` : "");
        if (r.ok) { $("#seeMoney").onclick = () => go("money"); drawImports((await api("/api/money/summary")).imports || []); }
      } catch (e) { $("#impOut").innerHTML = `<div class="msg err">${esc(e.message)}</div>`; }
    }
  };

  VIEWS["money-tx"] = async () => {
    if (moneyOff()) return;
    const meta = await moneyMeta();
    const s = await api("/api/money/summary");
    const cats = meta.out.concat(meta.in);
    view.innerHTML = head("Transactions", "Tap a row to fix its category or mark it as business. Kanakku can remember it for that payee.") +
      `<div class="card"><div class="inline-form">
        <div><label for="fM">Month</label><select id="fM"><option value="">All</option>${(s.months || []).map((m) => `<option>${esc(m)}</option>`).join("")}</select></div>
        <div><label for="fC">Category</label><select id="fC"><option value="">All</option>${cats.map((c) => `<option>${esc(c)}</option>`).join("")}</select></div>
        <div><label for="fD">In / out</label><select id="fD"><option value="">Both</option><option value="debit">Money out</option><option value="credit">Money in</option></select></div>
        <div><label for="fT">Tag</label><select id="fT"><option value="">All</option><option value="personal">Personal</option><option value="business">Business</option></select></div>
        <div><label for="fS">Payee</label><input id="fS" type="text" placeholder="Swiggy"></div></div>
        <div id="txBox" class="mt"></div></div>`;
    async function draw() {
      const qs = new URLSearchParams({ month: $("#fM").value, category: $("#fC").value, direction: $("#fD").value, tag: $("#fT").value, search: $("#fS").value });
      const rows = await api("/api/money/transactions?" + qs.toString());
      const tot = rows.reduce((a, r) => a + (r.direction === "debit" ? -r.amount : r.amount), 0);
      $("#txBox").innerHTML = `<p class="hint">${rows.length} transactions · net ${tot < 0 ? "−" : "+"}${rs(Math.abs(tot))}</p>` + (rows.length ?
        `<div class="table-wrap"><table><thead><tr><th>Date</th><th>Payee / payer</th><th>Category</th><th class="hide-sm">App</th><th class="hide-sm">Tag</th><th class="num">Amount</th></tr></thead><tbody>
        ${rows.map((r) => `<tr data-tx="${r.id}"><td class="click">${esc(r.date)} <span class="hint hide-sm">${esc(r.time)}</span></td><td class="click">${esc(r.counterparty)}</td>
        <td class="click">${esc(r.category)}${r.cat_source === "ai" ? ' <span class="hint">(AI)</span>' : r.cat_source === "you" ? ' <span class="hint">(you)</span>' : ""}</td>
        <td class="hide-sm">${esc(r.app)}</td><td class="hide-sm">${esc(r.tag)}</td><td class="num ${r.direction === "credit" ? "tx-in" : ""}">${r.direction === "credit" ? "+" : "−"}${rs(r.amount)}</td></tr>`).join("")}</tbody></table></div>`
        : `<div class="empty"><b>No transactions match</b>Change the filters above.</div>`);
      $$("[data-tx]").forEach((tr) => (tr.onclick = () => editTx(rows.find((r) => String(r.id) === tr.dataset.tx), cats, draw)));
    }
    ["fM", "fC", "fD", "fT"].forEach((id) => ($("#" + id).onchange = draw));
    let t; $("#fS").oninput = () => { clearTimeout(t); t = setTimeout(draw, 300); };
    draw();
  };
  function editTx(r, cats, done) {
    const bg = document.createElement("div"); bg.className = "modal-bg";
    bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><h3>${esc(r.counterparty)}</h3>
      <p class="hint">${esc(r.date)} · ${r.direction === "credit" ? "Money in" : "Money out"} ${rs(r.amount)} · ${esc(r.app)}${r.upi_ref ? " · UPI ref " + esc(r.upi_ref) : ""}</p>
      <label for="eC">Category</label><select id="eC">${cats.map((c) => `<option ${c === r.category ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>
      <label for="eT">Tag</label><select id="eT"><option value="personal">Personal</option><option value="business" ${r.tag === "business" ? "selected" : ""}>Business</option></select>
      <label for="eN">Note</label><input id="eN" type="text" maxlength="200" value="${esc(r.note || "")}">
      <label class="check mt"><input type="checkbox" id="eR" checked> <span>Always use this for “${esc(r.counterparty)}”</span></label>
      <div class="cta-row"><button class="btn brick" id="eSave">Save</button><button class="btn danger" id="eDel">Delete</button><button class="btn ghost" id="eNo">Cancel</button></div></div>`;
    document.body.appendChild(bg);
    $("#eNo", bg).onclick = () => bg.remove();
    $("#eSave", bg).onclick = async () => {
      try { const x = await post("/api/money/transactions/" + r.id, { category: $("#eC", bg).value, tag: $("#eT", bg).value, note: $("#eN", bg).value, remember: $("#eR", bg).checked });
        bg.remove(); toast(x.changed > 1 ? `Updated ${x.changed} transactions for this payee.` : "Saved.", true); done(); } catch (e) { toast(e.message); }
    };
    $("#eDel", bg).onclick = async () => { try { await api("/api/money/transactions/" + r.id, { method: "DELETE" }); bg.remove(); toast("Deleted.", true); done(); } catch (e) { toast(e.message); } };
  }

  VIEWS["money-budgets"] = async () => {
    if (!ME.money_enabled) { view.innerHTML = head("Bills and budgets") + '<div id="billsBox"></div>'; await billsCard($("#billsBox")); return; }
    const meta = await moneyMeta();
    const s = await api("/api/money/summary");
    const spent = {}; (s.by_category || []).forEach((r) => (spent[r.category] = r.amount));
    const lim = {}; (s.budgets || []).forEach((b) => (lim[b.category] = b.limit));
    view.innerHTML = head("Bills and budgets", s.month ? `Budgets are checked against ${s.month}. You'll see an alert at 80% and 100%.` : "Set a monthly limit for any category.") +
      `<div id="billsBox"></div><div class="grid2"><div class="card"><h3>Monthly budgets</h3><div class="inline-form">
        <div><label for="bC">Category</label><select id="bC">${meta.out.map((c) => `<option>${esc(c)}</option>`).join("")}</select></div>
        <div><label for="bL">Limit (₹)</label><input id="bL" type="number" min="0" step="100" placeholder="5000"></div>
        <div><button class="btn brick" id="bSave">Set budget</button></div></div>
        <p class="hint">Set 0 to remove a budget.</p><div id="bList" class="mt"></div></div>
      <div class="card"><h3>Regular payments</h3>${(s.recurring || []).length ? tableHtml({ kind: "table", columns: ["Payee", "Amount", "Next due"],
        rows: s.recurring.map((r) => [r.payee, rs(r.amount), r.next_due]), total_rows: s.recurring.length }) : '<p class="hint">Import at least two months to find EMIs, rent and subscriptions.</p>'}</div></div>
      <div class="card"><h3>Privacy and data</h3>
        ${ME.money_ai_global ? `<label class="toggle"><input type="checkbox" id="aiT" ${ME.money_ai ? "checked" : ""}> Let the AI sort payees the rules don't know (business names only; people's names are never sent)</label>` : '<p class="hint">AI sorting is turned off by the admin. Keyword rules are used.</p>'}
        <p class="hint mt">Statement files are never stored. Transactions are kept until you delete them, or for at most the period in the Privacy Policy.</p>
        <button class="btn danger small" id="delMoney">Delete all my money data</button></div>`;
    billsCard($("#billsBox"));
    const rows = Object.keys(lim).map((c) => ({ label: c, value: spent[c] || 0, max: lim[c] }));
    const box = document.createElement("div"); box.className = "bars";
    rows.forEach((r) => { const b = bars([{ label: r.label, value: r.value, text: `${rs(r.value)} / ${rs(r.max)}`, cls: r.value > r.max ? "over" : r.value > 0.8 * r.max ? "t" : "c" }], { max: Math.max(r.max, r.value) }); box.appendChild(b); });
    $("#bList").appendChild(rows.length ? box : Object.assign(document.createElement("p"), { className: "hint", textContent: "No budgets yet." }));
    $("#bSave").onclick = async () => { try { await post("/api/money/budgets", { category: $("#bC").value, limit: $("#bL").value }); toast("Budget saved.", true); go("money-budgets"); } catch (e) { toast(e.message); } };
    if ($("#aiT")) $("#aiT").onchange = async () => { try { await post("/api/money/settings", { money_ai: $("#aiT").checked }); await loadMe(); toast("Saved.", true); } catch (e) { toast(e.message); } };
    $("#delMoney").onclick = async () => {
      if (!(await confirmBox("Delete all money data?", "Every transaction, budget, rule and money report is deleted for good.", "DELETE"))) return;
      try { await post("/api/money/delete-all", { confirm: "DELETE" }); toast("All money data deleted.", true); go("money"); } catch (e) { toast(e.message); }
    };
  };

  VIEWS["a-money"] = async () => {
    const m = await api("/api/admin/money");
    const bk = await api("/api/admin/books");
    const sw = (key, on, label) => `<label class="toggle"><input type="checkbox" data-sw="${key}" ${on ? "checked" : ""}> ${esc(label)}</label>`;
    view.innerHTML = head("Books and money usage", "Switch books and statement sources on or off. You see totals only; users' transactions, payees, questions and reports stay private.") +
      `<div class="card"><h3>Main switches</h3><div class="grid2">
        <div>${sw("money_enabled", m.settings.money_enabled, "My money section is on for all users")}<p class="hint">Off hides My money for everyone.</p></div>
        <div>${sw("money_ai_categorise", m.settings.money_ai_categorise, "AI sorts business payees")}<p class="hint">People's names are never sent either way.</p></div></div></div>
      <div class="card"><h3>Books</h3><p class="hint">Switch a book off and it disappears from every user's menu.</p><div class="src-grid">${bk.map((x) => `<div class="src ${x.enabled ? "" : "off"}"><div class="src-top"><b>${esc(x.label)}</b>${sw(x.key, x.enabled, x.enabled ? "On" : "Off")}</div>
        <div class="src-num"><span><b>${x.users}</b> users</span><span><b>${x.records.toLocaleString("en-IN")}</b> records</span></div></div>`).join("")}</div></div>
      <div class="card"><h3>Statement sources</h3><p class="hint">Turn a source off and users get a clear message if they try to import it.</p>
        <div class="src-grid">${m.sources.map((x) => `<div class="src ${x.enabled ? "" : "off"}">
          <div class="src-top"><b>${esc(x.name)}</b>${sw(x.key, x.enabled, x.enabled ? "On" : "Off")}</div>
          <p class="hint">${x.name === "PhonePe" ? "PDF from History → Download Statement" : x.name === "Google Pay" ? "PDF statement from transaction history" : x.name === "Paytm" ? "Excel from Balance and History" : x.name === "Bank" ? "Excel or CSV from net banking" : "Any other PDF, Excel or CSV statement"}</p>
          <div class="src-num"><span><b>${x.imports}</b> imports</span><span><b>${(x.added || 0).toLocaleString("en-IN")}</b> transactions</span><span><b>${x.failed_30d}</b> failed (30d)</span></div>
          <p class="hint">Last import: ${x.last ? when(x.last) : "never"}</p></div>`).join("")}</div>
        <p class="mt"><button class="btn small brick" id="tryImp">Open the import page</button></p></div>
      <div class="kpis">${kpi(m.users, "users tracking money")}${kpi(m.transactions.toLocaleString("en-IN"), "transactions stored")}${kpi(m.imports_30d, "imports, 30 days")}${kpi(m.failed_30d, "failed imports, 30 days")}
      ${kpi(m.reports_30d, "money reports and questions, 30 days")}${kpi("₹" + m.ai_cost_30d, "money AI cost, 30 days")}</div>
      <div class="card"><h3>Failed imports</h3><p class="hint">Use these to spot statement formats that need support. No file content is kept.</p>${m.failed.length ? tableHtml({ kind: "table", columns: ["When", "User", "Type", "Reason"], rows: m.failed.map((r) => [when(r.ts), r.email || "", r.file_kind, r.error]), total_rows: m.failed.length }) : '<p class="hint">None.</p>'}</div>
      <p class="hint">Retention and PDF page limits are in <a href="#a-settings" id="toSet">Settings</a>.</p>`;
    $$("[data-sw]").forEach((c) => (c.onchange = async () => {
      try { await post("/api/admin/money/source", { key: c.dataset.sw, enabled: c.checked }); await loadMe(); toast("Saved.", true); go("a-money"); }
      catch (e) { toast(e.message); c.checked = !c.checked; }
    }));
    $("#tryImp").onclick = () => go("money-import");
    $("#toSet").onclick = (e) => { e.preventDefault(); go("a-settings"); };
  };

  // ---------- ADMIN ----------
  const kpi = (v, l) => `<div class="kpi"><b>${v == null ? "—" : esc(v)}</b><span>${esc(l)}</span></div>`;

  VIEWS["a-today"] = async () => {
    const o = await api("/api/admin/overview");
    setHelpCount(o.open_help); setLeadCount(o.open_leads);
    view.innerHTML = head("Today", "How Kanakku is doing right now.", `<a class="btn small ghost" href="/api/admin/users.xlsx">Download users (Excel)</a>`) +
      (o.ai_ready ? "" : `<div class="banner">OPENAI_API_KEY is empty in .env, so no questions can run.</div>`) +
      `<div class="kpis">${kpi(o.users, "registered users")}${kpi(o.new_today, "new today")}${kpi(o.active_7d, "active in 7 days")}${kpi(o.questions_today, "questions today")}
      ${kpi(o.success_rate == null ? "—" : o.success_rate + "%", "answered correctly")}${kpi(o.self_corrected, "fixed by the agents themselves")}
      ${kpi(o.avg_seconds + "s", "average answer time")}${kpi("₹" + o.cost_today, "AI cost today")}
      ${kpi("₹" + o.cost_month, "AI cost, 30 days")}${kpi(o.open_leads, "new sales leads")}${kpi(o.open_help, "open help requests")}${kpi(o.security_24h, "security events, 24h")}</div>
      <div class="grid2"><div class="card"><h3>Email alerts to you</h3>
        <p>${o.email_on ? "On. New sales leads and help requests are emailed to you." : "Off. Leads and help requests still appear here. To get emails, add your Gmail App Password to .env (SMTP_USER, SMTP_PASSWORD, ADMIN_NOTIFY_EMAIL) and restart."}</p>
        <button class="btn small" id="testMail">Send a test email</button></div>
      <div class="card"><h3>Sample data</h3><p>Load Murugan's sample books into your admin account: a sales file, petty cash, credit book, loans, a gold loan, a chit, bills, three months of PhonePe, Google Pay, Paytm and bank statements, sample sales leads and a help request.</p>
        <div class="cta-row"><button class="btn small brick" id="sLoad">Load sample data</button><button class="btn small danger" id="sRemove">Remove sample data</button></div></div></div>
      <div class="card"><h3>Last 14 days</h3><div id="dayChart"></div></div>`;
    $("#testMail").onclick = async () => { try { const r = await post("/api/admin/test-email"); toast("Test email sent to " + r.to, true); } catch (e) { toast(e.message); } };
    $("#sLoad").onclick = async () => { try { await post("/api/admin/samples", { action: "load" }); toast("Sample data loaded. Open My money or Sales leads.", true); go("a-today"); } catch (e) { toast(e.message); } };
    $("#sRemove").onclick = async () => {
      if (!(await confirmBox("Remove sample data?", "Sample files, money data, questions, sample leads and the sample help request in your admin account are deleted."))) return;
      try { await post("/api/admin/samples", { action: "remove" }); toast("Sample data removed.", true); go("a-today"); } catch (e) { toast(e.message); }
    };
    const s = chartSvg({ title: "Questions per day", labels: o.days.map((d) => d.day), values: o.days.map((d) => d.questions) });
    if (s) $("#dayChart").appendChild(s);
  };

  VIEWS["a-users"] = async () => {
    view.innerHTML = head("Users", "Block, unblock, reset a password or delete a user.") +
      `<div class="card"><label for="uSearch">Search</label><input id="uSearch" type="text" placeholder="Name, email or business"><div id="uList" class="mt"></div></div>`;
    async function draw() {
      const users = await api("/api/admin/users?search=" + encodeURIComponent($("#uSearch").value));
      $("#uList").innerHTML = `<div class="table-wrap"><table><thead><tr><th>User</th><th>Business</th><th>Questions</th><th>AI cost</th><th>Joined</th><th>Last sign-in</th><th>Status</th><th></th></tr></thead><tbody>
        ${users.map((u) => `<tr><td><b>${esc(u.name)}</b><br><span class="hint">${esc(u.email)}${u.google ? " · Google" : ""}</span></td>
        <td>${esc(u.business)}${u.city ? "<br><span class='hint'>" + esc(u.city) + "</span>" : ""}</td><td class="num">${u.questions}</td><td class="num">₹${inr(u.cost)}</td>
        <td>${when(u.created_at)}</td><td>${when(u.last_login)}</td>
        <td>${u.role === "admin" ? "Admin" : u.blocked ? '<span class="badge fail">Blocked</span>' : "Active"}</td>
        <td>${u.role === "admin" ? "" : `<button class="btn small ghost" data-act="${u.blocked ? "unblock" : "block"}" data-id="${u.id}">${u.blocked ? "Unblock" : "Block"}</button>
          <button class="btn small ghost" data-act="reset" data-id="${u.id}">Reset password</button>
          <button class="btn small danger" data-act="delete" data-id="${u.id}" data-email="${esc(u.email)}">Delete</button>`}</td></tr>`).join("")}</tbody></table></div>`;
      $$("[data-act]", $("#uList")).forEach((b) => (b.onclick = async () => {
        const id = b.dataset.id, act = b.dataset.act;
        try {
          if (act === "reset") {
            if (!(await confirmBox("Reset this password?", "A temporary password is created. Give it to the user privately; they'll be asked to change it."))) return;
            const r = await post(`/api/admin/users/${id}/reset-password`);
            await confirmBox("Temporary password", "Share this privately with the user: " + r.temporary_password);
          } else if (act === "delete") {
            const v = await confirmBox("Delete this user?", "Their files, questions and help messages are deleted for good.", b.dataset.email);
            if (!v) return;
            await post(`/api/admin/users/${id}/delete`, { confirm: v });
          } else await post(`/api/admin/users/${id}/${act}`);
          toast("Done.", true); draw();
        } catch (e) { toast(e.message); }
      }));
    }
    let t; $("#uSearch").oninput = () => { clearTimeout(t); t = setTimeout(draw, 300); };
    draw();
  };

  VIEWS["a-runs"] = async (filter) => {
    const runs = await api("/api/admin/runs" + (filter ? "?status=" + filter : ""));
    view.innerHTML = head("Agent runs", "Every question, with tokens, cost and where the agents got stuck.",
      `<div class="cta-row"><button class="btn small ${filter ? "ghost" : ""}" id="fAll">All</button><button class="btn small ${filter === "failed" ? "" : "ghost"}" id="fFail">Failed only</button></div>`) +
      `<div class="card"><div class="rowlist">${runs.length ? runs.map((r) => `<div class="lrow"><div><div class="t">${esc(r.question)}</div>
        <div class="m">${esc(r.email || "deleted user")} · ${esc(r.file_name || "")} · ${when(r.created_at)} · ${r.tokens_in + r.tokens_out} tokens · ₹${inr(r.cost_inr)}${r.retries ? " · " + r.retries + " self-fixes" : ""}</div>
        ${r.error ? `<div class="m">Reason: ${esc(r.error)}</div>` : ""}
        <details class="how"><summary>Agent steps</summary>${stepsHtml(r.steps)}</details></div>
        <div>${badge(r)}</div></div>`).join("") : `<div class="empty"><b>Nothing here</b>No runs match.</div>`}</div></div>`;
    $("#fAll").onclick = () => go("a-runs"); $("#fFail").onclick = () => go("a-runs", "failed");
  };

  VIEWS["a-cost"] = async () => {
    const c = await api("/api/admin/costs");
    const total = c.per_day.reduce((s, d) => s + (d.c || 0), 0);
    view.innerHTML = head("AI cost", `OpenAI model: ${c.model}. Prices used: $${c.prices.in_usd_per_m} in / $${c.prices.out_usd_per_m} out per million tokens, ₹${c.prices.usd_to_inr} per $. Change them in .env.`) +
      `<div class="kpis">${kpi("₹" + inr(Math.round(total * 100) / 100), "last 30 days")}${kpi(c.per_day.reduce((s, d) => s + d.n, 0), "questions, 30 days")}
      ${kpi(c.per_day.reduce((s, d) => s + (d.ti || 0) + (d.tout || 0), 0).toLocaleString("en-IN"), "tokens, 30 days")}
      ${kpi(c.per_user.length, "users who asked")}</div>
      <div class="grid2"><div class="card"><h3>By day</h3><div id="costChart"></div>${c.per_day.length ? "" : '<p class="hint">No questions yet.</p>'}</div>
      <div class="card"><h3>By user</h3>${tableHtml({ kind: "table", columns: ["User", "Questions", "Tokens", "Cost ₹"], rows: c.per_user.map((u) => [u.email, u.n, (u.ti || 0) + (u.tout || 0), u.c]), total_rows: c.per_user.length })}</div></div>`;
    const s = chartSvg({ title: "Cost per day", labels: c.per_day.map((d) => d.d.replace(" ", "/")), values: c.per_day.map((d) => d.c || 0) });
    if (s) $("#costChart").appendChild(s);
  };

  const KIND = { login_failed: "Wrong password", login_locked: "Account locked", sandbox_block: "Code blocked by sandbox", upload_rejected: "Upload rejected",
    admin_denied: "Admin page refused", signup: "New sign-up", pw_changed: "Password changed", account_deleted: "Account deleted", run_error: "AI service error",
    server_error: "Server error", login_blocked_user: "Blocked user tried to sign in", pw_change_failed: "Wrong current password" };
  VIEWS["a-security"] = async () => {
    const rows = await api("/api/admin/security");
    view.innerHTML = head("Security log", "Sign-in problems, blocked code, rejected uploads and refused admin access. Kept 180 days.") +
      `<div class="card">${rows.length ? tableHtml({ kind: "table", columns: ["When", "What", "Email", "IP", "Detail"],
        rows: rows.map((r) => [when(r.ts), KIND[r.kind] || r.kind, r.email || "", r.ip || "", r.detail || ""]), total_rows: rows.length }) : '<div class="empty"><b>All quiet</b>No events yet.</div>'}</div>`;
  };

  VIEWS["a-help"] = async () => {
    const rows = await api("/api/admin/help");
    setHelpCount(rows.filter((r) => r.status === "open").length);
    view.innerHTML = head("Help requests", "Messages users sent from Quick help. Your reply shows in their My account page.") +
      `<div class="card"><div class="rowlist">${rows.length ? rows.map((r) => `<div class="lrow"><div class="grow"><div class="t">${esc(r.message)}</div>
        <div class="m">${esc(r.name || "")} · ${esc(r.contact || "")} · ${when(r.ts)}</div>
        ${r.reply ? `<div class="m">Your reply: ${esc(r.reply)}</div>` : `<textarea data-reply="${r.id}" placeholder="Write a reply (for example a temporary password note)"></textarea>`}</div>
        <div class="acts">${r.status === "open" ? `<button class="btn small brick" data-send="${r.id}">Reply and close</button>` : '<span class="badge rev">Closed</span>'}</div></div>`).join("")
        : '<div class="empty"><b>No help requests</b>When users ask for a person, it shows here.</div>'}</div></div>`;
    $$("[data-send]").forEach((b) => (b.onclick = async () => {
      try { await post(`/api/admin/help/${b.dataset.send}/reply`, { reply: $(`[data-reply="${b.dataset.send}"]`).value }); toast("Reply saved.", true); go("a-help"); }
      catch (e) { toast(e.message); }
    }));
  };

  VIEWS["a-settings"] = async () => {
    const s = await api("/api/admin/settings");
    const f = (k, l, hint) => `<label for="s_${k}">${esc(l)}</label><input id="s_${k}" type="number" value="${esc(s[k])}"><p class="hint">${esc(hint)}</p>`;
    view.innerHTML = head("Settings", "Changes apply immediately and are recorded in Admin activity.") +
      `<div class="grid2"><div class="card">${f("max_upload_mb", "Largest upload (MB)", "1 to 50")}${f("max_rows", "Most rows per file", "1,000 to 10,00,000")}
      ${f("retention_days", "Delete uploaded files after (days)", "1 to 365. The Privacy Policy says 30; update it if you change this.")}</div>
      <div class="card"><h3>My money</h3>${f("money_enabled", "My money section on (1) or off (0)", "Off hides it for every user.")}
      ${f("money_ai_categorise", "AI sorting of business payees on (1) or off (0)", "People's names are never sent either way.")}
      ${f("money_retention_days", "Keep transactions for (days)", "30 to 3650. The Privacy Policy says up to 400 days.")}
      ${f("money_max_pdf_pages", "Most pages in a statement PDF", "1 to 200")}</div>
      <div class="card">${f("max_retries", "Self-correction tries", "0 to 5. Each try costs tokens.")}${f("daily_question_limit", "Questions per user per day", "1 to 1000")}
      <button class="btn brick" id="saveSet">Save settings</button></div></div>`;
    $("#saveSet").onclick = async () => {
      const body = {}; ["max_upload_mb", "max_rows", "retention_days", "max_retries", "daily_question_limit", "money_enabled", "money_ai_categorise", "money_retention_days", "money_max_pdf_pages"].forEach((k) => (body[k] = $("#s_" + k).value));
      try { await post("/api/admin/settings", body); await loadMe(); toast("Settings saved.", true); } catch (e) { toast(e.message); }
    };
  };

  VIEWS["a-audit"] = async () => {
    const rows = await api("/api/admin/audit");
    view.innerHTML = head("Admin activity", "Every admin action, for accountability.") +
      `<div class="card">${rows.length ? tableHtml({ kind: "table", columns: ["When", "Admin", "Action", "Detail"], rows: rows.map((r) => [when(r.ts), r.email || "", r.action, r.detail || ""]), total_rows: rows.length })
        : '<div class="empty"><b>No admin actions yet</b></div>'}</div>`;
  };

  VIEWS["a-leads"] = async () => {
    const rows = await api("/api/admin/leads");
    setLeadCount(rows.filter((r) => r.status === "new").length);
    view.innerHTML = head("Sales leads", "People who asked for a call back from the website or Quick help.", `<a class="btn small ghost" href="/api/admin/leads.xlsx">Download Excel</a>`) +
      `<div class="card"><div class="rowlist">${rows.length ? rows.map((r) => `<div class="lrow"><div class="grow"><div class="t">${esc(r.name)}${r.business ? " · " + esc(r.business) : ""}${r.sample ? ' <span class="hint">(sample)</span>' : ""}</div>
        <div class="m">${r.phone ? `<a href="tel:${esc(r.phone.replace(/[^\d+]/g, ""))}">${esc(r.phone)}</a> · ` : ""}${r.email ? `<a href="mailto:${esc(r.email)}">${esc(r.email)}</a> · ` : ""}${esc(r.city || "")} · ${when(r.ts)}</div>
        ${r.message ? `<div class="m">${esc(r.message)}</div>` : ""}</div>
        <div class="acts"><span class="status-pill ${esc(r.status)}">${esc(r.status)}</span>
        <select data-lead="${r.id}" aria-label="Status">${["new", "contacted", "won", "lost"].map((x) => `<option ${x === r.status ? "selected" : ""}>${x}</option>`).join("")}</select></div></div>`).join("")
        : '<div class="empty"><b>No leads yet</b>Requests from the website\'s Contact sales form appear here.</div>'}</div></div>`;
    $$("[data-lead]").forEach((sel) => (sel.onchange = async () => { try { await post("/api/admin/leads/" + sel.dataset.lead, { status: sel.value }); toast("Updated.", true); go("a-leads"); } catch (e) { toast(e.message); } }));
  };
  function setLeadCount(n) { const c = $("#leadCount"); c.textContent = n; c.classList.toggle("hidden", !n); }

  function setHelpCount(n) { const c = $("#helpCount"); c.textContent = n; c.classList.toggle("hidden", !n); }

  // ---------- quick help ----------
  const panel = $("#helpPanel");
  $("#helpFab").onclick = () => { panel.classList.toggle("hidden"); if (!panel.classList.contains("hidden")) $("#helpInput").focus(); };
  $("#helpClose").onclick = () => panel.classList.add("hidden");
  function bubble(text, me) { const b = document.createElement("div"); b.className = "bubble " + (me ? "me" : "bot"); b.textContent = text; $("#helpLog").appendChild(b); $("#helpLog").scrollTop = 1e6; return b; }
  function helpCard(html) { const d = document.createElement("div"); d.className = "help-card"; d.innerHTML = html; $("#helpLog").appendChild(d); $("#helpLog").scrollTop = 1e6; return d; }
  function adminForm(prefill) {
    const c = helpCard(`<b>Message the admin</b><textarea maxlength="1000" placeholder="Describe what you need">${esc(prefill || "")}</textarea>
      <input type="text" maxlength="120" placeholder="Phone or email for the reply (optional)"><button class="btn small brick" type="button">Send to admin</button>`);
    $("button", c).onclick = async () => {
      const msg = $("textarea", c).value.trim(); if (msg.length < 5) { toast("Please describe what you need."); return; }
      try { const r = await post("/api/help/handover", { message: msg, contact: $("input", c).value.trim() }); c.remove();
        bubble("Sent to the Kanakku admin" + (r.emailed ? " (they've been emailed)" : "") + ". The reply will appear in My account → Help messages.");
      } catch (x) { toast(x.message); }
    };
    $("textarea", c).focus();
  }
  async function salesCard() {
    let ct = { phone: "", email: "", whatsapp: "" }; try { ct = await api("/api/contact"); } catch (e) {}
    const tel = ct.phone.replace(/[^\d+]/g, "");
    const c = helpCard(`<b>Contact sales</b><span>Call or WhatsApp <b>${esc(ct.phone)}</b> or email <b>${esc(ct.email)}</b>.</span>
      <div class="contact-row"><a class="btn small" href="tel:${esc(tel)}">Call</a><a class="btn small" target="_blank" rel="noopener" href="https://wa.me/${esc(ct.whatsapp)}">WhatsApp</a><a class="btn small" href="mailto:${esc(ct.email)}?subject=Kanakku%20enquiry">Email</a></div>
      <span class="hint">Or ask for a call back:</span><input type="text" maxlength="20" placeholder="Your phone number" value="">
      <textarea maxlength="1000" placeholder="What do you need? (optional)"></textarea><button class="btn small brick" type="button">Request a call back</button>`);
    $("button", c).onclick = async () => {
      try { await post("/api/sales", { name: ME.name, email: ME.email, business: ME.business, city: ME.city, phone: $("input", c).value.trim(), message: $("textarea", c).value.trim() });
        c.remove(); bubble("Thanks! Our sales team will contact you soon."); } catch (x) { toast(x.message); }
    };
  }
  $("#hSales").onclick = salesCard;
  $("#hAdmin").onclick = () => adminForm("");
  $("#helpForm").onsubmit = async (e) => {
    e.preventDefault();
    const m = $("#helpInput").value.trim(); if (!m) return;
    bubble(m, true); $("#helpInput").value = "";
    const wait = bubble("Checking your books…");
    try {
      const r = await post("/api/help", { message: m });
      wait.textContent = r.answer;
      if (r.sources && r.sources.length) { const s = document.createElement("div"); s.className = "chip-row"; r.sources.forEach((x) => { const c = document.createElement("span"); c.className = "chip"; c.textContent = x; s.appendChild(c); }); $("#helpLog").appendChild(s); }
      const b = document.createElement("button"); b.className = "btn small " + (r.team ? "brick" : "ghost"); b.type = "button";
      b.textContent = r.team ? "Ask the agent team to work it out" : "Need more detail? Ask the agent team";
      b.onclick = async () => { b.disabled = true; try { const x = await post("/api/money/ask", { question: m }); panel.classList.add("hidden"); go("history", x.id); } catch (er) { bubble(er.message); b.disabled = false; } };
      $("#helpLog").appendChild(b); $("#helpLog").scrollTop = 1e6;
    } catch (x) { wait.textContent = x.message; }
  };

  // ---------- start ----------
  async function loadMe() {
    ME = await api("/api/me");
    $("#whoami").textContent = ME.name + " · " + ME.email;
    $("#adminNav").classList.toggle("hidden", ME.role !== "admin");
    $("#moneyNav").classList.toggle("hidden", !ME.money_enabled);
    Object.entries(ME.books || {}).forEach(([k, on]) => $$(".book-" + k).forEach((el) => el.classList.toggle("hidden", !on)));
  }
  loadMe().then(() => {
    const [name, arg] = (location.hash.slice(1) || (ME.role === "admin" ? "a-today" : "home")).split("/");
    go(ME.must_change_pw ? "account" : name, arg);
    if (ME.role === "admin") api("/api/admin/overview").then((o) => { setHelpCount(o.open_help); setLeadCount(o.open_leads); }).catch(() => {});
  });
})();
