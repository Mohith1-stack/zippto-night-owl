import json
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from app.services.cleaning import (
    detect_and_resolve_duplicates,
    normalize_cities,
    normalize_timestamps_to_ist,
    run_cleaning_pipeline,
)
from app.services.db_loader import load_phase1_to_db
from app.services.ingestion import IngestionError, RawDatasetBundle, ingest_raw_datasets
from app.services.validation import validate_dimensions_and_integrity


def _make_sample_orders() -> pd.DataFrame:
    return pd.DataFrame(
        [
            # 1. Exact duplicate pair (row 1 & row 2)
            {
                "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
                "city": "BLR", "created_at": "2026-09-28 00:00:00", "source_system": "app",
                "status": "DELIVERED", "gmv": 500.0, "discount": 0.0, "delivery_fee": 25.0,
                "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
            },
            {
                "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
                "city": "BLR", "created_at": "2026-09-28 00:00:00", "source_system": "app",
                "status": "DELIVERED", "gmv": 500.0, "discount": 0.0, "delivery_fee": 25.0,
                "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0, "is_test": False,
            },
            # 2. Cross-system conflicting raw duplicate (legacy_pos UTC == app IST, different city spelling)
            {
                "order_id": "O2", "customer_id": "C2", "store_id": "S2", "rider_id": "R2",
                "city": "Bombay", "created_at": "2026-09-27T18:30:00Z", "source_system": "legacy_pos",
                "status": "DELIVERED", "gmv": 600.0, "discount": 50.0, "delivery_fee": 0.0,
                "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 14.0, "is_test": False,
            },
            {
                "order_id": "O2", "customer_id": "C2", "store_id": "S2", "rider_id": "R2",
                "city": "mumbai", "created_at": "2026-09-28 00:00:00", "source_system": "app",
                "status": "DELIVERED", "gmv": 600.0, "discount": 50.0, "delivery_fee": 0.0,
                "promo_code": "NIGHT15", "promised_minutes": 15, "delivered_minutes": 14.0, "is_test": False,
            },
            # 3. Midnight & 04:00 boundary tests via UTC and IST
            # 2026-09-28 03:59:59 IST -> Night
            {
                "order_id": "O3_NIGHT_END", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
                "city": "bengaluru ", "created_at": "2026-09-28 03:59:59", "source_system": "app",
                "status": "DELIVERED", "gmv": 400.0, "discount": 0.0, "delivery_fee": 25.0,
                "promo_code": None, "promised_minutes": 15, "delivered_minutes": 10.0, "is_test": False,
            },
            # 2026-09-27T22:30:00Z == 2026-09-28 04:00:00 IST -> Day
            {
                "order_id": "O4_DAY_START", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
                "city": "Bangalore", "created_at": "2026-09-27T22:30:00Z", "source_system": "legacy_pos",
                "status": "DELIVERED", "gmv": 450.0, "discount": 0.0, "delivery_fee": 15.0,
                "promo_code": None, "promised_minutes": 10, "delivered_minutes": 9.0, "is_test": False,
            },
            # 4. Two partial refunds linked to O1 (tests multiple refunds support & non-delivered separation)
            {
                "order_id": "O1-R", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
                "city": "Bengaluru", "created_at": "2026-09-28 06:00:00", "source_system": "app",
                "status": "REFUNDED", "gmv": -100.0, "discount": 0.0, "delivery_fee": 0.0,
                "promo_code": None, "promised_minutes": 15, "delivered_minutes": None, "is_test": False,
            },
            # 5. QA Test order (must be excluded)
            {
                "order_id": "T1", "customer_id": "C_TEST_QA", "store_id": "S1", "rider_id": "R1",
                "city": "Bengaluru", "created_at": "2026-09-28 12:00:00", "source_system": "app",
                "status": "DELIVERED", "gmv": 100.0, "discount": 0.0, "delivery_fee": 15.0,
                "promo_code": None, "promised_minutes": 10, "delivered_minutes": 8.0, "is_test": True,
            },
            # 6. Cancelled order (retained in cleaned_orders with is_delivered=False, is_cancelled=True)
            {
                "order_id": "O5_CANCEL", "customer_id": "C3", "store_id": "S3", "rider_id": "R3",
                "city": "Hyd", "created_at": "2026-09-28 15:00:00", "source_system": "app",
                "status": "CANCELLED", "gmv": 300.0, "discount": 0.0, "delivery_fee": 15.0,
                "promo_code": None, "promised_minutes": 10, "delivered_minutes": None, "is_test": False,
            },
        ]
    )


def _make_dims():
    customers = pd.DataFrame([
        {"customer_id": "C1", "city": "Bengaluru", "signup_date": "2026-05-01"},
        {"customer_id": "C2", "city": "Mumbai", "signup_date": "2026-05-02"},
        {"customer_id": "C3", "city": "Hyderabad", "signup_date": "2026-05-03"},
    ])
    stores = pd.DataFrame([
        {"store_id": "S1", "city": "Bengaluru", "night_enabled": True},
        {"store_id": "S2", "city": "Mumbai", "night_enabled": True},
        {"store_id": "S3", "city": "Hyderabad", "night_enabled": True},
    ])
    riders = pd.DataFrame([
        {"rider_id": "R1", "city": "Bengaluru"},
        {"rider_id": "R2", "city": "Mumbai"},
        {"rider_id": "R3", "city": "Hyderabad"},
    ])
    exp = pd.DataFrame([
        {"customer_id": "C1", "experiment_group": "control", "assigned_at": "2026-09-28"},
        {"customer_id": "C2", "experiment_group": "free_delivery", "assigned_at": "2026-09-28"},
        {"customer_id": "C3", "experiment_group": "control", "assigned_at": "2026-09-28"},
    ])
    return customers, stores, riders, exp


def test_city_normalization_and_unknown_flag():
    df = pd.DataFrame({"city": ["BLR", "Bangalore", "bengaluru ", "Bombay", "mumbai", "Gurgaon", "Hyd", "Pune"]})
    norm, audit = normalize_cities(df)
    assert norm["city"].tolist() == [
        "Bengaluru", "Bengaluru", "Bengaluru", "Mumbai", "Mumbai", "Gurugram", "Hyderabad", "UNKNOWN"
    ]
    assert norm["is_unknown_city"].tolist() == [False, False, False, False, False, False, False, True]
    assert audit["unknown_city_rows"] == 1


def test_timestamp_utc_to_ist_and_boundaries():
    df = pd.DataFrame([
        {"created_at": "2026-09-27T18:29:59Z", "source_system": "legacy_pos"},  # 23:59:59 IST Sept 27 -> Day, pre-launch
        {"created_at": "2026-09-27T18:30:00Z", "source_system": "legacy_pos"},  # 00:00:00 IST Sept 28 -> Night, launch
        {"created_at": "2026-09-28 03:59:59", "source_system": "app"},          # 03:59:59 IST -> Night
        {"created_at": "2026-09-27T22:30:00Z", "source_system": "legacy_pos"},  # 04:00:00 IST -> Day
    ])
    out, audit = normalize_timestamps_to_ist(df)
    assert audit["explicit_utc_rows"] == 3
    assert audit["naive_ist_rows"] == 1
    assert out["hour_ist"].tolist() == [23, 0, 3, 4]
    assert out["day_part"].tolist() == ["Day", "Night", "Night", "Day"]
    assert out["is_since_launch"].tolist() == [False, True, True, True]


def test_duplicate_detection_and_conflicting_resolution():
    raw = _make_sample_orders()
    city_df, _ = normalize_cities(raw)
    ts_df, _ = normalize_timestamps_to_ist(city_df)
    dedup, audit = detect_and_resolve_duplicates(ts_df)

    assert audit["total_raw_rows"] == 9
    assert audit["unique_order_ids"] == 7
    assert audit["total_duplicate_rows_removed"] == 2
    assert audit["raw_conflicting_duplicate_order_ids"] == 1  # O2 differs in city/tz/source before norm
    assert audit["post_normalization_conflicting_order_ids"] == 0  # resolved cleanly after norm!
    # Deterministic retention keeps `app` over `legacy_pos` for O2
    o2_row = dedup[dedup["order_id"] == "O2"].iloc[0]
    assert o2_row["source_system"] == "app"
    assert o2_row["city"] == "Mumbai"


def test_refund_separation_test_and_cancelled_exclusion():
    raw = _make_sample_orders()
    customers, stores, riders, exp = _make_dims()
    res = run_cleaning_pipeline(raw, customers, stores, riders, exp)

    # Test order T1 excluded; Refund O1-R separated to refunds; O1, O2, O3, O4, O5 remain in cleaned_orders
    assert "T1" not in set(res.cleaned_orders["order_id"])
    assert "O1-R" not in set(res.cleaned_orders["order_id"])
    assert len(res.refunds) == 1
    assert res.refunds.iloc[0]["refund_amount"] == -100.0
    assert res.refunds.iloc[0]["base_order_id"] == "O1"

    o1 = res.cleaned_orders[res.cleaned_orders["order_id"] == "O1"].iloc[0]
    assert o1["refund_amount_abs"] == 100.0
    assert o1["net_gmv"] == 400.0

    # Delivered vs Cancelled separation
    delivered = res.cleaned_orders[res.cleaned_orders["is_delivered"]]
    cancelled = res.cleaned_orders[res.cleaned_orders["is_cancelled"]]
    assert len(delivered) == 4
    assert len(cancelled) == 1
    assert cancelled.iloc[0]["order_id"] == "O5_CANCEL"


def test_multiple_refunds_and_orphan_refund_detection():
    raw = _make_sample_orders()
    # Add second partial refund on O1 (O1-R2) + orphan refund on NONEXISTENT (ORPHAN-R)
    extra = pd.DataFrame([
        {
            "order_id": "O1-R2", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-28 07:00:00", "source_system": "app",
            "status": "REFUNDED", "gmv": -50.0, "discount": 0.0, "delivery_fee": 0.0,
            "promo_code": "NONE", "promised_minutes": 15, "delivered_minutes": 0.0, "is_test": False,
        },
        {
            "order_id": "ORPHAN-R", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-28 07:00:00", "source_system": "app",
            "status": "REFUNDED", "gmv": -75.0, "discount": 0.0, "delivery_fee": 0.0,
            "promo_code": "NONE", "promised_minutes": 15, "delivered_minutes": 0.0, "is_test": False,
        },
    ])
    extra.loc[:, "promo_code"] = None
    extra["delivered_minutes"] = float("nan")
    raw_multi = pd.concat([raw, extra], ignore_index=True)
    customers, stores, riders, exp = _make_dims()
    res = run_cleaning_pipeline(raw_multi, customers, stores, riders, exp)

    assert len(res.refunds) == 2
    assert res.audit["refunds"]["orders_with_multiple_refunds"] == 1
    o1 = res.cleaned_orders[res.cleaned_orders["order_id"] == "O1"].iloc[0]
    assert o1["refund_count"] == 2
    assert o1["refund_amount_abs"] == 150.0
    assert o1["net_gmv"] == 350.0

    assert len(res.unresolved_refunds) == 1
    assert res.unresolved_refunds.iloc[0]["base_order_id"] == "ORPHAN"


def test_referential_integrity_validation():
    raw = _make_sample_orders()
    customers, stores, riders, exp = _make_dims()
    res = run_cleaning_pipeline(raw, customers, stores, riders, exp)
    val = validate_dimensions_and_integrity(res)
    assert val["all_checks_passed"] is True

    # Break FK by dropping C3 from customers
    bad_cust = customers[customers["customer_id"] != "C3"].copy()
    res_bad = run_cleaning_pipeline(raw, bad_cust, stores, riders, exp)
    val_bad = validate_dimensions_and_integrity(res_bad)
    assert val_bad["all_checks_passed"] is False
    assert val_bad["referential_integrity_checks"]["orders_missing_customer"] == 1


def test_idempotent_database_ingestion():
    raw = _make_sample_orders()
    customers, stores, riders, exp = _make_dims()
    res = run_cleaning_pipeline(raw, customers, stores, riders, exp)
    val = validate_dimensions_and_integrity(res)

    bundle = RawDatasetBundle(
        raw_dir=Path("."),
        orders=raw,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=exp,
        cost_rider_by_hour=pd.DataFrame([{"hour": 0, "rider_cost_per_order": 58.0}]),
        cost_sheet={"gross_margin_on_goods": 0.22, "packaging_cost_per_order": 7.0, "night_store_cost_per_store_per_night_inr": 2300.0},
    )
    test_engine = create_engine("sqlite:///:memory:")

    counts_1 = load_phase1_to_db(test_engine, bundle, res, {"validation": val})
    counts_2 = load_phase1_to_db(test_engine, bundle, res, {"validation": val})
    assert counts_1 == counts_2

    with test_engine.connect() as conn:
        n_orders = conn.execute(text("SELECT COUNT(*) FROM staging_orders")).scalar_one()
        n_raw = conn.execute(text("SELECT COUNT(*) FROM raw_orders")).scalar_one()
        n_ref = conn.execute(text("SELECT COUNT(*) FROM staging_refunds")).scalar_one()
    assert n_orders == len(res.cleaned_orders)
    assert n_raw == len(raw)
    assert n_ref == len(res.refunds)


def test_ingestion_raises_on_missing_dir():
    with pytest.raises(IngestionError):
        ingest_raw_datasets(Path(__file__).resolve().parent / "nonexistent_raw_dir")
