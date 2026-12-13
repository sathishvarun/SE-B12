# Data, storage, models and accuracy

## How the data is stored

| What | Table | Notes |
|---|---|---|
| Companies | `tenants` | seats, status, rules (MQL/SQL scores, discount limit, meeting mode, website form key) |
| People who sign in | `users` | bcrypt password hash, role, department, manager, lockout, authenticator secret |
| Customers | `accounts`, `contacts` | consent per channel with note and date; soft delete + anonymise on erasure |
| Sales | `leads`, `opportunities`, `products`, `activities` | lead score + readable reasons + signals |
| Conversations | `messages` | email and WhatsApp, in and out, with delivery status |
| Marketing | `segments`, `templates`, `journeys`, `journey_enrollments` | |
| Service | `cases` | from Quick help or support |
| Agents | `agent_events` | every action and handover; approvals live here |
| Audit | `audit_log` | sign-ins, failures, views, exports, erasures, role changes, approvals |

Local: one SQLite file at `data/crm.db`. Live: PostgreSQL 16 with row-level security.

## How much space

| Item | Approx. size |
|---|---|
| Contact + lead | 2 KB |
| Message | 1 KB |
| Call with transcript and summary | 5–10 KB |
| Agent log line | 0.5 KB |

10,000 contacts × 20 messages each + 2,000 calls ≈ **250 MB**. Keep the same again for backups. A 1,000-contact company uses about 25 MB.

## Models

| Job | Model | Where | Memory |
|---|---|---|---|
| Agent replies, call summaries, Quick help wording | Qwen 2.5 7B Instruct | Ollama on the server | ≈ 8 GB RAM (4-bit) |
| Short spoken replies on the Voice desk, quick tags | Qwen 2.5 1.5B | Ollama | ≈ 2 GB |
| Help search | BM25 (built in) | app | none |
| Speech to text / text to speech | Browser Web Speech API (ta-IN, en-IN) | user's Chrome / Edge | none |

Optional upgrades when the server is bigger:
- Search: `intfloat/multilingual-e5-small` (Sentence Transformers) + Qdrant for large help libraries.
- Phone-line voice: `faster-whisper` (small) for Tamil/English speech to text, AI4Bharat `indic-parler-tts` for natural Tamil speech.
- If the VPS can't hold a 7B model, switch `OLLAMA_MODEL` to `qwen2.5:3b`. Using a cloud model (e.g. Claude) is possible but sends customer text off the server, so it is off by default and should be agreed in writing with each company.

## Accuracy

- **Scores are rules, not guesses.** Same facts → same score, and every point is listed on the lead ("+20 Asked for price or quotation").
- **Numbers never come from AI.** Prices come from Products, amounts from Opportunities, discounts from the Deal agent's rule.
- **Quick help only uses what it found.** It answers from help pages and records you may see, names its source, and opens a Case when it can't answer.
- **Without Ollama nothing breaks.** Agents switch to short fixed replies in English or Tamil.
- **People can always overrule.** Change a stage and tick "Keep this stage"; pause agents per contact or for the company.
