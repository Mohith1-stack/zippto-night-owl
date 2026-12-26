from datetime import date, datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.main import app as fastapi_app
from app.models.warehouse import FactPackagingCost  # noqa: F401
from app.services.customer_intelligence import (
    get_customer_cohorts,
    get_customer_overlap,
    get_customer_rfm,
    get_customer_segments,
)
from app.services.forecasting import (
    _build_daily_city_series,
    generate_night_forecast,
    get_forecast_cities_breakdown,
    run_rolling_origin_backtest,
)

client = TestClient(fastapi_app)


def _create_synthetic_phase6_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    for i, c in enumerate(cities, start=1):
        db.execute(
            text("INSERT INTO dim_stores (store_id, city, night_enabled) VALUES (:sid, :c, TRUE)"),
            {"sid": f"ST{i}", "c": c},
        )
        db.execute(
            text("INSERT INTO dim_riders (rider_id, city) VALUES (:rid, :c)"),
            {"rid": f"R{i}", "c": c},
        )

    # 8 customers (including 2 zero-order users C7, C8)
    for i in range(1, 9):
        db.execute(
            text("INSERT INTO dim_customers (customer_id, city, signup_date) VALUES (:cid, :c, '2026-07-01')"),
            {"cid": f"C{i}", "c": cities[(i - 1) % 4]},
        )

    db.execute(
        text(
            "INSERT INTO dim_hour (hour_key, hour_label, day_part, hour_band) "
            "VALUES (1, '01:00', 'Night', '01:00-01:59 (Night)')"
        )
    )
    db.execute(
        text(
            "INSERT INTO dim_hour (hour_key, hour_label, day_part, hour_band) "
            "VALUES (14, '14:00', 'Day', '10:00-16:59 (Midday)')"
        )
    )
    db.execute(text("INSERT INTO fact_rider_hourly_costs (hour_key, rider_cost_per_order) VALUES (1, 58.0)"))
    db.execute(text("INSERT INTO fact_rider_hourly_costs (hour_key, rider_cost_per_order) VALUES (14, 35.0)"))

    # Dates: 14 pre-launch days + 42 post-launch days (2026-09-28 .. 2026-11-08)
    start_d = date(2026, 9, 14)
    for offset in range(56):
        d = start_d + timedelta(days=offset)
        wk = ((d - date(2026, 8, 3)).days // 7) + 1
        is_post = d >= date(2026, 9, 28)
        db.execute(
            text(
                "INSERT INTO dim_date (date_key, year, month, day, day_of_week, day_name, is_weekend, week_num, is_since_launch) "
                "VALUES (:dk, :yr, :mo, :dy, :dow, :dn, :isw, :wk, :isp)"
            ),
            {
                "dk": d,
                "yr": d.year,
                "mo": d.month,
                "dy": d.day,
                "dow": d.weekday(),
                "dn": d.strftime("%A"),
                "isw": d.weekday() >= 5,
                "wk": wk,
                "isp": is_post,
            },
        )

    db.execute(
        text(
            "INSERT INTO fact_packaging_costs (cost_id, effective_from, gross_margin_on_goods, packaging_cost_per_order, night_store_cost_per_store_per_night_inr, notes) "
            "VALUES (1, '2026-09-14', 0.22, 7.0, 2300.0, 'synthetic test')"
        )
    )

    oid = 1
    # Inject pre-launch "Night" orders (< 2026-09-28) to prove pre-launch exclusion
    for d_off in range(7):
        d = date(2026, 9, 14) + timedelta(days=d_off)
        for _ in range(50):
            db.execute(
                text(
                    "INSERT INTO fact_orders (order_id, customer_id, store_id, rider_id, order_date, hour_key, city, "
                    "created_at_raw, created_at_ist, source_system, was_explicit_utc, is_test, status, gmv, discount, delivery_fee, "
                    "promised_minutes, is_since_launch, day_part, hour_band) "
                    "VALUES (:oid, 'C1', 'ST1', 'R1', :od, 1, 'Bengaluru', :raw, :ist, 'app', FALSE, FALSE, 'DELIVERED', 500, 0, 0, "
                    "15, FALSE, 'Night', '01:00-01:59 (Night)')"
                ),
                {"oid": f"PRE_{oid}", "raw": str(d), "ist": datetime.combine(d, datetime.min.time()), "od": d},
            )
            oid += 1

    # Post-launch 42 days (omit day_off=5 for Bengaluru to verify calendar zero-fill)
    for d_off in range(42):
        d = date(2026, 9, 28) + timedelta(days=d_off)
        for c_idx, c in enumerate(cities):
            if d_off == 5 and c == "Bengaluru":
                continue
            for k in range(3 + c_idx):
                cid = f"C{(k % 4) + 1}"  # C1..C4 place night orders
                db.execute(
                    text(
                        "INSERT INTO fact_orders (order_id, customer_id, store_id, rider_id, order_date, hour_key, city, "
                        "created_at_raw, created_at_ist, source_system, was_explicit_utc, is_test, status, gmv, discount, delivery_fee, "
                        "promised_minutes, is_since_launch, day_part, hour_band) "
                        "VALUES (:oid, :cid, :sid, :rid, :od, 1, :c, :raw, :ist, 'app', FALSE, FALSE, 'DELIVERED', 450, 20, 25, "
                        "15, TRUE, 'Night', '01:00-01:59 (Night)')"
                    ),
                    {
                        "oid": f"POSTN_{oid}",
                        "raw": str(d),
                        "ist": datetime.combine(d, datetime.min.time()),
                        "od": d,
                        "cid": cid,
                        "sid": f"ST{c_idx + 1}",
                        "rid": f"R{c_idx + 1}",
                        "c": c,
                    },
                )
                oid += 1
        # Day orders for C3, C4 (night-and-day) and C5, C6 (day-only)
        for cid in ["C3", "C4", "C5", "C6"]:
            db.execute(
                text(
                    "INSERT INTO fact_orders (order_id, customer_id, store_id, rider_id, order_date, hour_key, city, "
                    "created_at_raw, created_at_ist, source_system, was_explicit_utc, is_test, status, gmv, discount, delivery_fee, "
                    "promised_minutes, is_since_launch, day_part, hour_band) "
                    "VALUES (:oid, :cid, 'ST1', 'R1', :od, 14, 'Bengaluru', :raw, :ist, 'app', FALSE, FALSE, 'DELIVERED', 600, 0, 25, "
                    "15, TRUE, 'Day', '10:00-16:59 (Midday)')"
                ),
                {"oid": f"POSTD_{oid}", "raw": str(d), "ist": datetime.combine(d, datetime.min.time()), "od": d, "cid": cid},
            )
            oid += 1

    db.commit()
    return db


def test_synthetic_customer_intelligence_and_exclusivity():
    db = _create_synthetic_phase6_db()
    overlap = get_customer_overlap(db)
    assert overlap["total_customers"] == 8

    part = {r["segment"]: r["customers"] for r in overlap["channel_partition"]}
    assert part["Night-only customers"] == 2  # C1, C2
    assert part["Night-and-day customers"] == 2  # C3, C4
    assert part["Day-only customers"] == 2  # C5, C6
    assert part["No delivered purchases"] == 2  # C7, C8
    assert sum(part.values()) == overlap["total_customers"]

    segs = get_customer_segments(db)
    assert segs["total_customers"] == 8
    assert sum(r["customers"] for r in segs["channel_segments"]) == 8

    rfm = get_customer_rfm(db)
    assert rfm["active_buyers"] == 6
    assert rfm["zero_order_customers"] == 2
    assert sum(s["customers"] for s in rfm["segments"]) == 6

    cohorts = get_customer_cohorts(db)
    max_w = cohorts["max_observable_week"]
    for cell in cohorts["matrix"]:
        assert cell["calendar_week"] <= max_w
        assert cell["eligible"] is True
    db.close()


def test_synthetic_forecasting_calendar_prelaunch_and_intervals():
    db = _create_synthetic_phase6_db()
    panel = _build_daily_city_series(db)

    # Pre-launch dates (< 2026-09-28) strictly excluded
    assert min(panel["date"]) == date(2026, 9, 28)
    # 42 post-launch days * 4 cities = 168 exact rows (missing Bengaluru day_off=5 is zero-filled)
    assert len(panel) == 42 * 4
    missing_blr = panel[(panel["city"] == "Bengaluru") & (panel["date"] == date(2026, 9, 28) + timedelta(days=5))]
    assert len(missing_blr) == 1
    assert int(missing_blr["night_orders"].iloc[0]) == 0

    bt = run_rolling_origin_backtest(db)
    assert bt["num_folds"] >= 1
    for f in bt["fold_details"]:
        assert f["train_end"] < f["eval_start"]

    fc1 = generate_night_forecast(db, horizon_days=28)
    fc2 = generate_night_forecast(db, horizon_days=28)
    assert len(fc1["daily_forecasts"]) == 28
    assert len(fc1["weekly_forecasts"]) == 4
    assert fc1["training_start_date"] == "2026-09-28"
    assert fc1["forecast_start_date"] == "2026-11-09"
    assert fc1["summary"]["total_forecast_orders"] == fc2["summary"]["total_forecast_orders"]

    for row in fc1["daily_forecasts"]:
        assert row["pi_95_low"] >= 0
        assert row["pi_95_low"] <= row["pi_80_low"]
        assert row["pi_80_low"] <= row["pi_80_high"]
        assert row["pi_95_low"] <= row["pi_95_high"]

    weekly_sum = sum(w["total_point_forecast"] for w in fc1["weekly_forecasts"])
    daily_sum = sum(d["point_forecast"] for d in fc1["daily_forecasts"])
    assert abs(weekly_sum - daily_sum) < 0.05

    cities_fc = get_forecast_cities_breakdown(db, horizon_days=28)
    assert cities_fc["reconciled_total_equals_city_sum"] is True
    db.close()


def test_phase6_full_warehouse_api_endpoints():
    for ep in [
        "/api/analytics/customers/segments",
        "/api/analytics/customers/overlap",
        "/api/analytics/customers/rfm",
        "/api/analytics/customers/cohorts",
        "/api/analytics/customers/retention-detail",
        "/api/analytics/forecast",
        "/api/analytics/forecast?city=Bengaluru&horizon_days=14",
        "/api/analytics/forecast/cities",
        "/api/analytics/forecast/model-performance",
        "/api/analytics/forecast/history",
    ]:
        r = client.get(ep)
        assert r.status_code == 200, f"{ep} failed: {r.text}"

    ov = client.get("/api/analytics/customers/overlap").json()
    assert ov["total_customers"] == 42000
    assert sum(r["customers"] for r in ov["channel_partition"]) == 42000

    fc = client.get("/api/analytics/forecast").json()
    assert fc["training_start_date"] == "2026-09-28"
    assert fc["training_end_date"] == "2026-11-22"
    assert fc["forecast_start_date"] == "2026-11-23"
    assert fc["forecast_end_date"] == "2026-12-20"
    assert len(fc["daily_forecasts"]) == 28
    assert len(fc["weekly_forecasts"]) == 4

    cities_fc = client.get("/api/analytics/forecast/cities").json()
    assert cities_fc["reconciled_total_equals_city_sum"] is True

    bad = client.get("/api/analytics/forecast?horizon_days=30")
    assert bad.status_code == 422
