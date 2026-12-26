from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict

from sqlalchemy import Engine, text

from app.core.database import Base
from app.models.staging import (
    DataQualityAuditLog,
    RawOrderRecord,
    StagingCustomer,
    StagingExperimentAssignment,
    StagingOrder,
    StagingRefund,
    StagingRider,
    StagingStore,
)
from app.services.cleaning import CleaningResult
from app.services.ingestion import RawDatasetBundle


def load_phase1_to_db(
    target_engine: Engine,
    bundle: RawDatasetBundle,
    cleaned: CleaningResult,
    summary: Dict[str, Any],
) -> Dict[str, int]:
    """
    Create raw/staging tables and perform an atomic, idempotent reload of Phase 1 data.
    Rerunning replaces staging and raw snapshot rows inside one transaction so no duplicates accrue.
    """
    Base.metadata.create_all(bind=target_engine)

    tables_to_clear = [
        StagingRefund.__tablename__,
        StagingOrder.__tablename__,
        StagingExperimentAssignment.__tablename__,
        StagingRider.__tablename__,
        StagingStore.__tablename__,
        StagingCustomer.__tablename__,
        RawOrderRecord.__tablename__,
    ]

    with target_engine.begin() as conn:
        for tbl in tables_to_clear:
            conn.execute(text(f"DELETE FROM {tbl}"))

        bundle.orders.to_sql(RawOrderRecord.__tablename__, conn, if_exists="append", index=False, chunksize=5000)

        cleaned.cleaned_customers[["customer_id", "city", "signup_date"]].to_sql(
            StagingCustomer.__tablename__, conn, if_exists="append", index=False, chunksize=5000
        )
        cleaned.cleaned_stores[["store_id", "city", "night_enabled"]].to_sql(
            StagingStore.__tablename__, conn, if_exists="append", index=False, chunksize=1000
        )
        cleaned.cleaned_riders[["rider_id", "city"]].to_sql(
            StagingRider.__tablename__, conn, if_exists="append", index=False, chunksize=1000
        )
        cleaned.cleaned_experiment_assignments[["customer_id", "experiment_group", "assigned_at"]].to_sql(
            StagingExperimentAssignment.__tablename__, conn, if_exists="append", index=False, chunksize=5000
        )

        order_cols = [
            "order_id", "customer_id", "store_id", "rider_id", "city", "city_raw",
            "created_at_raw", "created_at_ist", "order_date_ist", "hour_ist", "day_part",
            "is_since_launch", "source_system", "was_explicit_utc", "status",
            "is_delivered", "is_cancelled", "gmv", "discount", "delivery_fee",
            "promo_code", "promised_minutes", "delivered_minutes", "refund_count",
            "refund_amount_abs", "net_gmv",
        ]
        cleaned.cleaned_orders[order_cols].to_sql(
            StagingOrder.__tablename__, conn, if_exists="append", index=False, chunksize=5000
        )

        refund_cols = [
            "refund_id", "base_order_id", "customer_id", "store_id", "city",
            "created_at_raw", "created_at_ist", "refund_amount",
        ]
        if not cleaned.refunds.empty:
            cleaned.refunds[refund_cols].to_sql(
                StagingRefund.__tablename__, conn, if_exists="append", index=False, chunksize=5000
            )

        run_ts = datetime.now(timezone.utc)
        for step in cleaned.audit["counts_funnel"]:
            conn.execute(
                DataQualityAuditLog.__table__.insert().values(
                    run_timestamp_utc=run_ts,
                    stage=step["stage"],
                    rows_before=step["before"],
                    rows_affected=step["removed_or_separated"],
                    rows_after=step["after"],
                    details_json=json.dumps(summary.get("validation", {})),
                )
            )

    return {
        "raw_orders": int(len(bundle.orders)),
        "staging_customers": int(len(cleaned.cleaned_customers)),
        "staging_stores": int(len(cleaned.cleaned_stores)),
        "staging_riders": int(len(cleaned.cleaned_riders)),
        "staging_experiment_assignments": int(len(cleaned.cleaned_experiment_assignments)),
        "staging_orders": int(len(cleaned.cleaned_orders)),
        "staging_refunds": int(len(cleaned.refunds)),
    }
