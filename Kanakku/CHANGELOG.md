# Changelog

## 1.5.0 — 5 December 2026
- New colours across the website, user side and admin side: Mocha brown #5B4632, Champagne gold #F4D9A0, Burnt amber #C8792C and Charcoal black #171717, with Aurora green #39C95A for money in and Crimson red #A31C1B for money out and warnings. New logo colours.

## 1.4.1 — 5 December 2026
- Ask Kanakku chat answers from each user's own books (RAG knowledge base with BM25, people's names hidden from the AI); nothing goes to the admin unless the user presses Message the admin.

## 1.4.0 — 5 December 2026
- One clear story: every கணக்கு of a small business owner, Shop books and Home books.
- New Home screen: cash in hand, owed to you, you owe, EMIs, everything due in 7 days, alerts.
- New books: Petty cash (with close-the-day), Credit book, Loans and EMIs (EMI schedule, prepay calculator), gold loans and hand loans (கைமாத்து), Chit funds (சீட்டு), Bills calendar.
- Ask Kanakku over all books; monthly report now uses six sub-agents (adds Cash Book Keeper, Credit Collector, Loan Tracker); Accounts pack Excel for the auditor.
- Admin: switches and usage totals for each book. One demo person: Murugan, Sri Murugan Stores.

## 1.3.0 — 5 December 2026
- Contact sales on the website and in Quick help (phone, WhatsApp, email, call-back form); Sales leads page for the admin with Excel export.
- Email alerts to the admin for sales leads and help requests (SMTP in .env), with a test-email button.
- Quick help answers from the full guide, then a small AI answer, then 'Message the admin'.
- Admin can switch each statement source (PhonePe, Google Pay, Paytm, Bank, other) on or off.
- Sample data for the admin account (load and remove).
- Browsers always load the latest CSS/JS (cache fix).

## 1.2.0 — 5 December 2026
- Agents now run as real AutoGen group chats: the main agent decides each step.
- New My money section: PhonePe, Google Pay, Paytm and bank statement imports, duplicates removed, categories, budgets, alerts, regular payments, money questions, monthly report from the Money Manager team, Excel export.
- Admin: My money usage page and settings. Privacy Policy and Security page updated.

## 1.1.0 — 5 December 2026
Switched the AI provider from Claude to OpenAI (ChatGPT models). Key: OPENAI_API_KEY in .env. Privacy Policy updated.

## 1.0.0 — 5 December 2026
First release: AutoGen self-correcting data analyst with OpenAI, user and admin sides, sandbox, legal pages, tests.
