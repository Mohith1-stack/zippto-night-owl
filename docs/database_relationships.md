# Zippto Night Owl — Database Relationships & ER Diagram (Phase 2)

## Entity-Relationship Diagram

```mermaid
erDiagram
    dim_customers ||--o{ fact_orders : places
    dim_stores ||--o{ fact_orders : fulfills
    dim_riders ||--o{ fact_orders : delivers
    dim_date ||--o{ fact_orders : order_date
    dim_hour ||--o{ fact_orders : order_hour

    fact_orders ||--o{ fact_refunds : has_refunds
    dim_customers ||--o{ fact_refunds : receives
    dim_stores ||--o{ fact_refunds : processes
    dim_date ||--o{ fact_refunds : refund_date

    dim_customers ||--|| fact_experiment_assignments : assigned_to
    dim_date ||--o{ fact_experiment_assignments : assigned_on

    dim_hour ||--|| fact_rider_hourly_costs : priced_by_hour
    dim_stores ||--o{ fact_store_night_costs : incurs_nightly_cost
    dim_date ||--o{ fact_store_night_costs : night_date
    dim_date ||--o{ fact_packaging_costs : effective_from

    ingestion_runs ||--o{ data_quality_audit : logs_cleaning
    ingestion_runs ||--o{ data_load_audit : logs_loads
```

## Lineage & Integrity Guarantees

1. **Order-to-Refund Separation:** `fact_refunds.base_order_id` references `fact_orders.order_id` (1-to-many), preventing refund rows from inflating order counts while supporting multiple partial refunds per order.
2. **Dimension Integrity:** Every `fact_orders` row enforces valid foreign keys to `dim_customers`, `dim_stores`, `dim_riders`, `dim_date`, and `dim_hour`.
3. **Store-Night Cost Spine:** `fact_store_night_costs` covers the Cartesian product of `dim_stores WHERE night_enabled = TRUE` (`16` stores) × post-launch nights (`2026-09-28` to `2026-11-22`, `56` nights = `896` rows), ensuring zero-order store-nights are never dropped.
4. **Experiment Assignment Uniqueness:** `fact_experiment_assignments.customer_id` is both primary key and foreign key to `dim_customers`, guaranteeing 1:1 assignment per customer.
