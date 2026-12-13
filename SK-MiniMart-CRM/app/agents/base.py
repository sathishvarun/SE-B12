from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AgentEvent, Department, Tenant, User
from ..services.mailer import render_email, send_email


def log(db: Session, tenant_id: int, agent: str, action: str, detail: str = "", handover: str = "",
        target_type: str = "", target_id: int | None = None, status: str = "done", payload: dict | None = None) -> AgentEvent:
    ev = AgentEvent(tenant_id=tenant_id, agent=agent, action=action, detail=detail[:2000], handover=handover,
                    target_type=target_type, target_id=target_id, status=status, payload=payload or {})
    db.add(ev)
    db.flush()
    return ev


def tenant_setting(tenant: Tenant, key: str, default):
    return (tenant.settings or {}).get(key, default)


def people_to_alert(db: Session, tenant_id: int, dept_kind: str = "sales") -> list[User]:
    owners = list(db.scalars(select(User).where(User.tenant_id == tenant_id, User.role == "owner", User.active.is_(True))))
    dept = db.scalars(select(Department).where(Department.tenant_id == tenant_id, Department.kind == dept_kind)).first()
    if dept and dept.head_user_id:
        head = db.get(User, dept.head_user_id)
        if head and head.active and head not in owners:
            owners.append(head)
    return owners


def alert(db: Session, tenant_id: int, title: str, lines: list[str], link: str, dept_kind: str = "sales") -> None:
    for person in people_to_alert(db, tenant_id, dept_kind):
        body = render_email("alert", person.name.split()[0], lines, button=("Open in CRM", settings.BASE_URL + link))
        send_email(person.email, title, body)
