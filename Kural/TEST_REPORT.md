# Test report — 7 Dec 2026 (v3: duplicates, photos, ward scorecard, responsive, live hosting)
- Automated tests: **37 passed** — zones/wards, demo ward team scope, CSV validation, PII masking, ward matcher,
  OpenAI structured-output chain, retry → needs review, agent hierarchy (1 main, 6 sub, 19 children) with every
  hand-over through main, urgency safety override, 3-level escalation, citizen report / track / rating, voice
  complaints and phone webhook token, RAG quick help (found / not found, EN + TA), and new:
  - duplicate reports are linked, different problems stay separate, closing the first closes the linked ones;
  - photos: wrong tracking number refused, non-image refused, one citizen photo only, resized to ≤1600 px with
    **no EXIF/GPS left**, ward team can add "after" photo, signed-out users and other wards' officers get no access;
  - public ward scorecard sorted, scores 0–100, no personal fields;
  - health check, production guard (refuses demo data unless SHOWCASE=1), security headers, cookie flags.
- Browser sweep (`tools/qa/sweep.py`): **171 page views, 0 issues** — public pages, ward team and admin on desktop,
  iPhone 390 px and Android 360 px, Tamil and large-text modes: no console errors, no failed requests, no sideways
  scrolling, no password in HTML, no browser storage.
- Layout audit at 360 / 390 / 768 / 1280 px: no text overlapping or running off screen; phone menu opens and closes.
- Production run (same files and settings as the Docker image): health check OK, HSTS on, `Secure` cookie, demo data loaded.
