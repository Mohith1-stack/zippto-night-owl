from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import check_database_connection, engine  # noqa: E402
from app.services.migrations import apply_migrations  # noqa: E402
from app.services.warehouse_loader import load_warehouse  # noqa: E402
from app.services.warehouse_validation import validate_warehouse  # noqa: E402


EXPECTED_PHASE1_COUNTS = {
    "fact_orders": 325642,
    "delivered_orders": 316981,
    "fact_refunds": 10005,
    "dim_customers": 42000,
    "dim_stores": 28,
    "dim_riders": 240,
    "fact_experiment_assignments": 42000,
    "fact_store_night_costs": 896,
    "vw_delivered_orders": 316981,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 2 database migrations, load, and validation")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    args = parser.parse_args()

    status, detail = check_database_connection()
    if status != "connected":
        print(
            json.dumps(
                {
                    "postgresql_status": status,
                    "detail": detail,
                    "migrations_applied": False,
                    "warehouse_loaded": False,
                    "message": "PostgreSQL authentication/connection failed; offline schema & tests verified separately.",
                },
                indent=2,
            )
        )
        sys.exit(2)

    applied = apply_migrations(engine)
    load_res = load_warehouse(engine, args.raw_dir, args.processed_dir)
    val_res = validate_warehouse(engine, expected_counts=EXPECTED_PHASE1_COUNTS)

    print(
        json.dumps(
            {
                "postgresql_status": status,
                "migrations_applied": applied,
                "load_result": load_res,
                "validation": val_res,
            },
            indent=2,
        )
    )
    if not val_res["all_checks_passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
