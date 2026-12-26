# Zippto Night Owl — Database Schema Architecture (Phase 2)

## Architecture Overview

The warehouse follows a normalized star schema designed for PostgreSQL (`backend/app/models/warehouse.py` and `backend/migrations/versions/001_create_warehouse_tables.sql`), cleanly separating dimensions, order/refund/experiment transactions, cost schedules, and pipeline audit logs.

## Table Inventory & Grain

### A. Dimensions
| Table | Grain | Primary Key | Key Constraints |
|---|---|---|---|
| `dim_customers` | One row per customer | `customer_id` | `city IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')` |
| `dim_stores` | One row per dark store | `store_id` | `city` check, `night_enabled BOOLEAN` |
| `dim_riders` | One row per rider | `rider_id` | `city` check |
| `dim_date` | One row per IST calendar date | `date_key` | `week_num`, `is_since_launch` (`>= 2026-09-28`) |
| `dim_hour` | One row per IST hour (`0..23`) | `hour_key` | `0 <= hour_key <= 23`, `day_part IN ('Night','Day')` |

### B. Transaction Fact Tables
| Table | Grain | Primary Key | Foreign Keys & Constraints |
|---|---|---|---|
| `fact_orders` | One canonical non-test order (`DELIVERED` or `CANCELLED`) | `order_id` | FKs to `dim_customers`, `dim_stores`, `dim_riders`, `dim_date`, `dim_hour`; `is_test = FALSE`; `gmv >= 0`, `discount >= 0`, `delivery_fee >= 0` |
| `fact_refunds` | One refund transaction (`-R`) | `refund_id` | FK `base_order_id -> fact_orders(order_id)`, plus `dim_customers`, `dim_stores`, `dim_date`; `refund_amount < 0` |
| `fact_experiment_assignments` | One assignment per customer | `customer_id` | FK -> `dim_customers(customer_id)`, `dim_date(date_key)`; `experiment_group IN ('control','free_delivery')` |

### C. Cost Tables
| Table | Grain | Primary Key | Notes |
|---|---|---|---|
| `fact_rider_hourly_costs` | One payout rate per hour (`0..23`) | `hour_key` | FK -> `dim_hour(hour_key)` |
| `fact_store_night_costs` | One row per `night_enabled` store × post-launch night | `(store_id, night_date)` | FKs -> `dim_stores`, `dim_date`; includes zero-order nights (`is_zero_order_night`) |
| `fact_packaging_costs` | One active cost-sheet version | `cost_id` | Stores `0.22` gross margin, `7.00` packaging, `2300.00` store-night cost |

### D. Audit Tables
| Table | Grain | Primary Key | Notes |
|---|---|---|---|
| `ingestion_runs` | One row per pipeline run | `run_id` | Start/completion timestamps, source file SHA-256 JSON |
| `data_quality_audit` | One row per cleaning stage per run | `audit_id` | FK -> `ingestion_runs(run_id)` |
| `data_load_audit` | One row per target table per run | `load_audit_id` | Records `inserted_rows`, `updated_rows`, `skipped_rows`, `target_row_count` |

## Migration & Rollback Strategy
- Versioned SQL scripts live in `backend/migrations/versions/` (`001_create_warehouse_tables.sql`, `002_create_indexes.sql`, `003_create_analytical_views.sql`) and are applied in order via `app/services/migrations.py`, tracked in `schema_migrations`.
- Re-running migrations is safe and non-destructive (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `CREATE OR REPLACE VIEW`).
- Documented reverse-dependency rollbacks live in `backend/migrations/rollback/` (`003_drop_views.sql` → `002_drop_indexes.sql` → `001_drop_tables.sql`).
