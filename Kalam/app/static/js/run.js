/* Kalam: live tracker. Streams what the agents do (Server-Sent Events) and lights up each agent card. */
(function () {
  "use strict";
  var tracker = document.getElementById("tracker");
  if (!tracker) return;
  var runId = tracker.getAttribute("data-run");
  var timeline = document.getElementById("timeline");
  var cards = {};
  tracker.querySelectorAll(".tk").forEach(function (c) { cards[c.getAttribute("data-agent")] = c; });
  var start = Date.now(), lastId = 0, finished = false;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function short(t, n) { t = String(t || ""); return t.length > n ? t.slice(0, n - 1) + "…" : t; }
  function setCard(name, state, label, found) {
    var c = cards[name]; if (!c) return;
    if (state === "working") Object.keys(cards).forEach(function (k) { if (k !== name && k !== "Manager") cards[k].classList.remove("working"); });
    c.classList.remove("working", "done"); c.classList.add(state);
    c.querySelector(".st").textContent = label;
    if (found) c.querySelector(".found").textContent = short(found, 110);
  }
  function add(ev) {
    var row = el("div", "ev " + ev.kind);
    row.appendChild(el("time", "", ev.at));
    var box = el("div"), who = el("div", "who");
    who.appendChild(el("span", "", ev.agent || "Kalam"));
    if (ev.target) { who.appendChild(el("span", "arrow", "→")); who.appendChild(el("span", "", ev.target)); }
    var tag = { handover: "gives the task", report_back: "reports back", tool: "working", task: "approved", done: "finished", error: "problem", guardrail: "sent back" }[ev.kind];
    if (tag) who.appendChild(el("span", "chip", tag));
    box.appendChild(who); box.appendChild(el("div", "txt", ev.text)); row.appendChild(box);
    timeline.appendChild(row); timeline.scrollTop = timeline.scrollHeight;

    if (ev.kind === "handover") { setCard("Manager", "working", "Giving out tasks"); setCard(ev.target, "working", "Working…"); }
    else if (ev.kind === "report_back") { setCard(ev.agent, "done", "Done ✓", ev.text); }
    else if (ev.kind === "tool") { setCard(ev.agent, "working", "Working…", ev.text); }
    else if (ev.kind === "guardrail") { setCard(ev.target, "working", "Fixing its answer", ev.text); }
    else if (ev.kind === "done") { Object.keys(cards).forEach(function (k) { setCard(k, "done", "Done ✓"); }); }
  }
  function status(d) {
    if (d.searches != null) document.getElementById("statSearch").textContent = d.searches;
    if (["done", "failed", "cancelled"].indexOf(d.status) >= 0 && !finished) {
      finished = true;
      document.getElementById("liveTag").textContent = "";
      var stop = document.getElementById("stopForm"); if (stop) stop.remove();
      if (d.status === "done") { document.getElementById("doneBox").hidden = false; window.scrollTo({ top: 0, behavior: "smooth" }); }
      else {
        var f = document.getElementById("failBox"); f.hidden = false;
        if (d.status === "cancelled") f.firstChild.textContent = "The research was stopped. ";
        else if (d.error) f.firstChild.textContent = d.error + " ";
        Object.keys(cards).forEach(function (k) { cards[k].classList.remove("working"); });
      }
    }
  }
  function connect() {
    var es = new EventSource("/api/runs/" + encodeURIComponent(runId) + "/events?after=" + lastId);
    es.addEventListener("step", function (m) { var ev = JSON.parse(m.data); lastId = ev.id; add(ev); });
    es.addEventListener("status", function (m) { status(JSON.parse(m.data)); });
    es.onerror = function () { es.close(); if (!finished) setTimeout(connect, 3000); };
  }
  connect();
  setInterval(function () {
    if (finished) return;
    var s = Math.floor((Date.now() - start) / 1000);
    document.getElementById("elapsed").textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  }, 1000);
})();
