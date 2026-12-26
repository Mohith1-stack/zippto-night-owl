from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.main import app
from app.services.experiment import (
    apply_holm_bonferroni,
    bootstrap_diff_means,
    get_experiment_margin,
    get_experiment_summary,
    get_randomization_audit,
    get_weekly_novelty_analysis,
)
from app.services.migrations import apply_migrations
from app.services.warehouse_loader import load_warehouse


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


def _build_exp_dataset(base_dir: Path) -> tuple[Path, Path]:
    raw_dir = base_dir / "raw"
    proc_dir = base_dir / "processed"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame([
        {"hour": 0, "rider_cost_per_order": 58.0},
        {"hour": 1, "rider_cost_per_order": 58.0},
    ]).to_csv(raw_dir / "cost_rider_by_hour.csv", index=False)

    with (raw_dir / "cost_sheet.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "gross_margin_on_goods": 0.22,
                "packaging_cost_per_order": 7.0,
                "night_store_cost_per_store_per_night_inr": 2300.0,
                "notes": "Net revenue = 22%*(GMV-discount)+delivery_fee",
            },
            f,
        )

    # 20 users (10 control, 10 free_delivery) including zero-order users
    custs = []
    exps = []
    for i in range(1, 21):
        cid = f"C{i:02d}"
        grp = "free_delivery" if i <= 10 else "control"
        custs.append({"customer_id": cid, "city": "Bengaluru", "city_raw": "Bengaluru", "signup_date": "2026-06-01"})
        exps.append({"customer_id": cid, "experiment_group": grp, "assigned_at": "2026-09-28"})

    pd.DataFrame(custs).to_csv(proc_dir / "cleaned_customers.csv", index=False)
    pd.DataFrame(exps).to_csv(proc_dir / "cleaned_experiment_assignments.csv", index=False)
    pd.DataFrame([{"store_id": "S1", "city": "Bengaluru", "city_raw": "Bengaluru", "night_enabled": True}]).to_csv(
        proc_dir / "cleaned_stores.csv", index=False
    )
    pd.DataFrame([{"rider_id": "R1", "city": "Bengaluru", "city_raw": "Bengaluru"}]).to_csv(
        proc_dir / "cleaned_riders.csv", index=False
    )

    # Orders across 8 weeks: treatment gets stronger lift in Week 1, fades by Week 8
    orders = []
    oid = 1
    # Pre-launch Day order for baseline balance
    orders.append({
        "order_id": f"O{oid}", "customer_id": "C01", "store_id": "S1", "rider_id": "R1",
        "city": "Bengaluru", "city_raw": "Bengaluru",
        "created_at_raw": "2026-09-20 01:00:00", "created_at_ist": "2026-09-20T01:00:00+05:30",
        "order_date_ist": "2026-09-20", "hour_ist": 1, "day_part": "Day", "is_since_launch": False,
        "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
        "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
        "delivery_fee": 15.0, "promo_code": None, "promised_minutes": 10, "delivered_minutes": 9.0,
        "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
    })
    oid += 1

    # Week 1 (2026-09-28): 6 treatment users order, 2 control users order
    for cid in ["C01", "C02", "C03", "C04", "C05", "C06"]:
        orders.append({
            "order_id": f"O{oid}", "customer_id": cid, "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-09-28 00:30:00", "created_at_ist": "2026-09-28T00:30:00+05:30",
            "order_date_ist": "2026-09-28", "hour_ist": 0, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
            "delivery_fee": 0.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
        })
        oid += 1
    for cid in ["C11", "C12"]:
        orders.append({
            "order_id": f"O{oid}", "customer_id": cid, "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-09-28 01:00:00", "created_at_ist": "2026-09-28T01:00:00+05:30",
            "order_date_ist": "2026-09-28", "hour_ist": 1, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
            "delivery_fee": 25.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
        })
        oid += 1

    # Week 8 (2026-11-16): 2 treatment vs 2 control (plus 1 non-compliant control with fee=0)
    for cid in ["C01", "C02"]:
        orders.append({
            "order_id": f"O{oid}", "customer_id": cid, "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-11-16 00:30:00", "created_at_ist": "2026-11-16T00:30:00+05:30",
            "order_date_ist": "2026-11-16", "hour_ist": 0, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
            "delivery_fee": 0.0, "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
        })
        oid += 1
    for idx, cid in enumerate(["C11", "C12"]):
        orders.append({
            "order_id": f"O{oid}", "customer_id": cid, "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "city_raw": "Bengaluru",
            "created_at_raw": "2026-11-16 01:00:00", "created_at_ist": "2026-11-16T01:00:00+05:30",
            "order_date_ist": "2026-11-16", "hour_ist": 1, "day_part": "Night", "is_since_launch": True,
            "source_system": "app", "was_explicit_utc": False, "status": "DELIVERED",
            "is_delivered": True, "is_cancelled": False, "gmv": 500.0, "discount": 0.0,
            "delivery_fee": 0.0 if idx == 1 else 25.0,
            "promo_code": None, "promised_minutes": 15, "delivered_minutes": 12.0,
            "refund_count": 0, "refund_amount_abs": 0.0, "net_gmv": 500.0,
        })
        oid += 1

    pd.DataFrame(orders).to_csv(proc_dir / "cleaned_orders.csv", index=False)
    pd.DataFrame(columns=[
        "refund_id", "base_order_id", "customer_id", "store_id", "city",
        "created_at_raw", "created_at_ist", "source_system", "was_explicit_utc",
        "refund_amount", "has_matching_delivered_order",
    ]).to_csv(proc_dir / "refunds.csv", index=False)
    with (proc_dir / "data_quality_summary.json").open("w", encoding="utf-8") as f:
        json.dump({"ingestion": {"files": {}}, "cleaning": {"counts_funnel": []}}, f)
    return raw_dir, proc_dir


def test_bootstrap_reproducibility_and_ci_validity():
    xt = np.array([1.0, 2.0, 0.0, 3.0, 1.0, 0.0, 2.0, 1.0])
    xc = np.array([0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0])
    b1 = bootstrap_diff_means(xt, xc, n_resamples=1000, seed=42)
    b2 = bootstrap_diff_means(xt, xc, n_resamples=1000, seed=42)
    assert b1 == b2
    assert b1["ci_95_low"] <= b1["abs_diff"] <= b1["ci_95_high"]


def test_holm_bonferroni_monotonicity():
    adj = apply_holm_bonferroni({"m1": 0.001, "m2": 0.03, "m3": 0.4})
    assert adj["m1"] == 0.003
    assert adj["m2"] == 0.06
    assert adj["m3"] == 0.4


def test_experiment_pipeline_and_api_endpoints():
    scratch = Path(__file__).resolve().parents[1] / ".pytest_phase4_tmp"
    try:
        raw_dir, proc_dir = _build_exp_dataset(scratch)
        eng = _make_sqlite_fk_engine()
        apply_migrations(eng)
        load_warehouse(eng, raw_dir, proc_dir)
        SessionTest = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        with SessionTest() as db:
            rand = get_randomization_audit(db)
            assert rand["total_assigned_users"] == 20
            assert rand["duplicate_assignments"] == 0
            assert rand["treatment_users"] == 10
            assert rand["control_users"] == 10

            exp = get_experiment_summary(db, n_resamples=500, seed=42)
            # Zero-order users included in denominator (10 vs 10)
            assert exp["population"]["treatment_users"] == 10
            assert exp["population"]["control_users"] == 10
            assert exp["primary_outcome"]["treatment_total_orders"] == 8
            assert exp["primary_outcome"]["control_total_orders"] == 4
            assert exp["primary_outcome"]["treatment_mean"] == 0.8
            assert exp["primary_outcome"]["control_mean"] == 0.4

            # Conversion: 6/10 = 60% vs 2/10 = 20%
            conv = exp["secondary_outcomes"]["conversion"]
            assert conv["treatment_converters"] == 6
            assert conv["control_converters"] == 2
            assert conv["ci_95_newcombe_low_pp"] <= conv["abs_diff_pp"] <= conv["ci_95_newcombe_high_pp"]

            # Fixed store cost counted ONCE at company level (50 nights Sept 28..Nov 16 x 2300 = 115,000)
            m = get_experiment_margin(db, n_resamples=500, seed=42)
            comp = m["company_wide_night_totals"]
            assert comp["total_fixed_store_night_cost_counted_once"] == 50 * 2300.0
            assert comp["company_fully_loaded_night_cm"] == round(
                comp["total_variable_cm"] - comp["total_fixed_store_night_cost_counted_once"], 2
            )

            # Compliance check detects the 1 unexpected control fee=0
            assert exp["compliance"]["treatment_waived_zero_fee"] == 8
            assert exp["compliance"]["control_unexpected_zero_fee"] == 1

            # Weekly novelty & Treatment x Week model across 8 windows
            wk = get_weekly_novelty_analysis(db)
            assert len(wk["weekly_effects"]) == 8
            assert wk["weekly_effects"][0]["treatment_orders"] == 6
            assert wk["weekly_effects"][7]["treatment_orders"] == 2
            assert wk["linear_decay_model_clustered"]["treat_x_week_slope"] < 0

        def _override_db():
            with SessionTest() as s:
                yield s

        app.dependency_overrides[get_db] = _override_db
        try:
            client = TestClient(app)
            for ep in [
                "/api/analytics/experiment?n_resamples=300",
                "/api/analytics/experiment/randomization",
                "/api/analytics/experiment/weekly",
                "/api/analytics/experiment/margin?n_resamples=300",
            ]:
                r = client.get(ep)
                assert r.status_code == 200, f"{ep} failed: {r.text}"
        finally:
            app.dependency_overrides.clear()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
