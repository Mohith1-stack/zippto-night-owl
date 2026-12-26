from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import check_database_connection, engine as pg_engine, get_db
from app.main import app
from app.services.migrations import apply_migrations
from app.services.question_answers import (
    compute_all_12_questions,
    verify_sql_vs_pandas_reconciliation,
)
from app.services.unit_economics import compute_unit_economics
from app.services.warehouse_loader import load_warehouse

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _make_sqlite_fk_engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return eng


def _build_synthetic_dataset(base_dir: Path) -> tuple[Path, Path]:
    raw_dir = base_dir / "raw"
    proc_dir = base_dir / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    # Raw orders with 1 duplicate, 1 UTC row, 1 test row, 1 cancelled, 1 refund (+6h lag)
    raw_orders = pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "BLR", "created_at": "2026-09-27T19:00:00Z", "source_system": "legacy_pos",
            "status": "DELIVERED", "gmv": 500.0, "discount": 50.0, "delivery_fee": 25.0,
            "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
        },
        # Duplicate of O1
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-28 00:30:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 500.0, "discount": 50.0, "delivery_fee": 25.0,
            "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
        },
        {
            "order_id": "O2", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-29 01:15:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 400.0, "discount": 0.0, "delivery_fee": 0.0,
            "promo_code": None, "promised_minutes": 15, "delivered_minutes": 18.0, "is_test": False,
        },
        {
            "order_id": "O3_DAY", "customer_id": "C2", "store_id": "S_MUM_D", "rider_id": "R2",
            "city": "Mumbai", "created_at": "2026-09-29 14:00:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 1000.0, "discount": 0.0, "delivery_fee": 15.0,
            "promo_code": None, "promised_minutes": 10, "delivered_minutes": 10.0, "is_test": False,
        },
        # Refund of O1 stamped 6h later (06:30 IST = Day, must belong to O1 Night!)
        {
            "order_id": "O1-R", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-28 06:30:00", "source_system": "app",
            "status": "REFUNDED", "gmv": -100.0, "discount": 0.0, "delivery_fee": 0.0,
            "promo_code": None, "promised_minutes": 15, "delivered_minutes": None, "is_test": False,
        },
    ])
    raw_orders.to_csv(raw_dir / "orders.csv", index=False)

    pd.DataFrame([
        {"hour": 0, "rider_cost_per_order": 58.0},
        {"hour": 1, "rider_cost_per_order": 58.0},
        {"hour": 14, "rider_cost_per_order": 34.0},
    ]).to_csv(raw_dir / "cost_rider_by_hour.csv", index=False)

    with (raw_dir / "cost_sheet.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "gross_margin_on_goods": 0.22,
                "packaging_cost_per_order": 7.0,
                "night_store_cost_per_store_per_night_inr": 2300.0,
                "notes": "Net revenue = 22% of (GMV - discount) + delivery fee.",
            },
            f,
        )

    pd.DataFrame([
        {"customer_id": "C1", "city": "Bengaluru", "city_raw": "Bengaluru", "signup_date": "2026-05-01"},
        {"customer_id": "C2", "city": "Mumbai", "city_raw": "Mumbai", "signup_date": "2026-05-02"},
        {"customer_id": "C3_ZERO", "city": "Mumbai", "city_raw": "Mumbai", "signup_date": "2026-05-03"},
    ]).to_csv(proc_dir / "cleaned_customers.csv", index=False)

    # 2 night-enabled stores across 2 nights (Sept 28 & 29) -> 4 store-nights (2 with 0 orders!)
    pd.DataFrame([
        {"store_id": "S_BLR_N", "city": "Bengaluru", "city_raw": "Bengaluru", "night_enabled": True},
        {"store_id": "S_MUM_N", "city": "Mumbai", "city_raw": "Mumbai", "night_enabled": True},
        {"store_id": "S_MUM_D", "city": "Mumbai", "city_raw": "Mumbai", "night_enabled": False},
    ]).to_csv(proc_dir / "cleaned_stores.csv", index=False)

    pd.DataFrame([
        {"rider_id": "R1", "city": "Bengaluru", "city_raw": "Bengaluru"},
        {"rider_id": "R2", "city": "Mumbai", "city_raw": "Mumbai"},
    ]).to_csv(proc_dir / "cleaned_riders.csv", index=False)

    pd.DataFrame([
        {"customer_id": "C1", "experiment_group": "control", "assigned_at": "2026-09-28"},
        {"customer_id": "C2", "experiment_group": "free_delivery", "assigned_at": "2026-09-28"},
        {"customer_id": "C3_ZERO", "experiment_group": "free_delivery", "assigned_at": "2026-09-28"},
    ]).to_csv(proc_dir / "cleaned_experiment_assignments.csv", index=False)

    pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-09-28 00:30:00", "created_at_ist": "2026-09-28T00:30:00+05:30",
            "order_date_ist": "2026-09-28", "hour_ist": 0, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 50.0,
            "delivery_fee": 25.0, "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 1, "refund_amount_abs": 100.0, "net_gmv": 400.0,
        },
        {
            "order_id": "O2", "customer_id": "C1", "store_id": "S_BLR_N", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-09-29 01:15:00", "created_at_ist": "2026-09-29T01:15:00+05:30",
            "order_date_ist": "2026-09-29", "hour_ist": 1, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 400.0, "discount": 0.0,
            "delivery_fee": 0.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": 18.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 400.0,
        },
        {
            "order_id": "O3_DAY", "customer_id": "C2", "store_id": "S_MUM_D", "rider_id": "R2",
            "city": "Mumbai", "city_raw": "Mumbai",
            "created_at_raw": "2026-09-29 14:00:00", "created_at_ist": "2026-09-29T14:00:00+05:30",
            "order_date_ist": "2026-09-29", "hour_ist": 14, "day_part": "Day", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 1000.0, "discount": 0.0,
            "delivery_fee": 15.0, "promo_code": None, "promised_minutes": 10, "delivered_minutes": 10.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 1000.0,
        },
    ]).to_csv(proc_dir / "cleaned_orders.csv", index=False)

    pd.DataFrame([
        {
            "refund_id": "O1-R", "base_order_id": "O1", "customer_id": "C1",
            "store_id": "S_BLR_N", "city": "Bengaluru", "created_at_raw": "2026-09-28 06:30:00",
            "created_at_ist": "2026-09-28T06:30:00+05:30", "source_system": "app",
            "was_explicit_utc": False, "refund_amount": -100.0, "has_matching_delivered_order": True,
        }
    ]).to_csv(proc_dir / "refunds.csv", index=False)

    with (proc_dir / "data_quality_summary.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "ingestion": {"files": {}},
                "cleaning": {
                    "counts_funnel": [
                        {"stage": "Duplicate order_id removal", "before": 5, "removed_or_separated": 1, "after": 4}
                    ]
                },
                "validation": {"all_checks_passed": True},
            },
            f,
        )

    return raw_dir, proc_dir


def test_unit_economics_and_12_questions_synthetic_with_zero_order_nights():
    scratch = Path(__file__).resolve().parents[1] / ".pytest_phase3_tmp"
    try:
        raw_dir, proc_dir = _build_synthetic_dataset(scratch)
        eng = _make_sqlite_fk_engine()
        apply_migrations(eng)
        load_warehouse(eng, raw_dir, proc_dir)
        SessionTest = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        with SessionTest() as db:
            ue = compute_unit_economics(db)
            # 2 night-enabled stores x 2 nights = 4 store-nights x 2300 = 9200.0
            assert ue["reconciliation"]["total_eligible_store_night_cost"] == 9200.0
            assert ue["reconciliation"]["sum_city_night_store_cost"] == 9200.0
            assert ue["reconciliation"]["sum_hour_band_night_store_cost"] == 9200.0
            assert ue["reconciliation"]["reconciled"] is True

            # Verify Night Net Revenue: O1 = 0.22*(500-50)+25 = 124; O2 = 0.22*400+0 = 88 -> total 212
            night_row = [x for x in ue["day_vs_night"] if x["segment"] == "Night"][0]
            assert night_row["net_revenue"] == 212.0
            assert night_row["rider_costs"] == 116.0  # 58 * 2
            assert night_row["packaging_costs"] == 14.0  # 7 * 2
            assert night_row["night_store_costs"] == 9200.0
            assert night_row["contribution_margin"] == round(212.0 - 116.0 - 14.0 - 9200.0, 2)

            # Day gets 0 night store cost: O3 = 0.22*1000 + 15 = 235 - 34 - 7 = 194
            day_row = [x for x in ue["day_vs_night"] if x["segment"] == "Day"][0]
            assert day_row["night_store_costs"] == 0.0
            assert day_row["contribution_margin"] == 194.0

            # Verify 12 questions & endpoints
            qs = {q["question_number"]: q for q in compute_all_12_questions(db)}
            assert qs[1]["data"][0]["delivered_orders_all_16_weeks"] == 3
            # Q2 Net GMV: Mumbai 1000, Bengaluru (500+400-100)=800
            assert qs[2]["data"][0]["city"] == "Mumbai"
            assert float(qs[2]["data"][0]["net_gmv"]) == 1000.0
            assert float(qs[2]["data"][1]["net_gmv"]) == 800.0
            # Q5 On-time: Night = 1/2 = 50%, Day = 1/1 = 100%
            q5_map = {r["day_part"]: float(r["on_time_pct"]) for r in qs[5]["data"]}
            assert q5_map["Night"] == 50.0
            assert q5_map["Day"] == 100.0
            # Q8 Repeat rate: C1 placed 2 night orders -> 1/1 = 100%
            assert float(qs[8]["data"][0]["night_repeat_rate_pct"]) == 100.0
            # Q9 Refund rate: O1-R (100) must classify under Night (100/900 = 11.11%), NOT Day!
            q9_map = {r["day_part"]: float(r["refund_rate_pct"]) for r in qs[9]["data"]}
            assert q9_map["Night"] == 11.11
            assert q9_map["Day"] == 0.0
            # Q10 & Q11 from raw_orders
            assert qs[10]["data"][0]["duplicate_rows_removed"] == 1
            assert qs[11]["data"][0]["explicit_utc_raw_rows"] == 1
            # Q12 experiment denominator includes C3_ZERO (0 night orders in free_delivery)
            q12_map = {r["experiment_group"]: r for r in qs[12]["data"]}
            assert q12_map["control"]["assigned_users"] == 1
            assert q12_map["control"]["night_delivered_orders"] == 2
            assert q12_map["free_delivery"]["assigned_users"] == 2
            assert q12_map["free_delivery"]["night_delivered_orders"] == 0

        # Test FastAPI analytics endpoints via dependency override
        def _override_db():
            with SessionTest() as s:
                yield s

        app.dependency_overrides[get_db] = _override_db
        try:
            client = TestClient(app)
            for ep in [
                "/api/analytics/overview",
                "/api/analytics/overview?city=Bengaluru&start_date=2026-09-28&end_date=2026-09-30",
                "/api/analytics/cities",
                "/api/analytics/night-day",
                "/api/analytics/hourly",
                "/api/analytics/unit-economics",
                "/api/analytics/questions",
                "/api/analytics/data-quality",
            ]:
                r = client.get(ep)
                assert r.status_code == 200, f"{ep} failed: {r.text}"

            bad = client.get("/api/analytics/overview?start_date=2026-10-10&end_date=2026-09-28")
            assert bad.status_code == 422
        finally:
            app.dependency_overrides.clear()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def test_full_dataset_sql_vs_pandas_reconciliation():
    """Verify every single Q1-Q12 and Unit Economics total reconciles 100% between SQL and Pandas on the full dataset."""
    raw_dir = PROJECT_ROOT / "data" / "raw"
    proc_dir = PROJECT_ROOT / "data" / "processed"

    pg_status, _ = check_database_connection()
    target_engine = pg_engine if pg_status == "connected" else _make_sqlite_fk_engine()
    apply_migrations(target_engine)
    load_warehouse(target_engine, raw_dir, proc_dir, chunk_size=50000)

    SessionLocalTest = sessionmaker(autocommit=False, autoflush=False, bind=target_engine)
    with SessionLocalTest() as db:
        recon = verify_sql_vs_pandas_reconciliation(db, proc_dir, raw_dir)
        assert recon["all_reconciled"] is True, recon["checks"]
        ue = compute_unit_economics(db)
        assert ue["reconciliation"]["reconciled"] is True
