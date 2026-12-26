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
from app.services.cleaning import run_cleaning_pipeline  # noqa: E402
from app.services.db_loader import load_phase1_to_db  # noqa: E402
from app.services.ingestion import ingest_raw_datasets  # noqa: E402
from app.services.pipeline import execute_phase1_pipeline  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Zippto Night Owl Phase 1 data pipeline")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--load-db", action="store_true", help="Attempt PostgreSQL loading after verification")
    args = parser.parse_args()

    summary = execute_phase1_pipeline(args.raw_dir, args.processed_dir)
    print(json.dumps({
        "processed_outputs": summary["processed_outputs"],
        "counts_funnel": summary["cleaning"]["counts_funnel"],
        "validation_passed": summary["validation"]["all_checks_passed"],
    }, indent=2))

    if args.load_db:
        status, detail = check_database_connection()
        if status != "connected":
            print(f"DB_LOAD_SKIPPED: PostgreSQL not connected ({detail})")
            sys.exit(2)
        bundle = ingest_raw_datasets(args.raw_dir)
        cleaned = run_cleaning_pipeline(
            bundle.orders, bundle.customers, bundle.stores, bundle.riders, bundle.experiment_assignment
        )
        counts = load_phase1_to_db(engine, bundle, cleaned, summary)
        print("DB_LOAD_SUCCEEDED:", json.dumps(counts))


if __name__ == "__main__":
    main()
