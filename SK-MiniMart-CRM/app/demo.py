"""The demo company that friends and testers sign in to.

It is a separate company ("SK Mini Mart — Demo") with the same people and sample data as the sample company, but:
- every showcase login uses one shared password (shown on /demo) and can be opened with one click;
- passwords, sign-in settings and the showcase logins themselves can't be changed or switched off, so one tester can't lock out the next;
- mail goes to the outbox only (addresses end in .example);
- the platform owner can reset it to fresh sample data at any time.
Your real company and your own CEO login are never reachable from it.
"""
from __future__ import annotations

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from . import seed as S
from .config import settings
from .db import Base, session_scope
from .models import Tenant, User

# Who testers can sign in as, grouped like a real company. key → (email local part, label, one line on what they do, one thing to try)
# Leaders see dashboards only; heads, team leads, seniors and associates do the work of their department.
# In hierarchy order: leadership first, then the workforce (HR, Payroll), money (Accounts), operations, Legal and IT.
GROUPS = [
    ("Leadership", "Dashboards only — the company overview and department dashboards. Approvals for CXOs.", [
        ("ceo", "ceo", "CEO / Owner", "Revenue, costs, profit, money to collect, leads and every department at a glance.", "Departments › open any dashboard"),
        ("cfo", "meenakshi.cfo", "CFO", "Money dashboards for Accounts, Payroll and Procurement. Approves purchases above ₹50,000.", "Approvals › decide a big purchase"),
        ("coo", "prakash.coo", "COO", "Operations dashboards: Sales, Marketing, Support, Contacts, Procurement and IT.", "Departments › Sales dashboard"),
        ("cwo", "lavanya.cwo", "CWO (Chief Workforce Officer)", "Workforce dashboards: People & HR, Payroll and Legal.", "Departments › People & HR dashboard"),
    ]),
    ("People & HR", "Logins, roles, leave, attendance and holidays.", [
        ("hr", "hema.hr", "HR Manager", "Creates logins, sets levels, approves everyone's leave.", "People › Logins & roles"),
        ("hr_exec", "ramya.d", "HR Executive", "Employee records and the attendance register.", "People › Attendance register"),
        ("assistant", "priya.a", "HR Assistant", "Day-to-day HR work; can't create heads or CXOs.", "Try to make someone a head — it is refused"),
    ]),
    ("Payroll", "Monthly salaries, payslips and PF / ESI.", [
        ("payroll", "saranya.payroll", "Payroll Manager", "Runs and finalises the monthly payroll.", "Payroll › Payroll runs"),
        ("payroll_exec", "mohan.r", "Payroll Executive", "Prepares payroll and employee pay records.", "Payroll › Employee records"),
    ]),
    ("Finance & accounts", "Books, payroll and stock value all sit under Accounts.", [
        ("accounts", "revathi.accounts", "Head of Accounts", "Invoices, collections, expenses, GST, Tally export, payroll and inventory.", "Finance › Collections"),
        ("acc_senior", "karthikeyan.s", "Senior Accountant", "Invoices, payments and GST returns.", "Finance › GST & tax"),
        ("acc_exec", "bala.accounts", "Accounts Executive", "Records payments and pays staff claims.", "Finance › Staff claims to pay"),
    ]),
    ("Sales", "Leads, deals, quotations, targets, calls and the voice desk.", [
        ("saleshead", "sakthivel.sales", "Head of Sales", "The whole department's customers and deals, targets and big-discount approvals.", "Sales › Targets"),
        ("lead", "arun.k", "Sales Team Lead", "Their team's customers and deals; gives tasks to the team by voice.", "Tap Speak: “Kavin deliver rice to Anand Stores tomorrow”"),
        ("senior", "sneha.j", "Senior Sales Executive", "Own and junior colleagues' leads and quotations.", "Sales › Quotations: make a quote"),
        ("exec", "kavin.r", "Sales Executive", "Own leads and customers; others' phone numbers are partly hidden.", "Tap Speak: “நாளைக்கு ரமேஷுக்கு கால் பண்ணணும்”"),
    ]),
    ("Marketing", "Segments, templates, journeys and contact imports.", [
        ("marketing", "krishnaveni.marketing", "Head of Marketing", "Every campaign, journey and segment in Marketing.", "Marketing › Journeys"),
        ("mkt_senior", "vimal.r", "Senior Marketing Executive", "Builds segments and message templates.", "Marketing › Segments"),
        ("mkt_exec", "keerthana.s", "Marketing Executive", "Runs journeys and follows up new contacts.", "Marketing › Templates"),
    ]),
    ("Customer support", "Cases and customer messages.", [
        ("support", "gokul.support", "Head of Customer Support", "All open cases and who is handling them.", "Service › Cases"),
        ("support_exec", "deepa.k", "Support Executive", "Their own cases and replies.", "Service › Cases: close one"),
    ]),
    ("Contact management", "Clean customer data: duplicates, gaps, consent and privacy requests.", [
        ("contacts", "anand.p", "Head of Contact Management", "Data quality and privacy requests for the company.", "Customers › Data quality"),
        ("contacts_exec", "swetha.l", "Data Executive", "Imports and fixes contact details.", "Customers › Import contacts"),
    ]),
    ("Procurement & inventory", "Stock, purchase requests and suppliers.", [
        ("procurement", "selvam.procurement", "Head of Procurement", "Stock levels, suppliers and purchase approvals.", "Inventory › Purchase requests"),
        ("stores", "naveen.g", "Stores Executive", "Updates stock and raises purchase requests.", "Inventory › Stock"),
    ]),
    ("Legal", "Contracts and renewals.", [
        ("legal", "jayanthi.legal", "Legal Counsel", "Every contract and what is due for renewal.", "Legal › Contracts"),
        ("legal_assoc", "harish.b", "Legal Associate", "Drafts and files contracts.", "Legal › add a contract"),
    ]),
    ("IT & admin", "Runs the system — no customer, salary or money data.", [
        ("it", "vignesh.it", "IT System Admin", "Company rules, mail & WhatsApp, agents control room, audit log.", "System › Audit log"),
        ("it_support", "rahul.s", "IT Support", "Company assets and helpdesk tickets.", "IT › Company assets"),
    ]),
]
REPORTS_TO = {'Leadership': 'CEO and C-level', 'People & HR': 'Reports to the CWO', 'Payroll': 'Reports to the CFO', 'Finance & accounts': 'Reports to the CFO', 'Sales': 'Reports to the COO', 'Marketing': 'Reports to the COO', 'Customer support': 'Reports to the COO', 'Contact management': 'Reports to the COO', 'Procurement & inventory': 'Reports to the COO', 'Legal': 'Reports to the CEO', 'IT & admin': 'Reports to the COO'}
TOUR = [(k, local, label, what, [tip]) for _, _, people in GROUPS for k, local, label, what, tip in people]
TOUR_KEYS = {k for k, *_ in TOUR}


def demo_email(local: str) -> str:
    return f"{local}@{S.DEMO_DOMAIN}"


def is_demo_tenant(tenant: Tenant | None) -> bool:
    return bool(tenant and (tenant.settings or {}).get("demo"))


def locked_ids(tenant: Tenant | None) -> set[int]:
    return set((tenant.settings or {}).get("demo_locked", [])) if is_demo_tenant(tenant) else set()


def get_demo_tenant(db: Session) -> Tenant | None:
    return db.scalars(select(Tenant).where(Tenant.slug == S.DEMO_SLUG)).first()


def _build(db: Session) -> Tenant:
    t, d = S.make_company(db, "SK Mini Mart — Demo", S.DEMO_SLUG, 80, "Coimbatore", domain=S.DEMO_DOMAIN)
    S.DOM, S.DEMO_PASSWORD = S.DEMO_DOMAIN, S.DEMO_SHARED_PASSWORD
    try:
        owner = S.add_user(db, t, "Karthik S", demo_email("ceo"), "owner", password=S.DEMO_SHARED_PASSWORD,
                           title="CEO & Founder (demo)", code="SKM001")
        S._demo_people_and_data(db, t, d, owner)
        S._demo_hr_finance(db, t)
        S._demo_departments(db, t)
        S._demo_history(db, t)
        S._demo_sales_extras(db, t)
        S._demo_erp(db, t)
        S._demo_more(db, t)
    finally:
        S.DOM, S.DEMO_PASSWORD = "skminimart.com", None
    db.flush()
    ids = list(db.scalars(select(User.id).where(User.tenant_id == t.id)))
    t.settings = dict(t.settings, demo=True, demo_locked=ids)
    return t


def ensure_demo_company() -> None:
    """Create the demo company once (on start-up), unless turned off with DEMO_COMPANY=false."""
    if not settings.DEMO_COMPANY:
        return
    with session_scope() as db:
        if not get_demo_tenant(db):
            _build(db)


def _wipe(db: Session, tenant_id: int) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        if table.name != "tenants" and "tenant_id" in table.c:
            db.execute(delete(table).where(table.c.tenant_id == tenant_id))
    db.execute(delete(Tenant.__table__).where(Tenant.__table__.c.id == tenant_id))


def reset_demo_company() -> None:
    """Throw away everything testers changed and rebuild fresh sample data (platform owner only)."""
    with session_scope() as db:
        if db.bind.dialect.name == "sqlite":
            db.execute(text("PRAGMA foreign_keys=OFF"))
        old = get_demo_tenant(db)
        if old:
            _wipe(db, old.id)
            db.flush()
            db.expunge_all()
        _build(db)


def is_shared_login(db: Session, user: User | None) -> bool:
    """A showcase login of the demo company (password, sign-in settings and status are locked)."""
    if not user:
        return False
    return user.id in locked_ids(db.get(Tenant, user.tenant_id))


LOCKED_MSG = "This is a shared demo login, so its password and sign-in settings can't be changed. Add a new person to try this."
