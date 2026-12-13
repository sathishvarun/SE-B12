"""Shared page helpers: rendering with the menu, form reading with CSRF check, flash messages."""
from pathlib import Path

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select

from .config import settings
from .db import SessionLocal
from .models import AgentEvent
from .security import ROLE_LABELS, check_csrf, csrf_token, fmt_dt, mask_email, mask_phone, modules_for, scoped_events

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.globals.update(settings=settings, ROLE_LABELS=ROLE_LABELS)
from .services.calendar import IST  # noqa: E402
templates.env.filters["dt"] = fmt_dt
templates.env.filters["day"] = lambda d: (d + IST).strftime("%d %b %Y") if d else "—"
templates.env.filters["channel"] = lambda c: {"whatsapp": "WhatsApp", "email": "Email"}.get(c, c)
def _indian(n: float) -> str:
    """1234567 → 12,34,567 (Indian digit grouping)."""
    s = f"{abs(round(n)):d}"
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return s


def inr(v) -> str:
    v = v or 0
    return ("−₹" if v < 0 else "₹") + _indian(v)


def inr_short(v) -> str:
    """Big money the way people say it: ₹2.78 Cr, ₹28.4 L."""
    v = v or 0
    sign, a = ("−" if v < 0 else ""), abs(v)
    if a >= 1e7:
        return f"{sign}₹{a / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"{sign}₹{a / 1e5:.1f} L"
    return inr(v)


templates.env.filters["inr"] = inr
templates.env.filters["inr_short"] = inr_short

# Top menu modelled on Salesforce (Sales, Service, Marketing Cloud), Dynamics 365 and an ERP (People, Finance).
# Each item: (module needed, label, link, one-line help shown in the drop-down and on the Home tiles)
NAV = [
    ("My work", "me", [
        ("tasks", "My tasks", "/tasks", "Your to-dos, and what you gave others"),
        ("self_service", "Attendance", "/attendance", "Check in and out each day"),
        ("people", "My profile", "/me/profile", "Your details, bank and job info"),
        ("self_service", "My leave", "/people/leave", "Apply and see your balance"),
        ("self_service", "My payslips", "/people/payslips", "Your monthly salary slips"),
        ("self_service", "Expense claims", "/claims", "Get back money you spent for work"),
        ("people", "Notice board", "/announcements", "Company announcements"),
        ("helpdesk", "Helpdesk", "/helpdesk", "Ask Payroll, Finance, Legal, IT or HR"),
        ("approvals", "Approvals", "/approvals", "Everything waiting for your yes or no"),
        ("people", "Org chart", "/people", "Who reports to whom"),
    ]),
    ("Customers", "customers", [
        ("contacts", "Contacts", "/contacts", "Everyone you deal with"),
        ("accounts", "Accounts", "/accounts", "Customer businesses"),
        ("inbox", "Inbox", "/inbox", "Email and WhatsApp in one place"),
        ("data_quality", "Data quality", "/contacts/quality", "Duplicates, missing consent, gaps"),
        ("import_contacts", "Import contacts", "/contacts/import", "Bring in a list from Excel (CSV)"),
        ("privacy", "Privacy requests", "/setup/privacy", "Consent, export and erase"),
    ]),
    ("Sales", "sales", [
        ("leads", "Leads", "/leads", "People who might buy, scored by the agents"),
        ("opportunities", "Opportunities", "/opportunities", "Deals you expect to win"),
        ("quotes", "Quotations", "/quotes", "Price quotes sent to customers"),
        ("targets", "Targets", "/targets", "Monthly target and how much is done"),
        ("activities", "Calls & meetings", "/activities", "What's booked and what's done"),
        ("voice", "Voice desk", "/voice", "Talk with the Voice agent's help"),
        ("products", "Products & prices", "/products", "The price list everyone quotes from"),
    ]),
    ("Marketing", "marketing", [
        ("segments", "Segments", "/marketing/segments", "Saved audiences"),
        ("templates", "Templates", "/marketing/templates", "Email and WhatsApp text"),
        ("journeys", "Journeys", "/marketing/journeys", "Step-by-step automatic follow-ups"),
    ]),
    ("Service", "service", [("cases", "Cases", "/cases", "Customer questions and complaints")]),
    ("Finance", "finance", [
        ("finance", "Finance overview", "/finance", "Billed, collected, spent, GST due"),
        ("finance", "Invoices", "/finance/invoices", "GST invoices for won deals"),
        ("finance", "Collections", "/finance/collections", "Who owes what, and how late"),
        ("finance", "Expenses", "/finance/expenses", "Bills you paid, with input GST"),
        ("finance", "Staff claims to pay", "/finance/claims", "Approved expense claims"),
        ("finance", "Export for Tally / CA", "/finance/export", "Sales, receipts and expenses as CSV"),
        ("finance", "GST & tax", "/finance/tax", "Monthly GST, PF, ESI and TDS"),
        ("prices", "Products & prices", "/products", "Selling prices the team quotes from"),
    ]),
    ("Payroll", "payroll", [
        ("payroll", "Payroll runs", "/payroll", "Salaries, PF, ESI, TDS, monthly run"),
        ("payroll", "Employee records", "/people/employees", "Bank, PAN, UAN and job details"),
    ]),
    ("People", "hr", [
        ("people_admin", "Employees", "/people/employees", "Everyone's job details"),
        ("people_admin", "Logins & roles", "/setup/users", "Add people; make someone head, senior, junior or assistant"),
        ("people_admin", "Departments & heads", "/setup/departments", "Who heads which department"),
        ("people_admin", "Joining requests", "/setup/requests", "People asking for a login"),
        ("people_admin", "Leave (all staff)", "/people/leave", "Approve leave and see who's away"),
        ("people_admin", "Attendance register", "/people/attendance", "Present, on leave, absent, late"),
        ("people_admin", "Holidays", "/people/holidays", "The company holiday list"),
    ]),
    ("Legal", "legal", [("legal", "Contracts", "/contracts", "Customer, vendor, staff and lease contracts")]),
    ("Inventory", "inventory", [
        ("inventory", "Stock", "/inventory", "What's in stock and what's needed"),
        ("inventory", "Purchase requests", "/inventory/purchases", "Buy stock, approvals and purchase orders"),
        ("inventory", "Suppliers", "/inventory/suppliers", "Who we buy from, with ratings"),
        ("inventory", "Products & prices", "/products", "Item list and selling prices"),
    ]),
    ("IT", "it", [("assets", "Company assets", "/assets", "Laptops, phones, vehicles and who has them")]),
    ("Agents", "agents", [
        ("agents", "Agent control room", "/agents", "What the agents did; pause or resume them"),
        ("agents_view", "Agent run log", "/agents", "What the agents did on your records"),
    ]),
    ("Departments", "insights", [("insights", "Department dashboards", "/insights", "Revenue, profit, stock, strengths and risks")]),
    ("Reports", "reports", [("reports", "Sales reports", "/reports", "Funnel, pipeline, billing, agent work")]),
    ("System", "setup", [
        ("setup", "Company rules", "/setup", "Lead scores, discount limit, sign-in domain"),
        ("setup", "Mail & WhatsApp", "/setup/integrations", "Connections and the mail outbox"),
        ("setup", "Audit log", "/setup/audit", "Who did what"),
        ("setup", "Data & storage", "/setup/data", "What's stored and how much"),
    ]),
]


def nav_for(user):
    mods = modules_for(user)
    menus = []
    for title, key, items in NAV:
        links, seen = [], set()
        for mod, label, href, desc in items:
            if mod in mods and href not in seen:
                links.append({"label": label, "href": href, "desc": desc})
                seen.add(href)
        if links:
            if key == "insights" and user.role == "dept_head":
                title = "My department"
            menus.append({"title": title, "key": key, "links": links})
    return menus


CORE_MENUS = {"me", "insights", "agents", "setup", "reports"}


def split_nav(menus):
    """Few department menus → show them on the bar. Many (CEO, admin, CXOs) → one 'Departments' mega-menu."""
    core_first = [m for m in menus if m["key"] == "me"]
    depts = [m for m in menus if m["key"] not in CORE_MENUS]
    core_last = [m for m in menus if m["key"] in CORE_MENUS - {"me"}]
    return core_first, depts, core_last, len(depts) > 3


def render(request: Request, name: str, status_code: int = 200, **ctx):
    user = getattr(request.state, "user", None)
    if user:
        with SessionLocal() as db:
            needs = db.scalar(select(func.count()).select_from(scoped_events(db, user, select(AgentEvent).where(
                AgentEvent.tenant_id == user.tenant_id, AgentEvent.status == "needs_approval")).subquery())) if user.role in ("cxo", "dept_head") else 0
        ctx.setdefault("needs_count", needs)
        nav = nav_for(user)
        ctx.setdefault("nav", nav)
        first, depts, last, mega = split_nav(nav)
        ctx.setdefault("nav_first", first)
        ctx.setdefault("nav_depts", depts)
        ctx.setdefault("nav_last", last)
        ctx.setdefault("nav_mega", mega)
        ctx.setdefault("mods", modules_for(user))
        path = request.url.path
        active = ""
        best = 0
        for m in nav:
            for link in m["links"]:
                h = link["href"]
                if (path == h or path.startswith(h.rstrip("/") + "/")) and len(h) > best:
                    active, best = m["key"], len(h)
        ctx.setdefault("active_menu", active)
    ctx.update(request=request, user=user, tenant=getattr(request.state, "tenant", None), csrf=csrf_token(request),
               flash=request.session.pop("flash", None), path=request.url.path,
               mphone=(lambda p: mask_phone(p, user)) if user else (lambda p: p),
               memail=(lambda e: mask_email(e, user)) if user else (lambda e: e))
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


async def read_form(request: Request) -> dict:
    form = await request.form()
    check_csrf(request, form.get("csrf"))
    return {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}


def flash(request: Request, text: str, kind: str = "ok"):
    request.session["flash"] = {"text": text, "kind": kind}


def back(url: str, request: Request | None = None, text: str | None = None, kind: str = "ok"):
    if request is not None and text:
        flash(request, text, kind)
    return RedirectResponse(url, status_code=303)
