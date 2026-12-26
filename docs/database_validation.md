# Zippto Night Owl — Database Validation & Reconciliation (Phase 2)

## Loading Methodology

- Implemented in [`backend/app/services/warehouse_loader.py`](../backend/app/services/warehouse_loader.py).
- Reads Phase 1 cleaned datasets from `data/processed/` using chunked streaming (`chunksize=25000` / `50000`) for `cleaned_orders.csv` inside a single atomic transaction (`with target_engine.begin()`).
- Enforces idempotency via primary-key existence checks and logs `inserted_rows`, `updated_rows`, `skipped_rows`, and `target_row_count` per table in `data_load_audit`.

## PostgreSQL Connectivity Status

- Pre-flight check via `GET /api/health` and `scripts/run_phase2.py`:
  - **PostgreSQL status:** `disconnected` (`FATAL: password authentication failed for user "postgres"` on `localhost:5432`, because `.env` has not been created with local PostgreSQL 18 credentials).
  - Live PostgreSQL migration and data load have **not** been marked complete; all schema DDL, migrations, views, constraints, idempotency, and full 325,642-row reconciliation checks were executed and verified in automated `pytest` tests (`test_warehouse.py`) against an in-memory foreign-key-enforced relational database (`PRAGMA foreign_keys=ON`).

## Automated Integrity & Reconciliation Targets

Implemented in [`backend/app/services/warehouse_validation.py`](../backend/app/services/warehouse_validation.py):
- **Primary & Foreign Key Checks:** `0` duplicate `order_id`s, `0` duplicate experiment customers, `0` missing customer/store/rider FKs, `0` orphan refunds.
- **Business Rule Checks:** `0` invalid Night/Day classifications (`00:00 <= hour_key < 04:00`), `0` invalid `is_since_launch` flags (`>= 2026-09-28`), `0` store-night cost rows for non-night-enabled stores.
- **Phase 1 Count Reconciliation:**
  - `dim_customers`: `42,000`
  - `dim_stores`: `28` (`16` `night_enabled`)
  - `dim_riders`: `240`
  - `fact_orders`: `325,642` (`316,981` `DELIVERED` + `8,661` `CANCELLED`)
  - `vw_delivered_orders`: `316,981`
  - `fact_refunds`: `10,005`
  - `fact_experiment_assignments`: `42,000`
  - `fact_store_night_costs`: `896` (`16` stores × `56` nights)
