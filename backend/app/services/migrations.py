from __future__ import annotations

import re
from pathlib import Path
from typing import List

from sqlalchemy import Engine, text

from app.core.database import Base
import app.models.staging  # noqa: F401  -- registers raw_orders on Base.metadata
import app.models.warehouse  # noqa: F401  -- registers ORM tables on Base.metadata


MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations" / "versions"


def _adapt_views_for_sqlite(sql_text: str) -> str:
    """Adapt PostgreSQL view DDL for SQLite offline verification (drop+create view, 1/0 booleans)."""
    adapted = sql_text.replace("CREATE OR REPLACE VIEW ", "CREATE VIEW ")
    # Convert boolean literals in SQLite views
    adapted = re.sub(r"\bTRUE\b", "1", adapted)
    adapted = re.sub(r"\bFALSE\b", "0", adapted)
    # Extract view names to emit DROP VIEW IF EXISTS before CREATE VIEW
    out_stmts: List[str] = []
    for stmt in adapted.split(";"):
        s = stmt.strip()
        if not s:
            continue
        m = re.match(r"CREATE VIEW\s+([a-zA-Z0-9_]+)\s+AS", s, re.IGNORECASE)
        if m:
            out_stmts.append(f"DROP VIEW IF EXISTS {m.group(1)}")
        out_stmts.append(s)
    return ";\n".join(out_stmts) + ";"


def apply_migrations(target_engine: Engine) -> List[str]:
    """
    Apply versioned SQL migrations in dependency order.
    On PostgreSQL, executes raw versioned SQL files directly and tracks schema_migrations.
    On SQLite (test engine), creates ORM tables with FK enforcement and dialect-adapted views.
    """
    dialect = target_engine.dialect.name
    applied: List[str] = []

    if dialect == "postgresql":
        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
        with target_engine.begin() as conn:
            for mf in migration_files:
                version = mf.name.split("_", 1)[0]
                sql_body = mf.read_text(encoding="utf-8")
                for stmt in sql_body.split(";"):
                    s = stmt.strip()
                    if s:
                        conn.execute(text(s))
                conn.execute(
                    text(
                        """
                        INSERT INTO schema_migrations (version, description)
                        VALUES (:version, :desc)
                        ON CONFLICT (version) DO NOTHING
                        """
                    ),
                    {"version": version, "desc": mf.name},
                )
                applied.append(mf.name)
        return applied

    # SQLite test/offline engine path
    Base.metadata.create_all(bind=target_engine)
    views_sql = (MIGRATIONS_DIR / "003_create_analytical_views.sql").read_text(encoding="utf-8")
    sqlite_views = _adapt_views_for_sqlite(views_sql)
    with target_engine.begin() as conn:
        for stmt in sqlite_views.split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))
    return ["orm_create_all", "003_create_analytical_views.sql (sqlite-adapted)"]
