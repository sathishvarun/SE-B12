"""Every word on the AllyHive website lives in this file.
Edit here, then run:  python3 build.py   (and  python3 -m pytest -q  to check nothing broke)
"""

BRAND = "AllyHive"
TAGLINE = "AI automation solutions"
FOUNDER = "AllyHive Team"  # public-facing name; no personal name shown on the site
EMAIL = "info@allyhive.in"                 # Google Workspace alias of sathish@allyhive.in
PRIVACY_EMAIL = "privacy@allyhive.in"      # privacy / grievance requests
SUPPORT_EMAIL = "support@allyhive.in"      # help for existing clients, bug and security reports
BILLING_EMAIL = "billing@allyhive.in"      # quotes, invoices, payments, GST
CAREERS_EMAIL = "careers@allyhive.in"      # jobs and internships
BOOKING_URL = "https://calendar.google.com/calendar/appointments/schedules/AcZssZ2BerWx0QiBF4AsGyMF8gog1BVbX96q_eOcfVJ5I0cYbyLhiwwJcIV39QxRj48n0ArYXW9jJlwd"  # Google Calendar booking page (30-min demo)
PHONE = "+91 76039 60020"
PHONE_E164 = "+917603960020"
UDYAM = "UDYAM-TN-03-0371851"              # MSME (Udyam) registration, Micro enterprise, Services, registered 17 Dec 2026
LEGAL_FORM = "an MSME registered under Udyam"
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
EMAIL_FOUNDER = "sathish@allyhive.in"   # main contact address shown on the site
UPDATED = "17 December 2026"

# ---------------------------------------------------------------- home
HERO = {
    "eyebrow": "AI automation company in Coimbatore",
    "h1": "Stop doing it by hand.",
    "h1_accent": "Let AI do it.",
    "lead": ("Every business has work that eats the day: bills, follow-ups, stock counts, missed calls. "
             "AllyHive turns that work into AI that runs on its own, in Tamil and English, so you can "
             "spend the day on customers instead of paperwork."),
}

BEFORE = [("Write 40 bills in the notebook", "-1.2deg"), ("Miss 9 customer calls during the rush", ".8deg"),
          ("Copy the day's sales into Excel until 10 pm", "-.5deg"), ("Reply to 60 WhatsApp messages one by one", "1deg"),
          ("Hunt for last month's GST file", "-.8deg")]
AFTER = [("Bills go out on their own", "40 sent"), ("Voice agent picks up every call", "9 orders taken"),
         ("Sales report waiting in your inbox", "7:00 am"), ("Chatbot answers WhatsApp", "60 replies"),
         ("GST files sorted and ready", "1 click")]

SERVICES = [
    {"slug": "ai-chatbots", "bot": "chat", "name": "AI chatbots",
     "short": "Answer customers on your website and WhatsApp, day and night, in Tamil and English.",
     "title": "AI Chatbot for WhatsApp and Websites in Coimbatore",
     "desc": "AllyHive builds AI chatbots that answer customers on WhatsApp and your website in Tamil and English, take orders and bookings, and hand tricky chats to your staff.",
     "h1": "An AI chatbot that answers your customers on WhatsApp",
     "intro": ("Most small businesses lose sales in the chat window. Someone asks for the price at 11 pm, nobody replies, "
               "and they buy from the shop that did. An AllyHive chatbot replies in seconds, from your own price list, "
               "menu or policy, and passes the conversation to a person when it should."),
     "does": [("Answers from your information only", "It reads your price list, menu, timings and policies. If the answer isn't there, it says so and calls a person in."),
              ("Takes orders, bookings and enquiries", "Table bookings, appointments, delivery orders and quotes are written straight into your sheet or CRM."),
              ("Speaks the way your customers do", "Tamil, English and Tanglish, typed or as a voice note."),
              ("Works where your customers already are", "WhatsApp through the official WhatsApp Business Platform, your website, and Instagram messages.")],
     "before": ["Customers wait hours for a reply", "Staff answer the same 20 questions daily", "Late-night enquiries go cold"],
     "after": ["Replies in under 10 seconds, all day", "Staff only handle what needs a person", "Bookings arrive while you sleep"],
     "fit": ["Restaurants and cloud kitchens", "Clinics and diagnostic labs", "Retail shops and showrooms", "Coaching centres and schools"],
     "proof": ("virundhu", "Virundhu reads restaurant reviews in Tamil, Tanglish and English and drafts the replies.")},
    {"slug": "ai-voice-agents", "bot": "voice", "name": "AI voice agents",
     "short": "Pick up every call, take orders and bookings, and log them for you.",
     "title": "AI Voice Agent for Business Calls in Tamil and English",
     "desc": "AllyHive AI voice agents answer every phone call in Tamil and English, take orders and appointments, and send you a written summary of each call.",
     "h1": "An AI voice agent that never misses a call",
     "intro": ("During the lunch rush or after closing time, the phone rings and nobody can pick up. Each missed call "
               "is a missed order. An AllyHive voice agent answers in a natural voice, understands Tamil and English, "
               "and writes down what the caller wanted."),
     "does": [("Answers every call, even three at once", "No engaged tone and no hold music. Each caller gets a reply straight away."),
              ("Takes orders and appointments", "It checks your free slots or stock and confirms the booking on the call."),
              ("Sends you a written summary", "Name, number, what they asked for and what was promised, on WhatsApp or email."),
              ("Hands over to you when needed", "Complaints and big orders are transferred to your number or flagged for a call-back.")],
     "before": ["9 or 10 missed calls on a busy day", "Orders written on scraps of paper", "No record of who called"],
     "after": ["Every call answered", "Every order logged with a timestamp", "A daily call report you can read in a minute"],
     "fit": ["Restaurants and hotels", "Clinics and hospitals", "Service centres", "Real estate offices"],
     "proof": ("kural", "Kural takes civic complaints spoken in Tamil, English or Hindi and routes each one to the right team.")},
    {"slug": "workflow-automation", "bot": "auto", "name": "Workflow automation",
     "short": "Billing, payroll, reports and follow-ups that run by themselves.",
     "title": "Business Workflow Automation: Billing, Payroll, Reports",
     "desc": "AllyHive automates repetitive office work for small businesses: invoices, payment reminders, attendance, payroll and daily reports, using n8n and Power Automate.",
     "h1": "The office work that runs itself while you sleep",
     "intro": ("Look at what your team does every day on a computer. Copying numbers from one place to another, sending "
               "the same reminder, making the same report. If it follows the same steps each time, it can run on its own. "
               "We build those workflows with n8n and Microsoft Power Automate, and we test them on your real data before go-live."),
     "does": [("Invoices and payment reminders", "Bills are created from your sales and sent by WhatsApp or email. Late payers get a polite reminder."),
              ("Attendance and payroll", "Punch-in data turns into a salary sheet with leave and overtime worked out."),
              ("Daily and monthly reports", "Sales, stock and cash numbers arrive in your inbox every morning, already added up."),
              ("Data entry between apps", "Orders, leads and payments move between your billing software, sheets and CRM without retyping.")],
     "before": ["Hours of copy and paste each week", "Reports ready days late", "Mistakes found after the money is gone"],
     "after": ["Data moves between apps by itself", "Reports ready at 7 am every day", "Numbers checked before anyone sees them"],
     "fit": ["Factories and CNC workshops", "Distributors and wholesalers", "Accounting and admin teams", "Any office with Excel"],
     "proof": ("kanakku", "Kanakku turns GPay, PhonePe, Paytm and bank statements into one monthly report a shop owner can trust.")},
    {"slug": "custom-crm-erp", "bot": "crm", "name": "Custom CRM & ERP",
     "short": "One app for leads, stock, staff and money, built around how you work.",
     "title": "Custom CRM and ERP Software for Small Businesses in India",
     "desc": "AllyHive builds custom CRM and ERP apps with AI agents for leads, customers, stock, staff and payments, with logins for each role and Tamil voice input.",
     "h1": "A CRM and ERP built around how your business works",
     "intro": ("Off-the-shelf software asks you to change the way you work. Then half the team goes back to the notebook. "
               "We build the app around your process instead: your stages, your reports, your words, with AI agents "
               "doing the follow-ups nobody has time for."),
     "does": [("Leads, customers and follow-ups", "Every enquiry is scored, assigned and followed up. Nothing slips through the cracks."),
              ("Stock, purchases and payments", "Know what is in stock, what is on order and who owes you money, on one screen."),
              ("A login for every role", "Owner, manager, sales and accounts each see only their own work."),
              ("Speak instead of type", "Staff who are not comfortable typing can update records by speaking in Tamil or English.")],
     "before": ["Customer details spread across phones and notebooks", "No idea which lead to call first", "Month-end is a guessing game"],
     "after": ["Every customer in one place", "AI ranks the leads worth calling today", "Live numbers for the owner, any time"],
     "fit": ["Wholesale and B2B sellers", "Supermarkets and retail chains", "Manufacturing units", "Service businesses with field staff"],
     "proof": ("skcrm", "SK Mini Mart CRM runs leads, WhatsApp, payments and purchase requests with 13 AI agents.")},
{"slug": "marketing-automation", "bot": "mkt", "name": "Marketing automation",
     "short": "Email, WhatsApp and SMS campaigns that find leads, follow up and report results.",
     "title": "Marketing Automation: Email, WhatsApp and Lead Nurturing",
     "desc": "AllyHive sets up marketing automation for growing businesses: lead capture, email and WhatsApp follow-ups, lead scoring and campaign reports, by a team experienced in Eloqua and Marketo.",
     "h1": "Marketing that follows up with every lead, automatically",
     "intro": ("Most leads don't buy on the first day. They need a reminder, an offer, a reason to come back. "
               "We have run marketing automation on enterprise platforms such as Oracle Eloqua and Marketo, "
               "and we bring the same discipline to your business, at a size and price that make sense."),
     "does": [("Lead capture from every source", "Website, Instagram, Google Ads, IndiaMART and walk-ins land in one list, with no duplicates."),
              ("Follow-up journeys", "Welcome messages, reminders and offers go out by email, WhatsApp or SMS at the right time."),
              ("Lead scoring", "Each lead gets a score from what they did, so your sales team calls the warm ones first."),
              ("Campaign reports", "See which campaign brought which customer, and what it cost.")],
     "before": ["Leads sit in a spreadsheet nobody opens", "One bulk message to everyone", "No idea which ad actually worked"],
     "after": ["Every lead followed up within minutes", "Messages based on what each person did", "A clear report of cost per customer"],
     "fit": ["Education and coaching", "Real estate", "B2B suppliers and manufacturers", "Retail with repeat customers"],
     "proof": ("skcrm", "SK Mini Mart CRM scores every lead as MQL or SQL and replies on WhatsApp and email by itself.")},
    {"slug": "digital-marketing-seo", "bot": "seo", "name": "SEO, GEO, AEO & ads",
     "short": "Get found on Google, in voice and answer boxes, and in ChatGPT, Gemini and Claude answers, with every lead tracked.",
     "title": "SEO, GEO and AEO Services, Google Ads and ChatGPT Ads",
     "desc": "AllyHive does SEO, GEO (generative engine optimization) and AEO (answer engine optimization), plus Google, Meta and ChatGPT ads, for businesses in Coimbatore and Tamil Nadu, with tracking for every lead.",
     "h1": "Be the business customers find first: on Google, in answers and in AI",
     "intro": ("Customers find businesses in three ways now: search results and Google Maps (SEO), direct answers in Google, voice assistants and answer boxes (AEO), "
               "and recommendations from AI assistants such as ChatGPT, Gemini and Claude (GEO). We work on all three, run paid ads where they pay back, "
               "and track every enquiry to the channel that brought it."),
     "does": [("SEO: search and Google Maps", "Google Business Profile, local rankings across your area, fast pages, structured data, city pages and helpful articles written for what your customers search."),
              ("AEO: answer engine optimization", "Short, direct answers to the questions customers ask, with FAQ markup, so Google answer boxes, AI Overviews and voice assistants can quote you."),
              ("GEO: generative engine optimization", "Clear, consistent facts about your business on your site, listings and profiles, plus AI-readable files such as llms.txt, so ChatGPT, Gemini, Claude and Perplexity describe and recommend you accurately."),
              ("Paid ads: Google, Meta and ChatGPT", "Google Search ads (which can also appear in AI Overviews and AI Mode), Facebook and Instagram ads, and ChatGPT ads where they fit your budget."),
              ("Tracking and monthly reports", "Every link and ad is tagged, so each enquiry shows its channel. One report each month: leads, cost per lead, rankings and how AI assistants describe you.")],
     "before": ["Not on Google Maps for your own area", "Ads running, but no idea which brings customers", "AI assistants don't know your business exists"],
     "after": ["Ranked in the map results around your shop", "Cost per lead for every channel", "Your business described correctly in AI answers"],
     "fit": ["Shops, clinics and restaurants", "Coaching centres and colleges", "Manufacturers and B2B suppliers", "New businesses launching"],
     "proof": ("kalam", "Kalam researches competitors and the market before a launch, the same groundwork we do before every campaign.")},
    {"slug": "dashboards-reports", "bot": "dash", "name": "Dashboards & reports",
     "short": "Live numbers for sales, stock and cash, on your phone every morning.",
     "title": "Business Dashboards and Automated Reports with Power BI",
     "desc": "AllyHive builds live business dashboards and automated daily reports from Excel, Tally, billing software and Google Sheets, using Power BI and custom web dashboards.",
     "h1": "Know your numbers every morning, without opening Excel",
     "intro": ("Many owners only see the real picture at month-end, when it's too late to act. We connect your billing software, "
               "Excel files and sheets, clean the data and give you one dashboard that updates by itself, plus a short report on WhatsApp or email each morning."),
     "does": [("One place for every number", "Sales, stock, cash, dues and staff in a single dashboard you can open on your phone."),
              ("Reports that arrive on their own", "A daily or weekly summary lands in your inbox or WhatsApp at the time you choose."),
              ("Alerts when something is off", "Low stock, a big unpaid bill or a sudden drop in sales triggers a message straight away."),
              ("Built on tools you can trust", "Power BI, Google Looker Studio or a custom web dashboard, whichever suits your team.")],
     "before": ["Numbers collected by hand at month-end", "Different reports give different totals", "Problems found weeks later"],
     "after": ["Live numbers any time of day", "One source of truth for everyone", "Alerts the same day something changes"],
     "fit": ["Retail chains and distributors", "Factories and workshops", "Clinics with several branches", "Owners who travel often"],
     "proof": ("kanakku", "Kanakku turns payment apps and bank statements into a monthly report an owner can trust.")},
    {"slug": "websites-apps", "bot": "web", "name": "Websites & business apps",
     "short": "Fast websites and web apps with booking, billing and AI built in.",
     "title": "Website and Web App Development in Coimbatore",
     "desc": "AllyHive builds fast, search-friendly business websites and web apps with WhatsApp booking, online payments, admin panels and AI features, hosted securely with HTTPS.",
     "h1": "A website that brings customers, not just a page that sits there",
     "intro": ("A website should answer questions, take bookings and show up on Google. We build fast, simple sites and web apps "
               "that work well on phones, with WhatsApp, payments and an admin panel you can manage yourself."),
     "does": [("Business websites", "Clear pages for your services, prices and location, written to be found on Google."),
              ("Booking and ordering", "Appointments, table bookings and orders with confirmations on WhatsApp."),
              ("Web apps with logins", "Customer portals, staff apps and admin panels with a login for each role."),
              ("Hosting and care", "Secure hosting with HTTPS, backups and updates handled for you.")],
     "before": ["An old site nobody updates", "Customers call just to ask the timings", "Bookings taken on paper"],
     "after": ["A fast site that ranks on Google", "Answers and bookings online, day and night", "Everything recorded in one admin panel"],
     "fit": ["Clinics and salons", "Restaurants and bakeries", "Schools and training centres", "Startups launching a product"],
     "proof": ("virundhu", "Virundhu is a full web app with Google sign-in, subscriptions, GST invoices and an admin console.")},
    {"slug": "custom-ai-solutions", "bot": "custom", "name": "Custom AI solutions",
     "short": "Something different in mind? Tell us the requirement and we'll build it.",
     "title": "Custom AI Solutions and AI Agents for Your Business",
     "desc": "Have a requirement that doesn't fit a standard product? AllyHive designs and builds custom AI agents, document readers, integrations and tools around your exact process.",
     "h1": "Your requirement, built as a working AI solution",
     "intro": ("Some problems don't fit any product on the market. Reading hundreds of invoices, checking job cards, matching payments, "
               "answering from a 200-page manual. Tell us what you need. We'll study it, show you a working prototype, and then build it properly."),
     "does": [("AI agents for your process", "Agents that read, decide and act inside your systems, with a person approving anything sensitive."),
              ("Documents and images", "Read invoices, bills, forms and photos, pull out the details and file them where they belong."),
              ("Answers from your own documents", "An assistant that answers staff or customer questions from your manuals and policies, with the source shown."),
              ("Connect the tools you already use", "Tally, Zoho, Google Sheets, WhatsApp, email and most software with an API or export.")],
     "before": ["A job only one person knows how to do", "Hours spent reading and typing from documents", "Tools that don't talk to each other"],
     "after": ["The process written down and running on its own", "Details pulled out and filed in seconds", "Your tools connected end to end"],
     "fit": ["Any business with a repetitive task", "Teams buried in paperwork", "Companies with in-house software", "Anyone with an idea to test"],
     "proof": ("kural", "Kural was built from scratch for city complaints: 6 specialist agents and 19 helpers route every report.")}
]


# ---------------------------------------------------------------- about the company (home page, right after the hero)
COMPANY = {
    "label": "About AllyHive",
    "h2": "An AI automation studio in Coimbatore that builds what your business actually needs",
    "paras": [
        "AllyHive is an AI automation company based in Chinnavedampatti, Coimbatore. We help shops, clinics, restaurants, factories and growing companies hand their repetitive work to AI, so their people can spend the day on customers.",
        "We don't sell one fixed product. We listen to how your business runs, find the tasks that eat the most hours, and build the chatbot, voice agent, workflow, app or report that fits. If what you need isn't on our list, we build that too.",
    ],
    "pillars": [
        ("Built for your business", "Every project starts from your process, your words and your data, not a template."),
        ("Tamil and English", "Customers and staff can type or speak in the language they are comfortable with."),
        ("You see it before you pay", "A free demo first, then a fixed written quote. No surprises."),
        ("Support after launch", "We stay with you after go-live, fix issues and grow the system as you grow."),
    ],
    "areas": "We work with businesses in Coimbatore, Tiruppur, Erode, Salem, Pollachi and across Tamil Nadu, and online with clients across India and abroad.",
}

IMPACT = [("30 min", "free demo, built around one task from your own business"),
          ("Fixed price", "agreed in writing before any work starts"),
          ("Tamil + English", "AI that talks to your customers in both"),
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

STEPS = [("Free demo", "A 30-minute call on WhatsApp or Google Meet. You show us the work you do by hand; we show you what AI can take off your plate."),
         ("Map the work", "We write down every manual step, how long it takes and what it costs you each month. You get a fixed quote in writing."),
         ("Build and test", "Your chatbot, voice agent, workflow or app is built and tested on your own data. You try it before anything goes live."),
         ("Go live and support", "We launch on secure servers, train your team, and stay on call. Small changes are part of the care plan.")]

WORK = [
    {"id": "skcrm", "name": "SK Mini Mart CRM", "url": "https://skcrm.sathishsakthivel.tech/demo",
     "what": "CRM and ERP for a business that sells to other businesses",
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
    ("Can you set up everything for us, including the domain and email?",
     "Yes. With our managed option we register your domain in your name, set up business email and host your website or app, then keep everything renewed under a yearly care plan. "
     "If you already have a domain, email or hosting, we can work with those instead; you invite us as a team member and keep full control."),
    ("Who owns the domain and the website you build?",
     "You do. Domains are always registered in your name, your data and content are yours from day one, and the custom work becomes yours once it is fully paid for. "
     "If you ever leave, we hand over your data, code and domain transfer code within 15 days."),
    ("What is AI automation, in simple words?",
     "It means handing repetitive work to software that can read, write and talk. A chatbot that answers customer questions, "
     "a voice agent that takes phone orders, or a workflow that makes your invoices are all AI automation. You decide the rules; the AI follows them every time."),
    ("Is my business too small for AI?",
     "No. Most of our work is for shops, clinics, restaurants and workshops with 2 to 50 people. Small teams feel the benefit fastest, "
     "because one automated task can free up a whole person's day."),
    ("How much does it cost?",
     "Each service has a clear pricing model, shown on our pricing page together with an ROI calculator. After the free demo you get a fixed price in writing for the build, "
     "plus a monthly plan for hosting and support. There are no hidden charges and no long lock-in."),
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
     "ChatGPT is a general assistant you talk to. We build tools that work inside your business: they know your prices and customers, "
     "connect to your WhatsApp and billing, and do the task instead of only suggesting it."),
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
    "h1": "About AllyHive: AI automation, built in Coimbatore",
    "lead": "We are a hands-on AI automation studio that turns the repetitive work of growing businesses into AI that runs on its own. We build it, explain it in plain words, and stay with you after launch.",
    "founder_h": "Our team",
    "paras": [
        ("Our work has always been the same: find the task a team repeats every day, and build a system that does it "
         "for them, from campaigns and follow-ups to reports and the tools behind them."),
        ("Big companies have whole teams for this. A shop in Gandhipuram or a clinic in Saravanampatti doesn't, "
         "yet they lose the same hours to the same kind of work. AllyHive was started to bring that automation to them, "
         "at a size and price that makes sense, with AI that speaks Tamil."),
        ("Everything we sell, we have built and run ourselves first. You can open our live products and try them. "
         "When you book a demo, you talk to the people who build it, not a sales team."),
    ],
}

PRIVACY = [
    ("Who we are", [
        f"{BRAND} is an AI automation business based in {AREA}, {CITY}, {STATE}, India. "
        "This policy explains what personal data this website collects and what we do with it, as required by India's "
        "Digital Personal Data Protection Act, 2023 and the Digital Personal Data Protection Rules, 2025."]),
    ("What this website collects", [
        "Browsing this website does not ask for any personal data. It has no sign-up, no cookies and no third-party tracking or advertising scripts.",
        "To know which buttons and pages help visitors, our own server counts a few anonymous actions, such as a press of the WhatsApp or demo button, use of the ROI calculator, or a form being sent. Each count holds only the action, the page and the day: no name, no IP address, no device ID and no cookie, so it cannot identify you. We also count which kind of site sent a visitor here (for example Facebook, Instagram, LinkedIn or Google), from the link's source tag or the browser's referring site, and nothing more.",
        "We collect personal data only when you choose to fill in one of our forms: the free demo request (also shown inside the Ask AllyHive assistant), the contact form or the feedback form."]),
    ("What our forms collect and why", [
        "The demo and contact forms ask for your first name, last name, email address, phone number, district, state, the services you are interested in and an optional message. "
        "The feedback form asks for a rating and a comment, and your name and email only if you want a reply. With a form we also save which kind of site sent you to us, such as Instagram or Google, so we know which of our pages and posts help people find us.",
        "We use these details only to reply to you, arrange your free demo, prepare a quote and improve our service. "
        "When you send a form, the details are saved on our own server in Mumbai, India, and sent to us by email and WhatsApp so we can reply quickly. Our hosting provider's weekly backups of that server are stored in Kuala Lumpur, Malaysia. We also send you one email to confirm we received it.",
        "Each form asks for your consent before it is sent. A form is never sent until you press the send button. We do not sell, rent or share these details for marketing, and we do not add you to any mailing list.",
        "Our web server is set not to keep visitor logs. The hosting layer in front of it may record basic technical details (IP address, browser type, page requested and time) "
        "for security and troubleshooting. We use them only for that, keep them only briefly, and never use them to identify or profile visitors."]),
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
    ("Client data inside the apps we build", [
        "When we build a chatbot, CRM or workflow for your business, your customers' data belongs to you. We process it only on your written instructions, "
        "keep it on secured servers, give access only to people who need it, and return or delete it when the work ends.",
        "Some projects use AI services, such as OpenAI or Anthropic, to read or write text. We use their business APIs, whose terms say API data is not used to train their models by default, "
        "and we tell you in writing which providers each project uses before it goes live. Some providers process data outside India, which the DPDP Act allows except for countries the Government restricts."]),
    ("How long we keep your details", [
        "We keep enquiries and form details for up to 2 years so we can follow up and keep a record of quotes, then delete them. You can ask us to delete them sooner. Client project records are kept as long as the law requires for accounts and tax, then deleted."]),
    ("Your rights", [
        "You can ask us to show, correct or delete the personal data we hold about you, or withdraw your consent to us contacting you. "
        "Write to the grievance contact below and we will reply within 7 days. If you are not satisfied, you may complain to the Data Protection Board of India."]),
    ("Security", [
        "The site is served only over HTTPS with modern security headers. Access to our systems is limited and protected by strong passwords and keys. "
        "If a data breach ever affects you, we will tell you without delay and report it to the Data Protection Board of India as the law requires. Our full approach is on the Security page."]),
    ("Children", [
        "Our services are for businesses. We do not knowingly collect personal data from anyone under 18."]),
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
        f"{BRAND}\u2122, the {BRAND} name and the {BRAND} logo are trademarks used by {BRAND}. An application to register {BRAND.upper()} "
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
        f"{BRAND} is registered as a Micro enterprise with the Ministry of MSME, Government of India, Udyam Registration No. {UDYAM}. "
        f"Address: 18, Ambigai Nagar, {AREA}, Coimbatore North, {CITY} {PIN}, {STATE}, India. Email: {EMAIL}. Phone: {PHONE}."]),
    ("Reporting misuse", [
        f"To report copying, impersonation or misuse of the {BRAND} name, email {SUPPORT_EMAIL} with links or screenshots. We aim to reply within 2 working days."]),
    ("Law", [f"These terms are governed by the laws of India, and the courts of {CITY}, {STATE} have jurisdiction. Last updated: {UPDATED}."]),
]


# ---------------------------------------------------------------- legal & company information page
ADDRESS = f"18, Ambigai Nagar, {AREA}, Coimbatore North, {CITY} {PIN}, {STATE}, India"
LEGAL_INFO = [
    ("Business name", f"{BRAND}\u2122"),
    ("Nature of business", "IT and software services: AI chatbots, AI voice agents, workflow automation, custom CRM and ERP, marketing automation, dashboards, websites and apps"),
    ("Business started", "16 December 2026"),
    ("Registered address", ADDRESS),
    ("Phone and WhatsApp", PHONE),
    ("General email", EMAIL),
    ("Business hours", "Monday to Friday, 9 am to 6 pm IST (Saturday and Sunday closed)"),
    ("Official website", "https://www.allyhive.in"),
]
REGISTRATIONS = [
    ("Udyam (MSME)", f"{UDYAM} (Micro enterprise, Services)", "17 December 2026"),
    (f"Trademark {BRAND.upper()} (Class {TM_CLASS})", f"Application No. {TM_APP_NO}", TM_FILED),
]
GRIEVANCE = [
    f"If you have a question or complaint about how we handle personal data, about this website or about our services, please contact our Grievance Officer.",
    f"Grievance Officer, {BRAND}, {ADDRESS}. Email: {PRIVACY_EMAIL}. Phone and WhatsApp: {PHONE}. Available Monday to Friday, 9 am to 6 pm IST.",
    "Please include your name, how to reach you and the details of your request. We acknowledge every request within 2 working days and reply in full within 7 days. "
    "If you are not satisfied with our reply about personal data, you may complain to the Data Protection Board of India.",
]
TM_NOTICE = [
    f"{BRAND}\u2122, the {BRAND} name and the {BRAND} logo are trademarks used by {BRAND}. An application to register {BRAND.upper()} has been filed with the Trade Marks Registry, India, in Class {TM_CLASS} (Application No. {TM_APP_NO}, filed {TM_FILED}).",
    "Other product and company names mentioned on this website, such as WhatsApp, Google, Microsoft, Salesforce, Zoho or Tally, are trademarks of their owners. "
    "We mention them only to say which tools our work connects with; it does not mean they endorse us.",
]

COOKIES = [
    ("Summary", ["This website does not use cookies. It has no advertising, no analytics service and no tracking scripts, so there is no cookie banner: there is nothing to accept or refuse."]),
    ("What your browser stores", [
        "After you send the free demo form, your browser keeps one yes-or-no note for that tab (session storage), so the Ask AllyHive assistant does not ask you again. "
        "It holds no personal details and is deleted when you close the tab.",
        "Your browser may also keep ordinary copies of our pages, styles and fonts (its cache) so the site loads faster next time. This is standard browser behaviour and holds no personal data."]),
    ("Anonymous counts", ["Our own server counts a few anonymous actions, such as a press of the WhatsApp or demo button. Each count holds only the action, the page and the day: "
                          "no cookie, no IP address and no device ID."]),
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
