from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.unit_economics import (
    DEFAULT_LAUNCH_DATE,
    _build_order_filters,
    _build_order_joins,
    compute_unit_economics,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def get_overview_metrics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    hour_band: Optional[str] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    """High-level KPI summary across the filtered delivered order population."""
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_sql, params = _build_order_filters(
        city, start_date, end_date, hour_band, week=week, experiment_group=experiment_group, alias="o"
    )
    sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        ),
        filtered AS (
            SELECT
                o.order_id,
                o.customer_id,
                o.day_part,
                o.gmv,
                o.discount,
                o.delivery_fee,
                o.delivered_minutes,
                o.promised_minutes,
                COALESCE(r.refund_abs, 0.0) AS refund_abs
            FROM fact_orders o
            {ord_joins}
            LEFT JOIN order_refunds r ON o.order_id = r.base_order_id
            WHERE {where_sql}
        )
        SELECT
            COUNT(*) AS delivered_orders,
            COUNT(DISTINCT customer_id) AS unique_customers,
            SUM(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
            SUM(CASE WHEN day_part = 'Day' THEN 1 ELSE 0 END) AS day_orders,
            COALESCE(SUM(gmv), 0.0) AS gross_gmv,
            COALESCE(SUM(refund_abs), 0.0) AS refunded_gmv,
            COALESCE(SUM(gmv) - SUM(refund_abs), 0.0) AS net_gmv,
            COALESCE(AVG(gmv), 0.0) AS aov_gross_gmv,
            COALESCE(AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 100.0 ELSE 0.0 END), 0.0) AS on_time_pct
        FROM filtered
    """
    row = db.execute(text(sql), params).mappings().one()

    repeat_sql = f"""
        WITH cust_cnt AS (
            SELECT o.customer_id, COUNT(*) AS cnt
            FROM fact_orders o
            {ord_joins}
            WHERE {where_sql}
            GROUP BY o.customer_id
        )
        SELECT
            COUNT(*) AS buyers,
            SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) AS repeat_buyers
        FROM cust_cnt
    """
    rep = db.execute(text(repeat_sql), params).mappings().one()
    buyers = int(rep["buyers"] or 0)
    rep_buyers = int(rep["repeat_buyers"] or 0)

    night_rep_sql = f"""
        WITH night_cust AS (
            SELECT o.customer_id, COUNT(*) AS cnt
            FROM fact_orders o
            {ord_joins}
            WHERE {where_sql} AND o.day_part = 'Night'
            GROUP BY o.customer_id
        )
        SELECT
            COUNT(*) AS night_buyers,
            SUM(CASE WHEN cnt >= 2 THEN 1 ELSE 0 END) AS night_repeat_buyers
        FROM night_cust
    """
    nrep = db.execute(text(night_rep_sql), params).mappings().one()
    nbuyers = int(nrep["night_buyers"] or 0)
    nrep_buyers = int(nrep["night_repeat_buyers"] or 0)

    ue = compute_unit_economics(
        db,
        city=city,
        start_date=start_date,
        end_date=end_date,
        hour_band=hour_band,
        week=week,
        experiment_group=experiment_group,
    )
    total_cm = sum(x["contribution_margin"] for x in ue["day_vs_night"])
    deliv_orders = int(row["delivered_orders"] or 0)
    gross_gmv = float(row["gross_gmv"] or 0.0)

    return {
        "filters": {
            "city": city,
            "start_date": str(start_date or DEFAULT_LAUNCH_DATE) if week is None else None,
            "end_date": str(end_date) if end_date else None,
            "hour_band": hour_band,
            "week": str(week) if week is not None else None,
            "experiment_group": experiment_group,
        },
        "delivered_orders": deliv_orders,
        "unique_customers": int(row["unique_customers"] or 0),
        "night_orders": int(row["night_orders"] or 0),
        "day_orders": int(row["day_orders"] or 0),
        "night_share_pct": round(100.0 * int(row["night_orders"] or 0) / deliv_orders, 4) if deliv_orders else 0.0,
        "gross_gmv": round(gross_gmv, 2),
        "refunded_gmv": round(float(row["refunded_gmv"] or 0.0), 2),
        "net_gmv": round(float(row["net_gmv"] or 0.0), 2),
        "refund_rate_pct": round(100.0 * float(row["refunded_gmv"] or 0.0) / gross_gmv, 2) if gross_gmv else 0.0,
        "aov_gross_gmv": round(float(row["aov_gross_gmv"] or 0.0), 2),
        "on_time_pct": round(float(row["on_time_pct"] or 0.0), 2),
        "repeat_rate_pct": round(100.0 * rep_buyers / buyers, 2) if buyers else 0.0,
        "night_repeat_rate_pct": round(100.0 * nrep_buyers / nbuyers, 2) if nbuyers else 0.0,
        "total_contribution_margin": round(total_cm, 2),
        "contribution_margin_per_order": round(total_cm / deliv_orders, 2) if deliv_orders else 0.0,
    }


def get_city_metrics(
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    hour_band: Optional[str] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> List[Dict[str, Any]]:
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_sql, params = _build_order_filters(
        None, start_date, end_date, hour_band, week=week, experiment_group=experiment_group, alias="o"
    )
    sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        )
        SELECT
            o.city,
            COUNT(*) AS delivered_orders,
            SUM(CASE WHEN o.day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(COALESCE(r.refund_abs, 0.0)), 2) AS refunded_gmv,
            ROUND(SUM(o.gmv) - SUM(COALESCE(r.refund_abs, 0.0)), 2) AS net_gmv,
            ROUND(AVG(o.gmv), 2) AS aov_gross_gmv,
            ROUND(COALESCE(AVG(CASE WHEN o.day_part = 'Night' THEN o.gmv END), 0.0), 2) AS night_aov,
            ROUND(100.0 * SUM(COALESCE(r.refund_abs, 0.0)) / NULLIF(SUM(o.gmv), 0), 2) AS refund_rate_pct,
            ROUND(100.0 * AVG(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
        FROM fact_orders o
        {ord_joins}
        LEFT JOIN order_refunds r ON o.order_id = r.base_order_id
        WHERE {where_sql}
        GROUP BY o.city
        ORDER BY net_gmv DESC
    """
    rows = db.execute(text(sql), params).mappings().all()
    ue = compute_unit_economics(
        db, start_date=start_date, end_date=end_date, hour_band=hour_band, week=week, experiment_group=experiment_group
    )
    cm_by_city: Dict[str, Dict[str, float]] = {}
    for item in ue["by_city"]:
        c = item["city"]
        if c not in cm_by_city:
            cm_by_city[c] = {"total_cm": 0.0, "night_cm": 0.0, "day_cm": 0.0, "night_orders": 0, "day_orders": 0}
        cm_by_city[c]["total_cm"] += item["contribution_margin"]
        if item["day_part"] == "Night":
            cm_by_city[c]["night_cm"] = item["contribution_margin"]
            cm_by_city[c]["night_orders"] = item["delivered_orders"]
        else:
            cm_by_city[c]["day_cm"] = item["contribution_margin"]
            cm_by_city[c]["day_orders"] = item["delivered_orders"]

    out: List[Dict[str, Any]] = []
    for idx, r in enumerate(rows, start=1):
        c = str(r["city"])
        c_info = cm_by_city.get(c, {"total_cm": 0.0, "night_cm": 0.0, "day_cm": 0.0, "night_orders": 0, "day_orders": 0})
        night_n = c_info["night_orders"]
        day_n = c_info["day_orders"]
        out.append({
            "rank_by_net_gmv": idx,
            "city": c,
            "delivered_orders": int(r["delivered_orders"]),
            "night_orders": int(r["night_orders"]),
            "gross_gmv": float(r["gross_gmv"]),
            "refunded_gmv": float(r["refunded_gmv"]),
            "net_gmv": float(r["net_gmv"]),
            "aov_gross_gmv": float(r["aov_gross_gmv"]),
            "night_aov": float(r["night_aov"] or 0.0),
            "refund_rate_pct": float(r["refund_rate_pct"] or 0.0),
            "on_time_pct": float(r["on_time_pct"]),
            "total_contribution_margin": round(c_info["total_cm"], 2),
            "night_contribution_margin": round(c_info["night_cm"], 2),
            "night_cm_per_order": round(c_info["night_cm"] / night_n, 2) if night_n else 0.0,
            "day_cm_per_order": round(c_info["day_cm"] / day_n, 2) if day_n else 0.0,
        })
    return out


def get_city_detail(
    db: Session,
    city: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    hourly = get_hourly_metrics(
        db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )
    trends = get_trends_metrics(
        db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )
    return {
        "city": city,
        "by_hour": hourly["by_hour"],
        "weekly": trends["weekly"],
    }


def get_night_day_metrics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> List[Dict[str, Any]]:
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_sql, params = _build_order_filters(
        city, start_date, end_date, None, week=week, experiment_group=experiment_group, alias="o"
    )
    sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, COUNT(*) AS ref_cnt, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        )
        SELECT
            o.day_part,
            COUNT(*) AS delivered_orders,
            COUNT(DISTINCT o.customer_id) AS unique_customers,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(COALESCE(r.refund_abs, 0.0)), 2) AS refunded_gmv,
            SUM(COALESCE(r.ref_cnt, 0)) AS refund_count,
            ROUND(SUM(o.gmv) - SUM(COALESCE(r.refund_abs, 0.0)), 2) AS net_gmv,
            ROUND(AVG(o.gmv), 2) AS aov_gross_gmv,
            ROUND(100.0 * AVG(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
        FROM fact_orders o
        {ord_joins}
        LEFT JOIN order_refunds r ON o.order_id = r.base_order_id
        WHERE {where_sql}
        GROUP BY o.day_part
        ORDER BY o.day_part DESC
    """
    rows = db.execute(text(sql), params).mappings().all()
    ue = compute_unit_economics(
        db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )
    ue_map = {x["segment"]: x for x in ue["day_vs_night"]}

    out: List[Dict[str, Any]] = []
    for r in rows:
        dp = str(r["day_part"])
        gmv = float(r["gross_gmv"])
        ref = float(r["refunded_gmv"])
        u = ue_map.get(dp, {})
        out.append({
            "day_part": dp,
            "delivered_orders": int(r["delivered_orders"]),
            "unique_customers": int(r["unique_customers"]),
            "gross_gmv": gmv,
            "refunded_gmv": ref,
            "refund_count": int(r["refund_count"]),
            "refund_rate_pct": round(100.0 * ref / gmv, 2) if gmv else 0.0,
            "net_gmv": float(r["net_gmv"]),
            "aov_gross_gmv": float(r["aov_gross_gmv"]),
            "on_time_pct": float(r["on_time_pct"]),
            "contribution_margin": u.get("contribution_margin", 0.0),
            "contribution_margin_per_order": u.get("contribution_margin_per_order", 0.0),
        })
    return out


def get_hourly_metrics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_sql, params = _build_order_filters(
        city, start_date, end_date, None, week=week, experiment_group=experiment_group, alias="o"
    )
    sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        )
        SELECT
            o.hour_key,
            o.day_part,
            o.hour_band,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(COALESCE(rf.refund_abs, 0.0)), 2) AS refunded_gmv,
            ROUND(100.0 * SUM(COALESCE(rf.refund_abs, 0.0)) / NULLIF(SUM(o.gmv), 0), 2) AS refund_rate_pct,
            ROUND(AVG(o.gmv), 2) AS aov_gross_gmv,
            ROUND(100.0 * AVG(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
            ROUND(AVG(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 2) AS net_rev_per_order,
            ROUND(AVG(rc.rider_cost_per_order), 2) AS rider_cost_per_order,
            ROUND(AVG(
                (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
                - rc.rider_cost_per_order
                - p.packaging_cost_per_order
                - CASE
                    WHEN o.day_part = 'Night' AND o.is_since_launch = TRUE AND snc.night_delivered_orders > 0
                        THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders
                    ELSE 0.0
                  END
            ), 2) AS cm_per_order
        FROM fact_orders o
        {ord_joins}
        JOIN fact_rider_hourly_costs rc ON o.hour_key = rc.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN order_refunds rf ON o.order_id = rf.base_order_id
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_sql}
        GROUP BY o.hour_key, o.day_part, o.hour_band
        ORDER BY o.hour_key
    """
    by_hour = [dict(r) for r in db.execute(text(sql), params).mappings().all()]
    ue = compute_unit_economics(
        db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )
    return {
        "by_hour": by_hour,
        "by_hour_band": ue["by_hour_band"],
    }


def get_trends_metrics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    hour_band: Optional[str] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    """Daily and weekly demand, Net GMV, and Night/Day trends from the warehouse."""
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_sql, params = _build_order_filters(
        city, start_date, end_date, hour_band, week=week, experiment_group=experiment_group, alias="o"
    )

    daily_sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        )
        SELECT
            o.order_date,
            COUNT(*) AS total_orders,
            SUM(CASE WHEN o.day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
            SUM(CASE WHEN o.day_part = 'Day' THEN 1 ELSE 0 END) AS day_orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(o.gmv) - SUM(COALESCE(rf.refund_abs, 0.0)), 2) AS net_gmv
        FROM fact_orders o
        {ord_joins}
        LEFT JOIN order_refunds rf ON o.order_id = rf.base_order_id
        WHERE {where_sql}
        GROUP BY o.order_date
        ORDER BY o.order_date
    """
    daily = [
        {**dict(r), "order_date": str(r["order_date"])}
        for r in db.execute(text(daily_sql), params).mappings().all()
    ]

    # Weekly needs dim_date; avoid duplicate alias if week already joined d_flt
    date_join = "" if week is not None else "JOIN dim_date d_flt ON o.order_date = d_flt.date_key"
    weekly_sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        )
        SELECT
            d_flt.week_num,
            MIN(o.order_date) AS week_start,
            COUNT(*) AS total_orders,
            SUM(CASE WHEN o.day_part = 'Night' THEN 1 ELSE 0 END) AS night_orders,
            SUM(CASE WHEN o.day_part = 'Day' THEN 1 ELSE 0 END) AS day_orders,
            ROUND(SUM(o.gmv), 2) AS gross_gmv,
            ROUND(SUM(o.gmv) - SUM(COALESCE(rf.refund_abs, 0.0)), 2) AS net_gmv,
            ROUND(SUM(CASE WHEN o.day_part = 'Night' THEN p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - p.packaging_cost_per_order - (CASE WHEN o.is_since_launch = TRUE AND snc.night_delivered_orders > 0 THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders ELSE 0.0 END) ELSE 0.0 END), 2) AS night_cm
        FROM fact_orders o
        {ord_joins}
        {date_join}
        JOIN fact_rider_hourly_costs rc ON o.hour_key = rc.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN order_refunds rf ON o.order_id = rf.base_order_id
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_sql}
        GROUP BY d_flt.week_num
        ORDER BY d_flt.week_num
    """
    weekly = [
        {**dict(r), "week_start": str(r["week_start"])}
        for r in db.execute(text(weekly_sql), params).mappings().all()
    ]

    return {"daily": daily, "weekly": weekly}


def get_data_quality_metrics(db: Session) -> Dict[str, Any]:
    audit_rows = [
        dict(r)
        for r in db.execute(
            text("SELECT stage, rows_before, rows_affected, rows_after FROM data_quality_audit ORDER BY audit_id")
        ).mappings().all()
    ]
    load_rows = [
        dict(r)
        for r in db.execute(
            text(
                "SELECT table_name, inserted_rows, updated_rows, skipped_rows, target_row_count "
                "FROM data_load_audit ORDER BY load_audit_id"
            )
        ).mappings().all()
    ]
    raw_summary = dict(
        db.execute(
            text(
                """
                SELECT
                    COUNT(*) AS raw_rows,
                    COUNT(DISTINCT order_id) AS unique_order_ids,
                    COUNT(*) - COUNT(DISTINCT order_id) AS duplicates_removed,
                    SUM(CASE WHEN created_at LIKE '%Z' OR created_at LIKE '%+00:00' THEN 1 ELSE 0 END) AS explicit_utc_rows
                FROM raw_orders
                """
            )
        ).mappings().one()
    )

    dq_path = PROJECT_ROOT / "data" / "processed" / "data_quality_summary.json"
    if dq_path.is_file():
        with dq_path.open("r", encoding="utf-8") as f:
            dq_json = json.load(f)
        cleaning = dq_json.get("cleaning", {})
        raw_summary["city_normalization_count"] = cleaning.get("city_normalization", {}).get("orders", {}).get("non_canonical_rows_normalized", 0)
        raw_summary["invalid_timestamp_count"] = cleaning.get("timestamp_normalization", {}).get("invalid_timestamp_rows", 0)
        raw_summary["test_orders_excluded"] = cleaning.get("test_and_cancelled", {}).get("unique_test_orders_excluded", 0)
        raw_summary["refund_records"] = cleaning.get("refunds", {}).get("total_unique_refund_rows", 0)
        raw_summary["cancelled_orders"] = cleaning.get("test_and_cancelled", {}).get("unique_cancelled_orders_retained_flagged", 0)
        raw_summary["delivered_orders"] = cleaning.get("test_and_cancelled", {}).get("unique_delivered_orders", 0)

    return {
        "raw_summary": raw_summary,
        "cleaning_funnel": audit_rows,
        "warehouse_loads": load_rows,
    }
