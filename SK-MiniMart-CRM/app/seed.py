"""First start: creates SK Mini Mart (the first company), its departments and the owner login.
With SEED_DEMO=true it also adds sample records and a second demo company to show that companies are kept apart.
"""
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select

from .config import DATA_DIR, settings
from .db import session_scope
from .models import (Account, Activity, Contact, Department, Journey, Lead, Message, Opportunity, Product, Segment,
                     Template, Tenant, User, now)
from .security import hash_password

DEPTS = [("Sales", "sales"), ("Marketing", "marketing"), ("Customer support", "support"), ("Contact management", "contacts"),
         ("Finance & accounts", "accounts"), ("Payroll", "payroll"), ("People & HR", "hr"), ("Legal", "legal"),
         ("Procurement & inventory", "procurement"), ("IT & admin", "it")]
DEMO_VERSION = 7  # bump when the demo people or data change: an older demo database is then rebuilt
# The sample people's email domain. Changed only while the separate demo company for testers is being built.
DOM = "skminimart.com"
DEMO_PASSWORD: str | None = None  # one shared password for the demo company's logins (testers), else random per person
DEMO_SLUG = "demo"
DEMO_DOMAIN = "skdemo.example"  # .example never receives real mail
DEMO_SHARED_PASSWORD = "SkDemo@2026"
DEFAULT_SETTINGS = {"mql_score": 50, "sql_score": 75, "discount_limit": 10, "default_meeting_mode": "Google Meet"}


def make_company(db, name: str, slug: str, seats: int, city: str, gst: str = "", domain: str = "") -> tuple[Tenant, dict]:
    t = Tenant(name=name, slug=slug, seat_limit=seats, city=city, gst_number=gst,
               settings=dict(DEFAULT_SETTINGS, intake_key=secrets.token_urlsafe(18), allowed_domains=[domain] if domain else [],
                             state="Tamil Nadu"))
    db.add(t)
    db.flush()
    depts = {}
    for dname, kind in DEPTS:
        d = Department(tenant_id=t.id, name=dname, kind=kind)
        db.add(d)
        db.flush()
        depts[kind] = d
    return t, depts


def add_user(db, tenant, name, email, role, dept=None, manager=None, password=None, platform=False, title="", code=""):
    u = User(tenant_id=tenant.id, name=name, email=email.lower(), role=role, department_id=dept.id if dept else None,
             manager_id=manager.id if manager else None, is_platform_owner=platform, job_title=title, employee_code=code,
             password_hash=hash_password(password or secrets.token_urlsafe(18)), joined_on=now() - timedelta(days=200))
    db.add(u)
    db.flush()
    if role == "dept_head" and dept:
        dept.head_user_id = u.id
    return u


def seed(quiet_owner: bool = False) -> None:
    with session_scope() as db:
        if db.scalars(select(Tenant)).first():
            return
        domain = settings.OWNER_EMAIL.rsplit("@", 1)[-1].lower()
        sk, d = make_company(db, settings.COMPANY_NAME, "sk-mini-mart", 50, "Coimbatore", domain=domain)
        password = settings.OWNER_PASSWORD or secrets.token_urlsafe(14)
        owner = add_user(db, sk, settings.OWNER_NAME, settings.OWNER_EMAIL, "owner", platform=True, password=password,
                         title="CEO & Founder", code="SKM001")
        if not settings.OWNER_PASSWORD and not quiet_owner:
            f = DATA_DIR / "owner-login.txt"
            f.write_text(f"CEO login\nEmail: {owner.email}\nPassword: {password}\n")
            f.chmod(0o600)
            print("\n  ================================================")
            print("   First start — your CEO login:")
            print(f"     Email:    {owner.email}")
            print(f"     Password: {password}")
            print(f"   (also saved in {f})")
            print("  ================================================\n")
        if not settings.SEED_DEMO:
            return
        sk.settings = dict(sk.settings, demo_version=DEMO_VERSION)
        _demo_people_and_data(db, sk, d, owner)
        _demo_hr_finance(db, sk)
        _demo_departments(db, sk)
        _demo_history(db, sk)
        _demo_sales_extras(db, sk)
        _demo_erp(db, sk)
        _demo_more(db, sk)
        _second_company(db)


def _demo_people_and_data(db, t, d, owner):
    # CEO → CXOs → department heads → team leads → seniors → juniors (every person gets a login)
    logins = []

    def person(name, email, role, dept, manager, title, code):
        u = add_user(db, t, name, email, role, d[dept] if dept else None, manager=manager, title=title, code=code,
                     password=(pw := DEMO_PASSWORD or secrets.token_urlsafe(9)))
        logins.append((title, name, email, pw))
        return u

    cfo = person("Meenakshi R", f"meenakshi.cfo@{DOM}", "cxo", "accounts", owner, "CFO", "SKM002")
    coo = person("Prakash V", f"prakash.coo@{DOM}", "cxo", "sales", owner, "COO", "SKM003")
    cwo = person("Lavanya S", f"lavanya.cwo@{DOM}", "cxo", "hr", owner, "CWO (Chief Workforce Officer)", "SKM004")
    # Sales
    divya = person("Sakthivel M", f"sakthivel.sales@{DOM}", "dept_head", "sales", coo, "Head of Sales", "SKM010")
    arun = person("Arun K", f"arun.k@{DOM}", "manager", "sales", divya, "Sales Team Lead", "SKM011")
    sneha = person("Sneha J", f"sneha.j@{DOM}", "senior", "sales", arun, "Senior Sales Executive", "SKM012")
    kavin = person("Kavin R", f"kavin.r@{DOM}", "member", "sales", arun, "Sales Executive", "SKM013")
    person("Priyanka M", f"priyanka.m@{DOM}", "member", "sales", sneha, "Sales Executive", "SKM014")
    # Marketing
    nisha = person("Krishnaveni R", f"krishnaveni.marketing@{DOM}", "dept_head", "marketing", coo, "Head of Marketing", "SKM030")
    vimal = person("Vimal R", f"vimal.r@{DOM}", "senior", "marketing", nisha, "Senior Marketing Executive", "SKM031")
    person("Keerthana S", f"keerthana.s@{DOM}", "member", "marketing", vimal, "Marketing Executive", "SKM032")
    # Customer support
    gokul = person("Gokul T", f"gokul.support@{DOM}", "dept_head", "support", coo, "Head of Customer Support", "SKM040")
    person("Deepa K", f"deepa.k@{DOM}", "member", "support", gokul, "Support Executive", "SKM041")
    # Contact management
    anand = person("Anand P", f"anand.p@{DOM}", "dept_head", "contacts", coo, "Head of Contact Management", "SKM045")
    person("Swetha L", f"swetha.l@{DOM}", "member", "contacts", anand, "Data Executive", "SKM046")
    # Finance & accounts
    revathi = person("Revathi M", f"revathi.accounts@{DOM}", "dept_head", "accounts", cfo, "Head of Accounts", "SKM020")
    person("Karthikeyan S", f"karthikeyan.s@{DOM}", "senior", "accounts", revathi, "Senior Accountant", "SKM022")
    person("Bala K", f"bala.accounts@{DOM}", "member", "accounts", revathi, "Accounts Executive", "SKM021")
    # Payroll
    saranya = person("Saranya V", f"saranya.payroll@{DOM}", "dept_head", "payroll", cfo, "Payroll Manager", "SKM060")
    person("Mohan R", f"mohan.r@{DOM}", "member", "payroll", saranya, "Payroll Executive", "SKM061")
    # People & HR
    hema = person("Hema N", f"hema.hr@{DOM}", "dept_head", "hr", cwo, "HR Manager", "SKM050")
    ramya = person("Ramya D", f"ramya.d@{DOM}", "member", "hr", hema, "HR Executive", "SKM051")
    person("Priya A", f"priya.a@{DOM}", "assistant", "hr", ramya, "HR Assistant", "SKM052")
    # Legal
    jayanthi = person("Jayanthi N", f"jayanthi.legal@{DOM}", "dept_head", "legal", owner, "Legal Counsel", "SKM070")
    person("Harish B", f"harish.b@{DOM}", "member", "legal", jayanthi, "Legal Associate", "SKM071")
    # Procurement & inventory
    selvam = person("Selvam K", f"selvam.procurement@{DOM}", "dept_head", "procurement", coo, "Head of Procurement", "SKM080")
    person("Naveen G", f"naveen.g@{DOM}", "member", "procurement", selvam, "Stores Executive", "SKM081")
    # IT & admin (the IT head is the system admin)
    vignesh = person("Vignesh A", f"vignesh.it@{DOM}", "admin", "it", coo, "IT & Systems Admin", "SKM090")
    d["it"].head_user_id = vignesh.id
    person("Rahul S", f"rahul.s@{DOM}", "member", "it", vignesh, "IT Support", "SKM091")
    if not settings.TESTING and not DEMO_PASSWORD:
        f = DATA_DIR / "demo-logins.txt"
        lines = ["SK Mini Mart CRM — demo team logins (private: don't share or upload)", "",
                 f"{'Title':<32}{'Name':<16}{'Email':<38}Password"]
        lines += [f"{a:<32}{b:<16}{c:<38}{p}" for a, b, c, p in logins]
        f.write_text("\n".join(lines) + "\n")
        f.chmod(0o600)
        print(f"  Demo team logins ({len(logins)} people) saved in {f}\n")

    def acc(name, industry, city, who):
        a = Account(tenant_id=t.id, name=name, industry=industry, city=city, owner_id=who.id)
        db.add(a); db.flush(); return a

    raman = acc("Raman Textiles", "Textile mill", "Tiruppur", arun)
    annam = acc("Hotel Annam", "Hotel", "Erode", kavin)
    murugan = acc("Sri Murugan Hall", "Wedding hall", "Coimbatore", arun)
    karthik_tr = acc("Karthik Traders", "Wholesale", "Pollachi", kavin)

    people = [
        ("Priya", "Raman", raman, "Purchase head", "priya@ramantex.example", "+919800001121", "Tiruppur", "Textile mill", "en", arun,
         ["asked_price", "bulk_intent", "whatsapp_reply", "long_call", "visited_pricing"], 60000, "Staff grocery kits, 200/month"),
        ("Ramesh", "G", annam, "Owner", "ramesh@hotelannam.example", "+919800002233", "Erode", "Hotel", "en", kavin,
         ["asked_price", "bulk_intent", "email_reply", "long_call"], 80000, "Rice and oil, monthly"),
        ("Karthik", "M", karthik_tr, "Partner", "karthik@karthiktraders.example", "+919800003344", "Pollachi", "Wholesale", "ta", kavin,
         ["asked_price", "whatsapp_reply"], 20000, "Quotation for pulses"),
        ("Meena", "S", None, "Owner", "meena.mess@example.com", "+919800004455", "Coimbatore", "Mess", "ta", kavin,
         ["bulk_intent", "long_call", "whatsapp_reply"], 15000, "Bulk rice + oil"),
        ("Fathima", "R", None, "Owner", "fathima.bakery@example.com", "+919800005566", "Coimbatore", "Bakery", "en", arun,
         ["email_open"], 0, "Flour and sugar"),
        ("Suresh", "Babu", None, "Owner", "suresh.babu@example.com", "+919800006677", "Mettupalayam", "", "en", divya,
         [], 0, ""),
        ("Lakshmi", "N", murugan, "Manager", "lakshmi@murugan.example", "+919800007788", "Coimbatore", "Wedding hall", "ta", arun,
         ["asked_price", "bulk_intent", "email_reply", "long_call", "meeting_booked"], 180000, "Wedding catering supply"),
    ]
    from .services.scoring import score_lead, stage_for
    leads = {}
    for fn, ln, account, title, email, phone, city, btype, lang, who, sig, budget, interest in people:
        c = Contact(tenant_id=t.id, account_id=account.id if account else None, first_name=fn, last_name=ln, title=title,
                    email=email, phone=phone, city=city, business_type=btype, language=lang, owner_id=who.id, source="website",
                    consent_email=True, consent_whatsapp=True, consent_note="Website form, ticked both boxes")
        db.add(c); db.flush()
        lead = Lead(tenant_id=t.id, contact_id=c.id, owner_id=who.id, signals=sig, budget=budget, interest=interest)
        lead.score, lead.score_reasons = score_lead(c, lead, sig)
        lead.stage = stage_for(lead.score, "new")
        db.add(lead); db.flush()
        leads[fn] = (c, lead)

    c, lead = leads["Lakshmi"]
    lead.stage = "opportunity"
    db.add(Opportunity(tenant_id=t.id, lead_id=lead.id, account_id=murugan.id, contact_id=c.id, name="Sri Murugan Hall — wedding catering supply",
                       amount=180000, stage="proposal", probability=50, owner_id=arun.id, close_date=now() + timedelta(days=12)))
    c, lead = leads["Ramesh"]
    db.add(Opportunity(tenant_id=t.id, lead_id=lead.id, account_id=annam.id, contact_id=c.id, name="Hotel Annam — monthly rice and oil",
                       amount=80000, stage="negotiation", probability=70, owner_id=kavin.id, close_date=now() + timedelta(days=5)))
    db.add(Opportunity(tenant_id=t.id, account_id=raman.id, name="Raman Textiles — Diwali gift hampers", amount=95000, stage="won",
                       probability=100, owner_id=arun.id, invoice_status="invoiced", close_date=now() - timedelta(days=20),
                       won_on=now() - timedelta(days=20)))
    # Customer details used by Finance (credit, payment days, GST state)
    annam.customer_type, annam.credit_limit, annam.payment_terms, annam.address = "Hotel", 1200000, 15, "12 Avinashi Road, Peelamedu"
    murugan.customer_type, murugan.credit_limit, murugan.payment_terms = "Caterer", 1500000, 7
    raman.customer_type, raman.credit_limit, raman.payment_terms = "Retail shop", 200000, 30

    c, lead = leads["Priya"]
    from .services.calendar import fmt_ist, next_free_slot
    slot = next_free_slot([], now())
    db.add(Activity(tenant_id=t.id, kind="meeting", subject="SK Mini Mart × Priya Raman — quick call", contact_id=c.id, lead_id=lead.id,
                    due_at=slot, duration_min=30, mode="Google Meet", owner_id=arun.id, by_agent="Meeting agent"))
    from .models import AgentEvent
    history = [
        ("Main agent", "main → lead", "New WhatsApp message", 'From Priya Raman: "Price list anuppunga, 200 kits monthly venum"', "contact", c.id, 300),
        ("Lead agent", "lead → main", "Scored lead", f"Priya Raman: 68 → {lead.score}, stage MQL → SQL. Asked for price; talked about bulk orders.", "lead", lead.id, 299),
        ("Reach-out agent", "reach-out → main", "Replied on WhatsApp", "To Priya Raman: \"We'll send the price list today…\" — waiting for WhatsApp connection", "contact", c.id, 298),
        ("Main agent", "main → meeting", "Lead is sales-ready", "Priya Raman reached the SQL score. Ask Meeting agent to book a call.", "lead", lead.id, 297),
        ("Meeting agent", "meeting → main", "Booked meeting", f"Google Meet with Priya Raman on {fmt_ist(slot)}.", "lead", lead.id, 296),
        ("Voice agent", "voice → main", "Call summary", "Needs 200 kits a month, wants price list, free Thursday.", "lead", lead.id, 360),
    ]
    for agent, hand, action, detail, ttype, tid, mins in history:
        db.add(AgentEvent(tenant_id=t.id, agent=agent, handover=hand, action=action, detail=detail, target_type=ttype, target_id=tid,
                          created_at=now() - timedelta(minutes=mins)))
    db.add(Activity(tenant_id=t.id, kind="call", subject="Call with Priya Raman", contact_id=c.id, lead_id=lead.id, status="done",
                    duration_min=6, owner_id=arun.id, by_agent="Voice agent",
                    body="Customer: Monthly 200 kits venum, delivery Tiruppur factory-ku.\nAgent: Sure, how many items per kit?\n"
                         "Customer: Price list send pannunga, Thursday free-a irukken.\n\n— Summary —\nNeeds 200 kits a month, wants price list, free Thursday."))
    db.add(Message(tenant_id=t.id, channel="whatsapp", direction="in", contact_id=c.id, body="Price list anuppunga, 200 kits monthly venum",
                   status="received", created_at=now() - timedelta(hours=5)))
    db.add(Message(tenant_id=t.id, channel="whatsapp", direction="out", contact_id=c.id, by_agent="Reach-out agent",
                   body="Hi Priya, thanks! We'll send the price list today. If you tell us the quantity you need, we can give you an exact quote.",
                   status="not_connected", created_at=now() - timedelta(hours=5)))
    c, _ = leads["Karthik"]
    db.add(Message(tenant_id=t.id, channel="whatsapp", direction="in", contact_id=c.id, body="பருப்பு ரேட் என்ன? quotation அனுப்புங்க",
                   status="received", created_at=now() - timedelta(hours=2)))

    for name, unit, price in [("Staff grocery kit (standard)", "kit", 1450), ("Ponni rice 25 kg", "bag", 1325), ("Groundnut oil 15 L", "tin", 2650),
                              ("Toor dal 1 kg", "kg", 148), ("Festival gift hamper", "box", 950)]:
        db.add(Product(tenant_id=t.id, name=name, unit=unit, price=price))

    t1 = Template(tenant_id=t.id, name="Welcome (English)", channel="email", subject="Good to meet you, {first_name}",
                  body="Thanks for your interest in {company}. We supply groceries in bulk for offices, hotels and halls across Coimbatore.\n\n"
                       "Reply with what you need and we'll send a price list the same day.")
    t2 = Template(tenant_id=t.id, name="Price list nudge (WhatsApp, Tamil)", channel="whatsapp", language="ta", subject="",
                  body="வணக்கம் {first_name}, {company} விலைப்பட்டியல் வேண்டுமா? அளவு சொன்னால் இன்றே அனுப்புகிறோம்.")
    t3 = Template(tenant_id=t.id, name="Day 5 follow-up", channel="email", subject="Still planning your monthly order, {first_name}?",
                  body="Just checking in. If it helps, we can fix a 15-minute call and work out the right quantities together.")
    db.add_all([t1, t2, t3]); db.flush()
    seg = Segment(tenant_id=t.id, name="Warm leads in Coimbatore", rules={"city": "Coimbatore", "min_score": 20})
    db.add(seg); db.flush()
    db.add(Journey(tenant_id=t.id, name="New lead welcome (3 steps)", segment_id=seg.id, status="draft",
                   steps=[{"day": 0, "channel": "email", "template_id": t1.id}, {"day": 2, "channel": "whatsapp", "template_id": t2.id},
                          {"day": 5, "channel": "email", "template_id": t3.id}]))


def _demo_hr_finance(db, t):
    from .models import Expense, LeaveRequest, SalaryStructure
    pay = {"owner": (80000, 32000, 28000), "cxo": (60000, 24000, 16000), "dept_head": (40000, 16000, 9000), "admin": (36000, 14400, 7000),
           "manager": (28000, 11200, 5800), "senior": (16000, 6400, 2600), "member": (11000, 4400, 1600)}
    for u in db.scalars(select(User).where(User.tenant_id == t.id)):
        b, h, sp = pay.get(u.role, (12000, 4800, 2000))
        db.add(SalaryStructure(tenant_id=t.id, user_id=u.id, basic=b, hra=h, special=sp, esi=True, pf=True,
                               professional_tax=208 if b >= 20000 else 0, monthly_tds=round(b * 0.08) if b >= 40000 else 0))
    kavin = db.scalars(select(User).where(User.email == f"kavin.r@{DOM}")).first()
    sneha = db.scalars(select(User).where(User.email == f"sneha.j@{DOM}")).first()
    arun = db.scalars(select(User).where(User.email == f"hema.hr@{DOM}")).first()  # People & HR decides leave
    start = now() + timedelta(days=3)
    db.add(LeaveRequest(tenant_id=t.id, user_id=kavin.id, kind="Casual leave", start_date=start.replace(hour=0, minute=0, second=0, microsecond=0),
                        end_date=start.replace(hour=0, minute=0, second=0, microsecond=0), days=1, reason="Family function in Erode",
                        approver_id=arun.id))
    past = (now() - timedelta(days=20)).replace(hour=0, minute=0, second=0, microsecond=0)
    db.add(LeaveRequest(tenant_id=t.id, user_id=sneha.id, kind="Sick leave", start_date=past, end_date=past + timedelta(days=1), days=2,
                        reason="Fever", status="approved", approver_id=arun.id, decided_by=arun.id))
    for days_ago, cat, vendor, desc, amt, rate in [(4, "Rent", "Ambigai Properties", "Godown rent", 25000, 18),
                                                   (9, "Transport & fuel", "Kovai Logistics", "Deliveries to Tiruppur", 6400, 5),
                                                   (12, "Software", "Hostinger", "VPS hosting", 1999, 18)]:
        db.add(Expense(tenant_id=t.id, spent_on=now() - timedelta(days=days_ago), category=cat, vendor=vendor, description=desc,
                       amount=amt, gst_rate=rate, gst_amount=round(amt * rate / 100, 2)))


def _demo_departments(db, t):
    """Profiles, stock levels, contracts and a couple of helpdesk requests so every department has something to show."""
    from .agents import helpdesk_agent, stock_agent
    from .models import Contract, EmployeeProfile, Product, Ticket, TicketMessage
    from .services import vault
    for i, u in enumerate(db.scalars(select(User).where(User.tenant_id == t.id))):
        db.add(EmployeeProfile(tenant_id=t.id, user_id=u.id, address="Coimbatore, Tamil Nadu", bank_name="Demo Bank",
                               bank_ifsc="DEMO0001234", bank_account_enc=vault.seal(f"50100{100000 + i * 7919:08d}"),
                               pan_enc=vault.seal(f"ABCDE{1000 + i}F"), uan=f"10{i:010d}"))
    stock = {"Staff grocery kit (standard)": (900, 60, 40, 220), "Ponni rice 25 kg": (1150, 140, 60, 200),
             "Groundnut oil 15 L": (2300, 12, 20, 45), "Toor dal 1 kg": (120, 90, 150, 400), "Festival gift hamper": (700, 35, 10, 30)}
    for p in db.scalars(select(Product).where(Product.tenant_id == t.id)):
        if p.name in stock:
            p.cost, p.stock, p.reorder_level, p.monthly_need = stock[p.name]
    db.flush()
    stock_agent.check(db, t.id)
    legal = db.scalars(select(User).where(User.email == f"jayanthi.legal@{DOM}")).first()
    for title, party, kind, value, start, days, status in [
            ("Annual supply agreement", "Raman Textiles", "Customer", 1200000, -335, 30, "signed"),
            ("Godown lease", "Ambigai Properties", "Lease", 300000, -120, 245, "signed"),
            ("Rice supply contract", "Kaveri Rice Mills", "Vendor", 650000, 0, 365, "review"),
            ("Mutual NDA", "Kovai Logistics", "NDA", 0, 0, 730, "draft")]:
        db.add(Contract(tenant_id=t.id, title=title, party=party, kind=kind, value=value, start_date=now() + timedelta(days=start),
                        end_date=now() + timedelta(days=days), status=status, owner_id=legal.id if legal else None))
    for email, subject, body in [(f"kavin.r@{DOM}", "November salary looks less than expected",
                                  "My November salary seems about ₹1,500 less. Can you check the deductions?"),
                                 (f"sneha.j@{DOM}", "Laptop very slow, can't open the CRM quickly",
                                  "My laptop takes 5 minutes to start. Please check.")]:
        who = db.scalars(select(User).where(User.email == email)).first()
        tk = Ticket(tenant_id=t.id, subject=subject, category="Other", raised_by=who.id)
        db.add(tk)
        db.flush()
        db.add(TicketMessage(tenant_id=t.id, ticket_id=tk.id, author_id=who.id, body=body))
        helpdesk_agent.route(db, tk, body)


def _demo_history(db, t):
    """Six months of invoices and bills so the CEO overview has real-looking revenue, costs and profit."""
    import random
    from .models import Account, Expense, Invoice, Payment, SalaryStructure
    from .services.calendar import IST
    from .services.payroll import financial_year, invoice_totals
    rnd = random.Random(42)
    salaries = sum(x.basic + x.hra + x.special for x in db.scalars(select(SalaryStructure).where(SalaryStructure.tenant_id == t.id)))
    customers = list(db.scalars(select(Account).where(Account.tenant_id == t.id)))
    items = [("Ponni rice 25 kg", 1450), ("Toor dal 1 kg", 162), ("Groundnut oil 15 L", 2650), ("Sugar 50 kg", 2150),
             ("Tea powder 1 kg", 420), ("Wheat flour 10 kg", 465)]
    margins = [0.06, 0.08, 0.05, 0.10, 0.12]
    today = now() + IST
    seq: dict[str, int] = {}
    for back in range(5, -1, -1):
        y, m = today.year, today.month - back
        while m <= 0:
            y, m = y - 1, m + 12
        first = today.replace(year=y, month=m, day=1, hour=10, minute=0, second=0, microsecond=0) - IST
        fixed = 25000 + 6400 + 4200 + 1999
        target = (salaries * 1.13 + fixed) / (1 - 0.62 - margins[5 - back]) if back else 0
        if back:
            for cat, vendor, desc, amt, rate in [("Salaries & PF", "Staff", "Monthly salaries with employer PF/ESI", round(salaries * 1.13) if back != 2 else 0, 0),
                                                 ("Stock purchases", "Kovai Wholesale Traders", "Rice, dal, oil and sugar", round(target * 0.62), 5),
                                                 ("Rent", "Ambigai Properties", "Godown rent", 25000, 18),
                                                 ("Electricity", "TANGEDCO", "Godown power", 4200, 0),
                                                 ("Transport & fuel", "Kovai Logistics", "Deliveries", 6400, 5)]:
                if not amt:
                    continue
                db.add(Expense(tenant_id=t.id, spent_on=first + timedelta(days=rnd.randint(2, 25)), category=cat, vendor=vendor,
                               description=desc, amount=amt, gst_rate=rate, gst_amount=round(amt * rate / 100, 2)))
        n_inv = 6 if back else 3
        share = (target / n_inv) if back else 0
        for i in range(n_inv):
            issued = first + timedelta(days=min(3 + i * 4 + rnd.randint(0, 2), max(1, today.day - 1) if not back else 27))
            want = share * rnd.uniform(0.8, 1.2) if back else rnd.uniform(60000, 140000)
            name, rate = items[i % len(items)]
            qty = max(1, round(want / rate))
            tot = invoice_totals([{"desc": name, "qty": qty, "rate": rate, "gst": 5}], True)
            fy = financial_year(issued + IST)
            seq[fy] = seq.get(fy, 0) + 1
            status = "paid" if back >= 2 or (back == 1 and i < 4) else "issued"
            acc = customers[(i + back) % len(customers)] if customers else None
            inv = Invoice(tenant_id=t.id, number=f"SMM/{fy}/{seq[fy]:04d}", customer_name=acc.name if acc else "Walk-in wholesale",
                           account_id=acc.id if acc else None, customer_gstin=acc.gst_number if acc else "",
                           items=[{"desc": name, "qty": qty, "rate": rate, "gst": 5, "amount": tot["taxable"], "tax": tot["cgst"] + tot["sgst"]}],
                           taxable=tot["taxable"], cgst=tot["cgst"], sgst=tot["sgst"], igst=0, total=tot["total"], status=status,
                           issued_on=issued, due_on=issued + timedelta(days=15))
            db.add(inv)
            db.flush()
            paid = tot["total"] if status == "paid" else (round(tot["total"] * 0.4, 2) if back == 1 and i == 4 else 0)
            if paid:
                inv.amount_paid = paid
                db.add(Payment(tenant_id=t.id, invoice_id=inv.id, amount=paid, mode=["UPI", "NEFT/RTGS", "Cheque"][i % 3],
                               reference=f"DEMO{inv.id:06d}", received_on=issued + timedelta(days=rnd.randint(5, 14))))


def _demo_sales_extras(db, t):
    """Quotes, this month's targets and one deal won this month, so Sales, Finance and the CEO see them working."""
    from .models import Account, Opportunity, Product, Quote, SalesTarget
    from .services.calendar import IST
    from .services.payroll import invoice_totals
    users = {u.email.split("@")[0]: u for u in db.scalars(select(User).where(User.tenant_id == t.id))}
    month = (now() + IST).strftime("%Y-%m")
    head = users.get("sakthivel.sales")
    for key, amt in (("arun.k", 250000), ("sneha.j", 150000), ("kavin.r", 120000), ("priyanka.m", 100000)):
        if key in users:
            db.add(SalesTarget(tenant_id=t.id, user_id=users[key].id, month=month, amount=amt, set_by=head.id if head else None))
    annam = db.scalars(select(Account).where(Account.tenant_id == t.id, Account.name.like("Hotel Annam%"))).first()
    murugan = db.scalars(select(Account).where(Account.tenant_id == t.id, Account.name.like("Sri Murugan%"))).first()
    if annam and "kavin.r" in users:
        db.add(Opportunity(tenant_id=t.id, account_id=annam.id, name="Hotel Annam — December rice order", amount=72000, stage="won", probability=100,
                           owner_id=users["kavin.r"].id, won_on=now() - timedelta(days=3), close_date=now() - timedelta(days=3)))
    prods = {p.name: p for p in db.scalars(select(Product).where(Product.tenant_id == t.id))}
    n = 0
    for acc, status, lines in ((annam, "accepted", [("Ponni rice 25 kg", 40), ("Groundnut oil 15 L", 8)]),
                               (murugan, "sent", [("Ponni rice 25 kg", 60), ("Toor dal 1 kg", 150), ("Groundnut oil 15 L", 20)])):
        if not acc:
            continue
        items = [{"desc": f"{prods[nm].name} ({prods[nm].unit})", "qty": q, "rate": prods[nm].price, "gst": 5, "product_id": prods[nm].id}
                 for nm, q in lines if nm in prods]
        if not items:
            continue
        opp = db.scalars(select(Opportunity).where(Opportunity.account_id == acc.id, Opportunity.stage.notin_(["won", "lost"]))).first()
        n += 1
        from .services.payroll import financial_year
        db.add(Quote(tenant_id=t.id, number=f"Q/{financial_year(now() + IST)}/{n:04d}",
                     opportunity_id=opp.id if opp else None, account_id=acc.id, customer_name=acc.name, items=items, status=status,
                     valid_until=now() + timedelta(days=12), owner_id=opp.owner_id if opp else None, note="Free delivery within Coimbatore",
                     **invoice_totals(items, True)))


def _demo_erp(db, t):
    """Suppliers, holidays, a notice, assets, tasks and a claim, so each team sees its new pages working."""
    from .models import Announcement, Asset, Attendance, ExpenseClaim, Holiday, Supplier, Task
    from .services.calendar import IST
    users = {u.email.split("@")[0]: u for u in db.scalars(select(User).where(User.tenant_id == t.id))}
    for name, who, supplies, city, email, rating in (
            ("Kovai Wholesale Traders", "Ganesan", "Rice, sugar, wheat flour", "Coimbatore", "orders@kovaiwholesale.example", 4),
            ("Palani Oil Mills", "Murali", "Groundnut and gingelly oil", "Palani", "sales@palanioil.example", 5),
            ("Erode Pulses Co.", "Sundar", "Toor dal, urad dal, chana", "Erode", "", 3)):
        db.add(Supplier(tenant_id=t.id, name=name, contact_person=who, supplies=supplies, city=city, email=email, rating=rating, phone="98765 4" + str(rating) * 4))
    y = (now() + IST).year + 1
    for day, name in ((f"{y}-01-14", "Pongal"), (f"{y}-01-15", "Thiruvalluvar Day"), (f"{y}-01-26", "Republic Day"),
                      (f"{y}-04-14", "Tamil New Year"), (f"{y}-05-01", "May Day"), (f"{y}-08-15", "Independence Day")):
        db.add(Holiday(tenant_id=t.id, day=day, name=name))
    hema = users.get("hema.hr")
    db.add(Announcement(tenant_id=t.id, title="Pongal holidays: 14 and 15 January",
                        body="The office and godown are closed on 14 and 15 January. Please plan deliveries before the 13th. Happy Pongal!",
                        posted_by=hema.id if hema else None, show_until=now() + timedelta(days=30)))
    for i, (name, kind, cost, who) in enumerate((("Dell Latitude 3440", "Laptop", 52000, "sakthivel.sales"), ("Lenovo ThinkPad E14", "Laptop", 61000, "revathi.accounts"),
                                                  ("Samsung Galaxy A35", "Phone", 24000, "kavin.r"), ("TVS XL100 (TN 37 AB 1234)", "Two-wheeler", 48000, "naveen.g"),
                                                  ("Essae weighing scale 100 kg", "Weighing scale", 9500, None)), start=1):
        u = users.get(who) if who else None
        db.add(Asset(tenant_id=t.id, tag=f"AST-{i:04d}", name=name, kind=kind, cost=cost, assigned_to=u.id if u else None,
                     status="in_use" if u else "in_store", bought_on=now() - timedelta(days=120 * i)))
    kavin, arun = users.get("kavin.r"), users.get("arun.k")
    if kavin and arun:
        db.add(Task(tenant_id=t.id, title="Call Sri Murugan Caterers about the quote", owner_id=kavin.id, created_by=arun.id,
                    due_on=now() + timedelta(days=1), priority="high"))
        db.add(Task(tenant_id=t.id, title="Visit Hotel Annam with December price list", owner_id=kavin.id, created_by=kavin.id, due_on=now() - timedelta(days=1)))
        db.add(ExpenseClaim(tenant_id=t.id, user_id=kavin.id, category="Travel & fuel", amount=640, description="Petrol for Erode customer visits",
                            bill_ref="HP-88231", approver_id=arun.id, spent_on=now() - timedelta(days=2)))
        db.add(Attendance(tenant_id=t.id, user_id=arun.id, day=(now() + IST).strftime("%Y-%m-%d"), check_in=now() - timedelta(hours=2), mode="Office"))


def _demo_more(db, t):
    """More sample records so every menu has something real-looking: leads across the funnel, customer cases, a joining
    request, a bank change, a finished payroll, stock movements, a week of attendance, leave, claims and a purchase order."""
    import random
    from .models import (AccessRequest, Activity, Attendance, Case, ChangeRequest, Department, ExpenseClaim, Journey, JourneyEnrollment,
                         LeaveRequest, PayrollRun, Payslip, Product, PurchaseRequest, SalaryStructure, StockMove, Supplier, Task)
    from .services import payroll as pay
    from .services import vault
    from .services.calendar import IST
    from .services.scoring import score_lead, stage_for
    rnd = random.Random(7)
    users = {u.email.split("@")[0]: u for u in db.scalars(select(User).where(User.tenant_id == t.id))}
    U = lambda k: users.get(k)  # noqa: E731
    sales = [U(k) for k in ("kavin.r", "priyanka.m", "sneha.j", "arun.k") if U(k)]
    # ---- leads across the whole funnel
    more = [("Arul", "P", "Tiruppur", "Hostel / mess", ["asked_price", "bulk_intent", "long_call", "email_reply"], 60000, "Monthly rice for 120 boys"),
            ("Bhuvana", "S", "Coimbatore", "Restaurant", ["asked_price", "whatsapp_reply", "bulk_intent"], 40000, "Oil and dal every week"),
            ("Chandru", "K", "Salem", "Supermarket", ["email_open", "asked_price"], 25000, "Festival combo packs"),
            ("Devi", "M", "Erode", "Caterer", ["bulk_intent", "long_call"], 90000, "Wedding season supply"),
            ("Elango", "R", "Karur", "Retail shop", ["email_open"], 0, "Price list"),
            ("Gayathri", "V", "Coimbatore", "School / college", ["asked_price", "email_reply", "meeting_booked", "bulk_intent"], 150000, "Canteen supply for 900 students"),
            ("Harini", "T", "Pollachi", "Bakery", [], 0, ""),
            ("Imran", "A", "Coimbatore", "Hotel", ["whatsapp_reply"], 0, "Sugar and flour"),
            ("Jeeva", "N", "Udumalpet", "Retail shop", ["email_open", "whatsapp_reply"], 8000, "Small monthly order"),
            ("Kalaivani", "S", "Tiruppur", "Office canteen", ["asked_price", "bulk_intent", "email_reply", "long_call", "meeting_booked"], 120000, "Factory canteen, 400 staff")]
    for i, (fn, ln, city, btype, sig, budget, interest) in enumerate(more):
        who = sales[i % len(sales)]
        c = Contact(tenant_id=t.id, first_name=fn, last_name=ln, email=f"{fn.lower()}.{ln.lower()}@example.in", phone=f"+9198{rnd.randint(10000000, 99999999)}",
                    city=city, business_type=btype, language="ta" if i % 3 == 0 else "en", owner_id=who.id, source=["website", "whatsapp", "referral", "walk-in"][i % 4],
                    consent_email=i % 4 != 3, consent_whatsapp=i % 5 != 4, consent_note="Asked on the phone and noted by the salesperson",
                    created_at=now() - timedelta(days=rnd.randint(1, 50)))
        db.add(c)
        db.flush()
        lead = Lead(tenant_id=t.id, contact_id=c.id, owner_id=who.id, signals=sig, budget=budget, interest=interest)
        lead.score, lead.score_reasons = score_lead(c, lead, sig)
        lead.stage = stage_for(lead.score, "new") if i != 4 else "nurturing"
        db.add(lead)
        db.flush()
        if lead.stage == "sql":
            db.add(Activity(tenant_id=t.id, kind="call", subject=f"Call {fn} about {interest.lower() or 'their needs'}", contact_id=c.id, lead_id=lead.id,
                            due_at=now() + timedelta(days=rnd.randint(1, 4), hours=rnd.randint(1, 6)), duration_min=15, owner_id=who.id, by_agent="Meeting agent"))
    # ---- marketing journey enrolments
    j = db.scalars(select(Journey).where(Journey.tenant_id == t.id)).first()
    if j:
        for c in db.scalars(select(Contact).where(Contact.tenant_id == t.id, Contact.consent_email.is_(True)).limit(4)):
            db.add(JourneyEnrollment(tenant_id=t.id, journey_id=j.id, contact_id=c.id, step_index=1, next_at=now() + timedelta(days=2)))
    # ---- customer service cases
    support = db.scalars(select(Department).where(Department.tenant_id == t.id, Department.kind == "support")).first()
    for subj, body, frm, status in (("Rice bags delivered 2 short", "We ordered 40 bags, got 38. Please send the rest or adjust the bill.", "ramesh@hotelannam.example", "open"),
                                    ("Need GST invoice copy", "Please email the GST invoice for last month's order for our auditor.", "lakshmi@murugan.example", "answered"),
                                    ("Oil tin leaking", "One groundnut oil tin was leaking on arrival. Photo attached in WhatsApp.", "arul.p@example.in", "open")):
        db.add(Case(tenant_id=t.id, subject=subj, body=body, source="email", from_email=frm, department_id=support.id if support else None,
                    assigned_to=U("deepa.k").id if U("deepa.k") else None, status=status,
                    answer="Sent the invoice copy by email." if status == "answered" else "", created_at=now() - timedelta(days=rnd.randint(0, 6))))
    # ---- someone asking to join, and a bank change waiting for Payroll
    db.add(AccessRequest(tenant_id=t.id, company_code=t.slug, name="Vasanth R", email=f"vasanth.r@{DOM}", phone="+919812345670",
                         role_wanted="member", department_wanted="Sales", note="Joined on Monday as Sales Executive, Erode route"))
    if U("priyanka.m"):
        db.add(ChangeRequest(tenant_id=t.id, user_id=U("priyanka.m").id, kind="bank",
                             payload_enc=vault.seal({"bank_name": "Indian Bank", "bank_ifsc": "IDIB000C032", "account": "6091234567"}),
                             summary="New bank: Indian Bank ••••4567 (IDIB000C032)"))
    # ---- a finished payroll two months back (its salaries count as that month's cost)
    d = (now() + IST).replace(day=1)
    for _ in range(2):
        d = (d - timedelta(days=1)).replace(day=1)
    month = d.strftime("%Y-%m")
    _, _, days = pay.month_bounds(month)
    run = PayrollRun(tenant_id=t.id, month=month, status="final", created_by=U("saranya.payroll").id if U("saranya.payroll") else None)
    db.add(run)
    db.flush()
    totals = {"gross": 0, "deductions": 0, "net": 0, "people": 0, "pf": 0, "esi": 0, "tds": 0, "pt": 0, "employer": 0}
    for s in db.scalars(select(SalaryStructure).where(SalaryStructure.tenant_id == t.id)):
        r = pay.payslip(s, days, 0)
        db.add(Payslip(tenant_id=t.id, run_id=run.id, user_id=s.user_id, month=month, days_in_month=days, lop_days=0, earnings=r["earnings"],
                       deductions=r["deductions"], employer=r["employer"], gross=r["gross"], total_deductions=r["total_deductions"], net=r["net"]))
        totals["people"] += 1
        totals["gross"] += r["gross"]; totals["deductions"] += r["total_deductions"]; totals["net"] += r["net"]  # noqa: E702
        dd = r["deductions"]
        totals["pf"] += dd.get("PF (employee 12%)", 0); totals["esi"] += dd.get("ESI (0.75%)", 0)  # noqa: E702
        totals["tds"] += dd.get("Income tax (TDS)", 0); totals["pt"] += dd.get("Professional tax", 0)  # noqa: E702
        totals["employer"] += sum(r["employer"].values())
    run.totals = {k: round(v, 2) for k, v in totals.items()}
    # ---- stock in and out
    for p in db.scalars(select(Product).where(Product.tenant_id == t.id)):
        db.add(StockMove(tenant_id=t.id, product_id=p.id, qty=round(p.monthly_need or 50), reason="Opening stock for the month",
                         by_user=U("naveen.g").id if U("naveen.g") else None, created_at=now() - timedelta(days=12)))
        db.add(StockMove(tenant_id=t.id, product_id=p.id, qty=-round((p.monthly_need or 50) * 0.4), reason="Dispatched to customers",
                         by_user=U("naveen.g").id if U("naveen.g") else None, created_at=now() - timedelta(days=4)))
    # ---- a purchase order already sent to a supplier
    sup = db.scalars(select(Supplier).where(Supplier.tenant_id == t.id, Supplier.name == "Palani Oil Mills")).first()
    oil = db.scalars(select(Product).where(Product.tenant_id == t.id, Product.name.like("Groundnut oil%"))).first()
    if sup and oil:
        from .services.payroll import financial_year
        db.add(PurchaseRequest(tenant_id=t.id, product_id=oil.id, qty=60, vendor=sup.name, supplier_id=sup.id, rate=2180, est_cost=130800,
                               reason="Pongal season stock", status="ordered", raised_by=U("naveen.g").id if U("naveen.g") else None,
                               decided_by=U("meenakshi.cfo").id if U("meenakshi.cfo") else None, po_number=f"PO/{financial_year(now() + IST)}/0001",
                               ordered_at=now() - timedelta(days=1), expected_on=now() + timedelta(days=4)))
    # ---- a week of attendance for everyone (a few late, one day off)
    staff = [u for u in users.values() if u.role != "owner" and u.active]
    day = (now() + IST).date()
    count = 0
    while count < 6:
        day -= timedelta(days=1)
        if day.weekday() == 6:
            continue
        count += 1
        for u in staff:
            if rnd.random() < 0.06:
                continue  # absent
            start = datetime(day.year, day.month, day.day, 9, rnd.choice([5, 15, 25, 30, 35, 40, 50, 58])) - IST
            db.add(Attendance(tenant_id=t.id, user_id=u.id, day=day.isoformat(), check_in=start, check_out=start + timedelta(hours=8, minutes=rnd.randint(30, 90)),
                              mode="Field visit" if u.department and u.department.kind == "sales" and rnd.random() < 0.5 else "Office"))
    # ---- leave, claims and tasks for more people
    for who, kind, start_in, days_, status in (("deepa.k", "Sick leave", -3, 1, "approved"), ("mohan.r", "Casual leave", 6, 2, "pending"),
                                               ("keerthana.s", "Earned leave", 20, 3, "pending")):
        u = U(who)
        if u:
            st = now() + timedelta(days=start_in)
            db.add(LeaveRequest(tenant_id=t.id, user_id=u.id, kind=kind, start_date=st, end_date=st + timedelta(days=days_ - 1), days=days_,
                                reason={"Sick leave": "Fever", "Casual leave": "Family function in Madurai", "Earned leave": "Trip home for Pongal"}[kind],
                                status=status, approver_id=U("hema.hr").id if U("hema.hr") else None))
    for who, cat, amt, desc, status in (("sneha.j", "Customer visit", 1250, "Lunch with Gayathri (college canteen)", "approved"),
                                        ("priyanka.m", "Phone & internet", 499, "Monthly data pack for field work", "paid"),
                                        ("naveen.g", "Travel & fuel", 860, "Diesel for supplier visit to Palani", "pending")):
        u = U(who)
        if u:
            mgr = db.get(User, u.manager_id) if u.manager_id else None
            db.add(ExpenseClaim(tenant_id=t.id, user_id=u.id, category=cat, amount=amt, description=desc, status=status, approver_id=mgr.id if mgr else None,
                                decided_by=mgr.id if mgr and status != "pending" else None, paid_ref="UTR5531209" if status == "paid" else "",
                                spent_on=now() - timedelta(days=rnd.randint(2, 9))))
    for who, by, title, due in (("revathi.accounts", "meenakshi.cfo", "Send GST return figures to the CA", 2), ("hema.hr", "hema.hr", "Plan Pongal gift kits for staff", 5),
                                ("selvam.procurement", "prakash.coo", "Get two quotes for new weighing scales", 3), ("vignesh.it", "vignesh.it", "Renew the domain and SSL", 9)):
        if U(who) and U(by):
            db.add(Task(tenant_id=t.id, title=title, owner_id=U(who).id, created_by=U(by).id, due_on=now() + timedelta(days=due)))


def _second_company(db):
    t, d = make_company(db, "Kovai Distributors (demo)", "kovai-distributors", 5, "Coimbatore", domain="kovaidist.example")
    add_user(db, t, "Senthil V", "senthil@kovaidist.example", "owner", title="Managing Director")
    boss = add_user(db, t, "Ganesh P", "ganesh.sales@kovaidist.example", "dept_head", d["sales"], title="Sales Head")
    c = Contact(tenant_id=t.id, first_name="Anitha", last_name="K", email="anitha@example.org", phone="+919811112222",
                city="Salem", business_type="Pharmacy", owner_id=boss.id, consent_email=True)
    db.add(c); db.flush()
    db.add(Lead(tenant_id=t.id, contact_id=c.id, owner_id=boss.id, stage="mql", score=55, score_reasons=["+20 Asked for price"]))
