# -*- coding: utf-8 -*-
"""More AllyHive website content (added from the Dec 2026 website review).

Everything a visitor reads on the pricing, ROI, case-study, resources and Tamil pages lives here.
Rules kept on purpose:
  * No invented testimonials, client names, logos or result numbers. TESTIMONIALS and each case study's
    "results" stay empty until real, permitted figures exist; empty means the section is simply not shown.
  * Prices: STARTING_PRICES holds only figures the owner has approved. A service without one shows
    "Fixed quote after the free demo".
"""

# ---------------------------------------------------------------- pricing
# Fill these with approved figures, e.g. "ai-chatbots": "₹15,000 + ₹2,000/month". Leave out to show a quote line.
STARTING_PRICES = {}

PRICING_MODELS = {   # how each service is priced (shown even before the figures are set)
    "ai-chatbots": ("One-time setup + monthly AI service plan", "Setup covers training it on your price list, menu or FAQs and connecting WhatsApp or your website. The monthly plan covers running, monitoring, AI usage within your plan and updates to its answers."),
    "ai-voice-agents": ("Custom quotation", "Depends on call volume, languages and which systems it books into. Phone-line and AI-usage costs are shown separately, at actuals."),
    "workflow-automation": ("Setup per workflow + monthly service plan", "Each workflow (for example: bill to WhatsApp, or form to Excel to reminder) is set up once and then run and monitored by us. Many clients start with one."),
    "custom-crm-erp": ("Project-based", "A fixed price for the agreed modules, paid in milestones, plus a yearly care plan for hosting, backups and updates."),
    "marketing-automation": ("Setup + monthly managed plan", "A one-time setup of journeys and lists, then a monthly plan where we run, report and improve the campaigns with you."),
    "dashboards-reports": ("Project-based", "A fixed price per dashboard or report set, with optional monthly updates when your data changes."),
    "websites-apps": ("Project-based", "A fixed price per website or app, plus a yearly care plan for hosting, security updates and small edits."),
    "ai-training": ("Per programme or per learner", "Depends on the format (workshop, bootcamp or 8-week course), the number of learners and whether it is on site or online. Quoted plus GST."),
    "custom-ai-solutions": ("Custom quotation", "Scoped after the free demo. You get a written plan, a fixed price and the milestones before any work starts."),
}

PRICE_INCLUDES = [
    "Free 30-minute demo built around one task from your business",
    "A written, fixed quote before any work starts, with no hidden charges",
    "Third-party costs (WhatsApp, phone lines, AI usage, domains) shown separately at actuals",
    "Testing on your own data before go-live, and training for your team",
    "30 days of free fixes after launch",
]

SUPPORT_PLANS = [  # what "support" means; times are working hours, Mon-Fri 9 am to 6 pm IST
    ("Reply to any question", "Within 1 working day", "WhatsApp, email or the contact form."),
    ("System down or not responding", "Started within 4 working hours", "We fix it, then tell you what happened and what we changed."),
    ("Small changes (wording, prices, a new FAQ)", "Within 3 working days", "Included in the monthly or yearly care plan."),
    ("New features", "Quoted first", "A written quote and a date before any work starts."),
]

# ---------------------------------------------------------------- ROI calculator defaults (from the review's example)
ROI_DEFAULTS = {"people": 3, "hours": 2, "rate": 150, "days": 26, "share": 50}

# ---------------------------------------------------------------- integrations
INTEGRATIONS = [
    ("Messaging", ["WhatsApp (Business app and official Cloud API)", "SMS", "Email (Gmail, Outlook, business mailboxes)", "Telegram"]),
    ("Accounts & billing", ["Tally (exports and XML)", "Marg, Vyapar and other billing software (exports)", "Zoho Books", "Excel and CSV files", "GPay, PhonePe and bank statements"]),
    ("Payments", ["Razorpay", "UPI payment links", "Stripe"]),
    ("Sales & marketing", ["Salesforce", "HubSpot", "Zoho CRM", "Oracle Eloqua", "Adobe Marketo Engage", "Google and Meta lead forms"]),
    ("Work tools", ["Google Sheets, Drive and Calendar", "Microsoft 365, SharePoint and Power Automate", "n8n", "Your own database or API"]),
    ("Online stores & reviews", ["Shopify", "WooCommerce", "Google Business reviews", "Zomato and Swiggy review exports"]),
]
INTEGRATION_NOTE = ("If a system has an API, an export file or a shared spreadsheet, we can usually connect to it. "
                    "We check your exact software on the free demo before we promise anything.")

# ---------------------------------------------------------------- "a shop owner asks" (the review's supermarket table)
OWNER_QUESTIONS = [
    ("What can you do for my shop?", "Stock alerts, supplier orders, customer credit reminders, a WhatsApp chatbot and a daily sales report.", "/services/workflow-automation/", "Retail automation"),
    ("Will stock update on its own?", "Yes, from your billing exports or sheet. Low stock is flagged before the shelf is empty.", "/services/custom-crm-erp/", "How a custom CRM works"),
    ("Will it connect to my billing software?", "Tally, Marg, Vyapar, Zoho Books, Excel and more, through exports or APIs.", "/pricing/#integrations", "Integration list"),
    ("Does it work on WhatsApp?", "Yes. Customers chat, order and get bills and reminders on WhatsApp, in Tamil or English.", "/services/ai-chatbots/", "WhatsApp chatbot"),
    ("How much will it cost?", "A fixed written quote after a free demo. Pricing models and an ROI calculator are on the pricing page.", "/pricing/", "Pricing"),
    ("Is my data safe?", "Encrypted connections, strict logins, nightly encrypted backups. Your data is never sold.", "/security/", "Security"),
    ("Will I get support?", "Yes, with clear response times. Small changes are part of the care plan.", "/pricing/#support", "Support & response times"),
    ("Can I see a demo first?", "Yes. A free 30-minute demo on WhatsApp or Google Meet, built around one task from your shop.", "/contact/", "Book a demo"),
]

# ---------------------------------------------------------------- testimonials: REAL ones only, with written permission
# Each: {"quote": "...", "name": "...", "business": "...", "result": "..."}  (result optional, must be a real figure)
TESTIMONIALS = []

# ---------------------------------------------------------------- per-service extras
SERVICE_EXTRA = {
    "ai-chatbots": {
        "problems": ["Customers ask the same questions all day and wait hours for a reply", "Late-night enquiries go to the shop that answers first", "Staff copy orders from chats into a notebook"],
        "flow": ["Customer messages on WhatsApp or your website", "AI answers from your price list, menu or FAQ", "Orders and bookings are saved and confirmed", "Anything unusual goes to your staff with the full chat"],
        "faqs": [("Will it say something wrong?", "It answers only from the information you give it. If the answer isn't there, it says so and hands the chat to a person."),
                 ("Can it reply in Tamil?", "Yes: Tamil, Tanglish and English. It replies in the customer's language."),
                 ("Do I need a new WhatsApp number?", "For the official WhatsApp API, yes, a number not already on the WhatsApp app. We help you set it up.")]},
    "ai-voice-agents": {
        "problems": ["Calls are missed during the rush or after hours", "Staff spend mornings on the phone taking the same details", "Callers hang up when nobody picks up"],
        "flow": ["A customer calls your number", "The voice agent answers in Tamil or English", "It takes the order, booking or enquiry and confirms it", "You get a summary on WhatsApp; urgent calls go to a person"],
        "faqs": [("Does it sound like a robot?", "It uses natural voices and short, polite replies. You approve the voice and the script before launch."),
                 ("What if the caller wants a person?", "It transfers the call or books a call-back, whichever you prefer."),
                 ("What does a call cost to run?", "Phone-line and AI usage costs depend on minutes used. We show them separately, at actuals, in the quote.")]},
    "workflow-automation": {
        "problems": ["The same data is typed into three places", "Reports are made by hand every week", "Follow-ups depend on someone remembering"],
        "flow": ["Something happens (a bill, a form, a payment, a date)", "The workflow picks it up automatically", "It updates your sheet, CRM or software", "It sends the message, reminder or report"],
        "faqs": [("Which tools do you use?", "n8n, Power Automate, Python and the APIs of your existing software, whichever fits your setup and budget."),
                 ("What if a step fails?", "It retries, then alerts you with the details, so nothing fails silently."),
                 ("Can I start small?", "Yes. Most clients start with one workflow, see the hours it saves, then add the next.")]},
    "custom-crm-erp": {
        "problems": ["Leads, orders and payments live in phones, Excel and memory", "Nobody knows which customer to call today", "Off-the-shelf CRMs don't match how you work"],
        "flow": ["Leads and customers come into one place", "AI scores leads and suggests the next action", "Orders, invoices and payments are tracked together", "Owners see one daily dashboard"],
        "faqs": [("Why not buy a ready-made CRM?", "Often you should, and we'll say so. We build custom only when your process doesn't fit the ready-made ones."),
                 ("Can staff use it in Tamil?", "Yes. Staff can type or speak in Tamil."),
                 ("Who owns the data?", "You do. You can export everything at any time.")]},
    "marketing-automation": {
        "problems": ["Leads are followed up late or not at all", "Everyone gets the same message", "Nobody knows which campaign brought which customer"],
        "flow": ["A lead comes in from your website, ads or WhatsApp", "It gets a welcome and the right follow-ups", "Messages change based on what each person does", "You see cost per customer by campaign"],
        "faqs": [("Which platforms do you work with?", "Enterprise platforms such as Oracle Eloqua, Marketo and Salesforce, and lighter tools such as HubSpot, Zoho and WhatsApp journeys."),
                 ("Is it legal to message my customers?", "Only with their consent. We set up opt-in, opt-out and records in line with India's DPDP Act."),
                 ("Can you run campaigns for us?", "Yes, on a monthly plan, or we set it up and train your team.")]},
    "dashboards-reports": {
        "problems": ["Reports take hours in Excel every week", "Figures differ between people", "Owners decide on gut feel because data comes late"],
        "flow": ["Data is pulled from your billing, sheets and apps", "It is cleaned and checked automatically", "A dashboard updates on its own", "A short summary reaches you every morning"],
        "faqs": [("Which dashboard tools do you use?", "Power BI, Looker Studio, or a simple web dashboard, whichever suits you and your budget."),
                 ("How fresh is the data?", "From live to daily, depending on your sources."),
                 ("Can it explain the numbers?", "Yes, an AI summary can describe what changed and why, in plain words.")]},
    "websites-apps": {
        "problems": ["The website doesn't bring enquiries", "Customers can't book or pay online", "Small edits take weeks"],
        "flow": ["We plan the pages your customers look for", "Design and build, mobile-first", "Forms, bookings or payments are connected", "Launch on secure hosting with backups and monitoring"],
        "faqs": [("Will it show up on Google?", "We build it to be found: fast pages, proper titles, structured data, a sitemap and Search Console set-up."),
                 ("Who owns the domain and site?", "You do. The domain is registered in your name."),
                 ("Is this website an example?", "Yes. This site was built the same way, with the security and launch checklist we use for clients.")]},
    "ai-training": {
        "problems": ["Your team wants to use AI but doesn't know where to start", "Generic AI courses don't fit your work", "Students need practical, job-ready AI skills"],
        "flow": ["Call: we understand your team or learners", "We design the programme around your work", "Hands-on sessions with real business examples", "Projects, review and follow-up support"],
        "faqs": [("Do participants need coding knowledge?", "No. Business teams learn with no-code tools; technical tracks start from the basics and go up to building AI agents."),
                 ("Can you train at our office or college?", "Yes. We train on site in Tamil Nadu and online anywhere."),
                 ("Is there a public course for individuals?", "Yes. The AllyHive AI Course is an 8-week online programme. See the AI Course page for details.")]},
    "custom-ai-solutions": {
        "problems": ["Your task doesn't fit any ready-made tool", "You have data but no time to use it", "You want AI but don't know where to start"],
        "flow": ["Free demo: you show us the task", "We write a plan with a fixed price", "We build and test it on your data", "Launch, train your team and support"],
        "faqs": [("What kind of things can you build?", "Document reading, research agents, quality checks, quoting tools, internal assistants: anything repetitive with clear rules."),
                 ("How do you keep AI accurate?", "It works from your data, shows its sources, and hands uncertain cases to a person."),
                 ("How long does it take?", "Small tools in 1 to 2 weeks; larger systems in milestones over a few weeks.")]},
}

# ---------------------------------------------------------------- case studies (honest: what it does, how, try it)
CASES = {
    "skcrm": {"who": "A retail and wholesale business that sells to other businesses",
              "challenge": ["Leads came in by phone, WhatsApp and walk-in, and were tracked in notebooks and Excel.", "Late payments and purchase needs depended on someone remembering.", "Staff found typing in English forms slow."],
              "how": ["Every lead, customer, deal and payment lives in one app.", "13 AI agents each handle one job: scoring leads, replying on WhatsApp, chasing late payments, raising purchase requests.", "Staff can speak in Tamil instead of typing.", "Role-based logins keep owner-only data private."],
              "features": ["Lead scoring (MQL / SQL)", "WhatsApp replies", "Payment follow-ups", "Purchase requests", "Tamil voice input", "Roles and audit log"]},
    "virundhu": {"who": "Restaurants and cloud kitchens with Google, Zomato and Swiggy reviews",
                 "challenge": ["Owners read reviews late at night across three apps.", "Serious complaints (food safety, wrong orders) were noticed too late.", "Replies were slow, short or missing."],
                 "how": ["All reviews arrive in one inbox.", "AI reads Tamil, Tanglish and English and sorts them by urgency.", "Food-safety issues are flagged within a minute.", "Reply drafts are ready for the owner to approve."],
                 "features": ["One review inbox", "Urgency and topic tags", "Food-safety alerts", "Reply drafts in the customer's language", "Owner approval before posting"]},
    "kanakku": {"who": "Small shops and households that pay by GPay, PhonePe, bank and cash",
                "challenge": ["Money movements were spread across several apps and paper.", "There was no reliable monthly picture.", "Making a report by hand took hours."],
                "how": ["Statements and billing exports are imported automatically.", "A team of AI agents categorises entries and writes a monthly report.", "The agents check each other's work before the report is shown.", "Owners can ask questions about their numbers in plain words."],
                "features": ["Statement import", "Automatic categories", "Monthly report", "Self-checking agents", "Ask-a-question"]},
    "kural": {"who": "City corporations, municipalities and panchayats",
              "challenge": ["Complaints arrived by phone and paper.", "Repeat reports of the same problem piled up.", "Deadlines slipped without anyone noticing."],
              "how": ["Citizens type or speak in Tamil, English or Hindi.", "AI finds the right ward and department.", "Repeat reports are merged into one case.", "Deadlines are set and late cases are escalated."],
              "features": ["Multilingual intake", "Ward detection", "Duplicate merging", "Deadlines and escalation", "Status for citizens"]},
    "kalam": {"who": "Founders and shop owners planning a new business or branch",
              "challenge": ["Competitor research meant a few Google searches and guesses.", "Competitors' prices and customer complaints were unknown.", "Plans were made without sources."],
              "how": ["You type your business idea and city.", "A manager agent briefs four specialist agents.", "They research competitors, prices, reviews and gaps.", "You get a six-part report with a source for every number."],
              "features": ["Multi-agent research", "Competitor prices", "Customer complaints", "Market gaps", "Sources for every figure"]},
}
CASE_RESULTS_NOTE = ("We publish measured results only with real figures and the client's written permission. "
                     "The product is live: open it and judge it yourself.")

# ---------------------------------------------------------------- founder & company
FOUNDER_EXPERTISE = [
    ("Marketing automation", "Campaigns, lead scoring and nurture journeys on enterprise platforms such as Oracle Eloqua, Adobe Marketo Engage and Salesforce."),
    ("Events and webinars", "Registration, reminders and follow-ups on ON24 and Cvent, connected to CRM."),
    ("AI agents", "Multi-agent systems with CrewAI, LangChain, LangGraph and AutoGen, using retrieval (RAG) on the client's own data."),
    ("Apps and data", "Python, FastAPI, PostgreSQL, Docker, n8n, Power Automate and Power BI, deployed on secure servers."),
]
FOUNDER_APPROACH = [
    ("Start from the work", "We watch how the task is done today and measure the hours before suggesting anything."),
    ("Smallest useful fix", "If a spreadsheet formula solves it, we say so. AI only where it clearly pays back."),
    ("You see it first", "Every build is tested on your own data before go-live."),
    ("Secure by default", "Logins, encryption, backups and audit logs are part of every project, not extras."),
]
MISSION = ("To give every small and growing business the AI workforce that big companies take for granted, delivered as a service "
           "at a size and price that makes sense, with AI that speaks their language.")

# ---------------------------------------------------------------- resources (short, practical articles)
ARTICLES = [
    {"slug": "how-to-choose-an-ai-course-tamil-nadu", "title": "How to choose an AI course in Tamil Nadu: 7 questions to ask",
     "desc": "Seven practical questions to ask any AI course in Coimbatore, Chennai or online before you pay, so you learn skills companies actually use.",
     "date": "2026-12-30",
     "body": [
         ("p", "There are now many AI courses in Tamil Nadu, online and in classrooms. They differ a lot. Before you pay for any of them, including ours, ask these seven questions."),
         ("h2", "1. Who teaches it, and do they build AI for real clients?"),
         ("p", "AI tools change every few months. Trainers who build and run AI systems for businesses know what companies use today. Ask what the trainers have built and who uses it."),
         ("h2", "2. Will you build something, or only watch videos?"),
         ("p", "Employers and clients want to see work. A good course has you build projects with your own code, not only collect notes and a certificate."),
         ("h2", "3. Does it go past prompts?"),
         ("p", "Writing good prompts is the first step. Look for Generative AI automation, Agentic AI that takes actions, building a full AI product, and putting it live on a server."),
         ("h2", "4. Does it cover deployment and the full lifecycle?"),
         ("p", "A project that only runs on your laptop is hard to show anyone. Ask whether you will deploy your work, secure it and keep it running: the AI Development Lifecycle from plan to launch."),
         ("h2", "5. How do classes work if you live outside Coimbatore or Chennai?"),
         ("p", "Online live classes with recordings let learners from Madurai, Tiruchirappalli, Salem, Tiruppur, Erode or a small town join the same batch. Check the class timings fit your day."),
         ("h2", "6. How big are the batches, and who reviews your work?"),
         ("p", "In a large batch, nobody looks at your code. Ask how many learners join each batch and how often a trainer reviews your work."),
         ("h2", "7. Are the fees, schedule and terms in writing?"),
         ("p", "Ask for the fees, dates, refund terms and what is included in writing before you pay. Be careful with any course that promises a job or a salary: a course can teach skills, but results depend on you."),
         ("p", "The AllyHive AI Course is our answer to these questions: 8 weeks online, five core topics, three project and launch weeks, and 3 live AI products. Message us on WhatsApp for the next batch dates and fees."),
     ]},
    {"slug": "is-this-task-worth-automating", "title": "Is this task worth automating? A 5-minute check",
     "desc": "A simple way to decide which task in your business to automate first, with the numbers that matter.",
     "date": "2026-12-16",
     "body": [
         ("p", "Not every task should be automated. The best first task is one your team repeats every day, follows the same steps each time, and costs real hours. Here is the check we use on every free demo."),
         ("h2", "1. Count the hours"),
         ("p", "Write down how many people do the task, how many hours each spends on it per day, and roughly what an hour of their time costs. Three people spending two hours a day at ₹150 an hour is about ₹23,400 a month over 26 working days."),
         ("h2", "2. Check that the steps repeat"),
         ("p", "If the task follows the same steps most of the time (copy this, check that, send a message), software can do it. If every case needs judgement, AI can help prepare the work, but a person should decide."),
         ("h2", "3. Look at the cost of mistakes"),
         ("p", "Some tasks are worth automating mainly because people make mistakes on them: wrong totals, missed follow-ups, forgotten reminders. Count those too."),
         ("h2", "4. Start with one"),
         ("p", "Automate one task, measure the hours it saves for a month, then decide on the next. Small, proven steps beat one big project."),
         ("p", "Want us to run this check with you? Book the free 1-task automation audit: a 30-minute call where we pick your best first task together."),
     ]},
    {"slug": "ai-for-restaurants-coimbatore", "title": "AI for restaurants in Coimbatore: reviews, orders and calls",
     "desc": "Three practical uses of AI for restaurants and cloud kitchens: review replies, WhatsApp orders and phone orders.",
     "date": "2026-12-16",
     "body": [
         ("p", "Restaurants live on reviews and repeat orders, and both slip when the team is busy. Here are three uses of AI that pay back quickly."),
         ("h2", "Answer every review, fast"),
         ("p", "Google, Zomato and Swiggy reviews arrive in three places. An AI inbox collects them, flags serious complaints such as food safety within a minute, and drafts polite replies in Tamil, Tanglish or English for the owner to approve."),
         ("h2", "Take orders on WhatsApp"),
         ("p", "A WhatsApp chatbot answers menu and timing questions, takes orders and table bookings, and passes anything unusual to your staff with the full chat."),
         ("h2", "Never miss a phone order"),
         ("p", "During the lunch rush, calls go unanswered. A voice agent can pick up, take the order in Tamil or English, and send it to the kitchen screen or WhatsApp."),
         ("p", "Book a free demo and we will show the review inbox working on your own restaurant's reviews."),
     ]},
    {"slug": "whatsapp-automation-for-clinics", "title": "WhatsApp automation for clinics: bookings and reminders",
     "desc": "How clinics and labs can use WhatsApp automation for appointments, reminders and common questions, safely.",
     "date": "2026-12-16",
     "body": [
         ("p", "Front desks in clinics spend the morning on the phone: booking, rescheduling and answering the same questions. WhatsApp automation takes most of that off their hands."),
         ("h2", "Bookings and rescheduling"),
         ("p", "Patients pick a slot on WhatsApp; the booking goes into your calendar or clinic software, and changes are handled the same way."),
         ("h2", "Reminders that reduce no-shows"),
         ("p", "A reminder the day before, with an easy way to reschedule, means fewer empty slots."),
         ("h2", "Answers to common questions"),
         ("p", "Timings, fees, directions and test preparation can be answered instantly in Tamil or English. Medical questions always go to your staff, never to the AI."),
         ("h2", "Privacy first"),
         ("p", "Health information is sensitive. Patients opt in, only the minimum data is stored, and access is logged, in line with India's DPDP Act."),
     ]},
    {"slug": "whatsapp-chatbot-cost-factors", "title": "What decides the cost of a WhatsApp chatbot",
     "desc": "The five things that decide what a WhatsApp chatbot costs to build and run, so you can compare quotes fairly.",
     "date": "2026-12-22",
     "body": [
         ("p", "Two WhatsApp chatbot quotes can differ a lot, and the reason is usually what each one actually includes. These five things decide the cost."),
         ("h2", "1. How many questions it must handle"),
         ("p", "A bot that answers timings, prices and directions is quick to build. One that takes orders, checks stock or books appointments needs more work, because it has to talk to your other systems."),
         ("h2", "2. Which systems it connects to"),
         ("p", "Connecting to a Google Sheet is simple. Connecting to billing software, a CRM or a booking calendar takes longer, and depends on whether that software has an API or an export."),
         ("h2", "3. Languages"),
         ("p", "Customers in Tamil Nadu write in Tamil, English and Tanglish. A bot that understands all three needs more testing than an English-only bot, and it is worth it."),
         ("h2", "4. WhatsApp's own message charges"),
         ("p", "Meta charges businesses for some kinds of WhatsApp messages through the official WhatsApp Business Platform. These charges are separate from the build cost and change over time, so check Meta's current rate card and ask any vendor to show them as a separate line."),
         ("h2", "5. Support after launch"),
         ("p", "Menus, prices and questions change. Ask what happens when you need an answer updated, and how fast someone responds if the bot stops working."),
         ("p", "When you compare quotes, ask each vendor to list these five points separately. Book a free 30-minute demo and we will scope your bot against them, with a fixed price before any work starts."),
     ]},
    {"slug": "ai-voice-agent-tamil-calls", "title": "AI voice agents for Tamil calls: what they can and can't do",
     "desc": "An honest look at AI phone agents for Indian businesses: where they save time, where a person is still needed.",
     "date": "2026-12-22",
     "body": [
         ("p", "An AI voice agent picks up your business phone, talks to the caller in Tamil or English, and either answers or passes the call on. Here is where it helps and where it does not."),
         ("h2", "What it does well"),
         ("p", "Answering the same questions all day: timings, location, prices, order status. Taking simple bookings and orders. Picking up after hours and during rush time, so no caller hears an unanswered ring."),
         ("h2", "What it should hand over"),
         ("p", "Complaints, negotiations, medical or legal questions, and anything the caller is upset about should go to a person. A good voice agent knows when to say, \"Let me connect you to our team\", and sends you a summary of the call."),
         ("h2", "Accents and mixed language"),
         ("p", "Callers switch between Tamil and English in one sentence. Test any voice agent with real callers from your area before you rely on it, and listen to the recordings in the first weeks."),
         ("h2", "Privacy"),
         ("p", "Tell callers when a call is answered by AI or recorded, keep recordings only as long as you need them, and limit who can listen to them."),
         ("p", "Want to hear one answer your own business questions? Book a free demo and we will set up a short test call."),
     ]},
    {"slug": "custom-crm-or-ready-made", "title": "Custom CRM or ready-made software? How to choose",
     "desc": "When ready-made CRM software is enough, when a custom CRM pays off, and the questions to ask before deciding.",
     "date": "2026-12-22",
     "body": [
         ("p", "Every growing business reaches the point where leads and customers no longer fit in a notebook or one spreadsheet. The next step is a CRM, and the first question is whether to buy one ready-made or have one built."),
         ("h2", "Ready-made is enough when"),
         ("p", "Your process looks like everyone else's: a lead comes in, someone calls, a quote goes out, the deal closes. Popular CRM products handle this well, and you can start this week."),
         ("h2", "A custom CRM pays off when"),
         ("p", "Your process is your advantage, or the ready-made tool forces your team to work around it. Examples are follow-ups that depend on your products or seasons, leads arriving on WhatsApp in Tamil, or staff who need a much simpler screen than a big CRM offers."),
         ("h2", "Questions to ask first"),
         ("p", "How many people will use it every day? Where do leads come from today? Which reports does the owner actually look at? Who will own the data, and can you export it at any time? The answers usually make the choice obvious."),
         ("h2", "A middle path"),
         ("p", "Many businesses keep a ready-made CRM and add small automations around it: WhatsApp alerts for new leads, automatic follow-up reminders and a simple owner dashboard."),
         ("p", "Not sure which fits you? In a free 30-minute call we look at how your leads move today and tell you honestly whether you need custom software at all."),
     ]},
    {"slug": "automate-billing-and-invoices", "title": "Automating billing and invoices: where to start",
     "desc": "A practical first step for small businesses that lose hours to manual billing, invoice reminders and payment follow-ups.",
     "date": "2026-12-22",
     "body": [
         ("p", "Billing is often the most repeated task in a small business: the same invoice format, the same reminders, the same check of who has paid. That makes it a good first thing to automate."),
         ("h2", "Start with the reminders"),
         ("p", "Before changing how invoices are made, automate the follow-up. A polite WhatsApp or email reminder before and after the due date, sent automatically, often brings payments in faster without anyone chasing."),
         ("h2", "Then the invoices themselves"),
         ("p", "If invoice details already sit in a sheet, order system or CRM, the invoice can be created and sent from there, with the right tax fields, instead of being typed again."),
         ("h2", "Keep your accountant in the loop"),
         ("p", "Automation prepares and sends documents; it does not replace your accountant or CA. Have them check the invoice format and tax fields once before you switch on automatic sending."),
         ("h2", "Measure it"),
         ("p", "Note how many hours billing takes today and how many days customers take to pay. Check both again after a month."),
         ("p", "Book a free demo and we will look at your current billing steps and suggest the one change that saves the most time."),
     ]},

]

# ---------------------------------------------------------------- Tamil overview page (/ta/)
TA = {
    "title": "AllyHive | கோயம்புத்தூரில் ஒரு AI ஆட்டோமேஷன் நிறுவனம்",
    "desc": "AllyHive: WhatsApp AI சாட்பாட், AI குரல் உதவியாளர், பணி ஆட்டோமேஷன், CRM, டாஷ்போர்டு. கோயம்புத்தூர் மற்றும் தமிழ்நாடு முழுவதும் உள்ள தொழில்களுக்கு. இலவச டெமோ.",
    "h1": "கையால் செய்யும் வேலைகளை இனி AI செய்யட்டும்.",
    "lead": "கடைகள், கிளினிக்குகள், உணவகங்கள், தொழிற்சாலைகள் தினமும் திரும்பத் திரும்பச் செய்யும் வேலைகளை, AI மூலம் தானாகவே நடக்கும்படி செய்கிறோம். தமிழிலும் ஆங்கிலத்திலும் பேசும் AI.",
    "services": [
        ("AI சாட்பாட்", "WhatsApp-இலும் இணையதளத்திலும் வாடிக்கையாளர்களின் கேள்விகளுக்கு இரவு பகல் பாராமல் பதில் சொல்லும்; ஆர்டர்களையும் முன்பதிவுகளையும் எடுக்கும்."),
        ("AI குரல் உதவியாளர்", "தொலைபேசி அழைப்புகளுக்குப் பதில் அளித்து, ஆர்டர்களையும் முன்பதிவுகளையும் தமிழிலேயே பதிவு செய்யும்."),
        ("பணி ஆட்டோமேஷன்", "பில், படிவம் அல்லது பணம் வந்தவுடன், Excel, உங்கள் மென்பொருள், WhatsApp செய்தி எல்லாம் தானாகவே அப்டேட் ஆகும்."),
        ("CRM மற்றும் ERP", "லீட்கள், வாடிக்கையாளர்கள், ஆர்டர்கள், பணவரவு அனைத்தும் ஒரே இடத்தில், உங்கள் வேலைமுறைக்கு ஏற்ப."),
        ("மார்க்கெட்டிங் ஆட்டோமேஷன்", "மின்னஞ்சல், WhatsApp, SMS மூலம் ஒவ்வொரு லீடையும் சரியான நேரத்தில் தொடர்ந்து, முடிவுகளை அறிக்கையாகத் தரும்."),
        ("டாஷ்போர்டு மற்றும் அறிக்கைகள்", "விற்பனை, ஸ்டாக், பணம் பற்றிய அறிக்கைகள் ஒவ்வொரு காலையும் தானாகவே உங்கள் போனுக்கு வரும்."),
        ("இணையதளம் மற்றும் வணிக ஆப்கள்", "முன்பதிவு, பில்லிங், AI வசதிகளுடன் கூடிய வேகமான இணையதளங்களும் வெப் ஆப்களும்."),
        ("உங்களுக்கான தனி AI தீர்வு", "உங்களுக்குத் தேவையானது இந்தப் பட்டியலில் இல்லையா? அதையும் உருவாக்கித் தருவோம்."),
    ],
    "how": [("இலவச டெமோ", "30 நிமிட இலவச அழைப்பு. நீங்கள் கையால் செய்யும் ஒரு வேலையை எங்களிடம் காட்டுங்கள்."),
            ("எழுத்தில் நிலையான விலை", "வேலை தொடங்கும் முன்பே விலையை எழுத்தில் தருவோம். மறைமுகக் கட்டணம் எதுவும் இல்லை."),
            ("உங்கள் தரவில் சோதனை", "பயன்பாட்டுக்கு வருவதற்கு முன், உங்கள் சொந்தத் தரவிலேயே சோதித்துப் பார்க்கலாம்."),
            ("தொடர் ஆதரவு", "பயன்பாட்டுக்கு வந்த பிறகும் உங்களுடனேயே இருந்து உதவுவோம்.")],
    "cta": "WhatsApp-இல் இலவச டெமோவுக்கு முன்பதிவு செய்யுங்கள்",
    "note": "மேலும் விவரங்கள் தற்போது ஆங்கிலப் பக்கங்களில் உள்ளன. உங்கள் கேள்விகளைத் தமிழிலேயே WhatsApp-இல் கேட்கலாம்.",
}


# ---------------------------------------------------------------- AllyHive AI Course (public page /ai-course/)
# No fees, dates or student numbers here until the owner approves them.
COURSE = {
    "title": "AI Course in Coimbatore and Online Across Tamil Nadu | AllyHive",
    "desc": "The AllyHive AI Course is now open: Generative AI and AI automation, Agentic AI products, AI product building, deployment and DevOps, and launch with the AI Development Lifecycle. Hands-on and online, from AllyHive in Coimbatore, for learners anywhere in Tamil Nadu.",
    "h1": "Learn Generative AI and Agentic AI by building 3 live AI products",
    "lead": ("The AllyHive AI Course is now open. A hands-on programme from the team that builds and runs AI agents for businesses every day. "
             "You learn by building: every topic uses a real business example, and you finish with 3 live AI products, run the AI as a Service way, that you can show an employer or a client. Classes are online, so you can join from Coimbatore, Chennai, Madurai, Tiruchirappalli, Salem, Tiruppur, Erode or anywhere in Tamil Nadu."),
    "facts": [("8 weeks", "from your first prompt to live AI products"),
              ("Daily", "short live class on Google Meet, plus recorded lessons"),
              ("Every Saturday", "a longer live review of the week's work"),
              ("3 AI products", "built, deployed on a server and launched live by you")],
    "levels": [
        ("Generative AI and AI Automation", "Use Generative AI for real work, and connect it to everyday tools such as sheets, email and WhatsApp so tasks run on their own."),
        ("Agentic AI Products", "Build AI agents that plan and take actions to finish a job, asking a person only when they should."),
        ("AI Product Building", "Turn an idea into a finished AI product with logins, data, payments and an admin panel, ready for real users."),
        ("Deployment and DevOps", "Put AI products on the internet properly: servers, domains, security, backups and monitoring."),
        ("Launch and the AI Development Lifecycle", "Plan, build, test, launch and keep improving an AI product, the same way we run AI for our clients."),
        ("Weeks 6 to 8: Project and launch weeks", "Put everything together on your 3 AI products, with guided project work and Saturday reviews, then launch them live, present a demo and prepare your portfolio for interviews or clients."),
    ],
    "how": [
        ("Learn every day", "A short live class each morning explains the day's topics. Recorded lessons and step-by-step PDFs let you revise at your own pace."),
        ("Practise every day", "Each day ends with a practice task you submit in your own code repository. The next day builds on it."),
        ("Review every Saturday", "A longer live session every Saturday goes through the week's work, answers questions and fixes what is stuck."),
        ("Build 3 AI products", "Three real AI products, built step by step with the AI Development Lifecycle, deployed on a server and launched live with a demo."),
    ],
    "different_h": "How the AllyHive AI Course is different",
    "different": [
        ("Taught by people who run AI for clients", "Your trainers build and run AI agents for businesses every week, so what you learn is what companies actually use."),
        ("Products, not certificates alone", "You leave with 3 live AI products and their code, not just a certificate and a few notes."),
        ("Real business examples", "Every topic uses a realistic business problem from Tamil Nadu and India, not a toy example."),
        ("The full lifecycle", "Most courses stop at prompts or a single tool. We cover the whole AI Development Lifecycle: plan, build, test, secure, launch and improve."),
        ("Daily rhythm with live help", "A short live class every day and a Saturday review keep you moving. You are never left alone with recordings."),
        ("Small batches", "Batches are kept small so every learner gets attention and feedback on their work."),
    ],
    "explain_h": "What these AI terms mean, in plain words",
    "explain": [
        ("Generative AI", "AI that creates something when you ask: text, images, voice or code. ChatGPT writing an email is Generative AI."),
        ("AI Automation", "Connecting AI to your everyday tools so a task runs on its own, for example reading a form and updating a sheet."),
        ("Agentic AI", "AI that plans and takes actions to finish a job, such as checking a calendar, booking a slot and sending a confirmation, asking a person only when it should."),
        ("AI product", "A finished app built around AI, with logins, data and payments, running on a server for real users. You will build three."),
    ],
    "who": ["Students and fresh graduates who want an AI career", "Working professionals moving into AI and automation",
            "Business owners who want to understand and use AI agents", "Developers who want to build production-ready AI products"],
    "includes": ["Daily live classes on Google Meet and recorded video lessons", "Saturday live review sessions",
                 "Step-by-step PDFs and practice files for every topic", "Project Lab with the key topics of all eight weeks",
                 "Claude Code Essentials: using AI for production-grade code", "3 AI products, deployed on a live server with a demo",
                 "Six months of access to the private classroom"],
    "faq": [
        ("Do I need to know coding before joining?", "No. The course starts from installing Python and writing your first program. If you already code, you move through the basics quickly."),
        ("What is the difference between Generative AI and Agentic AI?", "Generative AI creates things, such as text, images or voice, when you ask. Agentic AI goes further: it plans and takes actions, such as booking, updating records or calling other tools, to finish a task."),
        ("How are classes held?", "Online. A short live class on Google Meet every weekday morning, a longer live review every Saturday, and recorded lessons for every topic."),
        ("What will I build?", "Three live AI products: an AI assistant that answers from a company's documents, an AI agent system that completes a business task on its own, and a full AI product with logins, payments and an admin panel, all deployed on a server and kept in your own code portfolio."),
        ("What is an AI product, and how is it different from ordinary software?", "Ordinary software (SaaS) gives users screens to do the work themselves. An AI product does part of the work for them, such as answering, deciding or acting, and is run and improved as a service. That is how AllyHive delivers AI to businesses, and it is what you learn to build."),
        ("How do I join, and what does it cost?", "Message us on WhatsApp or email info@allyhive.in. We share the fees, the next batch dates and the course terms. Batches are kept small so every student gets attention."),
        ("Can I join from anywhere in Tamil Nadu?", "Yes. Classes are online, so learners from Coimbatore, Chennai, Madurai, Tiruchirappalli, Salem, Tiruppur, Erode and the rest of Tamil Nadu and India join the same batch. Colleges and companies can also book a batch on campus."),
        ("Can a college or company book a batch?", "Yes. We run batches for colleges, training institutes and companies, online or on campus. Write to us with the number of learners."),
    ],
}
COURSE_DISCLAIMER = ("Disclaimer: The AllyHive AI Course teaches practical skills and gives you hands-on project work. "
    "It does not promise a job, placement, salary or business income: results depend on each learner's effort and circumstances. "
    "Course topics, tools, schedule and batch dates may change to keep the content current. Fees, dates and course terms are shared in writing before you join. "
    "Product and company names such as ChatGPT, Claude, Gemini and WhatsApp belong to their owners and are used only to describe what we teach.")
COURSE_WA_TEXT = "Hi AllyHive, I would like details of the AI Course"
