"""Every word on the AllyHive website lives in this file.
Edit here, then run:  python3 build.py   (and  python3 -m pytest -q  to check nothing broke)
"""

BRAND = "AllyHive"
TAGLINE = "AI as a Service"
FOUNDER = "AllyHive Team"  # public-facing name; no personal name shown on the site
EMAIL = "info@allyhive.in"                 # Google Workspace alias of sathish@allyhive.in
PRIVACY_EMAIL = "info@allyhive.in"   # only info@ is shown publicly
SUPPORT_EMAIL = "info@allyhive.in"   # only info@ is shown publicly
BILLING_EMAIL = "info@allyhive.in"   # only info@ is shown publicly
CAREERS_EMAIL = "info@allyhive.in"   # only info@ is shown publicly
BOOKING_URL = "https://calendar.google.com/calendar/appointments/schedules/AcZssZ2BerWx0QiBF4AsGyMF8gog1BVbX96q_eOcfVJ5I0cYbyLhiwwJcIV39QxRj48n0ArYXW9jJlwd"  # Google Calendar booking page (30-min demo)
PHONE = "+91 76039 60020"
PHONE_E164 = "+917603960020"
UDYAM = "UDYAM-TN-03-0371851"              # MSME (Udyam) registration, Micro enterprise, Services, registered 17 Dec 2026
LEGAL_NAME = "AllyHive Technologies Private Limited"   # incorporated; CIN, incorporation date and GSTIN to be added when the owner sends them
LEGAL_FORM = "a private limited company incorporated under the Companies Act, 2013"
CIN = ""          # from the certificate of incorporation; shown only when set
GSTIN = ""
DOMAINS = ["allyhive.in", "www.allyhive.in"]   # the only official website addresses
TM_CLASS = "42"
TM_APP_NO = "8191095"
TM_FILED = "17 December 2026"                            # trademark application filed with the Trade Marks Registry, India (Chennai), 17 Dec 2026
WA_TEXT = "Hi AllyHive, I would like a free demo"
CITY = "Coimbatore"
AREA = "Chinnavedampatti"
PIN = "641049"
STATE = "Tamil Nadu"
PORTFOLIO = "https://www.sathishsakthivel.tech"
LINKEDIN = "https://www.linkedin.com/in/sathishvarun/"          # founder's personal profile: NOT shown on the site
COMPANY_LINKEDIN = "https://www.linkedin.com/company/allyhive/"  # AllyHive company page
COMPANY_INSTAGRAM = "https://www.instagram.com/allyhive.in/"
COMPANY_FACEBOOK = "https://www.facebook.com/profile.php?id=61598044312881"
EMAIL_FOUNDER = "info@allyhive.in"     # only info@ is shown on the site, never a person's name
UPDATED = "31 December 2026"

# ---------------------------------------------------------------- home
HERO = {
    "eyebrow": "AI as a Service · Coimbatore",
    "h1": "Whatever work slows you down,",
    "h1_accent": "we'll give it an AI agent.",
    "lead": ("Pick a ready AI agent, or tell us your idea and we'll build one. AllyHive agents answer customers, take calls, "
             "chase payments and prepare reports, in Tamil and English. Set up on your data, run by us, improved every month."),
    "chips": ["WhatsApp assistant", "AI receptionist", "Payment reminders", "Daily reports"],
}

BEFORE = [("Write 40 bills in the notebook", "-1.2deg"), ("Miss 9 customer calls during the rush", ".8deg"),
          ("Copy the day's sales into Excel until 10 pm", "-.5deg"), ("Reply to 60 WhatsApp messages one by one", "1deg"),
          ("Hunt for last month's GST file", "-.8deg")]
AFTER = [("Bills go out on their own", "40 sent"), ("Voice agent picks up every call", "9 orders taken"),
         ("Sales report waiting in your inbox", "7:00 am"), ("Chatbot answers WhatsApp", "60 replies"),
         ("GST files sorted and ready", "1 click")]

SERVICES = [
    {"slug": "ai-chatbots", "bot": "chat", "name": "AI chatbots",
     "short": "An AI assistant that answers customers on WhatsApp and your website, day and night, in Tamil and English.",
     "title": "AI Chatbot as a Service for WhatsApp and Websites",
     "desc": "A managed AI chatbot that answers customers on WhatsApp and your website in Tamil and English, takes orders and bookings, and hands tricky chats to your team. Set up and run by AllyHive.",
     "h1": "An AI assistant that answers your customers, managed for you",
     "intro": "Customers expect a reply in minutes, not hours. An AllyHive chat agent replies in seconds from your own price list, menu or policies, takes the order or booking, and passes the conversation to a person when it should. We train it, host it and keep its answers up to date, so you never manage the technology yourself.",
     "does": [("Answers from your information only", "It reads your price list, menu, timings and policies. If the answer isn't there, it says so and calls a person in."),
              ("Takes orders, bookings and enquiries", "Table bookings, appointments, delivery orders and quotes are written straight into your sheet or CRM."),
              ("Speaks the way your customers do", "Tamil, English and Tanglish, typed or as a voice note."),
              ("Works where your customers already are", "WhatsApp through the official WhatsApp Business Platform, your website, and Instagram messages.")],
     "before": ["Customers wait hours for a reply", "Staff answer the same 20 questions daily", "Late-night enquiries go cold"],
     "after": ["Replies in under 10 seconds, all day", "Staff only handle what needs a person", "Bookings arrive while you sleep"],
     "fit": ["Restaurants and cloud kitchens", "Clinics and diagnostic labs", "Retail shops and showrooms", "Coaching centres and schools"],
     "proof": ("virundhu", "Virundhu reads restaurant reviews in Tamil, Tanglish and English and drafts the replies.")},
    {"slug": "ai-voice-agents", "bot": "voice", "name": "AI voice agents",
     "short": "An AI receptionist that picks up every call, takes orders and bookings, and sends you a summary.",
     "title": "AI Voice Agent and AI Receptionist as a Service in Tamil and English",
     "desc": "A managed AI voice agent that answers every business call in Tamil and English, takes orders and appointments, and sends a written summary of each call. Set up and run by AllyHive.",
     "h1": "An AI receptionist that answers every call",
     "intro": "When the phone rings during a rush or after hours, a missed call is often a missed customer. An AllyHive voice agent answers in a natural voice, understands Tamil and English, captures what the caller needs and hands over to your team when it matters. We run the agent and the phone connection for you.",
     "does": [("Answers every call, even three at once", "No engaged tone and no hold music. Each caller gets a reply straight away."),
              ("Takes orders and appointments", "It checks your free slots or stock and confirms the booking on the call."),
              ("Sends you a written summary", "Name, number, what they asked for and what was promised, on WhatsApp or email."),
              ("Hands over to you when needed", "Complaints and big orders are transferred to your number or flagged for a call-back.")],
     "before": ["9 or 10 missed calls on a busy day", "Orders written on scraps of paper", "No record of who called"],
     "after": ["Every call answered", "Every order logged with a timestamp", "A daily call report you can read in a minute"],
     "fit": ["Restaurants and hotels", "Clinics and hospitals", "Service centres", "Real estate offices"],
     "proof": ("kural", "Kural takes civic complaints spoken in Tamil, English or Hindi and routes each one to the right team.")},
    {"slug": "workflow-automation", "bot": "auto", "name": "Workflow automation",
     "short": "AI agents that handle billing, reminders, payroll and reports without anyone copying data.",
     "title": "AI Workflow Automation as a Service: Billing, Payroll, Reports",
     "desc": "AllyHive runs AI-powered workflows for growing businesses: invoices, payment reminders, attendance, payroll and daily reports, built on n8n and Power Automate and managed for you.",
     "h1": "The office work that runs itself, looked after by us",
     "intro": "Look at what your team does on a computer every day: copying numbers, sending the same reminder, rebuilding the same report. If the steps repeat, an AI workflow can carry them out. We design it, test it on your real data, run it on our servers and watch it every day, so the work keeps happening even when nobody is at the desk.",
     "does": [("Invoices and payment reminders", "Bills are created from your sales and sent by WhatsApp or email. Late payers get a polite reminder."),
              ("Attendance and payroll", "Punch-in data turns into a salary sheet with leave and overtime worked out."),
              ("Daily and monthly reports", "Sales, stock and cash numbers arrive in your inbox every morning, already added up."),
              ("Data entry between apps", "Orders, leads and payments move between your billing software, sheets and CRM without retyping.")],
     "before": ["Hours of copy and paste each week", "Reports ready days late", "Mistakes found after the money is gone"],
     "after": ["Data moves between apps by itself", "Reports ready at 7 am every day", "Numbers checked before anyone sees them"],
     "fit": ["Factories and CNC workshops", "Distributors and wholesalers", "Accounting and admin teams", "Any office with Excel"],
     "proof": ("kanakku", "Kanakku turns GPay, PhonePe, Paytm and bank statements into one monthly report a shop owner can trust.")},
    {"slug": "custom-crm-erp", "bot": "crm", "name": "Custom CRM & ERP",
     "short": "One system for leads, stock, staff and money, with AI agents doing the follow-ups.",
     "title": "AI-Powered CRM and ERP for Growing Businesses in India",
     "desc": "AllyHive builds and runs AI-powered CRM and ERP systems for leads, customers, stock, staff and payments, with a login for each role, Tamil voice input and AI agents that follow up for you.",
     "h1": "A CRM that works for you, not one you have to feed",
     "intro": "Most CRM software waits for your team to type everything in, and soon half the team goes back to the notebook. Ours is shaped around your stages, reports and words, and AI agents inside it score leads, send follow-ups and flag dues on their own. We host it, back it up and keep it improving.",
     "does": [("Leads, customers and follow-ups", "Every enquiry is scored, assigned and followed up. Nothing slips through the cracks."),
              ("Stock, purchases and payments", "Know what is in stock, what is on order and who owes you money, on one screen."),
              ("A login for every role", "Owner, manager, sales and accounts each see only their own work."),
              ("Speak instead of type", "Staff who are not comfortable typing can update records by speaking in Tamil or English.")],
     "before": ["Customer details spread across phones and notebooks", "No idea which lead to call first", "Month-end is a guessing game"],
     "after": ["Every customer in one place", "AI ranks the leads worth calling today", "Live numbers for the owner, any time"],
     "fit": ["Wholesale and B2B sellers", "Supermarkets and retail chains", "Manufacturing units", "Service businesses with field staff"],
     "proof": ("skcrm", "AllyHive CRM runs leads, WhatsApp, payments and purchase requests with 13 AI agents.")},
{"slug": "marketing-automation", "bot": "mkt", "name": "Marketing automation",
     "short": "AI that captures every lead, follows up on email and WhatsApp, and reports what worked.",
     "title": "AI Marketing Automation as a Service: Leads, Email, WhatsApp",
     "desc": "AllyHive runs AI marketing automation for growing businesses: lead capture, email and WhatsApp follow-ups, lead scoring and campaign reports, by a team experienced in Eloqua and Marketo.",
     "h1": "Marketing that follows up with every lead, run for you",
     "intro": "Most leads don't buy on the first day. They need a timely reminder, a relevant offer and a reason to return. Our team has run marketing automation on enterprise platforms such as Oracle Eloqua and Marketo. We bring that discipline to your business as a managed service, with AI writing and timing each follow-up.",
     "does": [("Lead capture from every source", "Website, Instagram, Google Ads, IndiaMART and walk-ins land in one list, with no duplicates."),
              ("Follow-up journeys", "Welcome messages, reminders and offers go out by email, WhatsApp or SMS at the right time."),
              ("Lead scoring", "Each lead gets a score from what they did, so your sales team calls the warm ones first."),
              ("Campaign reports", "See which campaign brought which customer, and what it cost.")],
     "before": ["Leads sit in a spreadsheet nobody opens", "One bulk message to everyone", "No idea which ad actually worked"],
     "after": ["Every lead followed up within minutes", "Messages based on what each person did", "A clear report of cost per customer"],
     "fit": ["Education and coaching", "Real estate", "B2B suppliers and manufacturers", "Retail with repeat customers"],
     "proof": ("skcrm", "AllyHive CRM scores every lead as MQL or SQL and replies on WhatsApp and email by itself.")},
    {"slug": "dashboards-reports", "bot": "dash", "name": "Dashboards & reports",
     "short": "Live numbers for sales, stock and cash, with an AI summary on your phone every morning.",
     "title": "AI Business Dashboards and Automated Reports as a Service",
     "desc": "AllyHive connects your billing software, Excel, Tally and Google Sheets into live dashboards and AI-written daily reports, built with Power BI or custom dashboards and kept running for you.",
     "h1": "Know your numbers every morning, without opening Excel",
     "intro": "Many owners see the real picture only at month-end, when it's too late to act. We connect your data sources, clean the numbers and give you one dashboard that updates by itself, plus a short AI summary on WhatsApp or email each morning that says what changed and what needs attention.",
     "does": [("One place for every number", "Sales, stock, cash, dues and staff in a single dashboard you can open on your phone."),
              ("Reports that arrive on their own", "A daily or weekly summary lands in your inbox or WhatsApp at the time you choose."),
              ("Alerts when something is off", "Low stock, a big unpaid bill or a sudden drop in sales triggers a message straight away."),
              ("Built on tools you can trust", "Power BI, Google Looker Studio or a custom web dashboard, whichever suits your team.")],
     "before": ["Numbers collected by hand at month-end", "Different reports give different totals", "Problems found weeks later"],
     "after": ["Live numbers any time of day", "One source of truth for everyone", "Alerts the same day something changes"],
     "fit": ["Retail chains and distributors", "Factories and workshops", "Clinics with several branches", "Owners who travel often"],
     "proof": ("kanakku", "Kanakku turns payment apps and bank statements into a monthly report an owner can trust.")},
    {"slug": "websites-apps", "bot": "web", "name": "Websites & business apps",
     "short": "Fast websites and web apps with an AI assistant, booking and payments built in.",
     "title": "AI-Ready Websites and Web Apps in Coimbatore",
     "desc": "AllyHive builds fast, search-friendly websites and web apps with an AI assistant, WhatsApp booking, online payments and an admin panel, hosted securely and cared for by us.",
     "h1": "A website that answers, books and sells for you",
     "intro": "A website should answer questions, take bookings and be found on Google. We build fast sites and web apps that work beautifully on phones, with an AI assistant, WhatsApp and payments built in, and we look after hosting, security and updates so it keeps working.",
     "does": [("Business websites", "Clear pages for your services, prices and location, written to be found on Google."),
              ("Booking and ordering", "Appointments, table bookings and orders with confirmations on WhatsApp."),
              ("Web apps with logins", "Customer portals, staff apps and admin panels with a login for each role."),
              ("Hosting and care", "Secure hosting with HTTPS, backups and updates handled for you.")],
     "before": ["An old site nobody updates", "Customers call just to ask the timings", "Bookings taken on paper"],
     "after": ["A fast site that ranks on Google", "Answers and bookings online, day and night", "Everything recorded in one admin panel"],
     "fit": ["Clinics and salons", "Restaurants and bakeries", "Schools and training centres", "Startups launching a product"],
     "proof": ("virundhu", "Virundhu is a full web app with Google sign-in, subscriptions, GST invoices and an admin console.")},
    {"slug": "custom-ai-solutions", "bot": "custom", "name": "Custom AI solutions",
     "short": "A requirement no product covers? We design the AI agent for it and run it for you.",
     "title": "Custom AI Agents and AI Solutions for Your Business",
     "desc": "AllyHive designs, builds and runs custom AI agents, document readers and integrations around your exact process, with a working prototype before the full build.",
     "h1": "Your requirement, delivered as a working AI agent",
     "intro": "Some problems don't fit any product on the market: reading hundreds of invoices, checking job cards, matching payments, answering from a 200-page manual. Tell us what you need. We study it, show you a working prototype, then build it properly and keep it running as a service.",
     "does": [("AI agents for your process", "Agents that read, decide and act inside your systems, with a person approving anything sensitive."),
              ("Documents and images", "Read invoices, bills, forms and photos, pull out the details and file them where they belong."),
              ("Answers from your own documents", "An assistant that answers staff or customer questions from your manuals and policies, with the source shown."),
              ("Connect the tools you already use", "Tally, Zoho, Google Sheets, WhatsApp, email and most software with an API or export.")],
     "before": ["A job only one person knows how to do", "Hours spent reading and typing from documents", "Tools that don't talk to each other"],
     "after": ["The process written down and running on its own", "Details pulled out and filed in seconds", "Your tools connected end to end"],
     "fit": ["Any business with a repetitive task", "Teams buried in paperwork", "Companies with in-house software", "Anyone with an idea to test"],
     "proof": ("kural", "Kural was built from scratch for city complaints: 6 specialist agents and 19 helpers route every report.")},
    {"slug": "ai-training", "bot": "train", "name": "AI training",
     "short": "Practical AI training for teams, colleges and individuals, taught by people who run AI agents every day.",
     "title": "AI Training for Companies, Colleges and Professionals in Coimbatore",
     "desc": "Hands-on AI training from AllyHive: corporate AI workshops, college and faculty programmes, and an 8-week AI course covering Generative AI, automation, Agentic AI and SaaS product building.",
     "h1": "AI training that teams can use the next morning",
     "intro": "Most AI training stops at slides and demos. Ours is taught by the team that builds and runs AI agents for businesses every day, so every session uses real business examples and ends with something your people can use at work.",
     "does": [("Corporate AI workshops", "Half-day to multi-week programmes for owners, managers and staff: using AI safely, writing good prompts and automating everyday work."),
              ("College and faculty programmes", "AI courses, bootcamps and faculty development run with colleges and institutions, on campus or online."),
              ("The AllyHive AI Course", "An 8-week, hands-on programme covering Generative AI, Agentic AI and building 3 live SaaS products."),
              ("Team AI adoption", "We help a team pick its first AI use cases, set rules for safe use and build them together.")],
     "before": ["Staff unsure which AI tools are safe to use", "AI tried once, then forgotten", "Students who know theory but have never built anything"],
     "after": ["Clear rules and everyday AI habits in the team", "Real tasks automated during the training", "Learners with live projects to show"],
     "fit": ["Companies starting with AI", "Colleges and training institutes", "Students and working professionals"],
     "proof": ("", "")},
]


# ---------------------------------------------------------------- about the company (home page, right after the hero)
COMPANY = {
    "label": "About AllyHive",
    "h2": "An AI as a Service company: we don't hand you software, we hand you work that gets done",
    "paras": [
        "AllyHive is an AI as a Service company based in Chinnavedampatti, Coimbatore. We give shops, clinics, restaurants, factories and growing companies AI agents that take over their repetitive work, so their people can spend the day on customers.",
        "The old way was to buy software, train the team and hope they use it. With AI as a Service, you tell us the outcome you want. We set up the agents on your own data, run them on secure servers, watch them every day and improve them as your business changes, for one clear monthly plan.",
    ],
    "pillars": [
        ("Outcomes, not licences", "You pay for work that gets done: calls answered, follow-ups sent, reports delivered. Not for seats in an app."),
        ("Tamil and English", "Customers and staff can type or speak in the language they are comfortable with."),
        ("You see it before you pay", "A free demo on one of your real tasks first, then a fixed written quote."),
        ("Run and improved by us", "Hosting, monitoring, AI model updates and changes are part of the plan. No tech team needed."),
    ],
    "areas": "We serve businesses in Coimbatore, Tiruppur, Erode, Salem, Pollachi and across Tamil Nadu, and online across India and abroad.",
}

IMPACT = [("30 min", "free demo, built around one task from your own business"),
          ("One plan", "setup, running and care agreed in writing"),
          ("Tamil + English", "AI agents that talk to your customers in both"),
          ("24/7", "AI agents that don't take leave or lunch breaks")]

INDUSTRIES = [
    ("Restaurants & hotels", "Table bookings over WhatsApp, a voice agent for phone orders, and alerts when a review mentions food safety.",
     "Owner reads every review at night", "Urgent reviews flagged in under a minute"),
    ("Supermarkets & retail", "Stock alerts, supplier orders, customer credit and a daily sales report without opening Excel.",
     "Stock counted by hand on Sundays", "Low stock flagged before the shelf is empty"),
    ("Clinics & hospitals", "Appointment booking, reminders the day before, and answers to common questions in Tamil.",
     "Front desk on the phone all morning", "Patients book and reschedule by chat"),
    ("Factories & CNC shops", "Machine hours, operator shifts and job cards logged automatically, with a daily report for the owner.",
     "Shift hours written in a register", "Machine and operator hours in one report"),
    ("Real estate", "Every enquiry answered in minutes, site visits booked, and leads followed up until they decide.",
     "Leads from portals go cold", "Every lead contacted within 5 minutes"),
    ("Schools & coaching", "Admissions enquiries, fee reminders and parent updates, sent on time without extra staff.",
     "Fee follow-up by phone, one parent at a time", "Reminders and receipts sent automatically"),
]

STEPS = [("Free demo", "A 30-minute call on WhatsApp or Google Meet. You show us one task your team does by hand; we show you an AI agent doing it."),
         ("Plan the outcome", "We agree what the AI will do, how success is measured and what it costs each month. You get it in writing before anything starts."),
         ("Set up on your data", "We connect your WhatsApp, phone line, sheets or software, train the agent on your information and test it with you."),
         ("We run it, you grow", "The agent goes live on our secure servers. We monitor it daily, report results and keep improving it as part of your plan.")]

WORK = [
    {"id": "skcrm", "name": "AllyHive CRM", "url": "https://skcrm.sathishsakthivel.tech/demo",
     "what": "Sales, finance and team app for a business that sells to other businesses",
     "before": "Leads, payments and purchase requests tracked across phones, Excel and memory.",
     "after": "One app where 13 AI agents score leads, reply on WhatsApp, chase late payments and raise purchase requests. Staff can speak in Tamil instead of typing.",
     "tech": "FastAPI · PostgreSQL · Docker"},
    {"id": "virundhu", "name": "Virundhu", "url": "https://virundhu.sathishsakthivel.tech",
     "what": "Review inbox for restaurants",
     "before": "Owners read Google, Zomato and Swiggy reviews late at night and miss the serious ones.",
     "after": "Every review lands in one inbox. AI reads Tamil, Tanglish and English, flags food-safety issues within a minute and drafts replies.",
     "tech": "LangChain · React · PostgreSQL"},
    {"id": "kanakku", "name": "Kanakku", "url": "https://kanakku.sathishsakthivel.tech",
     "what": "Accounts for shops and homes",
     "before": "GPay, PhonePe, bank and cash entries scattered, with no clear monthly picture.",
     "after": "Statements are imported automatically and a team of AI agents writes a monthly report the owner can trust, checking its own work.",
     "tech": "AutoGen · FastAPI · SQLite"},
    {"id": "kural", "name": "Kural", "url": "https://kural.sathishsakthivel.tech",
     "what": "Complaint desk for cities and panchayats",
     "before": "Complaints arrive by phone and paper, and repeat reports of the same problem pile up.",
     "after": "Citizens type or speak in Tamil, English or Hindi. AI agents find the right ward, merge repeat reports, set deadlines and escalate anything late.",
     "tech": "LangChain · RAG · FastAPI"},
    {"id": "kalam", "name": "Kalam", "url": "https://kalam.sathishsakthivel.tech",
     "what": "Competitor research before you launch",
     "before": "Founders guess competitor prices and customer complaints from a few Google searches.",
     "after": "A manager agent briefs four specialist agents and returns a six-part competitor report with a source for every number.",
     "tech": "CrewAI · Claude · FastAPI"},
]

FAQ = [
    ("What is AI as a Service?",
     "It means you get AI that does real work for your business, without buying software or hiring a tech team. AllyHive sets up AI agents on your own data, runs them on secure servers, "
     "monitors them and keeps improving them. You pay a clear monthly plan for the outcome: calls answered, customers replied to, follow-ups sent, reports delivered."),
    ("How is AI as a Service different from buying software (SaaS)?",
     "With software, you buy a tool and your team still has to operate it every day. With AI as a Service, the AI agent does the task itself and we look after the technology behind it. "
     "You don't learn a new app; you see the work getting done and a report of what the AI did."),
    ("Can you set up everything for us, including the domain and email?",
     "Yes. With our managed option we register your domain in your name, set up business email and host your website or app, then keep everything renewed under a yearly care plan. "
     "If you already have a domain, email or hosting, we can work with those instead; you invite us as a team member and keep full control."),
    ("Who owns the domain and the website you build?",
     "You do. Domains are always registered in your name, your data and content are yours from day one, and the custom work becomes yours once it is fully paid for. "
     "If you ever leave, we hand over your data, code and domain transfer code within 15 days."),
    ("What does an AI agent actually do?",
     "An AI agent can read, write, talk and act inside your tools. It can answer a customer on WhatsApp, take a phone booking, prepare an invoice or chase a late payment. "
     "You decide the rules; the agent follows them every time and asks a person when it isn't sure."),
    ("Is my business too small for AI?",
     "No. Most of our work is for shops, clinics, restaurants and workshops with 2 to 50 people. Small teams feel the benefit fastest, "
     "because one automated task can free up a whole person's day."),
    ("How much does it cost?",
     "Each service has a clear pricing model, shown on our pricing page together with an ROI calculator. After the free demo you get a fixed price in writing for the setup, "
     "plus a monthly plan that covers running, monitoring and improving your AI agents. Third-party usage such as WhatsApp or phone lines is shown separately. No hidden charges and no long lock-in."),
    ("How long does it take to build?",
     "A WhatsApp chatbot or a single workflow usually goes live in one to two weeks. A custom CRM or ERP takes four to eight weeks, "
     "delivered in parts so you can start using it early."),
    ("Can the chatbot and voice agent speak Tamil?",
     "Yes. Our chatbots understand Tamil, English and Tanglish, and our voice agents speak and understand Tamil and English. "
     "Your customers can talk the way they normally do."),
    ("Does it work with WhatsApp?",
     "Yes. We connect through the official WhatsApp Business Platform from Meta, so your number stays verified and your messages are not at risk of being blocked. "
     "We help you set up the business account."),
    ("Will it work with my billing software, like Tally or Zoho?",
     "In most cases, yes. If your software can export reports or has an API, we can read from it and write to it. "
     "We check this on the free demo before you pay anything."),
    ("Will AI replace my staff?",
     "It replaces the boring parts of their job, not the people. Your team stops copying data and answering the same questions, "
     "and spends that time on customers and sales."),
    ("Is my business data safe?",
     "Your data stays yours. It is stored on private servers with encrypted HTTPS connections, each staff member gets their own login, "
     "and we never sell or share it. You can ask for a full export or deletion at any time."),
    ("What if the AI gives a wrong answer?",
     "The AI only answers from the information you give it. If it isn't sure, it says so and passes the conversation to a person. "
     "You can see every conversation and correct the answers yourself."),
    ("Do I need to know anything technical?",
     "No. If you can use WhatsApp, you can use what we build. We set everything up, train your team in Tamil or English, and stay on call."),
    ("How is this different from just using ChatGPT?",
     "ChatGPT is a general assistant you have to talk to. Our AI agents work inside your business: they know your prices and customers, "
     "connect to your WhatsApp, phone and billing, and complete the task instead of only suggesting it. We also run and maintain them for you."),
    ("What happens after it goes live?",
     "We watch it closely for the first weeks, fix anything that needs it, and make small changes as your business changes. "
     "Hosting, updates and support are part of the monthly plan."),
    ("Do you work with businesses outside Coimbatore?",
     "Yes. We are based in Coimbatore and work with businesses across Tamil Nadu, India and abroad. Most of the work happens on video calls and WhatsApp."),
    ("What if my website or app gets hacked?",
     "Every app we build is tested against common attacks before launch, and backups are taken daily. If something does go wrong, we follow a written plan: "
     "contain it, find out what was affected, tell you and anyone affected without delay, report it to the Data Protection Board as the law requires, and fix the cause. Details are on our Security page."),
    ("Do you help with Google search (SEO) and Google Ads?",
     "Yes. Every website we build is written and structured to be found on Google, and we set up Google Business Profile and Search Console for you. "
     "For Google Ads we build focused landing pages with conversion tracking, and we can plan and run the campaigns with you."),
    ("Which AI models do you use?",
     "We pick the right model for each job: OpenAI, Anthropic Claude, Google Gemini, or open-source models that can run on your own server when data must stay in-house. "
     "We tell you in writing which provider each project uses before it goes live."),
    ("Where is my data stored? Does it leave India?",
     "Your data is stored on the servers we agree with you in writing. Some AI providers process data outside India, which the DPDP Act allows except for countries the Government restricts. "
     "If your data must stay in India, we can use Indian hosting and AI models that run on your own server."),
    ("Can you build something that isn't on your services list?",
     "Yes. Many of our projects start as a custom requirement: reading a particular kind of document, connecting two systems, or an assistant for one team. "
     "Tell us the problem, we'll check if it can be done, show you a small working version, and then quote for the full build."),
    ("Do you also build websites and run marketing campaigns?",
     "Yes. We build business websites and web apps, and we set up marketing automation for email, WhatsApp and SMS follow-ups. Our team has run marketing automation on enterprise platforms such as Oracle Eloqua and Marketo."),
    ("What should I prepare for the free demo?",
     "Just think of one task your team does by hand every day or week. A screenshot or a sample bill helps, but it isn't required."),
]

ABOUT = {
    "h1": "About AllyHive: AI as a Service, from Coimbatore",
    "lead": f"{LEGAL_NAME} gives growing businesses AI agents that take over their repetitive work. We set them up, run them and keep improving them, and we explain everything in plain words.",
    "founder_h": "Our team",
    "paras": [
        ("For twenty years, businesses were told to buy software. Then they had to train people to use it, pay for seats nobody opened, "
         "and still do most of the work by hand. AI changes that: an agent can now do the task itself, not just store the data."),
        ("Large companies already have teams that build and run this kind of AI. A shop in Gandhipuram or a clinic in Saravanampatti doesn't, "
         "yet they lose the same hours to the same work. AllyHive was started to give them AI as a Service: the agents, the hosting and the care, at a size and price that makes sense, in Tamil and English."),
        ("Everything we offer, we have built and run ourselves first. You see every system working on your own data before you pay. "
         "When you book a demo, you talk to the people who build it, not a sales team."),
    ],
}

PRIVACY = [
    ("Who we are", [
        f"{BRAND} is the brand of {LEGAL_NAME}, an AI as a Service company based in {AREA}, {CITY}, {STATE}, India. "
        "This policy explains what personal data this website collects and what we do with it, as required by India's "
        "Digital Personal Data Protection Act, 2023 (the DPDP Act) and the Digital Personal Data Protection Rules, 2025. "
        f"For the personal data described here, {LEGAL_NAME} is the Data Fiduciary: we decide why and how it is used, and we are responsible for it."]),
    ("What this website collects", [
        "Browsing this website does not ask for any personal data. It has no sign-up, no cookies and no third-party tracking or advertising scripts.",
        "To know which buttons and pages help visitors, our own server counts a few anonymous actions, such as a press of the WhatsApp or demo button, use of the ROI calculator, or a form being sent. Each count holds only the action, the page and the day: no name, no IP address, no device ID and no cookie, so it cannot identify you. We also count which kind of site sent a visitor here (for example Facebook, Instagram, LinkedIn or Google), from the link's source tag or the browser's referring site, and nothing more.",
        "We collect personal data only when you choose to fill in one of our forms: the free demo request (also shown inside the Ask AllyHive assistant), the contact form the feedback form, or the course terms page for students."]),
    ("What our forms collect and why", [
        "The demo and contact forms ask for your first name, last name, email address, phone number, district, state, the services you are interested in and an optional message. "
        "The feedback form asks for a rating and a comment, and your name and email only if you want a reply. With a form we also save which kind of site sent you to us, such as Instagram or Google, so we know which of our pages and posts help people find us.",
        "We use these details only to reply to you, arrange your free demo, prepare a quote and improve our service. "
        "When you send a form, the details are saved on our own server in Mumbai, India, and sent to us by email and WhatsApp so we can reply quickly. Our hosting provider's weekly backups of that server are stored in Kuala Lumpur, Malaysia. We also send you one email to confirm we received it.",
        "Each form asks for your consent before it is sent. A form is never sent until you press the send button. We do not sell, rent or share these details for marketing, and we do not add you to any mailing list.",
        "Our web server is set not to keep visitor logs. The hosting layer in front of it may record basic technical details (IP address, browser type, page requested and time) "
        "for security and troubleshooting. We use them only for that, keep them only as long as security and the law require (at most one year), and never use them to identify or profile visitors."]),
    ("When you join our course", [
        "Students of the AllyHive AI Course sign the course terms on a separate page. There we collect the student's name, email address, phone number, batch name, signature, and the date and time of signing. We use them to open the course, to help during the course and to keep a record of the agreement. We compare the name, email address and batch name with the details the student gave us when registering. We may also record the live classes, so a student's voice, video or chat can be in a recording.",
        "We keep the signed record while the student's access lasts and for a maximum of 6 months after it ends. Then it is deleted automatically. The course itself runs on Skool, which has its own privacy policy.",
    ]),
    ("When you contact us", [
        "If you message us on WhatsApp, call us or email us, we receive the details you choose to share, such as your name, phone number, email address and your message.",
        "We use these details only to reply to you, prepare your free demo or quote, and deliver the work you ask for. We do not sell, rent or share them for marketing."]),
    ("Services we rely on", [
        "WhatsApp messages are handled by WhatsApp (Meta Platforms) under its own privacy policy. Email is handled by our email provider. "
        "Form alerts to our own WhatsApp are sent through a WhatsApp notification service. "
        "The website runs on a server rented from Hostinger. These providers process data only to deliver their service."]),
    ("The Ask AllyHive assistant", [
        "The assistant on this website runs entirely in your browser. It answers only from the text on this website, and the questions you type are not sent to us or to any AI company. "
        "The conversation is not saved: it disappears when you close the assistant or leave the page.",
        "Before you chat, the assistant offers the free demo form. Only the details you type into that form are sent to us, and only when you press send. You can skip it and just ask questions."]),
    ("Cookies", [
        "This website uses no cookies and no tracking. After you send the demo form, your browser remembers a simple yes or no for that browser tab (session storage), so the assistant does not ask you again. "
        "It holds no personal details and is cleared when you close the tab. There is no cookie banner because there is nothing to consent to."]),
    ("Sign-in and accounts", [
        "The public website has no sign-in today. Only our own staff sign in, to a private admin area that is not linked from the website. "
        "Staff passwords are never stored as written: we keep only a salted, one-way hash, and staff sessions end after 30 minutes without use or 8 hours at most.",
        "If we add a sign-in for clients or students, such as a client portal, course access or Sign in with Google, these rules apply to it from day one:",
        "We collect only what an account needs: your name, email address, phone number if you choose to give it, and your password as a salted, one-way hash, never the password itself. "
        "With Sign in with Google we receive only your name, email address and profile picture, and never your Google password.",
        "We keep a short record of sign-ins (date, time, device type and IP address) for one year, as the DPDP Rules require, only to keep your account safe and to spot misuse. "
        "We may send a one-time code to your email or phone to confirm it is you.",
        "Signing in sets one essential cookie that keeps you signed in. It is set only for secure (HTTPS) connections, cannot be read by scripts, and ends when you sign out or after a period without use. "
        "We never use it for tracking or advertising.",
        "You can see and correct your account details at any time, and ask us to delete your account. We then delete it, except records the law requires us to keep, such as invoices, and we tell you which ones.",
        "We will tell you before any sign-in starts collecting more than this, and update this policy first."]),
    ("Your customers' data in the software we build", [
        "When we build a chatbot, voice agent, CRM, ERP or workflow for your business, your customers' data belongs to you. Under the DPDP Act you are the Data Fiduciary for it and we act as your Data Processor. "
        "We process it only on your written instructions, under a written agreement, and never for our own purposes.",
        "Every system we build is designed to help you meet the DPDP Act and Rules from day one: clear notices and consent capture with an easy way to withdraw, "
        "tools to answer your customers' requests to see, correct or delete their data, access limited by role so each person sees only what their work needs, "
        "data encrypted in transit, regular backups, logs of who accessed what kept for one year, and automatic deletion when the agreed retention period ends.",
        "Where a system has a login screen for your staff or your customers, we also set it up with its own privacy policy and terms for its users, passwords stored only as salted one-way hashes, "
        "secure sign-in cookies, sign-in records kept for one year, protection against repeated wrong passwords, and a way for each user to see, correct or delete their account.",
        "If a breach ever affects your customers' data, we tell you at once with the details you need to inform them and to report to the Data Protection Board of India within 72 hours. "
        "When the work ends, we return the data to you or delete it, as you choose, and confirm in writing.",
        "Some projects use AI services, such as OpenAI or Anthropic, to read or write text. We use their business APIs, whose terms say API data is not used to train their models by default, "
        "and we tell you in writing which providers each project uses before it goes live. Some providers process data outside India, which the DPDP Act allows except for countries the Government restricts."]),
    ("How long we keep your details", [
        "We keep enquiries and form details for up to 2 years so we can follow up and keep a record of quotes, then delete them. You can ask us to delete them sooner. Client project records are kept as long as the law requires for accounts and tax, then deleted."]),
    ("Your rights under the DPDP Act", [
        "You can ask us for a summary of the personal data we hold about you, what we do with it, and the names of any other companies we have shared it with. "
        "You can ask us to correct, complete, update or delete it. When you ask us to delete it, we do so unless the law requires us to keep it, and we tell you if that applies.",
        "You can withdraw your consent at any time, and it is as easy as giving it: reply to any of our messages saying stop, or write to info@allyhive.in. "
        "Withdrawing does not affect what we did before, and we stop using your details for that purpose within a reasonable time.",
        "You can nominate another person to use these rights for you if you die or become unable to act. Write to us with their name and contact details.",
        "Once Consent Managers registered with the Data Protection Board of India are available, you may also give, review and withdraw consent through one of them.",
        "To use any of these rights, write to the grievance contact below. "
        "We confirm your request within 7 days and complete it well within the time the DPDP Rules allow. If you are not satisfied with our answer, you may complain to the Data Protection Board of India through its online platform."]),
    ("Security", [
        "The site is served only over HTTPS with modern security headers. Access to our systems is limited and protected by strong passwords and keys. "
        "If a personal data breach ever affects you, we will tell you without delay what happened, what it may mean for you, what we are doing about it and what you can do. We report it to the Data Protection Board of India at once, and in full within 72 hours, as the DPDP Rules require. We keep logs of access to personal data for one year, as the Rules require, only to detect and investigate misuse. Our full approach is on the Security page."]),
    ("Children", [
        "Our services are for businesses, and students of the AllyHive AI Course must be 18 or older. We do not knowingly collect personal data from anyone under 18. "
        "If we ever need to, for example for a college batch, we will first get verifiable consent from the parent or lawful guardian, as the DPDP Rules require. "
        "We never track children's behaviour or show them targeted advertising. If you believe a child has sent us their details, write to us and we will delete them."]),
    ("Grievance contact", [
        f"Grievance Officer, {BRAND}, {AREA}, {CITY} {PIN}, {STATE}, India. Email: {PRIVACY_EMAIL}. Phone and WhatsApp: {PHONE}."]),
    ("Changes to this policy", [
        f"If we change this policy, we will update this page and the date below. Last updated: {UPDATED}."]),
]

TERMS = [
    ("About these terms", [f"These terms apply to the {BRAND} website, the quotes we send and the services we provide. "
                           "Each project also has a signed agreement and a statement of work; where they differ from this page, the signed documents apply."]),
    ("Using this website", [
        "You may browse this website, share links to it and contact us through it. Please do not try to break into it, overload it, copy it in bulk with automated tools, "
        "or send anything unlawful, harmful or misleading through its forms.",
        "We keep the information on this website accurate and up to date, but it is general information, not advice or a binding offer. "
        "Prices, timelines and savings shown are examples; your quote and agreement set the actual terms.",
        "Links to other websites, such as WhatsApp or Google, are for your convenience. Those sites have their own terms and privacy policies."]),
    ("Free demo", ["The free demo is a no-obligation call. Ideas and estimates shared on the demo are guidance, not a contract."]),
    ("Two ways we can work with you", [
        "Option A, we handle everything: we register your domain, set up your business email and host your website or app on our server. "
        "You do not need to buy or manage anything yourself.",
        "Option B, you bring your own: you keep your existing domain, email and hosting, and invite us as a team member, or add the DNS records we send. "
        "We never ask for the main password of your accounts.",
        "Your proposal says which option applies. You can move from one to the other later."]),
    ("Domains, email and hosting we set up for you", [
        "Domains are always registered in your name, so you own them. For .in domains, the registry requires the owner to complete an identity check (eKYC); we guide you through it.",
        "Domain, email and hosting charges are billed at the provider's price, plus our setup fee where the quote says so. We buy or renew them only after you have paid for them.",
        "We remind you 30, 15 and 7 days before anything expires. If a renewal is not paid in time, the provider may suspend or release the service, and we are not responsible for that loss."]),
    ("Quotes and payment", [
        "Every project gets a fixed written quote before any work starts. The payment schedule, milestones and due dates are set out in your quote and signed agreement.",
        "Prices are in Indian rupees. GST is added where it applies."]),
    ("Yearly care plan", [
        "After go-live, a yearly care plan keeps your system running: domain, email and hosting renewals, backups, security updates, uptime checks and the support hours stated in your plan.",
        "Care plans are paid yearly in advance and renew each year unless either side gives 30 days' notice before the renewal date."]),
    ("Usage-based services", ["AI model usage, the WhatsApp Business API, SMS and similar services are charged by their providers based on use. "
                              "We bill these monthly at the provider's price plus the handling fee in your quote, and their own terms apply."]),
    ("Who owns what", [
        "You own your domain, your business data and the content you give us, from day one.",
        "You own the custom work we build for you once it is fully paid for. We keep our own reusable building blocks and give you a permanent licence to use them in your system."]),
    ("Your data", ["We use your data only to build and run your project, on your instructions. We keep it secure, tell you without delay (within 24 hours) if we learn of a breach, "
                   "and return or delete it when the work ends, as you choose. Our data-processing terms, signed with your agreement, give the details required by the DPDP Act."]),
    ("Testing, changes and support", [
        "You get a test link before launch. Please check it within 7 days; if no issues are raised, the work counts as accepted.",
        "Anything outside the agreed statement of work is a change request, which we quote before starting.",
        "Support hours are Monday to Friday, 9 am to 6 pm India time (Saturday and Sunday off), with response times set in your care plan. We fix bugs in what we built at no extra cost during the support period."]),
    ("What we promise", ["We test everything on your data before launch. AI can make mistakes, so we design every system to hand uncertain cases to a person."]),
    ("Limits", ["We are not responsible for outages or changes at third-party services such as WhatsApp, Google, hosting providers or your billing software, but we will help you work around them.",
                "Our total liability under any project is limited to the fees you paid us in the previous 12 months. We are not liable for indirect losses such as lost profit."]),
    ("Ending the work", ["Either side can end the agreement with 30 days' written notice. Within 15 days of the final payment, we hand over your data, your code and the transfer code for your domain, "
                         "and we remove our access to your accounts."]),
    ("Intellectual property", [
        f"All content on this website, including text, design, layout, graphics, logos, illustrations, screenshots, code and the {BRAND} knowledge base, "
        f"is owned by {BRAND}, or used with permission, and is protected under the Copyright Act, 1957 and other Indian laws.",
        "You may read, share links to and print pages for your own reference. You may not copy, republish, scrape, sell or reuse our content, design or code, "
        "in full or in part, on another website, app or product without our written permission.",
        "Code, designs and documents we build for a client are owned as set out in that client's signed agreement."]),
    ("Trademark and brand use", [
        f"{BRAND}\u2122, the {BRAND} name and the {BRAND} logo are trademarks used by {LEGAL_NAME}. An application to register {BRAND.upper()} "
        f"has been filed with the Trade Marks Registry, India, in Class {TM_CLASS} (Application No. {TM_APP_NO}, filed {TM_FILED}).",
        f"No one may use the {BRAND} name, logo or any confusingly similar name, logo, domain, social media handle, app name or email address "
        f"to offer software, AI, automation or IT services, or in a way that suggests a link with us, without our written permission. "
        "This includes using it in ads, keywords, business names or listings.",
        f"If you would like to mention {BRAND}, for example in a review, a news article or a case study, you may use our name in plain text, "
        "as long as it is accurate and does not suggest that we endorse you. For logo files or any other use, email us first."]),
    ("Official website, domains and impersonation", [
        f"Our only official website is https://www.allyhive.in (also reached at https://allyhive.in). Official emails come only from addresses ending in @allyhive.in, "
        f"and our only official WhatsApp and phone number is {PHONE}.",
        f"{BRAND} of {CITY}, India is not connected with any other website, domain, app or business using the name {BRAND} or a similar name. "
        "If you see a site, profile, message or invoice that claims to be us but uses a different domain or number, please do not share personal details or make any payment, "
        f"and report it to {SUPPORT_EMAIL}.",
        "We will take action, including legal action, against anyone who copies our content, uses our name or brand without permission, or registers domains, "
        "handles or listings meant to mislead people into thinking they are us."]),
    ("Business details", [
        f"{BRAND} is a brand of {LEGAL_NAME}, {LEGAL_FORM}" + (f" (CIN {CIN})" if CIN else "") + ". "
        f"Address: 18, Ambigai Nagar, {AREA}, Coimbatore North, {CITY} {PIN}, {STATE}, India. Email: {EMAIL}. Phone: {PHONE}."]),
    ("Reporting misuse", [
        f"To report copying, impersonation or misuse of the {BRAND} name, email {SUPPORT_EMAIL} with links or screenshots. We aim to reply within 2 working days."]),
    ("Law", [f"These terms are governed by the laws of India, and the courts of {CITY}, {STATE} have jurisdiction. Last updated: {UPDATED}."]),
]


# ---------------------------------------------------------------- legal & company information page
ADDRESS = f"18, Ambigai Nagar, {AREA}, Coimbatore North, {CITY} {PIN}, {STATE}, India"
LEGAL_INFO = [
    ("Company name", LEGAL_NAME),
    ("Brand", f"{BRAND}\u2122"),
    ("Type of company", "Private limited company under the Companies Act, 2013"),
    ("Nature of business", "AI as a Service and IT services: managed AI agents (chat, voice, workflow, marketing), AI-powered CRM and ERP, dashboards, websites and apps, and AI training"),
    ("Registered address", ADDRESS),
    ("Phone and WhatsApp", PHONE),
    ("General email", EMAIL),
    ("Business hours", "Monday to Friday, 9 am to 6 pm IST (Saturday and Sunday closed)"),
    ("Official website", "https://www.allyhive.in"),
]
REGISTRATIONS = ([("Corporate Identity Number (CIN)", CIN, "")] if CIN else []) + ([("GSTIN", GSTIN, "")] if GSTIN else []) + [
    (f"Trademark {BRAND.upper()} (Class {TM_CLASS})", f"Application No. {TM_APP_NO}", TM_FILED),
]
GRIEVANCE = [
    f"If you have a question or complaint about how we handle personal data, about this website or about our services, please contact our Grievance Officer.",
    f"Grievance Officer, {LEGAL_NAME}, {ADDRESS}. Email: {PRIVACY_EMAIL}. Phone and WhatsApp: {PHONE}. Available Monday to Friday, 9 am to 6 pm IST.",
    "Please include your name, how to reach you and the details of your request. We acknowledge every request within 2 working days and reply in full within 7 days. "
    "If you are not satisfied with our reply about personal data, you may complain to the Data Protection Board of India.",
]
TM_NOTICE = [
    f"{BRAND}\u2122, the {BRAND} name and the {BRAND} logo are trademarks used by {LEGAL_NAME}. An application to register {BRAND.upper()} has been filed with the Trade Marks Registry, India, in Class {TM_CLASS} (Application No. {TM_APP_NO}, filed {TM_FILED}).",
    "Other product and company names mentioned on this website, such as WhatsApp, Google, Microsoft, Salesforce, Zoho or Tally, are trademarks of their owners. "
    "We mention them only to say which tools our work connects with; it does not mean they endorse us.",
]

COOKIES = [
    ("Summary", ["The public website does not use cookies. It has no advertising, no analytics service and no tracking scripts, so there is no cookie banner: there is nothing to accept or refuse."]),
    ("What your browser stores", [
        "After you send the free demo form, your browser keeps one yes-or-no note for that tab (session storage), so the Ask AllyHive assistant does not ask you again. "
        "It holds no personal details and is deleted when you close the tab.",
        "Your browser may also keep ordinary copies of our pages, styles and fonts (its cache) so the site loads faster next time. This is standard browser behaviour and holds no personal data."]),
    ("Anonymous counts", ["Our own server counts a few anonymous actions, such as a press of the WhatsApp or demo button. Each count holds only the action, the page and the day: "
                          "no cookie, no IP address and no device ID."]),
    ("Signed-in areas", ["The public website has no sign-in, so it sets no cookies. If you sign in to an area such as a client portal, course access or our private staff area, "
                         "one essential cookie keeps you signed in. It works only over HTTPS, cannot be read by scripts, is not shared with anyone, and ends when you sign out or after a period without use. "
                         "Because it is strictly needed for the sign-in you asked for, it does not need a cookie banner. We never use cookies for tracking or advertising."]),
    ("Other websites we link to", ["When you press a WhatsApp button or open our Google booking page, you leave this website. WhatsApp (Meta) and Google may use their own cookies, "
                                   "under their own cookie and privacy policies."]),
    ("Changes", [f"If we ever add cookies, we will update this page and ask for your consent first where the law requires it. Questions: {PRIVACY_EMAIL}. Last updated: {UPDATED}."]),
]

ACCESSIBILITY = [
    ("Our aim", [f"We want everyone to be able to use the {BRAND} website, including people who use a screen reader, a keyboard instead of a mouse, or larger text. "
                 "We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.1 at level AA."]),
    ("What we have done", [
        "Every page has a \"Skip to content\" link, a clear heading order and named landmarks, so screen readers and keyboards can move around easily.",
        "All buttons, links and forms work with a keyboard, and the focused item is clearly outlined.",
        "Images have text descriptions, form fields have visible labels and error messages say what to fix.",
        "Text and background colours are chosen for strong contrast, and pages still work when zoomed to 200%.",
        "Animations are reduced or switched off if your device is set to reduce motion.",
        "Key information is also available in Tamil on our Tamil page."]),
    ("Known limits", ["Some downloadable files, such as our visiting card PDF, are images and may not be fully readable by screen readers. "
                      "The same details are written on our Contact and Legal pages."]),
    ("Tell us if something does not work", [f"If any part of this website is hard to use, email {EMAIL} or WhatsApp {PHONE}. "
                                            f"Tell us the page and the problem, and we will reply within 3 working days and offer the information in another way. Last reviewed: {UPDATED}."]),
]

# ---------------------------------------------------------------- security and data protection page
SECURITY_INTRO = ("Every app we build holds something valuable: customer phone numbers, bills, payments, staff records. "
                  "This page explains, in plain words, how we keep that data private and how we defend the website and the apps we build against attackers.")

SEC_PRINCIPLES = [
    ("Collect less", "We only store the data a feature truly needs. Data we never collect can never leak."),
    ("Lock every door", "Every login, every page and every API checks who you are and what you are allowed to see."),
    ("Assume someone will try", "We design and test every app as if an attacker is already looking at it, because one usually is."),
    ("You stay in control", "You can export your data or have it deleted at any time, and you always know which services handle it."),
]

SEC_SITE = [
    "Served only over HTTPS with a free, auto-renewing certificate, and HSTS so browsers never fall back to plain HTTP.",
    "No visitor logins, no cookies and no tracking scripts. The only personal data is what visitors choose to send through our forms.",
    "Forms are checked twice, in the browser and again on the server: every field has a length limit and a format check, and anything that looks like code is refused.",
    "Spam bots are stopped by a hidden trap field, a minimum time to fill the form, a limit of 5 forms per connection every 10 minutes, and a rule that only our own website may send forms.",
    "Form details are stored on our own server, never in the browser. The admin page that lists them needs a password and a 6-digit code from an authenticator app, "
    "locks after 8 wrong tries, signs out after 30 idle minutes, and records every sign-in, export and change in an activity log.",
    "Repeated or disguised input is handled: the same person pressing send twice creates one enquiry, and invisible characters that can disguise text are removed.",
    "Nightly backups of enquiries are encrypted (AES-256) and copied off the server.",
    "Strict browser security headers: Content Security Policy, no framing, no content sniffing, and a tight referrer policy.",
    "The only script is our own Ask AllyHive assistant, served from our own domain. No third-party code runs on the page.",
    "Only the form address accepts posted data. Every other address allows only reading, request sizes are capped and repeated hits from one address are slowed down.",
    "Runs in isolated containers behind a reverse proxy, as normal (non-root) users, on read-only file systems with memory limits, separate from every other app on the server.",
    "Scanners probing for WordPress, PHP or leaked config files get no answer at all, and slow-connection attacks are cut off after 10 seconds.",
]

SEC_APPS = [
    ("Sign-in and passwords", "Passwords are stored only as one-way hashes. Sign in with Google is available. Repeated failed logins are slowed down and locked. Reset links work once and expire within an hour."),
    ("Who sees what", "Each role and each customer account sees only its own data. We test this automatically, so one shop can never see another shop's records."),
    ("Data in transit and at rest", "HTTPS everywhere. Sensitive values such as access tokens are encrypted in the database. Backups are encrypted and kept off the main server."),
    ("Secrets and keys", "API keys and passwords live in server settings, never in the code, the browser or any shared code repository. Each project gets its own keys, rotated when someone leaves."),
    ("Payments", "Card details never touch our servers. Payments go through the payment provider's own page, and every payment is confirmed directly with the provider."),
    ("Logs and alerts", "Sign-ins, password changes, exports and deletions are logged. Unusual activity, such as many failed logins, sends an alert."),
    ("Updates", "Operating system, libraries and containers are kept up to date, and known security issues in dependencies are checked before every release."),
    ("Backups and recovery", "Daily backups, tested restores, and a written plan for getting back online if a server fails."),
]

ATTACKS = [
    ("Password guessing and stolen passwords", "Rate limits, account lock after repeated failures, strong password rules and optional two-step sign-in for admins."),
    ("SQL injection", "Every database query uses parameters, never text glued together from user input."),
    ("Cross-site scripting (XSS)", "Everything users type is escaped before it is shown, and a Content Security Policy blocks injected scripts."),
    ("Seeing someone else's data (broken access control)", "Every request checks ownership on the server, and automated tests try to read other accounts' records."),
    ("Fake requests from other sites (CSRF)", "Same-site cookies and anti-forgery tokens on every action that changes data."),
    ("Malicious file uploads", "Only expected file types are accepted, sizes are limited, and files are stored outside the web folder."),
    ("Tricking the AI (prompt injection)", "The AI answers only from approved content, can't reveal its instructions, and any sensitive action needs a person to approve it."),
    ("Bots and traffic floods", "Rate limits at the proxy, request size caps, and a firewall service in front of the server when a project needs it."),
    ("Fake emails pretending to be you", "SPF, DKIM and DMARC records on your domain so others can't send mail that looks like it came from you."),
    ("Leaked keys and server takeover", "SSH keys instead of passwords, no root login over the internet, a firewall that opens only the ports needed, and secrets kept out of code."),
]

SEC_BREACH = [
    "We contain the problem first: block access, rotate keys and take affected parts offline if needed.",
    "We find out what happened, which data was involved and whose.",
    "We tell you, and the people affected, without delay and in plain language.",
    "We report it to the Data Protection Board of India as the DPDP Act and Rules require.",
    "We fix the cause, write down what we learned and add a test so it can't happen the same way again.",
]

DISCLOSURE = [
    "In scope: www.allyhive.in, allyhive.in and the apps we run for our clients (with the client's agreement).",
    "Please do: tell us privately first, give us enough detail to reproduce the problem, and give us reasonable time to fix it before sharing it publicly.",
    "Please don't: access, change or delete other people's data, run tests that slow down or break the service (no flooding or load tests), use social engineering or phishing, or test physical premises.",
    "If you follow these rules and act in good faith, we will not take legal action against you for your research, and we will tell you when the issue is fixed.",
    "We do not run a paid bug bounty, but we are happy to thank you publicly if you would like.",
]

SEC_REPORT = ("Found a security problem on this website or in something we built? Please tell us privately on WhatsApp or email before sharing it publicly. "
              "We reply within 3 working days and will credit you if you'd like. Our contact details are also in /.well-known/security.txt.")

# ---------------------------------------------------------------- website launch checklist (resource article)
LAUNCH = {
    "title": "Website Launch Checklist for Small Businesses in India",
    "h1": "The website launch checklist we use before every go-live",
    "desc": "A practical checklist for launching a business website in India: domain and email, HTTPS, security, privacy and DPDP, SEO, Google Business Profile, speed, backups and what to do after launch.",
    "intro": ("Launching a website is more than putting pages online. Most problems we fix for new clients come from a step that was skipped on launch day. "
              "This is the checklist we use ourselves. Work through it in order, and tick off each item before you share the link."),
    "groups": [
        ("Domain and email", [
            "Buy the domain in the company's name and turn on auto-renew, so it never expires by accident.",
            "Turn on two-step sign-in for the domain registrar and hosting accounts.",
            "Create a company email on your own domain, such as hello@yourbusiness.in, instead of a personal Gmail.",
            "Add SPF, DKIM and DMARC records so your emails reach the inbox and nobody can fake them.",
        ]),
        ("Hosting and HTTPS", [
            "Serve every page over HTTPS and redirect http:// and the non-www address to one main address.",
            "Check the certificate renews automatically.",
            "Keep the server's software up to date, and allow only the ports the site needs.",
            "Use SSH keys for server access and switch off password and root logins.",
        ]),
        ("Security", [
            "Add security headers: HTTPS-only (HSTS), Content Security Policy, no framing and no content sniffing.",
            "Remove test pages, demo accounts and default passwords before launch.",
            "Change every admin password that was ever written in a document or chat.",
            "Keep API keys out of the code and out of shared code repositories.",
            "Limit login attempts and protect contact forms from spam bots.",
            "Publish a security.txt file so people know how to report a problem.",
        ]),
        ("Privacy and legal (India)", [
            "Publish a privacy policy that says what data you collect, why, for how long, who else handles it and how people can ask for deletion, as the DPDP Act 2023 and Rules 2025 expect.",
            "Name a grievance contact with an email address and phone number.",
            "Ask for consent before collecting personal data in forms, and collect only what you need.",
            "Show a cookie banner only if you actually use non-essential cookies or tracking.",
            "Add terms of service, and a refund policy if you sell online.",
            "Show your business name and address, and your GST number if you invoice online.",
        ]),
        ("Search (SEO)", [
            "Give every page a unique title and description that says what you do and where.",
            "Use one main heading per page and write for people first, not for keywords.",
            "Add structured data for your business, services and FAQ.",
            "Create a sitemap and robots.txt, then submit the sitemap in Google Search Console and Bing Webmaster Tools.",
            "Set up your Google Business Profile with the same name, address and phone as the website.",
            "Add a social sharing image so links look good on WhatsApp, LinkedIn and Facebook.",
        ]),
        ("Speed, mobile and accessibility", [
            "Test on a real phone: every button is easy to tap and nothing scrolls sideways.",
            "Keep images small and load fonts from your own server.",
            "Check the page with Google PageSpeed Insights and fix anything in red.",
            "Make sure text has enough contrast and every image has a description.",
        ]),
        ("Contact and conversion", [
            "Test every call, WhatsApp and email button on a phone.",
            "Make the main action, such as Book a free demo, visible on every page.",
            "Reply to the first enquiry within the hour. A fast reply wins more work than a fancy page.",
        ]),
        ("After launch", [
            "Set up uptime monitoring so you know within minutes if the site goes down.",
            "Take automatic backups and test a restore at least once.",
            "Watch Search Console for errors in the first weeks.",
            "Review the content every three months and keep prices, services and contact details current.",
        ]),
    ],
}

# IndexNow (Bing, Yandex and others; Bing feeds ChatGPT search and Copilot): public key, served at /<key>.txt
INDEXNOW_KEY = "2f12be5f296ec3d923e69b644c0f5dba"

REFUNDS = [
    ("About this policy", [
        "This policy explains how cancellations and refunds work for AllyHive Technologies Private Limited services and for the AllyHive AI Course. Your signed agreement, quote or course terms always come first: if anything in them differs from this page, the signed document applies.",
    ]),
    ("Free demo", [
        "The free demo is free and has no obligation, so there is nothing to cancel or refund.",
    ]),
    ("Projects and AI services", [
        "Every project starts with a fixed written quote. The payment schedule and milestones are set out in your quote and signed agreement.",
        "You can cancel before work starts by writing to info@allyhive.in. Any refund of an advance paid for work not yet started is made as set out in your signed agreement.",
        "Once work has started, payments for milestones already delivered and work already done are not refundable. If you end the agreement with 30 days' written notice, we bill only for work done up to the end date and hand over your data, code and domain transfer code as our Terms of service describe.",
    ]),
    ("Monthly AI service plan and yearly care plan", [
        "Plans renew for the period stated in your plan unless either side gives 30 days' notice before the renewal date. After notice, the plan runs until the end of the period already paid for.",
        "Fees for a period that has already started are not refunded, because hosting, monitoring and support for that period have already been arranged for you.",
    ]),
    ("Usage-based and third-party charges", [
        "AI model usage, the WhatsApp Business API, SMS, domains, email and hosting are charged by their providers. Charges already used or paid to a provider cannot be refunded by us, and the provider's own refund terms apply.",
    ]),
    ("AllyHive AI Course", [
        "Course fees, batch dates and any cancellation or refund terms are shared with you in writing before you join, and are confirmed when you sign the course terms.",
        "If we cancel or postpone a batch, we offer you a seat in the next batch or a refund of the fee for the classes not yet delivered.",
    ]),
    ("How to ask for a cancellation or refund", [
        "Write to info@allyhive.in or message +91 76039 60020 on WhatsApp with your name, the service or course, and your invoice or payment reference. We reply on working days, Monday to Friday, 9 am to 6 pm IST.",
        "When a refund is approved, it is paid to the original payment method, and we tell you the expected date in writing.",
    ]),
    ("Delivery of services", [
        "Our services are digital and are delivered online or on-site in Coimbatore. Nothing is shipped. Delivery dates are set in your quote or agreement, and course classes follow the published batch schedule.",
    ]),
]

DISCLAIMER = [
    ("General information", [
        "The content on this website, in our company profile and in our guides is for general information about our services. It is not legal, tax, financial or professional advice for your situation.",
    ]),
    ("Results from AI", [
        "AI agents work from your data, your process and the tools you connect. Results differ from business to business. Examples, estimates and savings shown on this website, including the ROI calculator, are illustrations, not promises.",
        "AI can make mistakes. We design every system to pass uncertain cases to a person, and you stay responsible for decisions made in your business.",
    ]),
    ("Scope and prices", [
        "The scope, price and delivery of any service are agreed only in a written quote or signed agreement. Anything on this website that differs from your signed agreement does not apply to it.",
    ]),
    ("AI Course", [
        "The AllyHive AI Course teaches practical skills and gives hands-on project work. It does not promise a job, placement, salary or business income. Results depend on each learner's effort and circumstances. Course topics, tools and schedule may change to keep the content current.",
    ]),
    ("Third-party names and services", [
        "Names such as ChatGPT, Claude, Gemini, WhatsApp, Google and Microsoft belong to their owners. We use them only to describe the tools we work with, and we are not endorsed by them. Their services are covered by their own terms.",
    ]),
    ("Links to other websites", [
        "Where we link to another website, we do so for your convenience. We do not control its content and are not responsible for it.",
    ]),
]

ACCEPTABLE_USE = [
    ("Why this policy exists", [
        "We build and run AI agents that talk to your customers and handle your business data. This policy sets out how those systems may be used, so that they stay safe, legal and fair to the people they serve.",
    ]),
    ("Allowed use", [
        "You may use the systems we build for lawful business purposes: answering customers, taking orders and bookings, sending reminders and updates people have agreed to receive, preparing reports, and running your internal work.",
    ]),
    ("Not allowed", [
        "Sending spam, bulk messages to people who have not agreed to hear from you, or messages that break WhatsApp, email or telecom rules, including India's TRAI rules on commercial communication.",
        "Collecting or using personal data without a lawful reason or without telling people, or in breach of the Digital Personal Data Protection Act, 2023.",
        "Impersonating a person or company, misleading customers, or presenting AI replies as a named human when they are not.",
        "Fraud, harassment, hate, unlawful content, or anything that breaks the law in India or where your customers are.",
        "Trying to break, overload or get around the security of our systems or anyone else's.",
    ]),
    ("How we use AI responsibly", [
        "AI writes wording and helps with decisions. Prices, amounts, scores and discounts follow rules you approve. Uncertain or sensitive cases go to a person.",
        "We keep your data for your project only, do not use it to train public AI models, and follow our Privacy policy.",
    ]),
    ("If the rules are broken", [
        "If a system is used against this policy, we may pause the affected feature, tell you what we found and work with you to fix it. Serious or repeated misuse can end the agreement under our Terms of service.",
        "To report misuse of an AllyHive system, write to info@allyhive.in.",
    ]),
]
