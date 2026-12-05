# Test report — 5 Dec 2026 (v2: government portal + multi-agent + OpenAI)
- Automated tests: 24 passed — zones/wards master (5 × 100), demo officer scoped to West zone, CSV validation,
  PII masking, ward matcher formats (Ward 45 / W45 / வார்டு 45 / 45), demo-engine accuracy, OpenAI structured-output
  chain, retry → needs review, agent hierarchy (1 main, 6 sub, 3 children each) and hand-overs only through main,
  urgency safety override, tone checker, 3-level escalation, citizen lodge/track/feedback, citizen form guards,
  officer cannot read/change/upload for other wards, bulk upload skips other wards and duplicates, admin-only routes,
  officer disable, ward master edit, reports + Excel export, brief, dashboard counts = table, lockout, cookie flags +
  security headers, sign-out everywhere, output escaping, production guard (refuses demo seed).
- Browser sweep (tools/qa/sweep.py): 180 page views — 17 public pages, 26 officer pages and 16 admin pages on desktop
  1440px, iPhone 390px and Android 360px, plus Tamil + large-text mode. 0 console errors, 0 failed requests,
  0 sideways scrolling, no password in HTML, no browser storage.
- Not tested here: live OpenAI calls (no key in the build environment).
