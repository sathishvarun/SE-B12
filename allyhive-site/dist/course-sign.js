/* Signing the course terms: draws the signature, checks the form, sends it to /api/course-terms. */
(() => {
  const form = document.getElementById("course-terms"); if (!form) return;
  const $ = (id) => document.getElementById(id), t0 = Date.now(), W = 600, H = 200;
  const pad = $("ct-pad"), g = pad.getContext("2d"), box = pad.parentElement, hint = $("ct-pad-h"), nodraw = $("ct-nodraw");
  let strokes = [], cur = null;
  const paint = () => {
    g.clearRect(0, 0, 1200, 400); g.lineWidth = 6; g.lineCap = g.lineJoin = "round"; g.strokeStyle = "#1f3d2b";
    for (const s of strokes) { g.beginPath(); g.moveTo(s[0] * 2, s[1] * 2); for (let i = 2; i < s.length; i += 2) g.lineTo(s[i] * 2, s[i + 1] * 2); if (s.length === 2) g.lineTo(s[0] * 2 + 1, s[1] * 2); g.stroke(); }
    hint.hidden = strokes.length > 0; hint.style.display = strokes.length ? "none" : "";
  };
  const at = (ev) => { const r = pad.getBoundingClientRect(), c = (v, m) => Math.max(0, Math.min(m, Math.round(v))); return [c((ev.clientX - r.left) / r.width * W, W), c((ev.clientY - r.top) / r.height * H, H)]; };
  const total = () => strokes.reduce((n, s) => n + s.length, 0);
  pad.addEventListener("pointerdown", (ev) => { if (strokes.length >= 60) return; ev.preventDefault(); pad.setPointerCapture(ev.pointerId); cur = at(ev); strokes.push(cur); err("sign", ""); paint(); });
  pad.addEventListener("pointermove", (ev) => { if (!cur || total() > 2300) return; const p = at(ev), n = cur.length; if (Math.hypot(p[0] - cur[n - 2], p[1] - cur[n - 1]) >= 3) { cur.push(p[0], p[1]); paint(); } });
  for (const k of ["pointerup", "pointercancel"]) pad.addEventListener(k, () => { cur = null; });
  $("ct-clear").addEventListener("click", () => { strokes = []; paint(); });
  nodraw.addEventListener("change", () => { box.classList.toggle("off", nodraw.checked); if (nodraw.checked) { strokes = []; paint(); err("sign", ""); } });

  function err(field, msg) {
    const p = $("ct-" + field + "-e"), i = $("ct-" + field); if (p) p.textContent = msg;
    if (i && i.setAttribute) { if (msg) i.setAttribute("aria-invalid", "true"); else i.removeAttribute("aria-invalid"); }
  }
  form.addEventListener("input", (ev) => { if (ev.target.name) err(ev.target.name, ""); err("form", ""); });
  const v = (n) => form.elements[n].value.trim().replace(/\s+/g, " "), on = (n) => form.elements[n].checked;
  function check() {
    const bad = [];
    if (v("name").length < 2) bad.push(["name", "Please write your full name."]);
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v("email"))) bad.push(["email", "Please enter a valid email address, like name@gmail.com."]);
    if (v("phone").replace(/\D/g, "").length < 10) bad.push(["phone", "Please enter your 10-digit mobile number."]);
    if (!/^ah-?ai-?batch-?\d{1,3}$/i.test(v("batch").replace(/ /g, ""))) bad.push(["batch", "Please write your batch name like AH-AI-Batch1."]);
    if (!on("agree")) bad.push(["agree", "Please tick this box to agree to the course terms."]);
    if (!on("privacy")) bad.push(["privacy", "Please tick this box so we may use your details for the course."]);
    if (!on("adult")) bad.push(["adult", "You must be 18 or older. If not, a parent or guardian should contact us first."]);
    if (!nodraw.checked && total() < 8) bad.push(["sign", "Please draw your signature in the box."]);
    if (!v("typed") || v("typed").toLowerCase() !== v("name").toLowerCase()) bad.push(["typed", "Please type your full name exactly as you wrote it above."]);
    return bad;
  }
  const go = (f) => { const i = $("ct-" + f) || pad; i.focus({ preventScroll: true }); (i.closest(".ct-f") || form).scrollIntoView({ block: "center" }); };
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    for (const f of ["name", "email", "phone", "batch", "agree", "privacy", "adult", "sign", "typed", "form"]) err(f, "");
    const bad = check(); bad.forEach(([f, m]) => err(f, m)); if (bad.length) return go(bad[0][0]);
    const b = $("ct-send"); b.disabled = true; b.textContent = "Sending\u2026";
    try {
      const r = await fetch("/api/course-terms", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
        name: v("name"), email: v("email"), phone: v("phone"), batch: v("batch"), typed: v("typed"), strokes, no_draw: nodraw.checked, agree: on("agree"), privacy: on("privacy"), adult: on("adult"),
        version: form.dataset.version, website: form.elements.website.value, elapsed_ms: Date.now() - t0 }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d.ok) { const f = d.field || "form"; err(f, d.error || "Something went wrong. Please try again."); if (d.field) go(f); return; }
      const out = $("ct-done"), add = (tag, txt) => { const x = document.createElement(tag); x.textContent = txt; out.append(x); };
      out.textContent = ""; $("sign-h").hidden = true; form.hidden = true; out.hidden = false;
      if (d.again) { add("h2", "You have already signed"); add("p", "We have your signed terms for this batch. You do not need to do anything more."); }
      else { add("h2", "Thank you. You have signed."); add("p", "Reference: " + d.ref + ". Signed on " + d.signed + "."); add("p", "We sent your signed PDF to " + v("email") + ". Open that email and press \u201cConfirm my email\u201d."); add("p", "Our team will then open the course for you."); }
      out.focus(); out.scrollIntoView({ block: "center" });
    } catch (e) { err("form", "No connection. Your signature is still here. Please try again."); }
    finally { b.disabled = false; b.textContent = "Sign and send"; }
  });
  $("ct-date").textContent = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata" });
  paint();
})();
