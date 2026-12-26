from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from app.services.cleaning import run_cleaning_pipeline
from app.services.ingestion import ingest_raw_datasets
from app.services.profiling import profile_raw_bundle
from app.services.validation import validate_dimensions_and_integrity


ORDERED_CLEAN_ORDER_COLS = [
    "order_id",
    "customer_id",
    "store_id",
    "rider_id",
    "city",
    "city_raw",
    "created_at_raw",
    "created_at_ist",
    "order_date_ist",
    "hour_ist",
    "day_part",
    "is_since_launch",
    "source_system",
    "was_explicit_utc",
    "status",
    "is_delivered",
    "is_cancelled",
    "gmv",
    "discount",
    "delivery_fee",
    "promo_code",
    "promised_minutes",
    "delivered_minutes",
    "refund_count",
    "refund_amount_abs",
    "net_gmv",
]

ORDERED_REFUND_COLS = [
    "refund_id",
    "base_order_id",
    "customer_id",
    "store_id",
    "city",
    "created_at_raw",
    "created_at_ist",
    "source_system",
    "was_explicit_utc",
    "refund_amount",
    "has_matching_delivered_order",
]


def execute_phase1_pipeline(raw_dir: Path, processed_dir: Path) -> Dict[str, Any]:
    """Run Steps 1-10 of Phase 1 and write cleaned CSVs and data_quality_summary.json."""
    processed_dir.mkdir(parents=True, exist_ok=True)

    bundle = ingest_raw_datasets(raw_dir)
    profile = profile_raw_bundle(bundle)
    cleaned = run_cleaning_pipeline(
        raw_orders=bundle.orders,
        raw_customers=bundle.customers,
        raw_stores=bundle.stores,
        raw_riders=bundle.riders,
        raw_experiment=bundle.experiment_assignment,
    )
    validation = validate_dimensions_and_integrity(cleaned)

    # Export cleaned outputs
    cleaned.cleaned_orders[ORDERED_CLEAN_ORDER_COLS].to_csv(processed_dir / "cleaned_orders.csv", index=False)
    cleaned.refunds[ORDERED_REFUND_COLS].to_csv(processed_dir / "refunds.csv", index=False)
    cleaned.cleaned_customers[["customer_id", "city", "city_raw", "signup_date"]].to_csv(
        processed_dir / "cleaned_customers.csv", index=False
    )
    cleaned.cleaned_stores[["store_id", "city", "city_raw", "night_enabled"]].to_csv(
        processed_dir / "cleaned_stores.csv", index=False
    )
    cleaned.cleaned_riders[["rider_id", "city", "city_raw"]].to_csv(
        processed_dir / "cleaned_riders.csv", index=False
    )
    cleaned.cleaned_experiment_assignments[["customer_id", "experiment_group", "assigned_at"]].to_csv(
        processed_dir / "cleaned_experiment_assignments.csv", index=False
    )

    summary = {
        "ingestion": bundle.metadata,
        "profiling": profile,
        "cleaning": cleaned.audit,
        "validation": validation,
        "processed_outputs": {
            "cleaned_orders.csv": int(len(cleaned.cleaned_orders)),
            "refunds.csv": int(len(cleaned.refunds)),
            "cleaned_customers.csv": int(len(cleaned.cleaned_customers)),
            "cleaned_stores.csv": int(len(cleaned.cleaned_stores)),
            "cleaned_riders.csv": int(len(cleaned.cleaned_riders)),
            "cleaned_experiment_assignments.csv": int(len(cleaned.cleaned_experiment_assignments)),
        },
    }

    with (processed_dir / "data_quality_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary
