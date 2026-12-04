"""Small helpers that write to the database from anywhere (routes, agents, threads)."""
from __future__ import annotations

from sqlalchemy import select

from ..db import AuditLog, Notification, RunEvent, User, db_session


def add_event(run_id: str, kind: str, text: str, agent: str = "", target: str = "") -> None:
    with db_session() as db:
        db.add(RunEvent(run_id=run_id, kind=kind, agent=agent[:60], target=target[:60], text=text[:4000]))


def notify(user_id: int, title: str, body: str = "", link: str = "") -> None:
    with db_session() as db:
        db.add(Notification(user_id=user_id, title=title[:160], body=body[:1000], link=link[:255]))


def notify_admins(title: str, body: str = "", link: str = "") -> None:
    with db_session() as db:
        for uid in db.scalars(select(User.id).where(User.role == "admin")):
            db.add(Notification(user_id=uid, title=title[:160], body=body[:1000], link=link[:255]))


def audit(action: str, detail: str = "", user_id: int | None = None, actor: str = "", ip: str = "") -> None:
    with db_session() as db:
        db.add(AuditLog(action=action, detail=detail[:2000], user_id=user_id, actor=actor[:255], ip=ip[:64]))
