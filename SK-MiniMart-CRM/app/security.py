"""Sign-in, sessions, CSRF, roles and record-level access rules.

Golden rule: every query for business data goes through `scoped()` or `get_scoped()`.
They always filter by the signed-in user's company (tenant_id) and then by what the role may see.
"""
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta

import bcrypt
from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import AuditLog, Department, Opportunity, Tenant, User, now

ROLES = ["owner", "cxo", "admin", "dept_head", "manager", "senior", "member", "assistant", "viewer"]
ROLE_LABELS = {
    "owner": "CEO · Super admin",
    "cxo": "CXO (CFO, COO, CWO…)",
    "admin": "System admin",
    "dept_head": "Department head",
    "manager": "Team lead",
    "senior": "Senior",
    "member": "Junior",
    "assistant": "Assistant / trainee",
    "viewer": "Viewer (read only)",
}
ROLE_RANK = {"owner": 0, "cxo": 1, "admin": 2, "dept_head": 3, "manager": 4, "senior": 5, "member": 6, "assistant": 7, "viewer": 8}
DEPT_KINDS = {
    "sales": "Sales", "marketing": "Marketing", "support": "Customer support", "contacts": "Contact management",
    "accounts": "Finance & accounts", "payroll": "Payroll", "hr": "People & HR", "legal": "Legal",
    "procurement": "Procurement & inventory", "it": "IT & admin",
}

# Each department sees ONLY its own work menus (plus "My work" for everyone)
DEPT_MODULES = {
    "sales": {"leads", "contacts", "accounts", "opportunities", "quotes", "targets", "activities", "inbox", "voice", "products", "reports", "agents_view"},
    "marketing": {"contacts", "segments", "journeys", "templates", "inbox", "reports", "agents_view"},
    "support": {"cases", "contacts", "inbox"},
    "contacts": {"contacts", "accounts", "data_quality", "privacy"},
    "accounts": {"finance", "prices"},
    "payroll": {"payroll", "people_records"},
    "hr": {"people_admin", "people_records"},
    "legal": {"legal"},
    "procurement": {"inventory"},
    "it": {"assets"},
}
# A head of Accounts runs the whole money side: books, payroll and stock value sit under Accounts.
HEAD_FAMILY = {"accounts": {"accounts", "payroll", "procurement"}}
# What each C-level officer looks after, by the department they sit in (plus any head who reports to them).
#   CFO (accounts): finance, payroll, procurement & inventory   ·   COO (sales): customer-facing operations
#   CWO (hr): people, leave, payroll and legal (the workforce)
CXO_FAMILY = {
    "accounts": {"accounts", "payroll", "procurement"},
    "sales": {"sales", "marketing", "support", "contacts", "procurement", "it"},
    "hr": {"hr", "payroll", "legal"},
}
# Everyone who works here: home, my profile/org chart, helpdesk, my leave and payslips
EVERYONE = {"home", "people", "helpdesk", "self_service", "tasks"}
ALL_MODULES = set().union(*DEPT_MODULES.values()) | EVERYONE | {"cases", "agents", "setup", "insights", "approvals", "exec"}
# Roles that People & HR may hand out. Only an HR head may create heads, CXOs or system admins.
HR_SENIOR_ROLES = {"cxo", "admin", "dept_head"}


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode())
    except ValueError:
        return False


DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt(rounds=12)).decode()


def password_problem(password: str) -> str | None:
    if len(password) < 10:
        return "Use at least 10 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Use both letters and numbers."
    if password.lower() in {"password123", "skminimart1", "1234567890a"}:
        return "That password is too easy to guess."
    return None


# ---------------------------------------------------------------- tokens (reset / invite links)
_serializer = URLSafeTimedSerializer(settings.SECRET_KEY)


def make_reset_token(user: User) -> str:
    # Includes part of the current hash, so the link stops working once the password changes.
    return _serializer.dumps({"uid": user.id, "h": (user.password_hash or "new")[-12:]}, salt="pw-reset")


def read_reset_token(db: Session, token: str, max_age: int = 60 * 60 * 24) -> User | None:
    try:
        data = _serializer.loads(token, salt="pw-reset", max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    user = db.get(User, data.get("uid"))
    if not user or (user.password_hash or "new")[-12:] != data.get("h"):
        return None
    return user


# ---------------------------------------------------------------- CSRF
def csrf_token(request: Request) -> str:
    tok = request.session.get("csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        request.session["csrf"] = tok
    return tok


def check_csrf(request: Request, submitted: str | None) -> None:
    expected = request.session.get("csrf")
    if not expected or not submitted or not secrets.compare_digest(expected, submitted):
        raise HTTPException(status_code=403, detail="This form expired. Please go back, refresh and try again.")


# ---------------------------------------------------------------- rate limiting (in memory, per IP)
_hits: dict[str, deque] = defaultdict(deque)


def rate_limited(key: str, limit: int, per_seconds: int) -> bool:
    if settings.TESTING:
        limit *= 100
    q = _hits[key]
    t = time.time()
    while q and q[0] < t - per_seconds:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(t)
    return False


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")) or "unknown"


# ---------------------------------------------------------------- audit
def audit(db: Session, request: Request | None, user: User | None, action: str, detail: str = "", tenant_id: int | None = None):
    db.add(AuditLog(
        tenant_id=tenant_id if tenant_id is not None else (user.tenant_id if user else None),
        user_id=user.id if user else None,
        action=action,
        detail=detail[:2000],
        ip=client_ip(request) if request else "",
    ))


# ---------------------------------------------------------------- current user
class LoginRequired(Exception):
    pass


def _drop_login(request: Request) -> None:
    for key in ("uid", "sv", "t"):
        request.session.pop(key, None)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    uid = request.session.get("uid")
    started = request.session.get("t", 0)
    if not uid or time.time() - started > settings.SESSION_HOURS * 3600:
        _drop_login(request)
        raise LoginRequired()
    user = db.get(User, uid)
    if not user or not user.active or user.session_version != request.session.get("sv"):
        _drop_login(request)
        raise LoginRequired()
    tenant = db.get(Tenant, user.tenant_id)
    if not tenant or (tenant.status != "active" and not user.is_platform_owner):
        _drop_login(request)
        raise LoginRequired()
    request.state.user = user
    request.state.tenant = tenant
    db.info["tenant_id"] = user.tenant_id
    if db.bind.dialect.name == "postgresql":
        from sqlalchemy import text
        db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(user.tenant_id)})
    return user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    try:
        return current_user(request, db)
    except LoginRequired:
        return None


def dept_kind(user: User) -> str | None:
    return user.department.kind if user.department else None


def overseen_kinds(user: User) -> set[str]:
    """Departments a CXO looks after: their own, plus every department whose head reports to them."""
    cached = getattr(user, "_overseen", None)
    if cached is not None:
        return cached
    from .db import SessionLocal
    kinds = {dept_kind(user)} - {None}
    with SessionLocal() as db:
        for d in db.scalars(select(Department).where(Department.tenant_id == user.tenant_id)):
            head = db.get(User, d.head_user_id) if d.head_user_id else None
            if head and head.manager_id == user.id:
                kinds.add(d.kind)
    try:
        user._overseen = kinds
    except AttributeError:
        pass
    return kinds


def setup_gaps(user: User) -> set[str]:
    """A brand-new company has only its CEO. Until People & HR and a System admin exist, the CEO gets their menus
    so they can add those people. The menus leave the CEO's login by themselves once the team is in place."""
    from sqlalchemy.orm import object_session
    db = object_session(user)
    if db is None:
        return set()
    others = select(func.count()).select_from(User).where(User.tenant_id == user.tenant_id, User.active.is_(True), User.id != user.id)
    gaps = set()
    if not db.scalar(others.where(User.department.has(kind="hr"), User.role.in_(["dept_head", "manager", "senior", "member"]))):
        gaps.add("people_admin")
    if not db.scalar(others.where(User.role == "admin")):
        gaps |= {"setup", "agents"}
    return gaps


def modules_for(user: User) -> set[str]:
    """Who sees which menus. The CEO sees the business picture only; the teams run the day-to-day.

    - CEO: company overview plus every department's pages to view. No approvals, no system settings, no picking roles.
    - People & HR: logins, roles, departments and heads, joining requests, everyone's leave.
    - IT & admin (System admin): company rules, mail/WhatsApp, agents, audit log, data. No customer, salary or money data.
    - CXOs: their function (CFO money, COO operations, CWO workforce) plus any department whose head reports to them.
    - Head of Accounts: finance, payroll and inventory (all money). Payroll and HR teams keep their own menus.
    - Everyone else: only their own department's menus, plus "My work".
    """
    kind = dept_kind(user)
    if user.role == "owner":
        # The CEO can open and view every department. Logins/roles stay with HR and system settings with IT.
        every_dept = set().union(*DEPT_MODULES.values()) - {"people_admin"}
        mods = {"home", "exec", "insights", "people", "tasks", "announce", "self_service", "helpdesk", "cases"} | every_dept | setup_gaps(user)
    else:
        mods = set(EVERYONE)
        if user.role == "admin":
            mods |= {"setup", "agents"} | DEPT_MODULES.get(kind or "", set())
        elif user.role == "cxo":
            kinds = overseen_kinds(user) | CXO_FAMILY.get(kind or "", set())
            mods |= set().union(*(DEPT_MODULES.get(k, set()) for k in kinds)) | {"insights"}
        else:
            mods |= DEPT_MODULES.get(kind or "", set())
            if user.role == "dept_head":
                mods.add("insights")
                mods |= set().union(*(DEPT_MODULES.get(k, set()) for k in HEAD_FAMILY.get(kind or "", set())))
        if user.role in ("cxo", "dept_head", "manager") or kind in ("payroll", "hr", "procurement", "accounts"):
            mods.add("approvals")
        if "people_admin" in mods:
            mods.add("announce")
        if "contacts" in mods and (kind == "contacts" or user.role in ("dept_head", "manager", "cxo")) and user.role != "viewer":
            mods.add("import_contacts")
    if user.is_platform_owner:
        mods.add("platform")
    return mods


def need_module(user: User, module: str) -> None:
    if module not in modules_for(user):
        raise HTTPException(status_code=403, detail="Your role doesn't include this area. Ask People & HR if you need it.")


def need_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(status_code=403, detail="Only " + ", ".join(ROLE_LABELS[r] for r in roles) + " can do this.")


def can_edit(user: User) -> bool:
    return user.role != "viewer"


# ---------------------------------------------------------------- record scoping
def visible_owner_ids(db: Session, user: User) -> set[int] | None:
    """None = every record in the company. Otherwise only records owned by these user ids."""
    if user.role in ("owner", "cxo"):
        return None
    if user.role == "admin":
        return {user.id}  # the system admin runs the software, not the customer data
    if user.role == "dept_head" and user.department_id:
        ids = db.scalars(select(User.id).where(User.tenant_id == user.tenant_id, User.department_id == user.department_id)).all()
        return set(ids) | {user.id}
    if user.role in ("manager", "senior"):
        return team_ids(db, user)
    if user.role == "viewer" and user.department_id:
        ids = db.scalars(select(User.id).where(User.tenant_id == user.tenant_id, User.department_id == user.department_id)).all()
        return set(ids)
    return {user.id}


def team_ids(db: Session, user: User) -> set[int]:
    """This person plus everyone who reports to them, all the way down."""
    ids, frontier = {user.id}, [user.id]
    while frontier:
        nxt = list(db.scalars(select(User.id).where(User.tenant_id == user.tenant_id, User.manager_id.in_(frontier))))
        frontier = [i for i in nxt if i not in ids]
        ids.update(frontier)
    return ids


def allowed_domains(tenant: Tenant) -> list[str]:
    return [d.lower().strip() for d in (tenant.settings or {}).get("allowed_domains", []) if d.strip()]


def email_allowed(tenant: Tenant, email: str) -> bool:
    doms = allowed_domains(tenant)
    return not doms or email.lower().rsplit("@", 1)[-1] in doms


def _sees_all(db: Session, user: User, model) -> bool:
    kind = dept_kind(user)
    # Accounts/billing head needs every deal to invoice it; marketing head needs every contact for consent and journeys.
    if user.role == "dept_head" and kind == "accounts" and model is Opportunity:
        return True
    if user.role == "dept_head" and kind == "marketing" and model.__name__ == "Contact":
        return True
    if kind == "contacts" and model.__name__ in ("Contact", "Account"):
        return True  # the contact management team keeps all customer data clean
    if user.role == "cxo" and visible_owner_ids(db, user) is None:
        return True
    return visible_owner_ids(db, user) is None


def scoped(db: Session, model, user: User):
    """A select() for `model` limited to this user's company and visibility."""
    stmt = select(model).where(model.tenant_id == user.tenant_id)
    if hasattr(model, "deleted_at"):
        stmt = stmt.where(model.deleted_at.is_(None))
    if hasattr(model, "owner_id") and not _sees_all(db, user, model):
        stmt = stmt.where(model.owner_id.in_(visible_owner_ids(db, user) or {-1}))
    return stmt


def scoped_events(db: Session, user: User, stmt):
    """Agent log lines are only shown for records this person may see."""
    if user.role in ("owner", "admin"):  # the admin watches the agents' run log
        return stmt
    from sqlalchemy import and_, or_
    from .models import AgentEvent, Contact, Lead
    lead_ids = scoped(db, Lead, user).with_only_columns(Lead.id)
    contact_ids = scoped(db, Contact, user).with_only_columns(Contact.id)
    opp_ids = scoped(db, Opportunity, user).with_only_columns(Opportunity.id)
    return stmt.where(or_(and_(AgentEvent.target_type == "lead", AgentEvent.target_id.in_(lead_ids)),
                          and_(AgentEvent.target_type == "contact", AgentEvent.target_id.in_(contact_ids)),
                          and_(AgentEvent.target_type == "opportunity", AgentEvent.target_id.in_(opp_ids))))


def get_scoped(db: Session, model, record_id: int, user: User):
    """Fetch one record or 404. Out-of-scope records look exactly like missing ones (no hints for attackers)."""
    obj = db.scalars(scoped(db, model, user).where(model.id == record_id)).first()
    if not obj:
        raise HTTPException(status_code=404, detail="Not found.")
    return obj


def mask_phone(phone: str, user: User) -> str:
    if not phone:
        return ""
    if user.role in ("member", "assistant", "senior", "viewer"):
        digits = re.sub(r"\D", "", phone)
        return f"+{digits[:2]} {digits[2:4]}•••• ••{digits[-2:]}" if len(digits) >= 8 else "••••"
    return phone


def mask_email(email: str, user: User) -> str:
    if not email or user.role not in ("member", "assistant", "senior", "viewer"):
        return email
    name, _, domain = email.partition("@")
    return f"{name[:2]}•••@{domain}"


def seats_used(db: Session, tenant_id: int) -> int:
    return len(db.scalars(select(User.id).where(User.tenant_id == tenant_id, User.active.is_(True))).all())


def department_head(db: Session, tenant_id: int, kind: str) -> tuple[Department | None, User | None]:
    dept = db.scalars(select(Department).where(Department.tenant_id == tenant_id, Department.kind == kind)).first()
    head = db.get(User, dept.head_user_id) if dept and dept.head_user_id else None
    return dept, head


def lock_check(user: User) -> str | None:
    if user.locked_until and user.locked_until > now():
        mins = int((user.locked_until - now()).total_seconds() // 60) + 1
        return f"Too many wrong tries. This account is locked for {mins} more minute(s)."
    return None


def register_failed_login(user: User) -> None:
    user.failed_logins = (user.failed_logins or 0) + 1
    if user.failed_logins >= 5:
        user.locked_until = now() + timedelta(minutes=15)
        user.failed_logins = 0


IST_OFFSET = timedelta(hours=5, minutes=30)


def fmt_dt(value: datetime | None) -> str:
    if not value:
        return ""
    return (value + IST_OFFSET).strftime("%d %b %Y, %I:%M %p")
