# Zippto Night Owl — SQL Analytical Views & Indexes (Phase 2)

All analytical views are defined in [`backend/migrations/versions/003_create_analytical_views.sql`](../backend/migrations/versions/003_create_analytical_views.sql) using normalized IST timestamps (`00:00 <= hour_key < 04:00` = `Night`; `>= 2026-09-28` = `is_since_launch`).

## Reusable SQL Views (11)

| View Name | Purpose | Source Tables |
|---|---|---|
| `vw_delivered_orders` | Canonical delivered orders enriched with aggregated refunds, date/week, store `night_enabled`, and `experiment_group` | `fact_orders`, `dim_date`, `dim_stores`, `fact_refunds`, `fact_experiment_assignments` |
| `vw_night_day_classification` | Night vs Day delivered volume, gross/refunded/net GMV, AOV, and on-time counts | `vw_delivered_orders` |
| `vw_daily_order_aggregates` | Daily orders, GMV, discounts, and delivery fees by city & day part | `vw_delivered_orders` |
| `vw_weekly_order_aggregates` | Weekly orders, active customers, GMV, and AOV by city, day part, and experiment group | `vw_delivered_orders` |
| `vw_city_performance` | City-level delivered volume, GMV, AOV, and on-time SLA | `vw_delivered_orders` |
| `vw_refund_aggregation` | Refund transactions and amounts grouped by parent order city, launch period, and day part | `fact_refunds`, `fact_orders` |
| `vw_customer_night_frequency` | Per-customer post-launch night delivered orders and GMV across all `42,000` users | `dim_customers`, `fact_experiment_assignments`, `vw_delivered_orders` |
| `vw_customer_daytime_behaviour` | Pre-launch vs post-launch daytime orders vs post-launch night orders per customer | `dim_customers`, `fact_experiment_assignments`, `vw_delivered_orders` |
| `vw_hourly_rider_costs` | Hourly rider cost joined with `dim_hour` bands | `dim_hour`, `fact_rider_hourly_costs` |
| `vw_store_night_fixed_costs` | Eligible night store-nights (`896` rows) with order counts & zero-order flag | `fact_store_night_costs`, `dim_date` |
| `vw_experiment_populations` | Assigned user counts and date bounds by experiment group and city | `fact_experiment_assignments`, `dim_customers` |

## Analytical Indexes (`002_create_indexes.sql`)

Indexes are targeted strictly to analytical filter/join predicates without over-indexing low-cardinality write paths:
- `fact_orders`: `customer_id`, `store_id`, `rider_id`, `city`, `created_at_ist`, `order_date`, `hour_band`, composite `(is_since_launch, day_part)`, composite `(status, is_since_launch)`, composite `(city, order_date)`.
- `fact_refunds`: `base_order_id`, `customer_id`, `city`, `refund_date`.
- `fact_experiment_assignments`: `experiment_group`.
- `fact_store_night_costs`: composite `(city, night_date)`.
- Dimensions: `dim_*.city`, `dim_date(is_since_launch, week_num)`, `dim_hour(hour_band)`.
