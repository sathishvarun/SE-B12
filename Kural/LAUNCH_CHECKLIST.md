# Kural launch checklist  (✅ built & tested · ⏳ needs you · ❌ not built by decision)

| Area | Item | Status |
|---|---|---|
| Public | Gov-style header, accessibility bar (A-/A/A+, contrast, skip link), English/Tamil, ticker, footer | ✅ |
| Public | Lodge (zone→ward, consent, honeypot, rate limit), Track (number + last 4), Feedback stars | ✅ |
| Public | Know your ward, Zone offices, Departments, Citizen's Charter, Public dashboard, Dept performance, FAQ, Contact, Grievance officer, How AI works | ✅ |
| Officer | Ward picker, dashboard, heat map, 9 grievance views, detail with timeline, assign field staff, resolve with note, correct AI tags | ✅ |
| Officer | Lodge on behalf, bulk CSV (skips other wards + duplicates), intake log, field staff | ✅ |
| Officer | Weekly brief, SLA compliance, department report, citizen feedback, Excel export | ✅ |
| Admin | City dashboard, zone-wise, ward-wise (100), alerts, coverage | ✅ |
| Admin | Officers (create, levels, ward assignment, disable, reset password), zones & wards master, departments & SLA | ✅ |
| Admin | Audit log, security page (lockouts, failed sign-ins) | ✅ |
| Agents | Main + 6 sub + 18 child agents, hand-overs via main, run log, per-agent stats, token cost | ✅ |
| Agents | 3-level escalation sweep every 10 minutes + manual button | ✅ |
| AI | OpenAI via langchain-openai, one provider | ✅ code; ⏳ verify live with your key |
| Demo | Demo ward officer + 276 sample petitions + citizen samples (demo engine, no AI cost) | ✅ |
| Security | bcrypt, HttpOnly cookie, lockout, server-side ward scope, admin-only routes, CSP, rate limits, PII masking | ✅ tested |
| Legal | Privacy policy, terms, consent at lodge | ✅ draft; ⏳ lawyer review |
| Not in pilot | Email/SMS/WhatsApp notifications to citizens, payments, Google sign-in for officers | ❌ (ask when needed) |
| Real data | Real zone/ward → area mapping for a customer city | ⏳ admin fills in Zones & wards master |
| Voice | Citizens speak complaints (Tamil/English/Hindi) with mobile, ward, town, GPS; audio playable by the ward team and admin | ✅ |
| Voice | AI transcription (OpenAI) | ✅ code; ⏳ live with your key (demo uses the browser's own speech recognition) |
| Voice | Phone-call line via IVR provider webhook `/api/voice/call` | ✅ code + tests; ⏳ Exotel/Twilio account + `VOICE_WEBHOOK_TOKEN` |
| Help | Quick help = RAG over all site content (EN/TA/HI), says "not available" otherwise | ✅ |
| Video | 19-scene tour, captions in EN/TA/HI, language picker | ✅ |
| Video | Natural voice-over EN/TA/HI (OpenAI TTS) | ⏳ built automatically by `./start.sh` on your Mac (needs internet + key) |
| A11y | Text size A- A A+ A++ and high contrast (header, footer, workspace) | ✅ tested |
| Launch | GitHub, VPS, HTTPS | ✅ approved 7 Dec 2026 |
| Agents | Duplicate Finder agent (repeat reports linked, close together) | ✅ built and tested |
| Citizen | Before / after photos (GPS stripped, private to citizen + ward team) | ✅ built and tested |
| Citizen | Public ward scorecard | ✅ built and tested |
| Citizen | WhatsApp share of tracking number | ✅ built |
| Design | Phone / tablet / laptop layouts | ✅ audited at 360, 390, 768, 1280 px |
| Launch | Docker image + VPS install script (Traefik HTTPS, backups, non-root, caps dropped) | ✅ built |
| Launch | DNS record kural.sathishsakthivel.tech | ⏳ set in hPanel |
| Launch | Live install on VPS (paste OpenAI key when asked) | ⏳ needs the owner |

