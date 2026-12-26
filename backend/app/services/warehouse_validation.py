from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy import Engine, text


def validate_warehouse(target_engine: Engine, expected_counts: Dict[str, int] | None = None) -> Dict[str, Any]:
    """Run automated integrity, reconciliation, and query-plan checks on the loaded warehouse."""
    with target_engine.connect() as conn:
        counts = {
            "dim_customers": int(conn.execute(text("SELECT COUNT(*) FROM dim_customers")).scalar_one()),
            "dim_stores": int(conn.execute(text("SELECT COUNT(*) FROM dim_stores")).scalar_one()),
            "dim_riders": int(conn.execute(text("SELECT COUNT(*) FROM dim_riders")).scalar_one()),
            "dim_date": int(conn.execute(text("SELECT COUNT(*) FROM dim_date")).scalar_one()),
            "dim_hour": int(conn.execute(text("SELECT COUNT(*) FROM dim_hour")).scalar_one()),
            "fact_orders": int(conn.execute(text("SELECT COUNT(*) FROM fact_orders")).scalar_one()),
            "delivered_orders": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_orders WHERE status = 'DELIVERED'")).scalar_one()
            ),
            "cancelled_orders": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_orders WHERE status = 'CANCELLED'")).scalar_one()
            ),
            "fact_refunds": int(conn.execute(text("SELECT COUNT(*) FROM fact_refunds")).scalar_one()),
            "fact_experiment_assignments": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_experiment_assignments")).scalar_one()
            ),
            "fact_rider_hourly_costs": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_rider_hourly_costs")).scalar_one()
            ),
            "fact_store_night_costs": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_store_night_costs")).scalar_one()
            ),
            "fact_packaging_costs": int(
                conn.execute(text("SELECT COUNT(*) FROM fact_packaging_costs")).scalar_one()
            ),
            "vw_delivered_orders": int(conn.execute(text("SELECT COUNT(*) FROM vw_delivered_orders")).scalar_one()),
        }

        integrity_checks = {
            "duplicate_order_ids": int(
                conn.execute(
                    text("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fact_orders")
                ).scalar_one()
            ),
            "duplicate_experiment_customers": int(
                conn.execute(
                    text("SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM fact_experiment_assignments")
                ).scalar_one()
            ),
            "orders_missing_customer": int(
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM fact_orders o LEFT JOIN dim_customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL"
                    )
                ).scalar_one()
            ),
            "orders_missing_store": int(
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM fact_orders o LEFT JOIN dim_stores s ON o.store_id = s.store_id WHERE s.store_id IS NULL"
                    )
                ).scalar_one()
            ),
            "orders_missing_rider": int(
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM fact_orders o LEFT JOIN dim_riders r ON o.rider_id = r.rider_id WHERE r.rider_id IS NULL"
                    )
                ).scalar_one()
            ),
            "refunds_missing_parent_order": int(
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM fact_refunds f LEFT JOIN fact_orders o ON f.base_order_id = o.order_id WHERE o.order_id IS NULL"
                    )
                ).scalar_one()
            ),
            "invalid_night_classification": int(
                conn.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM fact_orders
                        WHERE (hour_key BETWEEN 0 AND 3 AND day_part != 'Night')
                           OR (hour_key NOT BETWEEN 0 AND 3 AND day_part != 'Day')
                        """
                    )
                ).scalar_one()
            ),
            "invalid_launch_flag": int(
                conn.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM fact_orders
                        WHERE (order_date >= '2026-09-28' AND is_since_launch != :t)
                           OR (order_date < '2026-09-28' AND is_since_launch != :f)
                        """
                    ),
                    {"t": True, "f": False},
                ).scalar_one()
            ),
            "store_nights_for_non_night_stores": int(
                conn.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM fact_store_night_costs snc
                        JOIN dim_stores s ON snc.store_id = s.store_id
                        WHERE s.night_enabled = :f
                        """
                    ),
                    {"f": False},
                ).scalar_one()
            ),
        }

        reconciliation = {}
        if expected_counts:
            for k, exp_val in expected_counts.items():
                actual = counts.get(k)
                reconciliation[k] = {
                    "expected": exp_val,
                    "actual": actual,
                    "matched": actual == exp_val,
                }

        # Explain plan checks (EXPLAIN ANALYZE on PostgreSQL, EXPLAIN QUERY PLAN on SQLite)
        dialect = target_engine.dialect.name
        explain_prefix = "EXPLAIN ANALYZE" if dialect == "postgresql" else "EXPLAIN QUERY PLAN"
        sample_queries = {
            "city_night_filter": """
                SELECT city, COUNT(*), SUM(gmv)
                FROM fact_orders
                WHERE status = 'DELIVERED' AND is_since_launch = :t AND day_part = 'Night'
                GROUP BY city
            """,
            "experiment_join": """
                SELECT e.experiment_group, COUNT(o.order_id)
                FROM fact_experiment_assignments e
                LEFT JOIN fact_orders o
                    ON e.customer_id = o.customer_id
                   AND o.status = 'DELIVERED'
                   AND o.is_since_launch = :t
                   AND o.day_part = 'Night'
                GROUP BY e.experiment_group
            """,
            "store_night_coverage": """
                SELECT city, COUNT(*), SUM(night_store_cost_inr)
                FROM fact_store_night_costs
                GROUP BY city
            """,
        }
        explain_plans: Dict[str, List[str]] = {}
        for qname, qsql in sample_queries.items():
            rows = conn.execute(text(f"{explain_prefix} {qsql}"), {"t": True}).fetchall()
            explain_plans[qname] = [str(r) for r in rows]

    integrity_ok = all(v == 0 for v in integrity_checks.values())
    recon_ok = all(v["matched"] for v in reconciliation.values()) if reconciliation else True

    return {
        "dialect": target_engine.dialect.name,
        "counts": counts,
        "integrity_checks": integrity_checks,
        "reconciliation": reconciliation,
        "explain_plans": explain_plans,
        "all_checks_passed": bool(integrity_ok and recon_ok),
    }
