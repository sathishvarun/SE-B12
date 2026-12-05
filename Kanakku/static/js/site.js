// Landing page: the typing demo and scroll reveals.
(function () {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const els = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !reduce) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    els.forEach((el) => io.observe(el));
  } else { els.forEach((el) => el.classList.add("in")); }

  // Contact sales
  const form = document.getElementById("salesForm");
  if (form) {
    fetch("/api/contact").then((r) => r.json()).then((c) => {
      const tel = c.phone.replace(/[^\d+]/g, "");
      document.getElementById("sPhone").href = "tel:" + tel; document.getElementById("sPhoneT").textContent = "Call " + c.phone;
      document.getElementById("sWa").href = "https://wa.me/" + c.whatsapp + "?text=" + encodeURIComponent("Hi, I'd like to know more about Kanakku.");
      document.getElementById("sMail").href = "mailto:" + c.email + "?subject=" + encodeURIComponent("Kanakku enquiry");
      document.getElementById("sMailT").textContent = c.email;
    }).catch(() => {});
    form.onsubmit = async (e) => {
      e.preventDefault();
      const out = document.getElementById("sfOut"), btn = document.getElementById("sfBtn");
      const csrf = (document.cookie.match(/(?:^|; )kk_csrf=([^;]+)/) || [])[1] || "";
      const v = (id) => document.getElementById(id).value.trim();
      btn.disabled = true;
      try {
        const r = await fetch("/api/sales", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({ name: v("sfName"), phone: v("sfPhone"), email: v("sfEmail"), business: v("sfBiz"), city: v("sfCity"), message: v("sfMsg") }) });
        const j = await r.json();
        if (!r.ok) throw new Error(j.error || "Something went wrong.");
        out.className = "msg ok"; out.textContent = "Thank you! We'll call you soon. You can also call " + j.phone + "."; form.reset();
      } catch (x) { out.className = "msg err"; out.textContent = x.message; }
      btn.disabled = false;
    };
  }

  const textEl = document.getElementById("demoText");
  if (!textEl) return;
  const chips = Array.from(document.querySelectorAll("#demoAgents .agent-chip"));
  const num = document.getElementById("demoNum");
  const label = document.getElementById("demoLabel");
  const stamp = document.getElementById("demoStamp");
  const demos = [
    { q: "How much did we sell by UPI in November?", v: 17209, l: "UPI sales, November" },
    { q: "கடந்த மாதம் அதிகம் விற்ற பொருள் எது?", v: 39150, l: "Ponni Rice 25kg — top seller" },
    { q: "Total sales from June to November?", v: 499806, l: "6 months of sales" },
  ];
  const fmt = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  async function play(i) {
    const d = demos[i % demos.length];
    textEl.textContent = ""; stamp.classList.remove("show"); num.textContent = "₹0"; label.textContent = "thinking…";
    chips.forEach((c) => c.classList.remove("on", "done"));
    if (reduce) { textEl.textContent = d.q; num.textContent = fmt(d.v); label.textContent = d.l; stamp.classList.add("show"); return; }
    for (const ch of d.q) { textEl.textContent += ch; await wait(38); }
    for (const c of chips) { c.classList.add("on"); await wait(420); c.classList.remove("on"); c.classList.add("done"); }
    const t0 = performance.now();
    await new Promise((res) => {
      function step(t) { const p = Math.min(1, (t - t0) / 900); num.textContent = fmt(d.v * (1 - Math.pow(1 - p, 3))); p < 1 ? requestAnimationFrame(step) : res(); }
      requestAnimationFrame(step);
    });
    label.textContent = d.l; stamp.classList.add("show");
    await wait(3200); play(i + 1);
  }
  play(0);
})();
