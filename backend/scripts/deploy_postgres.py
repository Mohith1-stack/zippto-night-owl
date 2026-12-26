"""
Controlled Production PostgreSQL Migration, Warehouse Load, Reconciliation & EXPLAIN ANALYZE Script.

Usage:
    Set DATABASE_URL (and optionally APP_ENV=production) in environment/.env, then run:
        python scripts/deploy_postgres.py

Never truncates tables silently; never falls back to SQLite.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.services.question_answers import compute_all_12_questions
from app.services.warehouse_loader import load_warehouse_from_processed
from app.services.warehouse_migrations import apply_warehouse_migrations
from app.services.warehouse_validation import validate_warehouse_integrity

EXPECTED_COUNTS = {
    "raw_orders": 340249,
    "unique_raw_order_ids": 336547,
    "fact_orders": 325642,
    "delivered_orders": 316981,
    "fact_refunds": 10005,
    "dim_customers": 42000,
    "dim_stores": 28,
    "dim_riders": 240,
    "fact_experiment_assignments": 42000,
    "fact_store_night_costs": 896,
}


def main() -> int:
    db_url = settings.effective_database_url
    if not db_url.startswith("postgresql"):
        print("ERROR: DATABASE_URL is not configured for PostgreSQL.", file=sys.stderr)
        return 1

    engine = create_engine(db_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as conn:
            ver = conn.execute(text("SELECT version();")).scalar_one()
        print(f"PostgreSQL Connected: {str(ver).split(',')[0]}")
    except SQLAlchemyError as exc:
        print(f"ERROR: PostgreSQL connection failed ({type(exc).__name__}). Verify DATABASE_URL & TLS/sslmode.", file=sys.stderr)
        return 2

    t0 = time.perf_counter()
    print("1/4 Applying versioned DDL migrations...")
    apply_warehouse_migrations(engine)

    print("2/4 Running idempotent chunked warehouse loader...")
    processed_dir = ROOT_DIR / "data" / "processed"
    raw_dir = ROOT_DIR / "data" / "raw"
    load_stats = load_warehouse_from_processed(engine, processed_dir=processed_dir, raw_dir=raw_dir)
    load_secs = round(time.perf_counter() - t0, 2)

    print("3/4 Running integrity checks & exact row-count reconciliation...")
    from sqlalchemy.orm import sessionmaker
    Session = sessionmaker(bind=engine)
    with Session() as db:
        val = validate_warehouse_integrity(db)
        actual_counts = {
            "raw_orders": db.execute(text("SELECT COUNT(*) FROM raw_orders")).scalar_one(),
            "unique_raw_order_ids": db.execute(text("SELECT COUNT(DISTINCT order_id) FROM raw_orders")).scalar_one(),
            "fact_orders": db.execute(text("SELECT COUNT(*) FROM fact_orders")).scalar_one(),
            "delivered_orders": db.execute(text("SELECT COUNT(*) FROM fact_orders WHERE status='DELIVERED' AND is_test=FALSE")).scalar_one(),
            "fact_refunds": db.execute(text("SELECT COUNT(*) FROM fact_refunds")).scalar_one(),
            "dim_customers": db.execute(text("SELECT COUNT(*) FROM dim_customers")).scalar_one(),
            "dim_stores": db.execute(text("SELECT COUNT(*) FROM dim_stores")).scalar_one(),
            "dim_riders": db.execute(text("SELECT COUNT(*) FROM dim_riders")).scalar_one(),
            "fact_experiment_assignments": db.execute(text("SELECT COUNT(*) FROM fact_experiment_assignments")).scalar_one(),
            "fact_store_night_costs": db.execute(text("SELECT COUNT(*) FROM fact_store_night_costs")).scalar_one(),
        }
        mismatches = {
            k: {"expected": EXPECTED_COUNTS[k], "actual": int(actual_counts[k])}
            for k in EXPECTED_COUNTS
            if int(actual_counts[k]) != EXPECTED_COUNTS[k]
        }

        q12 = compute_all_12_questions(db)

        print("4/4 Executing PostgreSQL EXPLAIN ANALYZE benchmarks...")
        queries = {
            "city_net_gmv": "EXPLAIN ANALYZE SELECT city, SUM(gmv) FROM fact_orders WHERE status='DELIVERED' AND is_since_launch=TRUE GROUP BY city",
            "night_hour_agg": "EXPLAIN ANALYZE SELECT hour_key, COUNT(*) FROM fact_orders WHERE status='DELIVERED' AND day_part='Night' AND order_date >= '2026-09-28' GROUP BY hour_key",
            "exp_user_orders": "EXPLAIN ANALYZE SELECT e.experiment_group, COUNT(o.order_id) FROM fact_experiment_assignments e LEFT JOIN fact_orders o ON e.customer_id=o.customer_id AND o.day_part='Night' AND o.is_since_launch=TRUE GROUP BY e.experiment_group",
        }
        explain_out = {name: [r[0] for r in db.execute(text(sql)).fetchall()] for name, sql in queries.items()}
        db_size = db.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))")).scalar_one()

    report = {
        "load_seconds": load_secs,
        "database_size": db_size,
        "validation": val,
        "reconciliation_mismatches": mismatches,
        "q_answers": {q["question_number"]: q["answer"] for q in q12},
        "explain_analyze": explain_out,
        "load_summary": load_stats,
    }
    print(json.dumps(report, indent=2, default=str))
    return 0 if not mismatches else 3


if __name__ == "__main__":
    raise SystemExit(main())
