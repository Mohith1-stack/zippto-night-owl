from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Generator, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


class Base(DeclarativeBase):
    pass


LOCAL_TEST_DB_PATH = Path(__file__).resolve().parents[3] / "data" / "processed" / "zippto_test_warehouse.db"

REQUIRED_WAREHOUSE_TABLES = (
    "dim_customers",
    "dim_stores",
    "dim_riders",
    "fact_orders",
    "fact_refunds",
    "fact_experiment_assignments",
    "fact_store_night_costs",
)


def _redact_credentials(message: str) -> str:
    return re.sub(r"://([^:/\s]+):([^@/\s]+)@", r"://***:***@", message)


def _build_pg_engine():
    db_url = settings.effective_database_url
    if not db_url:
        # Dummy unconfigured Postgres URL that fails deterministically without connecting to localhost
        return create_engine("postgresql+psycopg2://unconfigured:invalid@127.0.0.1:1/missing")
    return create_engine(
        db_url,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        connect_args={"connect_timeout": 2},
    )


engine = _build_pg_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

_fallback_lock = threading.Lock()
_fallback_session_factory: sessionmaker | None = None
_pg_status_cache: Tuple[float, str, str | None] | None = None


def _get_fallback_session_factory() -> sessionmaker | None:
    global _fallback_session_factory
    if not settings.sqlite_fallback_allowed or not LOCAL_TEST_DB_PATH.is_file():
        return None
    with _fallback_lock:
        if _fallback_session_factory is None:
            fb_engine = create_engine(
                f"sqlite:///{LOCAL_TEST_DB_PATH}",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )

            @event.listens_for(fb_engine, "connect")
            def _enable_fk(dbapi_conn, _conn_record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

            _fallback_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=fb_engine)
        return _fallback_session_factory


def check_database_connection(use_cache: bool = False) -> Tuple[str, str | None]:
    """Verify live PostgreSQL connectivity and return (status, redacted_version_or_error)."""
    global _pg_status_cache
    if settings.is_production and not (settings.DATABASE_URL or "").strip():
        return ("disconnected", "DATABASE_URL is not configured for production.")

    now = time.monotonic()
    if use_cache and _pg_status_cache is not None and (now - _pg_status_cache[0]) < 15.0:
        return _pg_status_cache[1], _pg_status_cache[2]

    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version();")).scalar_one()
        res = ("connected", str(version).split(",")[0])
    except SQLAlchemyError as exc:
        res = ("disconnected", _redact_credentials(str(exc.__cause__ or exc)))
    except Exception as exc:
        res = ("disconnected", _redact_credentials(str(exc)))

    _pg_status_cache = (now, res[0], res[1])
    return res


def get_analytics_source(db_status: Optional[str] = None) -> str:
    if db_status is None:
        db_status, _ = check_database_connection(use_cache=True)
    if db_status == "connected":
        return "postgresql"
    if settings.sqlite_fallback_allowed and LOCAL_TEST_DB_PATH.is_file():
        return "local_sqlite_test_db"
    return "unavailable"


def check_schema_readiness(db_status: str) -> Tuple[bool, str]:
    """Check whether required analytical warehouse tables exist on the active source."""
    if db_status == "connected":
        try:
            insp = inspect(engine)
            existing = set(insp.get_table_names())
            missing = [t for t in REQUIRED_WAREHOUSE_TABLES if t not in existing]
            if missing:
                return False, f"Missing PostgreSQL tables: {', '.join(missing)}"
            return True, "postgresql_schema_ready"
        except Exception as exc:
            return False, _redact_credentials(str(exc))

    if settings.sqlite_fallback_allowed and LOCAL_TEST_DB_PATH.is_file():
        fb = _get_fallback_session_factory()
        if fb is not None:
            with fb() as s:
                insp = inspect(s.bind)
                existing = set(insp.get_table_names())
                missing = [t for t in REQUIRED_WAREHOUSE_TABLES if t not in existing]
                if not missing:
                    return True, "local_sqlite_schema_ready"
                return False, f"Missing SQLite tables: {', '.join(missing)}"

    return False, "No active analytical database available."


def get_db() -> Generator[Session, None, None]:
    pg_status, _ = check_database_connection(use_cache=not settings.is_production)
    if pg_status == "connected":
        db = SessionLocal()
    elif settings.sqlite_fallback_allowed:
        fb_factory = _get_fallback_session_factory()
        if fb_factory is None:
            raise HTTPException(status_code=503, detail="Database unavailable and SQLite fallback not found.")
        db = fb_factory()
    else:
        raise HTTPException(
            status_code=503,
            detail="PostgreSQL connection unavailable (SQLite fallback disabled).",
        )
    try:
        yield db
    finally:
        db.close()
