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

# Who testers can sign in as. key → (email local part, label, what it is for, things to try)
TOUR = [
    ("ceo", "ceo", "CEO / Owner",
     "Sees the whole company: the business overview plus every department's pages — customers, sales, marketing, finance, payroll, inventory, people, legal and IT assets. Logins and system settings stay with HR and IT.",
     ["Open Home and read the business overview", "Open Finance › Collections, then Sales › Leads", "Departments › Department dashboards"]),
    ("cfo", "meenakshi.cfo", "CFO",
     "All money in the company: invoices, collections, expenses, GST, Tally export, payroll runs, and stock and purchases. Approves purchases above ₹50,000.",
     ["Finance › Collections: see who owes money", "Payroll › Payroll runs", "Inventory › Stock value"]),
    ("coo", "prakash.coo", "COO",
     "Day-to-day operations: customers, sales, marketing, service, inventory and IT assets, with reports.",
     ["Sales › Leads board", "Inventory › Stock", "Reports › Sales reports"]),
    ("cwo", "lavanya.cwo", "CWO (Chief Workforce Officer)",
     "The whole workforce: people, logins and roles via HR, everyone's leave and attendance, payroll and legal.",
     ["People › Leave (all staff)", "Payroll › Payroll runs", "Legal"]),
    ("hr", "hema.hr", "HR Manager (People & HR head)",
     "Creates logins, sets head / team lead / senior / junior / assistant, approves everyone's leave, attendance register, holidays.",
     ["People › Logins & roles", "People › Leave (all staff): approve a request", "My work › Org chart (tree)"]),
    ("it", "vignesh.it", "IT System Admin",
     "System settings only: company rules, mail & WhatsApp, agents control room, audit log, company assets. No customer, salary or money data.",
     ["System › Audit log", "Agents › Agent control room", "Try to open /finance — it is blocked"]),
    ("saleshead", "sakthivel.sales", "Head of Sales",
     "Everything in Sales: leads, deals, quotations, targets, calls, voice desk, plus a department dashboard and big-discount approvals.",
     ["Sales › Quotations: make a quote from a deal", "Sales › Targets", "My department dashboard"]),
    ("lead", "arun.k", "Sales Team Lead",
     "Their own team's customers and deals. Can give tasks to the team, by typing or by voice.",
     ["Tap Speak: “Kavin deliver rice to Anand Stores tomorrow”", "My work › My tasks › Given by me", "Sales › Opportunities"]),
    ("exec", "kavin.r", "Sales Executive (junior)",
     "Only their own leads and customers. Phone numbers and emails of others are partly hidden.",
     ["Tap Speak: “நாளைக்கு ரமேஷுக்கு கால் பண்ணணும்”", "My work › Attendance: check in", "My work › Expense claims"]),
    ("accounts", "revathi.accounts", "Head of Accounts",
     "Everything under Accounts: invoices, payments, expenses, staff claims, Tally export, payroll and inventory (stock value and purchases).",
     ["Finance › Invoices: record a payment", "Payroll › Payroll runs", "Inventory › Stock"]),
    ("payroll", "saranya.payroll", "Payroll Manager (Finance team)",
     "Monthly salary runs, payslips, PF / ESI and employee pay records. Leave stays with HR.",
     ["Payroll › Payroll runs", "Payroll › Employee records", "Try to open Leave (all staff) — that is HR's"]),
    ("procurement", "selvam.procurement", "Head of Procurement",
     "Stock, purchase requests, suppliers and products.",
     ["Inventory › Stock", "Inventory › Purchase requests", "Inventory › Suppliers"]),
    ("marketing", "krishnaveni.marketing", "Head of Marketing",
     "Segments, message templates and multi-step journeys, plus contact imports.",
     ["Marketing › Journeys", "Customers › Import contacts", "My department dashboard"]),
    ("assistant", "priya.a", "HR Assistant",
     "Day-to-day HR work. Cannot create heads, CXOs or system admins.",
     ["People › Employees", "People › Attendance register", "Try to make someone a head — it is refused"]),
]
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
