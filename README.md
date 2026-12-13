# SE-B12 — Generative AI & Agentic Automation Portfolio

Demo projects by **[Sathish Sakthivel](https://github.com/sathishvarun)** — senior marketing automation specialist — showing how AI can automate real business work: RAG assistants, n8n workflows, multi-agent systems, fine-tuned models and live deployments. New projects are added regularly.

👉 **Full profile, featured projects and descriptions:** [github.com/sathishvarun](https://github.com/sathishvarun)

## 🚀 Live apps
- **SK Mini Mart CRM + ERP** (multi-company CRM, ERP and agents with a Tamil/English voice assistant) — [try the demo](https://skcrm.sathishsakthivel.tech/demo) · [code](SK-MiniMart-CRM)
- **Kural** (LangChain multi-agent grievance desk for cities and panchayats) — [live](https://kural.sathishsakthivel.tech) · [code](Kural)
- **Kanakku** (AutoGen multi-agent accounts for shop owners: shop + home books) — https://kanakku.sathishsakthivel.tech · [code](Kanakku)
- **Kalam** (CrewAI competitor research for Tamil Nadu founders) — https://kalam.sathishsakthivel.tech · [code](Kalam)
- **Virundhu** (review intelligence for Tamil Nadu restaurants) — https://virundhu.sathishsakthivel.tech · [code](Virundhu)
- **AI Help Desk** (AutoGen + RAG + human approval) — https://helpdesk.sathishsakthivel.tech · [code](Week5/smart-helpdesk-agents)
- **AI Customer Support Desk** (3-agent AutoGen) — https://support.sathishsakthivel.tech · [code](Week5/support-desk-project)

## ⭐ Newest project
- **SK Mini Mart CRM + ERP — one place for customers, money and people** (FastAPI + PostgreSQL 16 row-level security + Jinja + Docker/Traefik): multi-company CRM and ERP with a Main agent and 13 sub-agents (lead scoring, reach-out, meetings, deals, journeys, helpdesk routing, SLA, stock, collections, task reminders). Strict role-based menus for CEO, CFO, COO, CWO, ten department heads, team leads, seniors, juniors and assistants; quotations, GST invoices, collections, payroll (PF/ESI/PT/TDS), leave, attendance, expense claims, assets, suppliers and purchase orders. Staff who can't type can **speak in Tamil or English** to create tasks, leave, claims, leads and notes. README has diagrams of what every login sees. [code & diagrams](SK-MiniMart-CRM) · [try the demo: one-click logins per role](https://skcrm.sathishsakthivel.tech/demo)
- **Kural — every complaint, sorted before anyone reads it** (LangChain LCEL + OpenAI + FastAPI + SQLite + RAG): a Main Agent hands work to six sub-agents (Intake, Ward Routing, Triage, Reply, Escalation, Insight), each with three child agents. Citizens report by typing or by voice in English, Tamil or Hindi, with mobile number, town, ward and location; ward teams see only their wards, admin sees all five zones and 100 wards; late items escalate ward → zone → city automatically. Quick help answers only from the site's own knowledge base, plus a narrated product tour in three languages, duplicate-report linking, before/after photos and a public ward scorecard. [live demo](https://kural.sathishsakthivel.tech) · [code & concepts](Kural)
- **Kanakku — every கணக்கு, shop and home** (Microsoft AutoGen SelectorGroupChat + OpenAI + FastAPI + RAG + Docker/Traefik): a main agent leads sub-agent teams — a self-correcting data analyst (Planner, Coder, sandboxed Executor, Reviewer) and a money team (Importer, Categoriser, Expense, Income, Cash Book, Credit, Loan and Savings agents). PhonePe/GPay/Paytm/bank statement imports with duplicate removal, petty cash, credit book, loans and EMI maths, gold loans, chit funds, bills, a RAG chat over each user's own books, and an admin console with cost and privacy controls. [code & concepts](Kanakku) · [live](https://kanakku.sathishsakthivel.tech)
- **Kalam — know your competitors before you launch** (CrewAI hierarchical crew + Claude + SerpApi + FastAPI + Docker/Traefik): a Manager agent briefs four agents (Market Researcher, Review Analyst, Strategy Analyst, Report Writer), checks their work with guardrails and sends weak work back; the founder watches them live and gets a 6-section report where every price has a source. Share links, two-city comparison, fresh re-runs, PDF/Markdown download, and an admin view of Claude + SerpApi cost per report. [code & concepts](Kalam) · [live](https://kalam.sathishsakthivel.tech)
- **Virundhu — every guest, heard** (FastAPI + PostgreSQL + Redis/ARQ + LangChain + React 19 + Docker/Traefik): Google, QR, Zomato and Swiggy reviews in one inbox, read in Tamil, Tanglish and English, instant food-safety alerts, reply drafts, Quick help chat with hand-over to a person, admin console with billing and audit. [code & concepts](Virundhu) · [live](https://virundhu.sathishsakthivel.tech)
- **Beldex AI — bilingual crypto assistant** (FastAPI + LangChain RAG + FAISS/BM25 + CrewAI + Playwright + voice + Docker): separate user/admin sign-in, answers in English or Tamil (text or voice) with sources, and an admin console for sessions, time used, tokens, cost and CPU. [code & setup](beldex) · [live demo](https://demo.sathishsakthivel.tech)

## 🗂️ Projects by folder
| Folder | Focus | Highlights |
|---|---|---|
| [Week 1](Week1) | Python, APIs, local models | [FastAPI & Streamlit](Week1/Day4), [Ollama / Transformers](Week1/Day5) |
| [Week 2](Week2) | Prompting & RAG | [Prompting](Week2/Day1), [Traced RAG](Week2/Day3), [Multi-PDF RAG](Week2/Day4), [Shopping assistant](Week2/Day5) |
| [Week 3](Week3) | Graph RAG, n8n, Python automation | [Neo4j + Guardrails](Week3/Day1), [n8n setup](Week3/Day2), [AI ETL (n8n)](Week3/Day3/N8N%20P1), [Data routing](Week3/Day3/Workflow2), [Python ETL](Week3/Day3/AI%20Autmation%20using%20Python), [Scraper](Week3/Day5) |
| [Week 4](Week4) | n8n agents & CrewAI | [Telegram agents](Week4/Day1), [n8n agent workflows](Week4/Day2), [Travel planner](Week4/Day3), [Newsletter crew](Week4/Day4), [Support crew](Week4/Day5/support-agent) |
| [Week 5](Week5) | AutoGen multi-agent | [HR agent](Week5/Day1/hr-agent), [Weather agent](Week5/Day2/weather-news-agent), [Support hub](Week5/Day3/autogen-support-hub), [Support desk](Week5/support-desk-project), [AI Help Desk](Week5/smart-helpdesk-agents) |
| [Week 6](Week6) | Fine-tuning & distillation | [Marketing AI Assistant (LoRA + RAG)](Week6/Day1-Day2/Marketing_AI_Assistant), [SLM distillation](Week6/Day3-Day4/slm-distillation) |
| [sathish-portfolio](sathish-portfolio) | Portfolio website | [sathishsakthivel.tech: one self-contained page, in-browser Ask-me agent (BM25), Tamil voice](sathish-portfolio) |
| [SK-MiniMart-CRM](SK-MiniMart-CRM) | CRM + ERP SaaS | [Multi-company CRM/ERP: role-based views, 13 agents, Tamil/English voice assistant, GST, payroll](SK-MiniMart-CRM) |
| [Kural](Kural) | LangChain multi-agent SaaS | [Civic grievance desk: agent hierarchy, voice complaints, wards and zones, RAG help](Kural) |
| [Kanakku](Kanakku) | AutoGen multi-agent SaaS | [Shop + home accounts: agent teams, UPI imports, loans, chits, RAG chat, admin](Kanakku) |
| [Kalam](Kalam) | CrewAI multi-agent app | [Hierarchical crew: Manager + 4 agents, live tracker, sourced reports, admin costs](Kalam) |
| [Virundhu](Virundhu) | Full-stack SaaS | [Restaurant review intelligence: AI reading, alerts, billing, admin](Virundhu) |
| [beldex](beldex) | Full-stack AI product | [Beldex AI: RAG + agents + voice + admin analytics](beldex) |
| [Live session](Offline%20Session/Live%20Session%2024-10-2026) | Vector search | [Hybrid music search (Qdrant)](Offline%20Session/Live%20Session%2024-10-2026/spotify-hybrid-search) |

> Each project folder has its own README or source with setup steps. API keys are loaded from a local `.env` file (see `.env.example`) — never commit real keys.
