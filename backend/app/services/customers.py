from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.unit_economics import DEFAULT_LAUNCH_DATE


def get_customer_retention_metrics(
    db: Session,
    city: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    experiment_group: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Customer behaviour, night repeat rate, frequency distribution, weekly returning trend,
    night cohort retention, and validated daytime purchasing overlap among night users.
    """
    effective_start = start_date or DEFAULT_LAUNCH_DATE
    cust_clauses = []
    cust_params: Dict[str, Any] = {"launch_date": effective_start}
    if city:
        cust_clauses.append("c.city = :city")
        cust_params["city"] = city
    if experiment_group:
        cust_clauses.append("e.experiment_group = :experiment_group")
        cust_params["experiment_group"] = experiment_group
    cust_where = ("WHERE " + " AND ".join(cust_clauses)) if cust_clauses else ""

    ord_end_clause = "AND o.order_date <= :end_date" if end_date else ""
    if end_date:
        cust_params["end_date"] = end_date

    # 1. Night buyer counts & frequency distribution
    freq_sql = f"""
        WITH user_night AS (
            SELECT
                c.customer_id,
                COUNT(o.order_id) AS night_orders
            FROM dim_customers c
            LEFT JOIN fact_experiment_assignments e ON c.customer_id = e.customer_id
            LEFT JOIN fact_orders o
                ON c.customer_id = o.customer_id
               AND o.status = 'DELIVERED'
               AND o.is_test = FALSE
               AND o.day_part = 'Night'
               AND o.order_date >= :launch_date
               {ord_end_clause}
            {cust_where}
            GROUP BY c.customer_id
        )
        SELECT
            COUNT(*) AS total_customers,
            SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) AS night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
            SUM(CASE WHEN night_orders = 1 THEN 1 ELSE 0 END) AS one_time_night_customers,
            COALESCE(SUM(night_orders), 0) AS total_night_orders
        FROM user_night
    """
    summary = dict(db.execute(text(freq_sql), cust_params).mappings().one())
    nc = int(summary["night_customers"] or 0)
    rc = int(summary["repeat_night_customers"] or 0)
    tot_n = int(summary["total_night_orders"] or 0)
    summary["night_repeat_rate_pct"] = round(100.0 * rc / nc, 2) if nc else 0.0
    summary["night_orders_per_night_buyer"] = round(tot_n / nc, 4) if nc else 0.0

    # 2. Frequency distribution buckets (1, 2, 3, 4, 5, 6+)
    dist_sql = f"""
        WITH user_night AS (
            SELECT
                o.customer_id,
                COUNT(*) AS night_orders
            FROM fact_orders o
            JOIN dim_customers c ON o.customer_id = c.customer_id
            LEFT JOIN fact_experiment_assignments e ON o.customer_id = e.customer_id
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.day_part = 'Night'
              AND o.order_date >= :launch_date
              {ord_end_clause}
              {('AND c.city = :city' if city else '')}
              {('AND e.experiment_group = :experiment_group' if experiment_group else '')}
            GROUP BY o.customer_id
        )
        SELECT
            CASE
                WHEN night_orders >= 6 THEN '6+ orders'
                WHEN night_orders = 1 THEN '1 order'
                ELSE CAST(night_orders AS TEXT) || ' orders'
            END AS bucket,
            MIN(night_orders) AS sort_order,
            COUNT(*) AS customers
        FROM user_night
        GROUP BY bucket
        ORDER BY sort_order
    """
    freq_dist = [
        {"bucket": str(r["bucket"]), "customers": int(r["customers"])}
        for r in db.execute(text(dist_sql), cust_params).mappings().all()
    ]

    # 3. Weekly New vs Returning Night Customers
    wk_cust_sql = f"""
        WITH night_orders AS (
            SELECT
                o.customer_id,
                o.order_date,
                d.week_num
            FROM fact_orders o
            JOIN dim_date d ON o.order_date = d.date_key
            JOIN dim_customers c ON o.customer_id = c.customer_id
            LEFT JOIN fact_experiment_assignments e ON o.customer_id = e.customer_id
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.day_part = 'Night'
              AND o.order_date >= :launch_date
              {ord_end_clause}
              {('AND c.city = :city' if city else '')}
              {('AND e.experiment_group = :experiment_group' if experiment_group else '')}
        ),
        first_wk AS (
            SELECT customer_id, MIN(week_num) AS cohort_week
            FROM night_orders
            GROUP BY customer_id
        )
        SELECT
            n.week_num,
            COUNT(DISTINCT n.customer_id) AS active_night_customers,
            COUNT(DISTINCT CASE WHEN f.cohort_week = n.week_num THEN n.customer_id END) AS new_night_customers,
            COUNT(DISTINCT CASE WHEN f.cohort_week < n.week_num THEN n.customer_id END) AS returning_night_customers
        FROM night_orders n
        JOIN first_wk f ON n.customer_id = f.customer_id
        GROUP BY n.week_num
        ORDER BY n.week_num
    """
    weekly_returning = [dict(r) for r in db.execute(text(wk_cust_sql), cust_params).mappings().all()]

    # 4. Night Cohort Retention Matrix (cohort_week x relative week offset)
    cohort_sql = f"""
        WITH night_orders AS (
            SELECT o.customer_id, d.week_num
            FROM fact_orders o
            JOIN dim_date d ON o.order_date = d.date_key
            JOIN dim_customers c ON o.customer_id = c.customer_id
            LEFT JOIN fact_experiment_assignments e ON o.customer_id = e.customer_id
            WHERE o.status = 'DELIVERED'
              AND o.is_test = FALSE
              AND o.day_part = 'Night'
              AND o.order_date >= :launch_date
              {ord_end_clause}
              {('AND c.city = :city' if city else '')}
              {('AND e.experiment_group = :experiment_group' if experiment_group else '')}
        ),
        first_wk AS (
            SELECT customer_id, MIN(week_num) AS cohort_week
            FROM night_orders
            GROUP BY customer_id
        ),
        cohort_sizes AS (
            SELECT cohort_week, COUNT(*) AS cohort_users
            FROM first_wk
            GROUP BY cohort_week
        )
        SELECT
            f.cohort_week,
            cs.cohort_users,
            (n.week_num - f.cohort_week) AS week_offset,
            COUNT(DISTINCT n.customer_id) AS active_users,
            ROUND(100.0 * COUNT(DISTINCT n.customer_id) / cs.cohort_users, 1) AS retention_pct
        FROM night_orders n
        JOIN first_wk f ON n.customer_id = f.customer_id
        JOIN cohort_sizes cs ON f.cohort_week = cs.cohort_week
        GROUP BY f.cohort_week, cs.cohort_users, week_offset
        ORDER BY f.cohort_week, week_offset
    """
    cohorts = [dict(r) for r in db.execute(text(cohort_sql), cust_params).mappings().all()]

    # 5. Daytime Purchasing Behaviour Overlap (Pre vs Post launch Day orders for Night adopters vs Non-night users)
    overlap_sql = f"""
        WITH user_day AS (
            SELECT
                c.customer_id,
                SUM(CASE WHEN o.is_since_launch = FALSE AND o.day_part = 'Day' THEN 1 ELSE 0 END) AS pre_day_orders,
                SUM(CASE WHEN o.is_since_launch = TRUE AND o.day_part = 'Day' THEN 1 ELSE 0 END) AS post_day_orders,
                SUM(CASE WHEN o.is_since_launch = TRUE AND o.day_part = 'Night' THEN 1 ELSE 0 END) AS post_night_orders
            FROM dim_customers c
            LEFT JOIN fact_experiment_assignments e ON c.customer_id = e.customer_id
            LEFT JOIN fact_orders o
                ON c.customer_id = o.customer_id
               AND o.status = 'DELIVERED'
               AND o.is_test = FALSE
            {cust_where}
            GROUP BY c.customer_id
        )
        SELECT
            CASE WHEN post_night_orders > 0 THEN 'Night Adopters (>=1 Night Order)' ELSE 'Non-Night Users (0 Night Orders)' END AS segment,
            COUNT(*) AS customers,
            ROUND(AVG(pre_day_orders), 4) AS pre_launch_day_orders_per_user,
            ROUND(AVG(post_day_orders), 4) AS post_launch_day_orders_per_user,
            ROUND(AVG(post_day_orders) - AVG(pre_day_orders), 4) AS delta_day_orders_per_user
        FROM user_day
        GROUP BY segment
        ORDER BY customers ASC
    """
    daytime_overlap = [dict(r) for r in db.execute(text(overlap_sql), cust_params).mappings().all()]

    return {
        "summary": summary,
        "frequency_distribution": freq_dist,
        "weekly_new_vs_returning": weekly_returning,
        "cohort_retention": cohorts,
        "daytime_purchasing_overlap": daytime_overlap,
    }
