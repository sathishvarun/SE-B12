(function () {
  const $ = (id) => document.getElementById(id);
  const csrf = () => (document.cookie.match(/(?:^|; )kk_csrf=([^;]+)/) || [])[1] || "";
  function show(text, ok) { const m = $("msg"); m.textContent = text; m.className = "msg " + (ok ? "ok" : "err"); }
  async function post(url, data) {
    const r = await fetch(url, { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(data) });
    let j = {}; try { j = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error(j.error || "Something went wrong.");
    return j;
  }
  function tab(up) {
    $("tabIn").classList.toggle("on", !up); $("tabUp").classList.toggle("on", up);
    $("inForm").classList.toggle("hidden", up); $("upForm").classList.toggle("hidden", !up); $("fpForm").classList.add("hidden");
    $("title").textContent = up ? "Create your free account" : "Welcome back";
    $("msg").className = "msg hidden";
  }
  $("tabIn").onclick = () => tab(false);
  $("tabUp").onclick = () => tab(true);
  if (location.hash === "#create") tab(true);

  const err = new URLSearchParams(location.search).get("err");
  const errs = { google: "Google sign-in didn't finish. Please try again.", google_off: "Google sign-in isn't switched on yet. Use email for now.",
    blocked: "This account is blocked.", admin_google: "The admin account signs in with email and password." };
  if (err && errs[err]) show(errs[err]);

  fetch("/api/auth/config").then((r) => r.json()).then((c) => {
    if (c.google) { $("googleBtn").classList.remove("hidden"); $("orLine").classList.remove("hidden"); }
  }).catch(() => {});

  $("inForm").onsubmit = async (e) => {
    e.preventDefault(); $("inBtn").disabled = true;
    try { await post("/api/auth/login", { email: $("inEmail").value.trim(), password: $("inPw").value }); location.href = "/app"; }
    catch (x) { show(x.message); $("inBtn").disabled = false; }
  };
  $("upForm").onsubmit = async (e) => {
    e.preventDefault(); $("upBtn").disabled = true;
    try {
      await post("/api/auth/signup", { name: $("upName").value.trim(), business: $("upBiz").value.trim(), city: $("upCity").value.trim(),
        email: $("upEmail").value.trim(), password: $("upPw").value, consent: $("upConsent").checked });
      location.href = "/app#upload";
    } catch (x) { show(x.message); $("upBtn").disabled = false; }
  };
  $("forgotLink").onclick = (e) => { e.preventDefault(); $("inForm").classList.add("hidden"); $("fpForm").classList.remove("hidden");
    $("title").textContent = "Reset your password"; $("fpEmail").value = $("inEmail").value; $("fpEmail").focus(); };
  $("fpBack").onclick = () => tab(false);
  $("fpForm").onsubmit = async (e) => {
    e.preventDefault(); $("fpBtn").disabled = true;
    try {
      await post("/api/help/handover", { contact: $("fpEmail").value.trim(), message: "Password reset request. " + $("fpNote").value.trim() });
      show("Request sent. The admin will set a temporary password and contact you.", true); tab(false);
    } catch (x) { show(x.message); }
    $("fpBtn").disabled = false;
  };
  $("demoBtn").onclick = async () => {
    try { await post("/api/auth/demo", {}); location.href = "/app"; } catch (x) { show(x.message); }
  };
  if (location.hash === "#demo") $("demoBtn").focus();
})();
