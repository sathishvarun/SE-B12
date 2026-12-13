from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

_connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)

if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
IS_POSTGRES = engine.dialect.name == "postgresql"

if IS_POSTGRES:
    # Second lock: PostgreSQL row-level security (db/postgres_rls.sql). Each transaction of a signed-in
    # request carries the company id, and the database itself hides every other company's rows.
    @event.listens_for(SessionLocal, "after_begin")
    def _set_tenant(session, transaction, connection):
        tid = session.info.get("tenant_id")
        if tid:
            connection.exec_driver_sql("SELECT set_config('app.tenant_id', %s, true)", (str(tid),))


class Base(DeclarativeBase):
    pass


def get_system_db():
    """For SK Mini Mart platform work across companies (no company lock). Only the platform console uses it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
