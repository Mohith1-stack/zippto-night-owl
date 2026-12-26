from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.unit_economics import DEFAULT_LAUNCH_DATE

_CUST_CACHE: Dict[Tuple[Any, ...], Any] = {}


def _cache_key(db: Session, fn_name: str, *args: Any) -> Optional[Tuple[Any, ...]]:
    try:
        url_str = str(db.get_bind().url)
    except Exception:
        return None
    if ":memory:" in url_str or "mode=memory" in url_str:
        return None
    return (url_str, fn_name, *args)


def _load_customer_and_order_frames(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Build customer-grain summary across ALL assigned customers in scope (incl. zero-order users)
    and post-launch night order event frame for cohort/reactivation analysis.
    """
    ck = _cache_key(db, "_cust_frames", city, str(start_date), str(end_date))
    if ck and ck in _CUST_CACHE:
        c_df, n_df = _CUST_CACHE[ck]
        return c_df.copy(), n_df.copy()

    effective_start = start_date or DEFAULT_LAUNCH_DATE
    cust_where = "WHERE c.city = :city" if city else ""
    params: Dict[str, Any] = {"start_date": effective_start}
    if city:
        params["city"] = city
    end_clause = "AND o.order_date <= :end_date" if end_date else ""
    if end_date:
        params["end_date"] = end_date

    cust_sql = f"""
        WITH order_refunds AS (
            SELECT base_order_id, ABS(SUM(refund_amount)) AS refund_abs
            FROM fact_refunds
            GROUP BY base_order_id
        ),
        scoped_orders AS (
            SELECT
                o.customer_id,
                o.order_id,
                o.order_date,
                o.day_part,
                o.gmv,
                o.discount,
                o.delivery_fee,
                COALESCE(rf.refund_abs, 0.0) AS refund_abs,
                (p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
                  - rc.rider_cost_per_order - p.packaging_cost_per_order AS var_cm
            FROM fact_orders o
            JOIN fact_rider_hourly_costs rc ON o.hour_key = rc.hour_key
            CROSS JOIN fact_packaging_costs p
            LEFT JOIN order_refunds rf ON o.order_id = rf.base_order_id
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.order_date >= :start_date
              {end_clause}
        )
        SELECT
            c.customer_id,
            c.city,
            COUNT(o.order_id) AS delivered_orders,
            COALESCE(SUM(CASE WHEN o.day_part = 'Night' THEN 1 ELSE 0 END), 0) AS night_orders,
            COALESCE(SUM(CASE WHEN o.day_part = 'Day' THEN 1 ELSE 0 END), 0) AS day_orders,
            COALESCE(SUM(o.gmv), 0.0) AS gmv,
            COALESCE(SUM(o.gmv) - SUM(o.refund_abs), 0.0) AS net_gmv,
            COALESCE(SUM(CASE WHEN o.day_part = 'Night' THEN o.gmv ELSE 0.0 END), 0.0) AS night_gmv,
            COALESCE(SUM(CASE WHEN o.day_part = 'Day' THEN o.gmv ELSE 0.0 END), 0.0) AS day_gmv,
            COALESCE(SUM(o.var_cm), 0.0) AS variable_cm,
            MAX(o.order_date) AS last_order_date
        FROM dim_customers c
        LEFT JOIN scoped_orders o ON c.customer_id = o.customer_id
        {cust_where}
        GROUP BY c.customer_id, c.city
    """
    cust_rows = db.execute(text(cust_sql), params).mappings().all()
    cust_df = pd.DataFrame([dict(r) for r in cust_rows])
    if cust_df.empty:
        cust_df = pd.DataFrame(
            columns=[
                "customer_id",
                "city",
                "delivered_orders",
                "night_orders",
                "day_orders",
                "gmv",
                "net_gmv",
                "night_gmv",
                "day_gmv",
                "variable_cm",
                "last_order_date",
            ]
        )

    night_ord_sql = f"""
        SELECT
            o.customer_id,
            o.order_id,
            o.order_date,
            d.week_num
        FROM fact_orders o
        JOIN dim_date d ON o.order_date = d.date_key
        JOIN dim_customers c ON o.customer_id = c.customer_id
        WHERE o.status = 'DELIVERED'
          AND o.is_test = FALSE
          AND o.day_part = 'Night'
          AND o.order_date >= :start_date
          {end_clause}
          {('AND c.city = :city' if city else '')}
        ORDER BY o.customer_id, o.order_date
    """
    n_rows = db.execute(text(night_ord_sql), params).mappings().all()
    night_df = pd.DataFrame([dict(r) for r in n_rows])

    if ck:
        _CUST_CACHE[ck] = (cust_df.copy(), night_df.copy())
    return cust_df, night_df


def _summarize_segment(name: str, sub: pd.DataFrame, total_customers: int) -> Dict[str, Any]:
    cust_n = int(len(sub))
    orders_n = int(sub["delivered_orders"].sum()) if cust_n else 0
    night_n = int(sub["night_orders"].sum()) if cust_n else 0
    day_n = int(sub["day_orders"].sum()) if cust_n else 0
    gmv = float(sub["gmv"].sum()) if cust_n else 0.0
    net_gmv = float(sub["net_gmv"].sum()) if cust_n else 0.0
    vcm = float(sub["variable_cm"].sum()) if cust_n else 0.0
    return {
        "segment": name,
        "customers": cust_n,
        "customer_share_pct": round(100.0 * cust_n / total_customers, 2) if total_customers else 0.0,
        "delivered_orders": orders_n,
        "night_orders": night_n,
        "day_orders": day_n,
        "gmv": round(gmv, 2),
        "net_gmv": round(net_gmv, 2),
        "aov": round(gmv / orders_n, 2) if orders_n else 0.0,
        "orders_per_customer": round(orders_n / cust_n, 4) if cust_n else 0.0,
        "night_order_share_pct": round(100.0 * night_n / orders_n, 2) if orders_n else 0.0,
        "day_order_share_pct": round(100.0 * day_n / orders_n, 2) if orders_n else 0.0,
        "variable_contribution_margin": round(vcm, 2),
    }


def _scope_dict(city: Optional[str], start_date: Optional[date], end_date: Optional[date]) -> Dict[str, Optional[str]]:
    return {
        "city": city,
        "start_date": str(start_date or DEFAULT_LAUNCH_DATE),
        "end_date": str(end_date) if end_date else None,
    }


def get_customer_overlap(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Compare daytime purchasing between Night customers (>=1 night order) and Non-night customers."""
    cust_df, _ = _load_customer_and_order_frames(db, city=city, start_date=start_date, end_date=end_date)
    total_customers = len(cust_df)

    night_mask = cust_df["night_orders"] >= 1
    groups = [
        ("Night Customers (>=1 Night Order)", cust_df[night_mask]),
        ("Non-Night Customers (0 Night Orders)", cust_df[~night_mask]),
    ]

    comparison: List[Dict[str, Any]] = []
    for label, gdf in groups:
        n_cust = int(len(gdf))
        day_active = int((gdf["day_orders"] >= 1).sum()) if n_cust else 0
        day_orders = int(gdf["day_orders"].sum()) if n_cust else 0
        day_gmv = float(gdf["day_gmv"].sum()) if n_cust else 0.0
        day_repeat = int((gdf["day_orders"] >= 2).sum()) if n_cust else 0
        comparison.append({
            "group": label,
            "customers": n_cust,
            "customer_share_pct": round(100.0 * n_cust / total_customers, 2) if total_customers else 0.0,
            "daytime_active_customers": day_active,
            "daytime_conversion_pct": round(100.0 * day_active / n_cust, 2) if n_cust else 0.0,
            "daytime_delivered_orders": day_orders,
            "daytime_orders_per_customer": round(day_orders / n_cust, 4) if n_cust else 0.0,
            "daytime_gmv": round(day_gmv, 2),
            "daytime_gmv_per_customer": round(day_gmv / n_cust, 2) if n_cust else 0.0,
            "daytime_aov": round(day_gmv / day_orders, 2) if day_orders else 0.0,
            "avg_daytime_order_frequency_active": round(day_orders / day_active, 4) if day_active else 0.0,
            "repeat_daytime_customers": day_repeat,
            "repeat_daytime_pct": round(100.0 * day_repeat / day_active, 2) if day_active else 0.0,
        })

    channel_partition = [
        _summarize_segment(
            "Night-and-day customers",
            cust_df[(cust_df["night_orders"] >= 1) & (cust_df["day_orders"] >= 1)],
            total_customers,
        ),
        _summarize_segment(
            "Night-only customers",
            cust_df[(cust_df["night_orders"] >= 1) & (cust_df["day_orders"] == 0)],
            total_customers,
        ),
        _summarize_segment(
            "Day-only customers",
            cust_df[(cust_df["night_orders"] == 0) & (cust_df["day_orders"] >= 1)],
            total_customers,
        ),
        _summarize_segment(
            "No delivered purchases",
            cust_df[cust_df["delivered_orders"] == 0],
            total_customers,
        ),
    ]

    return {
        "scope": _scope_dict(city, start_date, end_date),
        "total_customers": total_customers,
        "causal_caveat": (
            "Observational comparison across all assigned customers including zero-order users. "
            "Night customers self-select into late-night ordering; differences in daytime purchasing reflect user engagement selection rather than a causal effect of night delivery."
        ),
        "night_vs_non_night": comparison,
        "channel_partition": channel_partition,
    }


def get_customer_segments(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Full behavioural customer segmentation with empirically derived P90 high-frequency threshold."""
    cust_df, _ = _load_customer_and_order_frames(db, city=city, start_date=start_date, end_date=end_date)
    total_customers = len(cust_df)

    night_buyers = cust_df[cust_df["night_orders"] >= 1]
    if night_buyers.empty:
        quantiles = {"p25": 0.0, "p50": 0.0, "p75": 0.0, "p90": 0.0, "p95": 0.0, "max": 0.0}
        hf_threshold = 6
    else:
        vals = night_buyers["night_orders"].to_numpy(dtype=float)
        quantiles = {
            "p25": float(np.percentile(vals, 25)),
            "p50": float(np.percentile(vals, 50)),
            "p75": float(np.percentile(vals, 75)),
            "p90": float(np.percentile(vals, 90)),
            "p95": float(np.percentile(vals, 95)),
            "max": float(np.max(vals)),
        }
        hf_threshold = max(2, int(round(quantiles["p90"])))

    channel_segments = [
        _summarize_segment("Night-only customers", cust_df[(cust_df["night_orders"] >= 1) & (cust_df["day_orders"] == 0)], total_customers),
        _summarize_segment("Day-only customers", cust_df[(cust_df["night_orders"] == 0) & (cust_df["day_orders"] >= 1)], total_customers),
        _summarize_segment("Night-and-day customers", cust_df[(cust_df["night_orders"] >= 1) & (cust_df["day_orders"] >= 1)], total_customers),
        _summarize_segment("No delivered purchases", cust_df[cust_df["delivered_orders"] == 0], total_customers),
    ]

    night_depth_segments = [
        _summarize_segment("One-time night customers (=1)", cust_df[cust_df["night_orders"] == 1], total_customers),
        _summarize_segment("Repeat night customers (>=2)", cust_df[cust_df["night_orders"] >= 2], total_customers),
        _summarize_segment(
            f"High-frequency night customers (>={hf_threshold}, >=P90)",
            cust_df[cust_df["night_orders"] >= hf_threshold],
            total_customers,
        ),
    ]

    return {
        "scope": _scope_dict(city, start_date, end_date),
        "total_customers": total_customers,
        "high_frequency_threshold_orders": hf_threshold,
        "night_frequency_quantiles": quantiles,
        "accounting_note": (
            "Channel segments are mutually exclusive and sum to total customers. "
            "High-frequency threshold (>=P90 night orders) is subset of Repeat night customers (>=2). "
            "Variable contribution excludes shared INR 2,300/store-night fixed store costs."
        ),
        "channel_segments": channel_segments,
        "night_depth_segments": night_depth_segments,
    }


def get_customer_rfm(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Supplementary empirical quintile RFM segmentation across active post-launch buyers."""
    cust_df, _ = _load_customer_and_order_frames(db, city=city, start_date=start_date, end_date=end_date)
    buyers = cust_df[cust_df["delivered_orders"] >= 1].copy()
    zero_count = int((cust_df["delivered_orders"] == 0).sum())

    if buyers.empty:
        return {
            "scope": _scope_dict(city, start_date, end_date),
            "as_of_date": str(end_date or DEFAULT_LAUNCH_DATE),
            "active_buyers": 0,
            "zero_order_customers": zero_count,
            "disclaimer": "No active buyers in selected filter slice.",
            "thresholds": {},
            "segments": [],
            "recency_histogram": [],
            "frequency_histogram": [],
        }

    max_dt = pd.to_datetime(buyers["last_order_date"]).max()
    as_of_str = str(max_dt.date())
    buyers["recency_days"] = (max_dt - pd.to_datetime(buyers["last_order_date"])).dt.days.astype(int)
    buyers["frequency"] = buyers["delivered_orders"].astype(int)
    buyers["monetary"] = buyers["gmv"].astype(float)
    buyers["is_night_buyer"] = (buyers["night_orders"] >= 1).astype(int)

    # Empirical rank-based quintile scores (handles ties deterministically)
    buyers["r_score"] = pd.qcut(buyers["recency_days"].rank(method="first"), q=5, labels=[5, 4, 3, 2, 1]).astype(int)
    buyers["f_score"] = pd.qcut(buyers["frequency"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    buyers["m_score"] = pd.qcut(buyers["monetary"].rank(method="first"), q=5, labels=[1, 2, 3, 4, 5]).astype(int)

    def _assign_rfm(row: pd.Series) -> str:
        r, f, m = int(row["r_score"]), int(row["f_score"]), int(row["m_score"])
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if f >= 4 and r >= 3:
            return "Loyal Customers"
        if r >= 4 and f >= 2:
            return "Potential Loyalists"
        if r >= 4 and f == 1:
            return "Recent Customers"
        if r <= 2 and f >= 3:
            return "At Risk"
        return "Hibernating"

    buyers["rfm_segment"] = buyers.apply(_assign_rfm, axis=1)

    rules = {
        "Champions": "R >= 4 & F >= 4 & M >= 4",
        "Loyal Customers": "F >= 4 & R >= 3 (excluding Champions)",
        "Potential Loyalists": "R >= 4 & F in {2,3} (or R>=4 & F>=4 & M<4)",
        "Recent Customers": "R >= 4 & F == 1",
        "At Risk": "R <= 2 & F >= 3",
        "Hibernating": "Remaining low-recency / low-frequency active buyers",
    }
    order = ["Champions", "Loyal Customers", "Potential Loyalists", "Recent Customers", "At Risk", "Hibernating"]
    active_n = len(buyers)

    segments: List[Dict[str, Any]] = []
    for seg in order:
        sub = buyers[buyers["rfm_segment"] == seg]
        cnt = int(len(sub))
        if cnt == 0:
            continue
        segments.append({
            "rfm_segment": seg,
            "rule_summary": rules[seg],
            "customers": cnt,
            "buyer_share_pct": round(100.0 * cnt / active_n, 2),
            "avg_recency_days": round(float(sub["recency_days"].mean()), 2),
            "avg_frequency": round(float(sub["frequency"].mean()), 2),
            "avg_monetary": round(float(sub["monetary"].mean()), 2),
            "total_gmv": round(float(sub["monetary"].sum()), 2),
            "night_buyer_share_pct": round(100.0 * float(sub["is_night_buyer"].mean()), 2),
        })

    thresholds = {
        "recency_days_quintiles": [round(float(x), 1) for x in np.percentile(buyers["recency_days"], [0, 20, 40, 60, 80, 100])],
        "frequency_quintiles": [round(float(x), 1) for x in np.percentile(buyers["frequency"], [0, 20, 40, 60, 80, 100])],
        "monetary_inr_quintiles": [round(float(x), 2) for x in np.percentile(buyers["monetary"], [0, 20, 40, 60, 80, 100])],
    }

    r_bins = [
        ("0-3 days", (buyers["recency_days"] >= 0) & (buyers["recency_days"] <= 3)),
        ("4-7 days", (buyers["recency_days"] >= 4) & (buyers["recency_days"] <= 7)),
        ("8-14 days", (buyers["recency_days"] >= 8) & (buyers["recency_days"] <= 14)),
        ("15-28 days", (buyers["recency_days"] >= 15) & (buyers["recency_days"] <= 28)),
        ("29+ days", buyers["recency_days"] >= 29),
    ]
    recency_hist = [{"bucket": lbl, "customers": int(m.sum())} for lbl, m in r_bins]

    f_bins = [
        ("1 order", buyers["frequency"] == 1),
        ("2-3 orders", (buyers["frequency"] >= 2) & (buyers["frequency"] <= 3)),
        ("4-5 orders", (buyers["frequency"] >= 4) & (buyers["frequency"] <= 5)),
        ("6-8 orders", (buyers["frequency"] >= 6) & (buyers["frequency"] <= 8)),
        ("9+ orders", buyers["frequency"] >= 9),
    ]
    freq_hist = [{"bucket": lbl, "customers": int(m.sum())} for lbl, m in f_bins]

    return {
        "scope": _scope_dict(city, start_date, end_date),
        "as_of_date": as_of_str,
        "active_buyers": active_n,
        "zero_order_customers": zero_count,
        "disclaimer": (
            "RFM segmentation is a supplementary descriptive heuristic derived from empirical buyer quintiles within the selected period. "
            "Labels such as 'Champions' or 'At Risk' are heuristic groupings rather than fixed customer traits."
        ),
        "thresholds": thresholds,
        "segments": segments,
        "recency_histogram": recency_hist,
        "frequency_histogram": freq_hist,
    }


def get_customer_cohorts(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Eligibility-aware weekly night-purchase cohort retention, repeat rate, and reactivation."""
    _, night_df = _load_customer_and_order_frames(db, city=city, start_date=start_date, end_date=end_date)
    if night_df.empty:
        return {
            "scope": _scope_dict(city, start_date, end_date),
            "max_observable_week": 0,
            "metric_distinctions": {},
            "cohort_summaries": [],
            "matrix": [],
            "weekly_returning_trend": [],
        }

    max_obs_week = int(night_df["week_num"].max())
    first_wk = night_df.groupby("customer_id", as_index=False).agg(
        cohort_week=("week_num", "min"),
        total_night_orders=("order_id", "count"),
        active_weeks=("week_num", "nunique"),
        min_week=("week_num", "min"),
        max_week=("week_num", "max"),
    )
    # Reactivated = ordered in >=2 distinct weeks AND skipped at least one calendar week between min and max active week
    first_wk["reactivated"] = (
        (first_wk["max_week"] - first_wk["min_week"] >= 2)
        & (first_wk["active_weeks"] < (first_wk["max_week"] - first_wk["min_week"] + 1))
    )

    wk_starts = (
        night_df.groupby("week_num", as_index=False)["order_date"]
        .min()
        .set_index("week_num")["order_date"]
        .to_dict()
    )

    merged = night_df.merge(first_wk[["customer_id", "cohort_week"]], on="customer_id", how="left")
    merged["week_offset"] = merged["week_num"] - merged["cohort_week"]

    cohort_sizes = first_wk.groupby("cohort_week").size().to_dict()
    active_by_cell = (
        merged.groupby(["cohort_week", "week_offset"])["customer_id"]
        .nunique()
        .to_dict()
    )

    matrix: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []

    for cw in sorted(cohort_sizes.keys()):
        c_size = int(cohort_sizes[cw])
        max_off = max_obs_week - int(cw)
        w1_elig = (cw + 1) <= max_obs_week
        w2_elig = (cw + 2) <= max_obs_week
        w1_pct = round(100.0 * active_by_cell.get((cw, 1), 0) / c_size, 1) if w1_elig else None
        w2_pct = round(100.0 * active_by_cell.get((cw, 2), 0) / c_size, 1) if w2_elig else None

        sub_c = first_wk[first_wk["cohort_week"] == cw]
        rep_buyers = int((sub_c["total_night_orders"] >= 2).sum())
        reactivated = int(sub_c["reactivated"].sum())

        summaries.append({
            "cohort_week": int(cw),
            "week_start": str(wk_starts.get(cw, "")),
            "cohort_size": c_size,
            "week1_eligible": w1_elig,
            "week1_retention_pct": w1_pct,
            "week2_eligible": w2_elig,
            "week2_retention_pct": w2_pct,
            "repeat_buyers": rep_buyers,
            "repeat_purchase_pct": round(100.0 * rep_buyers / c_size, 1) if c_size else 0.0,
            "reactivated_users": reactivated,
        })

        for off in range(0, max_off + 1):
            act = int(active_by_cell.get((cw, off), 0))
            matrix.append({
                "cohort_week": int(cw),
                "cohort_size": c_size,
                "week_offset": int(off),
                "calendar_week": int(cw + off),
                "active_users": act,
                "retention_pct": round(100.0 * act / c_size, 1) if c_size else 0.0,
                "eligible": True,
            })

    # Weekly new vs returning active night buyers
    wk_trend: List[Dict[str, Any]] = []
    for wk in sorted(merged["week_num"].unique()):
        sub_w = merged[merged["week_num"] == wk]
        new_u = int(sub_w[sub_w["cohort_week"] == wk]["customer_id"].nunique())
        ret_u = int(sub_w[sub_w["cohort_week"] < wk]["customer_id"].nunique())
        wk_trend.append({
            "week_num": int(wk),
            "week_start": str(wk_starts.get(wk, "")),
            "active_night_customers": new_u + ret_u,
            "new_night_customers": new_u,
            "returning_night_customers": ret_u,
        })

    return {
        "scope": _scope_dict(city, start_date, end_date),
        "max_observable_week": max_obs_week,
        "metric_distinctions": {
            "repeat_order_rate": "Percentage of night buyers placing >=2 delivered night orders at any time post-launch (includes same-week repeats).",
            "weekly_cohort_retention": "Percentage of an acquisition cohort returning in a specific subsequent eligible calendar week (cohort_week + offset <= max_observable_week).",
            "customer_reactivation": "Buyers who had at least one gap week with zero night orders between active night-order weeks and subsequently returned.",
        },
        "cohort_summaries": summaries,
        "matrix": matrix,
        "weekly_returning_trend": wk_trend,
    }


def get_customer_retention_detail(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Combined detailed customer retention endpoint unifying summary, overlap, frequency, and cohorts."""
    cust_df, _ = _load_customer_and_order_frames(db, city=city, start_date=start_date, end_date=end_date)
    night_buyers = cust_df[cust_df["night_orders"] >= 1]
    nc = int(len(night_buyers))
    rc = int((night_buyers["night_orders"] >= 2).sum())
    tot_n = int(night_buyers["night_orders"].sum())

    buckets = [
        ("1 order", night_buyers["night_orders"] == 1),
        ("2 orders", night_buyers["night_orders"] == 2),
        ("3 orders", night_buyers["night_orders"] == 3),
        ("4 orders", night_buyers["night_orders"] == 4),
        ("5 orders", night_buyers["night_orders"] == 5),
        ("6+ orders", night_buyers["night_orders"] >= 6),
    ]
    freq_dist = [{"bucket": lbl, "customers": int(m.sum())} for lbl, m in buckets if int(m.sum()) > 0]

    return {
        "scope": _scope_dict(city, start_date, end_date),
        "summary": {
            "total_customers": int(len(cust_df)),
            "night_customers": nc,
            "repeat_night_customers": rc,
            "one_time_night_customers": nc - rc,
            "total_night_orders": tot_n,
            "night_repeat_rate_pct": round(100.0 * rc / nc, 2) if nc else 0.0,
            "night_orders_per_night_buyer": round(tot_n / nc, 4) if nc else 0.0,
        },
        "frequency_distribution": freq_dist,
        "overlap": get_customer_overlap(db, city=city, start_date=start_date, end_date=end_date),
        "cohorts": get_customer_cohorts(db, city=city, start_date=start_date, end_date=end_date),
    }
