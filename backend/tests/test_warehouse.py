from __future__ import annotations

import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError

from app.core.database import check_database_connection, engine as pg_engine
from app.services.migrations import apply_migrations
from app.services.warehouse_loader import load_warehouse
from app.services.warehouse_validation import validate_warehouse

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _make_sqlite_fk_engine():
    eng = create_engine("sqlite:///:memory:")

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return eng


def _build_mini_processed(base_dir: Path) -> tuple[Path, Path]:
    raw_dir = base_dir / "raw"
    proc_dir = base_dir / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame([
        {"hour": 0, "rider_cost_per_order": 58.0},
        {"hour": 1, "rider_cost_per_order": 58.0},
        {"hour": 2, "rider_cost_per_order": 58.0},
        {"hour": 3, "rider_cost_per_order": 58.0},
        {"hour": 12, "rider_cost_per_order": 34.0},
    ]).to_csv(raw_dir / "cost_rider_by_hour.csv", index=False)

    with (raw_dir / "cost_sheet.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "gross_margin_on_goods": 0.22,
                "packaging_cost_per_order": 7.0,
                "night_store_cost_per_store_per_night_inr": 2300.0,
                "notes": "Test cost sheet",
            },
            f,
        )

    pd.DataFrame([
        {"customer_id": "C1", "city": "Bengaluru", "city_raw": "BLR", "signup_date": "2026-06-01"},
        {"customer_id": "C2", "city": "Mumbai", "city_raw": "Bombay", "signup_date": "2026-06-02"},
    ]).to_csv(proc_dir / "cleaned_customers.csv", index=False)

    pd.DataFrame([
        {"store_id": "S_NIGHT_1", "city": "Bengaluru", "city_raw": "Bengaluru", "night_enabled": True},
        {"store_id": "S_NIGHT_2", "city": "Mumbai", "city_raw": "Mumbai", "night_enabled": True},
        {"store_id": "S_DAY_ONLY", "city": "Bengaluru", "city_raw": "Bengaluru", "night_enabled": False},
    ]).to_csv(proc_dir / "cleaned_stores.csv", index=False)

    pd.DataFrame([
        {"rider_id": "R1", "city": "Bengaluru", "city_raw": "Bengaluru"},
        {"rider_id": "R2", "city": "Mumbai", "city_raw": "Mumbai"},
    ]).to_csv(proc_dir / "cleaned_riders.csv", index=False)

    pd.DataFrame([
        {"customer_id": "C1", "experiment_group": "control", "assigned_at": "2026-09-28"},
        {"customer_id": "C2", "experiment_group": "free_delivery", "assigned_at": "2026-09-28"},
    ]).to_csv(proc_dir / "cleaned_experiment_assignments.csv", index=False)

    # S_NIGHT_2 gets 0 night orders on 2026-09-28 & 2026-09-29 -> tests zero-order store-nights!
    pd.DataFrame([
        {
            "order_id": "O_PRE_DAY", "customer_id": "C1", "store_id": "S_DAY_ONLY", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-09-20 12:00:00", "created_at_ist": "2026-09-20T12:00:00+05:30",
            "order_date_ist": "2026-09-20", "hour_ist": 12, "day_part": "Day", "is_since_launch": False,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
            "delivery_fee": 15.0, "promo_code": None, "promised_minutes": 10, "delivered_minutes": 9.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
        },
        {
            "order_id": "O_NIGHT_1", "customer_id": "C1", "store_id": "S_NIGHT_1", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "BLR",
            "created_at_raw": "2026-09-28 01:00:00", "created_at_ist": "2026-09-28T01:00:00+05:30",
            "order_date_ist": "2026-09-28", "hour_ist": 1, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 400.0, "discount": 0.0,
            "delivery_fee": 25.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 2, "refund_amount_abs": 150.0, "net_gmv": 250.0,
        },
        {
            "order_id": "O_POST_DAY", "customer_id": "C2", "store_id": "S_NIGHT_2", "rider_id": "R2",
            "city": "Mumbai", "city_raw": "Mumbai",
            "created_at_raw": "2026-09-29 12:00:00", "created_at_ist": "2026-09-29T12:00:00+05:30",
            "order_date_ist": "2026-09-29", "hour_ist": 12, "day_part": "Day", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 600.0, "discount": 50.0,
            "delivery_fee": 15.0, "promo_code": "SAVE15", "promised_minutes": 10, "delivered_minutes": 14.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 600.0,
        },
        {
            "order_id": "O_CANCEL", "customer_id": "C2", "store_id": "S_NIGHT_2", "rider_id": "R2",
            "city": "Mumbai", "city_raw": "Mumbai",
            "created_at_raw": "2026-09-29 02:00:00", "created_at_ist": "2026-09-29T02:00:00+05:30",
            "order_date_ist": "2026-09-29", "hour_ist": 2, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "CANCELLED",
            "is_delivered": False, "is_cancelled": True, "gmv": 300.0, "discount": 0.0,
            "delivery_fee": 0.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": None,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 300.0,
        },
    ]).to_csv(proc_dir / "cleaned_orders.csv", index=False)

    pd.DataFrame([
        {
            "refund_id": "O_NIGHT_1-R1", "base_order_id": "O_NIGHT_1", "customer_id": "C1",
            "store_id": "S_NIGHT_1", "city": "Bengaluru", "created_at_raw": "2026-09-28 07:00:00",
            "created_at_ist": "2026-09-28T07:00:00+05:30", "source_system": "app",
            "was_explicit_utc": False, "refund_amount": -100.0, "has_matching_delivered_order": True,
        },
        {
            "refund_id": "O_NIGHT_1-R2", "base_order_id": "O_NIGHT_1", "customer_id": "C1",
            "store_id": "S_NIGHT_1", "city": "Bengaluru", "created_at_raw": "2026-09-28 08:00:00",
            "created_at_ist": "2026-09-28T08:00:00+05:30", "source_system": "app",
            "was_explicit_utc": False, "refund_amount": -50.0, "has_matching_delivered_order": True,
        },
    ]).to_csv(proc_dir / "refunds.csv", index=False)

    with (proc_dir / "data_quality_summary.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "ingestion": {"files": {}},
                "cleaning": {
                    "counts_funnel": [
                        {"stage": "test_stage", "before": 4, "removed_or_separated": 0, "after": 4}
                    ]
                },
                "validation": {"all_checks_passed": True},
            },
            f,
        )

    return raw_dir, proc_dir


def test_schema_constraints_pk_fk_and_check():
    eng = _make_sqlite_fk_engine()
    apply_migrations(eng)

    with eng.begin() as conn:
        conn.execute(text("INSERT INTO dim_customers VALUES ('C1', 'Bengaluru', '2026-06-01')"))
        conn.execute(text("INSERT INTO dim_stores VALUES ('S1', 'Bengaluru', 1)"))
        conn.execute(text("INSERT INTO dim_riders VALUES ('R1', 'Bengaluru')"))
        conn.execute(text("INSERT INTO dim_date VALUES ('2026-09-28', 2026, 9, 28, 0, 'Monday', 0, 9, 1)"))
        conn.execute(text("INSERT INTO dim_hour VALUES (0, '00:00-00:59', 'Night', '00:00-00:59 (Night)')"))

    # Duplicate PK must fail
    with pytest.raises(IntegrityError):
        with eng.begin() as conn:
            conn.execute(text("INSERT INTO dim_customers VALUES ('C1', 'Mumbai', '2026-06-01')"))

    # Unknown city CHECK constraint must fail
    with pytest.raises(IntegrityError):
        with eng.begin() as conn:
            conn.execute(text("INSERT INTO dim_customers VALUES ('C9', 'Pune', '2026-06-01')"))

    # Missing customer FK on fact_orders must fail
    with pytest.raises(IntegrityError):
        with eng.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO fact_orders (
                        order_id, customer_id, store_id, rider_id, order_date, hour_key,
                        city, created_at_raw, created_at_ist, source_system, was_explicit_utc,
                        is_test, status, gmv, discount, delivery_fee, promo_code,
                        promised_minutes, delivered_minutes, is_on_time, is_since_launch,
                        day_part, hour_band
                    ) VALUES (
                        'O_BAD', 'C_MISSING', 'S1', 'R1', '2026-09-28', 0,
                        'Bengaluru', '2026-09-28 00:10:00', '2026-09-28T00:10:00+05:30', 'app', 0,
                        0, 'DELIVERED', 100.0, 0.0, 25.0, NULL,
                        15, 10, 1, 1, 'Night', '00:00-00:59 (Night)'
                    )
                    """
                )
            )


def test_warehouse_load_idempotency_cost_coverage_and_views():
    scratch_root = Path(__file__).resolve().parents[1] / ".pytest_warehouse_tmp"
    try:
        raw_dir, proc_dir = _build_mini_processed(scratch_root)
        eng = _make_sqlite_fk_engine()
        apply_migrations(eng)

        res1 = load_warehouse(eng, raw_dir, proc_dir)
        res2 = load_warehouse(eng, raw_dir, proc_dir)

        # Idempotency: second run inserts 0 rows and skips all existing rows
        assert res1["tables"]["fact_orders"]["inserted"] == 4
        assert res2["tables"]["fact_orders"]["inserted"] == 0
        assert res2["tables"]["fact_orders"]["skipped"] == 4
        assert res2["tables"]["fact_refunds"]["inserted"] == 0

        # Zero-order store-nights covered: 2 night-enabled stores x 2 post-launch dates (Sept 28-29) = 4 rows
        # S_DAY_ONLY must NOT appear; S_NIGHT_2 has 0 delivered night orders on both dates
        assert res1["store_night_coverage"]["eligible_stores"] == 2
        assert res1["store_night_coverage"]["post_launch_nights"] == 2
        assert res1["store_night_coverage"]["expected_store_nights"] == 4
        assert res1["store_night_coverage"]["zero_order_store_nights"] == 3

        val = validate_warehouse(
            eng,
            expected_counts={
                "fact_orders": 4,
                "delivered_orders": 3,
                "fact_refunds": 2,
                "dim_customers": 2,
                "dim_stores": 3,
                "dim_riders": 2,
                "fact_experiment_assignments": 2,
                "fact_store_night_costs": 4,
                "vw_delivered_orders": 3,
            },
        )
        assert val["all_checks_passed"] is True

        # Verify view aggregations (multiple refunds aggregated on O_NIGHT_1, cancelled excluded from vw_delivered_orders)
        with eng.connect() as conn:
            o_night = conn.execute(
                text("SELECT refund_count, refund_amount_abs, net_gmv FROM vw_delivered_orders WHERE order_id = 'O_NIGHT_1'")
            ).fetchone()
            assert tuple(o_night) == (2, 150.0, 250.0)

            daytime = conn.execute(
                text(
                    "SELECT pre_launch_day_orders, post_launch_day_orders, post_launch_night_orders "
                    "FROM vw_customer_daytime_behaviour WHERE customer_id = 'C1'"
                )
            ).fetchone()
            assert tuple(daytime) == (1, 0, 1)
    finally:
        shutil.rmtree(scratch_root, ignore_errors=True)


def test_full_dataset_warehouse_reconciliation():
    """
    Reconcile all Phase 1 cleaned CSVs against the normalized warehouse schema.
    Uses live PostgreSQL when available, otherwise verifies against an in-memory FK-enforced relational DB.
    """
    raw_dir = PROJECT_ROOT / "data" / "raw"
    proc_dir = PROJECT_ROOT / "data" / "processed"
    assert (proc_dir / "cleaned_orders.csv").exists()

    pg_status, _ = check_database_connection()
    target_engine = pg_engine if pg_status == "connected" else _make_sqlite_fk_engine()

    apply_migrations(target_engine)
    load_res = load_warehouse(target_engine, raw_dir, proc_dir, chunk_size=50000)
    assert load_res["store_night_coverage"]["expected_store_nights"] == 896

    val = validate_warehouse(
        target_engine,
        expected_counts={
            "fact_orders": 325642,
            "delivered_orders": 316981,
            "fact_refunds": 10005,
            "dim_customers": 42000,
            "dim_stores": 28,
            "dim_riders": 240,
            "fact_experiment_assignments": 42000,
            "fact_store_night_costs": 896,
            "vw_delivered_orders": 316981,
        },
    )
    assert val["all_checks_passed"] is True
