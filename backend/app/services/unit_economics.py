from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session


DEFAULT_LAUNCH_DATE = date(2026, 9, 28)

HOUR_BAND_ORDER = [
    "00:00-00:59 (Night)",
    "01:00-01:59 (Night)",
    "02:00-02:59 (Night)",
    "03:00-03:59 (Night)",
    "04:00-05:59 (Off-Hours)",
    "06:00-09:59 (Morning)",
    "10:00-16:59 (Midday)",
    "17:00-21:59 (Evening Peak)",
    "22:00-23:59 (Late Evening)",
]


def _build_order_joins(week: Optional[int], experiment_group: Optional[str], alias: str = "o") -> str:
    joins = []
    if week is not None:
        joins.append(f"JOIN dim_date d_flt ON {alias}.order_date = d_flt.date_key")
    if experiment_group is not None:
        joins.append(f"JOIN fact_experiment_assignments e_flt ON {alias}.customer_id = e_flt.customer_id")
    return " ".join(joins)


def _build_order_filters(
    city: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
    hour_band: Optional[str],
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
    alias: str = "o",
) -> tuple[str, Dict[str, Any]]:
    clauses = [f"{alias}.status = 'DELIVERED'", f"{alias}.is_test = FALSE"]
    params: Dict[str, Any] = {}

    if start_date is not None:
        clauses.append(f"{alias}.order_date >= :start_date")
        params["start_date"] = start_date
    elif week is None:
        clauses.append(f"{alias}.order_date >= :start_date")
        params["start_date"] = DEFAULT_LAUNCH_DATE

    if end_date is not None:
        clauses.append(f"{alias}.order_date <= :end_date")
        params["end_date"] = end_date
    if city is not None:
        clauses.append(f"{alias}.city = :city")
        params["city"] = city
    if hour_band is not None:
        clauses.append(f"{alias}.hour_band = :hour_band")
        params["hour_band"] = hour_band
    if week is not None:
        clauses.append("d_flt.week_num = :week_num")
        params["week_num"] = week
    if experiment_group is not None:
        clauses.append("e_flt.experiment_group = :experiment_group")
        params["experiment_group"] = experiment_group

    return " AND ".join(clauses), params


def _build_store_cost_filters(
    city: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
    week: Optional[int] = None,
    alias: str = "snc",
) -> tuple[str, str, Dict[str, Any]]:
    joins = f"JOIN dim_date d_snc ON {alias}.night_date = d_snc.date_key" if week is not None else ""
    effective_start = max(start_date or DEFAULT_LAUNCH_DATE, DEFAULT_LAUNCH_DATE)
    clauses = [f"{alias}.night_date >= :snc_start_date"]
    params: Dict[str, Any] = {"snc_start_date": effective_start}

    if end_date is not None:
        clauses.append(f"{alias}.night_date <= :snc_end_date")
        params["snc_end_date"] = end_date
    if city is not None:
        clauses.append(f"{alias}.city = :snc_city")
        params["snc_city"] = city
    if week is not None:
        clauses.append("d_snc.week_num = :snc_week_num")
        params["snc_week_num"] = week

    return joins, " AND ".join(clauses), params


def _format_econ_row(
    label: str,
    delivered_orders: int,
    gmv: float,
    discounts: float,
    gross_profit: float,
    delivery_fee_revenue: float,
    net_revenue: float,
    rider_costs: float,
    packaging_costs: float,
    night_store_costs: float,
) -> Dict[str, Any]:
    cm = net_revenue - rider_costs - packaging_costs - night_store_costs
    denom = delivered_orders if delivered_orders > 0 else 1
    return {
        "segment": label,
        "delivered_orders": int(delivered_orders),
        "gmv": round(gmv, 2),
        "gross_profit": round(gross_profit, 2),
        "discounts": round(discounts, 2),
        "discount_pct_of_gmv": round(100.0 * discounts / gmv, 2) if gmv > 0 else 0.0,
        "delivery_fee_revenue": round(delivery_fee_revenue, 2),
        "net_revenue": round(net_revenue, 2),
        "rider_costs": round(rider_costs, 2),
        "packaging_costs": round(packaging_costs, 2),
        "night_store_costs": round(night_store_costs, 2),
        "contribution_margin": round(cm, 2),
        "contribution_margin_per_order": round(cm / denom, 2) if delivered_orders > 0 else 0.0,
        "net_revenue_per_order": round(net_revenue / denom, 2) if delivered_orders > 0 else 0.0,
        "rider_cost_per_order": round(rider_costs / denom, 2) if delivered_orders > 0 else 0.0,
        "packaging_cost_per_order": round(packaging_costs / denom, 2) if delivered_orders > 0 else 0.0,
        "night_store_cost_per_order": round(night_store_costs / denom, 2) if delivered_orders > 0 else 0.0,
    }


def compute_unit_economics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    hour_band: Optional[str] = None,
    week: Optional[int] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calculate full contribution-margin waterfall using cost_sheet & hourly rider tables.
    Fixed night store costs come from fact_store_night_costs (including zero-order nights)
    and are never applied to Day orders. When experiment_group is filtered, store-night
    costs are proportionally allocated by order share (descriptive).
    """
    ord_joins = _build_order_joins(week, experiment_group, alias="o")
    where_ord, ord_params = _build_order_filters(
        city, start_date, end_date, hour_band, week=week, experiment_group=experiment_group, alias="o"
    )
    snc_joins, where_snc, snc_params = _build_store_cost_filters(city, start_date, end_date, week=week, alias="snc")

    # 1. Day vs Night totals
    day_night_sql = f"""
        SELECT
            o.day_part,
            COUNT(*) AS delivered_orders,
            COALESCE(SUM(o.gmv), 0.0) AS gmv,
            COALESCE(SUM(o.discount), 0.0) AS discounts,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount)), 0.0) AS gross_profit,
            COALESCE(SUM(o.delivery_fee), 0.0) AS delivery_fee_revenue,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_revenue,
            COALESCE(SUM(r.rider_cost_per_order), 0.0) AS rider_costs,
            COALESCE(SUM(p.packaging_cost_per_order), 0.0) AS packaging_costs,
            COALESCE(SUM(
                CASE
                    WHEN o.day_part = 'Night' AND o.is_since_launch = TRUE AND snc.night_delivered_orders > 0
                        THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders
                    ELSE 0.0
                END
            ), 0.0) AS proportional_store_cost
        FROM fact_orders o
        {ord_joins}
        JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_ord}
        GROUP BY o.day_part
        ORDER BY o.day_part DESC
    """
    dn_rows = db.execute(text(day_night_sql), ord_params).mappings().all()

    total_store_night_cost = float(
        db.execute(
            text(f"SELECT COALESCE(SUM(snc.night_store_cost_inr), 0.0) FROM fact_store_night_costs snc {snc_joins} WHERE {where_snc}"),
            snc_params,
        ).scalar_one()
    )
    if hour_band is not None and "(Night)" not in hour_band:
        applicable_night_store_cost = 0.0
    elif experiment_group is not None:
        applicable_night_store_cost = sum(float(r["proportional_store_cost"]) for r in dn_rows if r["day_part"] == "Night")
    else:
        applicable_night_store_cost = total_store_night_cost

    day_vs_night: List[Dict[str, Any]] = []
    dn_map = {str(r["day_part"]): r for r in dn_rows}
    for dp in ["Night", "Day"]:
        row = dn_map.get(dp)
        if row is None and dp == "Night" and applicable_night_store_cost > 0:
            day_vs_night.append(
                _format_econ_row("Night", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, applicable_night_store_cost)
            )
        elif row is not None:
            snc_val = applicable_night_store_cost if dp == "Night" else 0.0
            day_vs_night.append(
                _format_econ_row(
                    dp,
                    int(row["delivered_orders"]),
                    float(row["gmv"]),
                    float(row["discounts"]),
                    float(row["gross_profit"]),
                    float(row["delivery_fee_revenue"]),
                    float(row["net_revenue"]),
                    float(row["rider_costs"]),
                    float(row["packaging_costs"]),
                    snc_val,
                )
            )

    # 2. By City
    city_sql = f"""
        SELECT
            o.city,
            o.day_part,
            COUNT(*) AS delivered_orders,
            COALESCE(SUM(o.gmv), 0.0) AS gmv,
            COALESCE(SUM(o.discount), 0.0) AS discounts,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount)), 0.0) AS gross_profit,
            COALESCE(SUM(o.delivery_fee), 0.0) AS delivery_fee_revenue,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_revenue,
            COALESCE(SUM(r.rider_cost_per_order), 0.0) AS rider_costs,
            COALESCE(SUM(p.packaging_cost_per_order), 0.0) AS packaging_costs,
            COALESCE(SUM(
                CASE
                    WHEN o.day_part = 'Night' AND o.is_since_launch = TRUE AND snc.night_delivered_orders > 0
                        THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders
                    ELSE 0.0
                END
            ), 0.0) AS proportional_store_cost
        FROM fact_orders o
        {ord_joins}
        JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_ord}
        GROUP BY o.city, o.day_part
        ORDER BY o.city, o.day_part DESC
    """
    city_snc_rows = db.execute(
        text(
            f"SELECT snc.city, COALESCE(SUM(snc.night_store_cost_inr), 0.0) AS snc "
            f"FROM fact_store_night_costs snc {snc_joins} WHERE {where_snc} GROUP BY snc.city"
        ),
        snc_params,
    ).fetchall()
    city_snc_map = {str(r[0]): float(r[1]) for r in city_snc_rows}

    city_rows = db.execute(text(city_sql), ord_params).mappings().all()
    city_row_map = {(str(r["city"]), str(r["day_part"])): r for r in city_rows}
    all_cities = sorted({str(r["city"]) for r in city_rows} | (set(city_snc_map.keys()) if experiment_group is None else set()))

    by_city: List[Dict[str, Any]] = []
    include_night_snc = hour_band is None or "(Night)" in hour_band
    for c in all_cities:
        for dp in ["Night", "Day"]:
            row = city_row_map.get((c, dp))
            if dp == "Night" and include_night_snc:
                snc_val = float(row["proportional_store_cost"]) if (experiment_group is not None and row is not None) else city_snc_map.get(c, 0.0)
            else:
                snc_val = 0.0
            if row is None:
                if dp == "Night" and snc_val > 0 and experiment_group is None:
                    item = _format_econ_row(f"{c} (Night)", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, snc_val)
                    item["city"] = c
                    item["day_part"] = dp
                    by_city.append(item)
                continue
            item = _format_econ_row(
                f"{c} ({dp})",
                int(row["delivered_orders"]),
                float(row["gmv"]),
                float(row["discounts"]),
                float(row["gross_profit"]),
                float(row["delivery_fee_revenue"]),
                float(row["net_revenue"]),
                float(row["rider_costs"]),
                float(row["packaging_costs"]),
                snc_val,
            )
            item["city"] = c
            item["day_part"] = dp
            by_city.append(item)

    # 3. By Hour Band
    hb_sql = f"""
        SELECT
            o.hour_band,
            o.day_part,
            COUNT(*) AS delivered_orders,
            COALESCE(SUM(o.gmv), 0.0) AS gmv,
            COALESCE(SUM(o.discount), 0.0) AS discounts,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount)), 0.0) AS gross_profit,
            COALESCE(SUM(o.delivery_fee), 0.0) AS delivery_fee_revenue,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_revenue,
            COALESCE(SUM(r.rider_cost_per_order), 0.0) AS rider_costs,
            COALESCE(SUM(p.packaging_cost_per_order), 0.0) AS packaging_costs,
            COALESCE(SUM(
                CASE
                    WHEN o.day_part = 'Night' AND o.is_since_launch = TRUE AND snc.night_delivered_orders > 0
                        THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders
                    ELSE 0.0
                END
            ), 0.0) AS active_store_night_cost
        FROM fact_orders o
        {ord_joins}
        JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_ord}
        GROUP BY o.hour_band, o.day_part
    """
    hb_rows = db.execute(text(hb_sql), ord_params).mappings().all()

    zero_order_cost = (
        0.0
        if experiment_group is not None
        else float(
            db.execute(
                text(
                    f"SELECT COALESCE(SUM(snc.night_store_cost_inr), 0.0) FROM fact_store_night_costs snc "
                    f"{snc_joins} WHERE {where_snc} AND snc.night_delivered_orders = 0"
                ),
                snc_params,
            ).scalar_one()
        )
    )
    total_night_orders_in_scope = sum(int(r["delivered_orders"]) for r in hb_rows if r["day_part"] == "Night")

    by_hour_band: List[Dict[str, Any]] = []
    for row in hb_rows:
        hb = str(row["hour_band"])
        dp = str(row["day_part"])
        n_ord = int(row["delivered_orders"])
        alloc = float(row["active_store_night_cost"])
        if dp == "Night" and zero_order_cost > 0 and total_night_orders_in_scope > 0:
            alloc += zero_order_cost * (n_ord / total_night_orders_in_scope)
        item = _format_econ_row(
            hb,
            n_ord,
            float(row["gmv"]),
            float(row["discounts"]),
            float(row["gross_profit"]),
            float(row["delivery_fee_revenue"]),
            float(row["net_revenue"]),
            float(row["rider_costs"]),
            float(row["packaging_costs"]),
            alloc,
        )
        item["hour_band"] = hb
        item["day_part"] = dp
        by_hour_band.append(item)

    by_hour_band.sort(key=lambda x: HOUR_BAND_ORDER.index(x["hour_band"]) if x["hour_band"] in HOUR_BAND_ORDER else 99)

    # 4. City x Hour Band breakdown
    chb_sql = f"""
        SELECT
            o.city,
            o.hour_band,
            o.day_part,
            COUNT(*) AS delivered_orders,
            COALESCE(SUM(o.gmv), 0.0) AS gmv,
            COALESCE(SUM(o.discount), 0.0) AS discounts,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount)), 0.0) AS gross_profit,
            COALESCE(SUM(o.delivery_fee), 0.0) AS delivery_fee_revenue,
            COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_revenue,
            COALESCE(SUM(r.rider_cost_per_order), 0.0) AS rider_costs,
            COALESCE(SUM(p.packaging_cost_per_order), 0.0) AS packaging_costs,
            COALESCE(SUM(
                CASE
                    WHEN o.day_part = 'Night' AND o.is_since_launch = TRUE AND snc.night_delivered_orders > 0
                        THEN snc.night_store_cost_inr * 1.0 / snc.night_delivered_orders
                    ELSE 0.0
                END
            ), 0.0) AS active_store_night_cost
        FROM fact_orders o
        {ord_joins}
        JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
        CROSS JOIN fact_packaging_costs p
        LEFT JOIN fact_store_night_costs snc ON o.store_id = snc.store_id AND o.order_date = snc.night_date
        WHERE {where_ord}
        GROUP BY o.city, o.hour_band, o.day_part
        ORDER BY o.city, o.hour_band
    """
    city_zero_map = {}
    if experiment_group is None:
        city_zero_rows = db.execute(
            text(
                f"SELECT snc.city, COALESCE(SUM(snc.night_store_cost_inr), 0.0) FROM fact_store_night_costs snc "
                f"{snc_joins} WHERE {where_snc} AND snc.night_delivered_orders = 0 GROUP BY snc.city"
            ),
            snc_params,
        ).fetchall()
        city_zero_map = {str(r[0]): float(r[1]) for r in city_zero_rows}
    chb_rows = db.execute(text(chb_sql), ord_params).mappings().all()
    city_night_ord_totals: Dict[str, int] = {}
    for r in chb_rows:
        if r["day_part"] == "Night":
            city_night_ord_totals[str(r["city"])] = city_night_ord_totals.get(str(r["city"]), 0) + int(r["delivered_orders"])

    by_city_hour_band: List[Dict[str, Any]] = []
    for row in chb_rows:
        c = str(row["city"])
        hb = str(row["hour_band"])
        dp = str(row["day_part"])
        n_ord = int(row["delivered_orders"])
        alloc = float(row["active_store_night_cost"])
        if dp == "Night" and city_zero_map.get(c, 0.0) > 0 and city_night_ord_totals.get(c, 0) > 0:
            alloc += city_zero_map[c] * (n_ord / city_night_ord_totals[c])
        item = _format_econ_row(
            f"{c} | {hb}",
            n_ord,
            float(row["gmv"]),
            float(row["discounts"]),
            float(row["gross_profit"]),
            float(row["delivery_fee_revenue"]),
            float(row["net_revenue"]),
            float(row["rider_costs"]),
            float(row["packaging_costs"]),
            alloc,
        )
        item["city"] = c
        item["hour_band"] = hb
        item["day_part"] = dp
        by_city_hour_band.append(item)

    # 5. Store-night cost summary by city & store
    snc_city_rows = db.execute(
        text(
            f"""
            SELECT
                snc.city,
                COUNT(DISTINCT snc.store_id) AS stores_count,
                COUNT(*) AS store_nights,
                SUM(CASE WHEN snc.night_delivered_orders = 0 THEN 1 ELSE 0 END) AS zero_order_nights,
                COALESCE(SUM(snc.night_store_cost_inr), 0.0) AS total_fixed_cost,
                COALESCE(SUM(snc.night_delivered_orders), 0) AS total_night_orders
            FROM fact_store_night_costs snc
            {snc_joins}
            WHERE {where_snc}
            GROUP BY snc.city
            ORDER BY total_night_orders DESC
            """
        ),
        snc_params,
    ).mappings().all()
    store_nights_summary = []
    for r in snc_city_rows:
        sn = int(r["store_nights"])
        n_ord = int(r["total_night_orders"])
        fc = float(r["total_fixed_cost"])
        store_nights_summary.append({
            "city": str(r["city"]),
            "stores_count": int(r["stores_count"]),
            "store_nights": sn,
            "zero_order_nights": int(r["zero_order_nights"]),
            "total_fixed_cost": round(fc, 2),
            "total_night_orders": n_ord,
            "avg_orders_per_store_night": round(n_ord / sn, 2) if sn else 0.0,
            "fixed_cost_per_order": round(fc / n_ord, 2) if n_ord else fc,
        })

    sum_city_night_snc = round(sum(x["night_store_costs"] for x in by_city if x["day_part"] == "Night"), 2)
    sum_hb_night_snc = round(sum(x["night_store_costs"] for x in by_hour_band if x["day_part"] == "Night"), 2)
    target_snc = round(applicable_night_store_cost, 2)
    reconciled = abs(sum_city_night_snc - target_snc) < 0.05 and (
        hour_band is not None or abs(sum_hb_night_snc - target_snc) < 0.05
    )

    return {
        "day_vs_night": day_vs_night,
        "by_city": by_city,
        "by_hour_band": by_hour_band,
        "by_city_hour_band": by_city_hour_band,
        "store_nights_summary": store_nights_summary,
        "reconciliation": {
            "total_eligible_store_night_cost": round(total_store_night_cost, 2),
            "applicable_store_night_cost": target_snc,
            "sum_city_night_store_cost": sum_city_night_snc,
            "sum_hour_band_night_store_cost": sum_hb_night_snc,
            "reconciled": bool(reconciled),
        },
    }


def compute_unit_economics_pandas(processed_dir: Path, raw_dir: Path) -> Dict[str, Any]:
    """Independent pure-Pandas unit economics verification against processed CSVs."""
    orders = pd.read_csv(processed_dir / "cleaned_orders.csv", low_memory=False)
    stores = pd.read_csv(processed_dir / "cleaned_stores.csv")
    rider_costs = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    with (raw_dir / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cs = json.load(f)

    deliv = orders[(orders["status"] == "DELIVERED") & (orders["order_date_ist"] >= "2026-09-28")].copy()
    deliv = deliv.merge(rider_costs, left_on="hour_ist", right_on="hour", how="left")

    gm = float(cs["gross_margin_on_goods"])
    pkg = float(cs["packaging_cost_per_order"])
    snc_rate = float(cs["night_store_cost_per_store_per_night_inr"])

    deliv["goods_margin"] = gm * (deliv["gmv"] - deliv["discount"])
    deliv["net_revenue"] = deliv["goods_margin"] + deliv["delivery_fee"]
    deliv["packaging_cost"] = pkg

    n_nights = deliv["order_date_ist"].nunique()
    n_night_stores = int(stores["night_enabled"].sum())
    total_store_cost = n_nights * n_night_stores * snc_rate

    out: Dict[str, Any] = {}
    for dp in ["Night", "Day"]:
        sub = deliv[deliv["day_part"] == dp]
        sc = total_store_cost if dp == "Night" else 0.0
        cm = float(sub["net_revenue"].sum() - sub["rider_cost_per_order"].sum() - sub["packaging_cost"].sum() - sc)
        out[dp] = {
            "delivered_orders": int(len(sub)),
            "gmv": round(float(sub["gmv"].sum()), 2),
            "net_revenue": round(float(sub["net_revenue"].sum()), 2),
            "rider_costs": round(float(sub["rider_cost_per_order"].sum()), 2),
            "packaging_costs": round(float(sub["packaging_cost"].sum()), 2),
            "night_store_costs": round(sc, 2),
            "contribution_margin": round(cm, 2),
            "contribution_margin_per_order": round(cm / len(sub), 2),
        }
    return out


def compute_pilot_sensitivity_scenarios(db: Session, launch_date: date = DEFAULT_LAUNCH_DATE) -> Dict[str, Any]:
    """
    Phase 9 Pre-Publication Sensitivity Analysis (Scenarios A, B, C).
    All scenarios explicitly label unverified operational assumptions rather than claiming causal optimality.
    """
    params = {"launch_date": launch_date}
    base = db.execute(
        text(
            """
            SELECT
                COUNT(*) AS n_orders,
                COALESCE(SUM(o.gmv), 0.0) AS gmv,
                COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_rev,
                COALESCE(SUM(r.rider_cost_per_order), 0.0) AS rider_costs,
                COALESCE(SUM(p.packaging_cost_per_order), 0.0) AS packaging_costs
            FROM fact_orders o
            JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
            CROSS JOIN fact_packaging_costs p
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.order_date >= :launch_date
              AND o.day_part = 'Night'
            """
        ),
        params,
    ).mappings().one()

    fixed_row = db.execute(
        text("SELECT COALESCE(SUM(night_store_cost_inr), 0.0) AS fixed_cost FROM fact_store_night_costs WHERE night_date >= :launch_date"),
        params,
    ).mappings().one()
    fixed_total = float(fixed_row["fixed_cost"])
    n_total = int(base["n_orders"])
    gmv_total = float(base["gmv"])
    net_rev_total = float(base["net_rev"])
    pack_total = float(base["packaging_costs"])

    # Scenario A: Gross basket eligibility thresholds (descriptive historical breakdown only)
    thresholds = [300, 400, 500, 600, 650, 700, 800]
    scenario_a: List[Dict[str, Any]] = []
    for t in thresholds:
        row = db.execute(
            text(
                """
                SELECT
                    COUNT(*) AS n,
                    COALESCE(SUM(o.gmv), 0.0) AS gmv,
                    COALESCE(AVG(o.gmv), 0.0) AS avg_gmv,
                    COALESCE(AVG(o.discount), 0.0) AS avg_disc,
                    COALESCE(SUM(o.delivery_fee), 0.0) AS collected_fee,
                    COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee - r.rider_cost_per_order - p.packaging_cost_per_order), 0.0) AS var_cm
                FROM fact_orders o
                JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
                CROSS JOIN fact_packaging_costs p
                WHERE o.status = 'DELIVERED'
                  AND o.is_test = FALSE
                  AND o.order_date >= :launch_date
                  AND o.day_part = 'Night'
                  AND o.gmv >= :thresh
                """
            ),
            {"launch_date": launch_date, "thresh": float(t)},
        ).mappings().one()
        n = int(row["n"])
        gmv = float(row["gmv"])
        vcm = float(row["var_cm"])
        scenario_a.append({
            "threshold_inr": t,
            "eligible_orders": n,
            "pct_night_orders": round(100.0 * n / n_total, 2) if n_total else 0.0,
            "eligible_gmv": round(gmv, 2),
            "pct_night_gmv": round(100.0 * gmv / gmv_total, 2) if gmv_total else 0.0,
            "avg_gmv": round(float(row["avg_gmv"]), 2),
            "avg_discount": round(float(row["avg_disc"]), 2),
            "observed_var_cm": round(vcm, 2),
            "observed_var_cm_per_order": round(vcm / n, 2) if n else 0.0,
        })

    # Scenario B: Night rider cost reduction from 58 -> 50 and 46 INR/order
    baseline_full_cm = net_rev_total - float(base["rider_costs"]) - pack_total - fixed_total
    scenario_b: List[Dict[str, Any]] = []
    for rc in [58.0, 50.0, 46.0]:
        rider_tot = rc * n_total
        var_cm = net_rev_total - rider_tot - pack_total
        full_cm = var_cm - fixed_total
        scenario_b.append({
            "rider_cost_per_order": rc,
            "rider_cost_total": round(rider_tot, 2),
            "variable_cm": round(var_cm, 2),
            "variable_cm_per_order": round(var_cm / n_total, 2) if n_total else 0.0,
            "fully_loaded_cm": round(full_cm, 2),
            "fully_loaded_cm_per_order": round(full_cm / n_total, 2) if n_total else 0.0,
            "savings_vs_baseline": round(full_cm - baseline_full_cm, 2),
        })

    # Scenario C: Theoretical fixed-cost impact of reducing night stores 4 -> 2 per city
    city_rows = db.execute(
        text(
            """
            SELECT
                o.city,
                COUNT(*) AS n,
                COALESCE(SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0.0) AS net_rev,
                COALESCE(SUM(r.rider_cost_per_order + p.packaging_cost_per_order), 0.0) AS var_cost
            FROM fact_orders o
            JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
            CROSS JOIN fact_packaging_costs p
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.order_date >= :launch_date
              AND o.day_part = 'Night'
            GROUP BY o.city
            ORDER BY o.city
            """
        ),
        params,
    ).mappings().all()
    snc_by_city = {
        str(r["city"]): float(r["fixed_cost"])
        for r in db.execute(
            text("SELECT city, COALESCE(SUM(night_store_cost_inr), 0.0) AS fixed_cost FROM fact_store_night_costs WHERE night_date >= :launch_date GROUP BY city"),
            params,
        ).mappings().all()
    }
    scenario_c: List[Dict[str, Any]] = []
    for r in city_rows:
        c = str(r["city"])
        n = int(r["n"])
        vcm = float(r["net_rev"]) - float(r["var_cost"])
        orig_fix = snc_by_city.get(c, 0.0)
        new_fix = orig_fix * 0.5
        scenario_c.append({
            "city": c,
            "night_orders": n,
            "variable_cm": round(vcm, 2),
            "baseline_fixed_cost": round(orig_fix, 2),
            "baseline_full_cm": round(vcm - orig_fix, 2),
            "baseline_cm_per_order": round((vcm - orig_fix) / n, 2) if n else 0.0,
            "stores_4to2_fixed_cost": round(new_fix, 2),
            "theoretical_fixed_savings": round(orig_fix - new_fix, 2),
            "theoretical_full_cm": round(vcm - new_fix, 2),
            "theoretical_cm_per_order": round((vcm - new_fix) / n, 2) if n else 0.0,
        })

    return {
        "scenario_a_basket_thresholds": scenario_a,
        "scenario_b_rider_costs": scenario_b,
        "scenario_c_store_consolidation": scenario_c,
        "assumptions_not_verified_by_dataset": [
            "Scenario A reflects historical basket composition only and does not estimate causal basket-expansion elasticity under a new MOV threshold.",
            "Scenario B assumes night rider payout reductions from ₹58 to ₹50 or ₹46 do not degrade rider supply or the 80.31% night on-time SLA.",
            "Scenario C assumes demand remains serviceable, remaining 2 stores absorb all orders, delivery coverage remains viable, rider costs do not increase, and no additional capacity costs arise.",
        ],
    }
