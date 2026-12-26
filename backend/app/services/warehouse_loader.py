from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set

import pandas as pd
from sqlalchemy import Engine, text

from app.models.warehouse import (
    DataLoadAudit,
    DataQualityAudit,
    DimCustomer,
    DimDate,
    DimHour,
    DimRider,
    DimStore,
    FactExperimentAssignment,
    FactOrder,
    FactPackagingCost,
    FactRefund,
    FactRiderHourlyCost,
    FactStoreNightCost,
    IngestionRun,
)


LAUNCH_DATE = date(2026, 9, 28)
DATASET_WEEK1_START = date(2026, 8, 3)


def _hour_band(h: int) -> str:
    if h == 0:
        return "00:00-00:59 (Night)"
    if h == 1:
        return "01:00-01:59 (Night)"
    if h == 2:
        return "02:00-02:59 (Night)"
    if h == 3:
        return "03:00-03:59 (Night)"
    if 6 <= h <= 9:
        return "06:00-09:59 (Morning)"
    if 10 <= h <= 16:
        return "10:00-16:59 (Midday)"
    if 17 <= h <= 21:
        return "17:00-21:59 (Evening Peak)"
    if 22 <= h <= 23:
        return "22:00-23:59 (Late Evening)"
    return "04:00-05:59 (Off-Hours)"


def _existing_keys(conn: Any, table_name: str, key_col: str) -> Set[Any]:
    rows = conn.execute(text(f"SELECT {key_col} FROM {table_name}")).fetchall()
    return {r[0] for r in rows}


def _existing_composite_keys(conn: Any, table_name: str, col1: str, col2: str) -> Set[tuple[Any, Any]]:
    rows = conn.execute(text(f"SELECT {col1}, {col2} FROM {table_name}")).fetchall()
    return {(r[0], r[1]) for r in rows}


def _record_load_audit(
    conn: Any,
    run_id: str,
    table_name: str,
    inserted: int,
    updated: int,
    skipped: int,
) -> Dict[str, int]:
    total = int(conn.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar_one())
    conn.execute(
        DataLoadAudit.__table__.insert().values(
            run_id=run_id,
            table_name=table_name,
            inserted_rows=inserted,
            updated_rows=updated,
            skipped_rows=skipped,
            target_row_count=total,
            logged_at_utc=datetime.now(timezone.utc),
        )
    )
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total_rows": total,
    }


def load_warehouse(
    target_engine: Engine,
    raw_dir: Path,
    processed_dir: Path,
    chunk_size: int = 25000,
) -> Dict[str, Any]:
    """
    Idempotently load dimensions, facts, cost tables, and audit records inside transactions.
    Reads cleaned_orders.csv in chunks to avoid unnecessary full-table memory duplication.
    """
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)

    with (processed_dir / "data_quality_summary.json").open("r", encoding="utf-8") as f:
        dq_summary = json.load(f)
    with (raw_dir / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    cust_df = pd.read_csv(processed_dir / "cleaned_customers.csv")
    stores_df = pd.read_csv(processed_dir / "cleaned_stores.csv")
    riders_df = pd.read_csv(processed_dir / "cleaned_riders.csv")
    exp_df = pd.read_csv(processed_dir / "cleaned_experiment_assignments.csv")
    refunds_df = pd.read_csv(processed_dir / "refunds.csv")
    rider_cost_df = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")

    # Determine date bounds without loading full orders dataframe into RAM: scan only order_date_ist column
    order_dates_only = pd.read_csv(processed_dir / "cleaned_orders.csv", usecols=["order_date_ist"])
    all_date_strs = pd.concat(
        [
            cust_df["signup_date"],
            exp_df["assigned_at"],
            order_dates_only["order_date_ist"],
            pd.to_datetime(refunds_df["created_at_ist"]).dt.strftime("%Y-%m-%d") if not refunds_df.empty else pd.Series(dtype=str),
        ],
        ignore_index=True,
    )
    min_date = pd.to_datetime(all_date_strs).min().date()
    max_order_date = pd.to_datetime(order_dates_only["order_date_ist"]).max().date()
    max_date = pd.to_datetime(all_date_strs).max().date()
    del order_dates_only

    date_range = pd.date_range(min_date, max_date, freq="D")
    dim_date_df = pd.DataFrame({
        "date_key": [d.date() for d in date_range],
        "year": [d.year for d in date_range],
        "month": [d.month for d in date_range],
        "day": [d.day for d in date_range],
        "day_of_week": [d.dayofweek for d in date_range],
        "day_name": [d.day_name() for d in date_range],
        "is_weekend": [d.dayofweek in (4, 5, 6) for d in date_range],
        "week_num": [((d.date() - DATASET_WEEK1_START).days // 7) + 1 for d in date_range],
        "is_since_launch": [d.date() >= LAUNCH_DATE for d in date_range],
    })

    dim_hour_df = pd.DataFrame({
        "hour_key": list(range(24)),
        "hour_label": [f"{h:02d}:00-{h:02d}:59" for h in range(24)],
        "day_part": ["Night" if 0 <= h < 4 else "Day" for h in range(24)],
        "hour_band": [_hour_band(h) for h in range(24)],
    })

    load_stats: Dict[str, Any] = {}

    with target_engine.begin() as conn:
        # Audit run header
        conn.execute(
            IngestionRun.__table__.insert().values(
                run_id=run_id,
                started_at_utc=started_at,
                completed_at_utc=None,
                status="running",
                raw_dir=str(raw_dir),
                source_files_json=json.dumps(dq_summary.get("ingestion", {}).get("files", {})),
            )
        )

        # 0. raw_orders (idempotent snapshot if empty, retains raw timestamps & duplicate rows for Q10/Q11)
        existing_raw_cnt = int(conn.execute(text("SELECT COUNT(*) FROM raw_orders")).scalar_one())
        raw_orders_path = raw_dir / "orders.csv"
        if existing_raw_cnt == 0 and raw_orders_path.is_file():
            raw_ins = 0
            for raw_chunk in pd.read_csv(raw_orders_path, chunksize=chunk_size, low_memory=False):
                raw_chunk.to_sql("raw_orders", conn, if_exists="append", index=False, chunksize=5000)
                raw_ins += int(len(raw_chunk))
            load_stats["raw_orders"] = _record_load_audit(conn, run_id, "raw_orders", raw_ins, 0, 0)
        elif existing_raw_cnt > 0:
            load_stats["raw_orders"] = _record_load_audit(
                conn, run_id, "raw_orders", 0, 0, existing_raw_cnt
            )

        # 1. dim_date
        existing_dates = {pd.to_datetime(d).date() for d in _existing_keys(conn, DimDate.__tablename__, "date_key")}
        new_dates = dim_date_df[~dim_date_df["date_key"].isin(existing_dates)]
        if not new_dates.empty:
            new_dates.to_sql(DimDate.__tablename__, conn, if_exists="append", index=False, chunksize=2000)
        load_stats["dim_date"] = _record_load_audit(
            conn, run_id, DimDate.__tablename__, len(new_dates), 0, len(dim_date_df) - len(new_dates)
        )

        # 2. dim_hour
        existing_hours = _existing_keys(conn, DimHour.__tablename__, "hour_key")
        new_hours = dim_hour_df[~dim_hour_df["hour_key"].isin(existing_hours)]
        if not new_hours.empty:
            new_hours.to_sql(DimHour.__tablename__, conn, if_exists="append", index=False)
        load_stats["dim_hour"] = _record_load_audit(
            conn, run_id, DimHour.__tablename__, len(new_hours), 0, len(dim_hour_df) - len(new_hours)
        )

        # 3. dim_customers
        cust_load = cust_df[["customer_id", "city", "signup_date"]].copy()
        cust_load["signup_date"] = pd.to_datetime(cust_load["signup_date"]).dt.date
        existing_custs = _existing_keys(conn, DimCustomer.__tablename__, "customer_id")
        new_custs = cust_load[~cust_load["customer_id"].isin(existing_custs)]
        if not new_custs.empty:
            new_custs.to_sql(DimCustomer.__tablename__, conn, if_exists="append", index=False, chunksize=5000)
        load_stats["dim_customers"] = _record_load_audit(
            conn, run_id, DimCustomer.__tablename__, len(new_custs), 0, len(cust_load) - len(new_custs)
        )

        # 4. dim_stores
        stores_load = stores_df[["store_id", "city", "night_enabled"]].copy()
        stores_load["night_enabled"] = stores_load["night_enabled"].astype(bool)
        existing_stores = _existing_keys(conn, DimStore.__tablename__, "store_id")
        new_stores = stores_load[~stores_load["store_id"].isin(existing_stores)]
        if not new_stores.empty:
            new_stores.to_sql(DimStore.__tablename__, conn, if_exists="append", index=False)
        load_stats["dim_stores"] = _record_load_audit(
            conn, run_id, DimStore.__tablename__, len(new_stores), 0, len(stores_load) - len(new_stores)
        )

        # 5. dim_riders
        riders_load = riders_df[["rider_id", "city"]].copy()
        existing_riders = _existing_keys(conn, DimRider.__tablename__, "rider_id")
        new_riders = riders_load[~riders_load["rider_id"].isin(existing_riders)]
        if not new_riders.empty:
            new_riders.to_sql(DimRider.__tablename__, conn, if_exists="append", index=False)
        load_stats["dim_riders"] = _record_load_audit(
            conn, run_id, DimRider.__tablename__, len(new_riders), 0, len(riders_load) - len(new_riders)
        )

        # 6. fact_orders (chunked streaming load)
        existing_orders = _existing_keys(conn, FactOrder.__tablename__, "order_id")
        orders_inserted = 0
        orders_skipped = 0
        for chunk in pd.read_csv(processed_dir / "cleaned_orders.csv", chunksize=chunk_size, low_memory=False):
            new_chunk = chunk[~chunk["order_id"].isin(existing_orders)].copy()
            orders_skipped += int(len(chunk) - len(new_chunk))
            if new_chunk.empty:
                continue
            new_chunk["order_date"] = pd.to_datetime(new_chunk["order_date_ist"]).dt.date
            new_chunk["hour_key"] = new_chunk["hour_ist"].astype(int)
            new_chunk["created_at_ist"] = pd.to_datetime(new_chunk["created_at_ist"])
            new_chunk["is_test"] = False
            new_chunk["is_on_time"] = new_chunk.apply(
                lambda r: bool(r["delivered_minutes"] <= r["promised_minutes"])
                if pd.notna(r["delivered_minutes"])
                else None,
                axis=1,
            )
            new_chunk["hour_band"] = new_chunk["hour_key"].apply(_hour_band)
            fact_cols = [
                "order_id", "customer_id", "store_id", "rider_id", "order_date", "hour_key",
                "city", "created_at_raw", "created_at_ist", "source_system", "was_explicit_utc",
                "is_test", "status", "gmv", "discount", "delivery_fee", "promo_code",
                "promised_minutes", "delivered_minutes", "is_on_time", "is_since_launch",
                "day_part", "hour_band",
            ]
            new_chunk[fact_cols].to_sql(FactOrder.__tablename__, conn, if_exists="append", index=False, chunksize=5000)
            existing_orders.update(new_chunk["order_id"].tolist())
            orders_inserted += int(len(new_chunk))

        load_stats["fact_orders"] = _record_load_audit(
            conn, run_id, FactOrder.__tablename__, orders_inserted, 0, orders_skipped
        )

        # 7. fact_refunds
        existing_refunds = _existing_keys(conn, FactRefund.__tablename__, "refund_id")
        if not refunds_df.empty:
            ref_load = refunds_df.copy()
            ref_load["refund_date"] = pd.to_datetime(ref_load["created_at_ist"]).dt.date
            ref_load["created_at_ist"] = pd.to_datetime(ref_load["created_at_ist"])
            new_refs = ref_load[~ref_load["refund_id"].isin(existing_refunds)].copy()
            ref_cols = [
                "refund_id", "base_order_id", "customer_id", "store_id", "refund_date",
                "city", "created_at_raw", "created_at_ist", "source_system", "refund_amount",
            ]
            if not new_refs.empty:
                new_refs[ref_cols].to_sql(FactRefund.__tablename__, conn, if_exists="append", index=False, chunksize=5000)
            ref_ins = len(new_refs)
            ref_skip = len(ref_load) - len(new_refs)
        else:
            ref_ins, ref_skip = 0, 0
        load_stats["fact_refunds"] = _record_load_audit(
            conn, run_id, FactRefund.__tablename__, ref_ins, 0, ref_skip
        )

        # 8. fact_experiment_assignments
        exp_load = exp_df[["customer_id", "experiment_group", "assigned_at"]].copy()
        exp_load["assigned_at"] = pd.to_datetime(exp_load["assigned_at"]).dt.date
        existing_exp = _existing_keys(conn, FactExperimentAssignment.__tablename__, "customer_id")
        new_exp = exp_load[~exp_load["customer_id"].isin(existing_exp)]
        if not new_exp.empty:
            new_exp.to_sql(FactExperimentAssignment.__tablename__, conn, if_exists="append", index=False, chunksize=5000)
        load_stats["fact_experiment_assignments"] = _record_load_audit(
            conn, run_id, FactExperimentAssignment.__tablename__, len(new_exp), 0, len(exp_load) - len(new_exp)
        )

        # 9. fact_rider_hourly_costs
        rc_load = rider_cost_df.rename(columns={"hour": "hour_key"})[["hour_key", "rider_cost_per_order"]].copy()
        existing_rc = _existing_keys(conn, FactRiderHourlyCost.__tablename__, "hour_key")
        new_rc = rc_load[~rc_load["hour_key"].isin(existing_rc)]
        if not new_rc.empty:
            new_rc.to_sql(FactRiderHourlyCost.__tablename__, conn, if_exists="append", index=False)
        load_stats["fact_rider_hourly_costs"] = _record_load_audit(
            conn, run_id, FactRiderHourlyCost.__tablename__, len(new_rc), 0, len(rc_load) - len(new_rc)
        )

        # 10. fact_packaging_costs
        existing_pkg = _existing_keys(conn, FactPackagingCost.__tablename__, "cost_id")
        if 1 not in existing_pkg:
            conn.execute(
                FactPackagingCost.__table__.insert().values(
                    cost_id=1,
                    effective_from=DATASET_WEEK1_START,
                    gross_margin_on_goods=float(cost_sheet["gross_margin_on_goods"]),
                    packaging_cost_per_order=float(cost_sheet["packaging_cost_per_order"]),
                    night_store_cost_per_store_per_night_inr=float(
                        cost_sheet["night_store_cost_per_store_per_night_inr"]
                    ),
                    notes=str(cost_sheet.get("notes", "")),
                )
            )
            pkg_ins, pkg_skip = 1, 0
        else:
            pkg_ins, pkg_skip = 0, 1
        load_stats["fact_packaging_costs"] = _record_load_audit(
            conn, run_id, FactPackagingCost.__tablename__, pkg_ins, 0, pkg_skip
        )

        # 11. fact_store_night_costs (every eligible night-enabled store x every post-launch night, incl. zero-order nights)
        night_dates = [d.date() for d in pd.date_range(LAUNCH_DATE, max_order_date, freq="D")]
        eligible_stores = stores_load[stores_load["night_enabled"]].copy()
        night_counts_rows = conn.execute(
            text(
                """
                SELECT store_id, order_date, COUNT(*) AS cnt
                FROM fact_orders
                WHERE status = 'DELIVERED' AND is_since_launch = :launched AND day_part = 'Night'
                GROUP BY store_id, order_date
                """
            ),
            {"launched": True},
        ).fetchall()
        night_counts_map = {(r[0], pd.to_datetime(r[1]).date()): int(r[2]) for r in night_counts_rows}

        night_cost_val = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
        snc_records: List[Dict[str, Any]] = []
        for _, srow in eligible_stores.iterrows():
            for nd in night_dates:
                cnt = night_counts_map.get((srow["store_id"], nd), 0)
                snc_records.append({
                    "store_id": srow["store_id"],
                    "night_date": nd,
                    "city": srow["city"],
                    "night_store_cost_inr": night_cost_val,
                    "night_delivered_orders": cnt,
                    "is_zero_order_night": cnt == 0,
                })
        snc_df = pd.DataFrame(snc_records)
        existing_snc = {
            (k[0], pd.to_datetime(k[1]).date())
            for k in _existing_composite_keys(conn, FactStoreNightCost.__tablename__, "store_id", "night_date")
        }
        snc_ins = 0
        snc_upd = 0
        snc_skip = 0
        new_snc_rows = []
        for rec in snc_records:
            key = (rec["store_id"], rec["night_date"])
            if key not in existing_snc:
                new_snc_rows.append(rec)
                snc_ins += 1
            else:
                # Re-sync order counts in case incremental orders arrived; report skipped if unchanged
                res = conn.execute(
                    text(
                        """
                        UPDATE fact_store_night_costs
                        SET night_delivered_orders = :cnt,
                            is_zero_order_night = :is_zero
                        WHERE store_id = :sid AND night_date = :nd
                          AND night_delivered_orders != :cnt
                        """
                    ),
                    {
                        "cnt": rec["night_delivered_orders"],
                        "is_zero": rec["is_zero_order_night"],
                        "sid": rec["store_id"],
                        "nd": rec["night_date"],
                    },
                )
                if res.rowcount and res.rowcount > 0:
                    snc_upd += 1
                else:
                    snc_skip += 1
        if new_snc_rows:
            pd.DataFrame(new_snc_rows).to_sql(
                FactStoreNightCost.__tablename__, conn, if_exists="append", index=False, chunksize=1000
            )
        load_stats["fact_store_night_costs"] = _record_load_audit(
            conn, run_id, FactStoreNightCost.__tablename__, snc_ins, snc_upd, snc_skip
        )

        # 12. data_quality_audit from Phase 1 funnel
        for step in dq_summary.get("cleaning", {}).get("counts_funnel", []):
            conn.execute(
                DataQualityAudit.__table__.insert().values(
                    run_id=run_id,
                    stage=step["stage"],
                    rows_before=step["before"],
                    rows_affected=step["removed_or_separated"],
                    rows_after=step["after"],
                    details_json=json.dumps(dq_summary.get("validation", {})),
                )
            )

        conn.execute(
            text("UPDATE ingestion_runs SET completed_at_utc = :ts, status = 'completed' WHERE run_id = :rid"),
            {"ts": datetime.now(timezone.utc), "rid": run_id},
        )

    return {
        "run_id": run_id,
        "tables": load_stats,
        "store_night_coverage": {
            "eligible_stores": int(len(eligible_stores)),
            "post_launch_nights": int(len(night_dates)),
            "expected_store_nights": int(len(snc_df)),
            "zero_order_store_nights": int(snc_df["is_zero_order_night"].sum()) if not snc_df.empty else 0,
        },
    }
