/* Kalam: shared page behaviour (menu, bell, help chat, small helpers). */
(function () {
  "use strict";
  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  window.kalamCsrf = csrf;

  function $(s, root) { return (root || document).querySelector(s); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  // mobile menu
  var menuBtn = $("#menuBtn"), scrim = $("#scrim");
  if (menuBtn) menuBtn.addEventListener("click", function (e) { e.stopPropagation(); document.body.classList.toggle("nav-open"); });
  if (scrim) scrim.addEventListener("click", function () { document.body.classList.remove("nav-open"); });

  // account menu
  var meBtn = $("#meBtn"), meMenu = $("#meMenu");
  if (meBtn) {
    meBtn.addEventListener("click", function (e) { e.stopPropagation(); var o = meMenu.classList.toggle("open"); meBtn.setAttribute("aria-expanded", o); });
    document.addEventListener("click", function (e) { if (!meMenu.contains(e.target)) meMenu.classList.remove("open"); });
  }

  // confirm before destructive actions
  document.addEventListener("submit", function (e) {
    var b = e.submitter || $("[data-confirm]", e.target);
    var msg = b && b.getAttribute && b.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) e.preventDefault();
  });

  // copy buttons
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-copy]");
    if (!b) return;
    var src = $(b.getAttribute("data-copy"));
    if (!src) return;
    var text = src.value != null && src.tagName === "INPUT" ? src.value : src.textContent.trim();
    navigator.clipboard && navigator.clipboard.writeText(text).then(function () {
      var old = b.innerHTML; b.textContent = "Copied"; setTimeout(function () { b.innerHTML = old; }, 1400);
    });
  });

  // password strength meter
  document.querySelectorAll("[data-meter]").forEach(function (inp) {
    var bar = document.getElementById(inp.getAttribute("data-meter"));
    var txt = document.getElementById(inp.getAttribute("data-meter") + "Text");
    inp.addEventListener("input", function () {
      var v = inp.value, s = 0;
      if (v.length >= 10) s++; if (v.length >= 14) s++;
      if (/[a-z]/.test(v) && /[A-Z]/.test(v)) s++;
      if (/\d/.test(v)) s++; if (/[^A-Za-z0-9]/.test(v)) s++;
      var pct = Math.min(100, s * 20), colours = ["#6D1131", "#6D1131", "#8C6B75", "#F2B705", "#F2B705", "#D9A100"];
      if (bar) { bar.style.width = pct + "%"; bar.style.background = colours[s]; }
      if (txt) txt.textContent = v.length < 10 ? "At least 10 characters, with a number or symbol." : ["Weak", "Weak", "Fair", "Good", "Strong", "Very strong"][s];
    });
  });

  // rating chips on reports
  document.querySelectorAll('input[name="rating"]').forEach(function (r) {
    r.addEventListener("change", function () {
      document.querySelectorAll('input[name="rating"]').forEach(function (o) {
        var l = o.closest("label"); l.classList.remove("chip-saffron", "chip-copper");
        if (o.checked) l.classList.add(o.value === "1" ? "chip-saffron" : "chip-copper");
      });
    });
  });

  // notification bell
  var bellBtn = $("#bellBtn"), drop = $("#bellDrop"), badge = $("#bellBadge"), list = $("#bellList");
  function paint(data) {
    if (!badge) return;
    badge.textContent = data.unread; badge.hidden = !data.unread;
    if (!list) return;
    list.innerHTML = "";
    if (!data.items.length) { var e = el("div", "item"); e.appendChild(el("span", "", "No notifications yet.")); list.appendChild(e); return; }
    data.items.forEach(function (n) {
      var a = el("a", "item" + (n.read ? "" : " unread"));
      a.href = n.link && n.link.charAt(0) === "/" ? n.link : "/app/notifications";
      a.appendChild(el("b", "", n.title));
      a.appendChild(el("span", "", (n.body ? n.body.slice(0, 110) + " · " : "") + n.at));
      list.appendChild(a);
    });
  }
  function load() {
    fetch("/api/notifications", { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) paint(d); }).catch(function () {});
  }
  if (bellBtn) {
    load(); setInterval(load, 30000);
    bellBtn.addEventListener("click", function (e) {
      e.stopPropagation(); var open = drop.classList.toggle("open"); bellBtn.setAttribute("aria-expanded", open);
    });
    document.addEventListener("click", function (e) { if (drop && !drop.contains(e.target)) drop.classList.remove("open"); });
    var readBtn = $("#bellRead");
    if (readBtn) readBtn.addEventListener("click", function () {
      fetch("/api/notifications/read", { method: "POST", headers: { "X-CSRF-Token": csrf }, credentials: "same-origin" }).then(load);
    });
  }

  // quick help chat: answers from the product guide, hands over to a person
  var GUIDE = [
    [/how.*(work|use)|what is kalam|agents?|crew/i, "Brief the crew in the Arena: your idea, one or two Tamil Nadu cities and your customer. The Manager assigns seven specialists and you watch them live. In about 5 minutes you get a mission with a 0 to 100 launch score. Each part of it sits with the agent that made it, in the crew rail on the left."],
    [/how many|limit|reports? (left|per)|quota/i, "Each account can brief the crew a few times a day (the count is in the Arena). The limit resets at midnight, India time. The sample report doesn't count."],
    [/price|source|where.*(data|number)|accurate|trust/i, "Prices come from public web pages and Google Maps, found live. Every price must have a working source link or the agent has to redo the work. Each claim shows high, medium or low confidence."],
    [/forgot|password|recovery|locked/i, "Use 'Forgot password' on the sign-in page with the recovery code you saved at sign-up. Lost the code too? Use 'Talk to a person' below and the admin will reset it."],
    [/private|privacy|data|safe|secure/i, "Only your idea, cities and customer go to the AI and search services, never your name or email. Reports are visible only to you unless you create a share link. See the privacy notice for details."],
    [/share|send.*report|link/i, "Open a mission, stay on the Verdict page and use 'Create share link'. Anyone with the link can read it for 7 days, and you can switch it off any time."],
    [/pdf|deck|download|slides?/i, "Every mission has PDF, pitch deck PDF and Markdown downloads at the top of the mission page."],
    [/tamil|translat|language/i, "Open a mission's Verdict page and press 'Read in Tamil' for a short Tamil summary."],
    [/watch|price change|weekly/i, "Turn on 'Watch these rivals' on a mission's Verdict page. Kalam re-checks their prices every week; moves show in the Rivals watchlist and under the bell."],
    [/argue|debate|devil/i, "The Devil's advocate argues against your idea and the Strategist must answer each point. Open Objections in a mission and press 'Send the Devil's advocate back' for a fresh round (up to 3)."],
    [/cost|free|pay|price of kalam|plan/i, "Kalam is a free demo. There are no plans or payments."],
    [/delete|remove/i, "Open the mission's Verdict page and use 'Delete mission' at the bottom. To delete your whole account, message the team."]
  ];
  var fab = $("#helpFab"), panel = $("#helpPanel"), body = $("#helpBody"), form = $("#helpForm"), input = $("#helpInput");
  function bubble(text, who) { var b = el("div", "bubble " + who, text); body.appendChild(b); body.scrollTop = body.scrollHeight; return b; }
  function answer(q) {
    bubble(q, "user");
    var hit = GUIDE.find(function (g) { return g[0].test(q); });
    var b = bubble(hit ? hit[1] : "I'm not sure about that one. A person from the team can help.", "assistant");
    var a = el("a", "", hit ? "Still stuck? Talk to a person" : "Talk to a person");
    a.href = "/contact?q=" + encodeURIComponent(q); a.style.display = "block"; a.style.marginTop = "6px";
    b.appendChild(a);
  }
  if (fab) {
    fab.addEventListener("click", function () { var o = panel.classList.toggle("open"); fab.setAttribute("aria-expanded", o); if (o) input.focus(); });
    $("#helpClose").addEventListener("click", function () { panel.classList.remove("open"); fab.setAttribute("aria-expanded", false); });
    $("#helpQuick").addEventListener("click", function (e) { if (e.target.tagName === "BUTTON") answer(e.target.textContent); });
    form.addEventListener("submit", function (e) { e.preventDefault(); var q = input.value.trim(); if (!q) return; input.value = ""; answer(q.slice(0, 300)); });
  }

  // installable app
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
  }
})();
