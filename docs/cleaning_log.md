# Phase 1 Cleaning Execution Log

- **Run Timestamp (UTC):** `2026-12-26T13:18:53.788637+00:00`
- **Source Directory:** `data/raw/` (all 8 source files verified via SHA-256 and schema checks)

## Step-by-Step Audit Trail

| Step | Action | Input Rows | Affected / Separated | Output Rows | Policy / Notes |
|---|---|---:|---:|---:|---|
| 1 | Raw Ingestion (`ingestion.py`) | 340,249 | 0 | 340,249 | Verified `orders.csv` SHA-256 `edc4f4fe...` |
| 2 | City Normalization (`cleaning.py`) | 340,249 | 102,359 | 340,249 | 13 raw variants → 4 canonical cities (`0` unknown) |
| 3 | Timestamp Normalization (`cleaning.py`) | 340,249 | 102,224 UTC | 340,249 | Explicit UTC converted to `Asia/Kolkata` (`0` invalid) |
| 4 | Duplicate Resolution (`cleaning.py`) | 340,249 | 3,702 removed | 336,547 | `1,133` exact + `2,569` cross-system; `0` post-norm conflicts; kept `app` > `legacy_pos` |
| 5 | QA Test Order Exclusion (`cleaning.py`) | 336,547 | 900 excluded | 335,647 | `is_test == True` (`C_TEST_QA`) removed from analytics |
| 6 | Refund Separation (`cleaning.py`) | 335,647 | 10,005 separated | 325,642 | `status == REFUNDED` moved to `refunds.csv`, linked on `base_order_id` (`0` orphans) |
| 7 | Unresolved Filter (`cleaning.py`) | 325,642 | 0 separated | 325,642 | `0` unresolved orders |
| 8 | Cancelled Flagging (`cleaning.py`) | 325,642 | 8,661 flagged | 316,981 delivered | `CANCELLED` retained with `is_delivered=False` |
| 9 | Dimension & FK Validation (`validation.py`) | 325,642 | 0 failures | Passed | 100% PK, FK, label, and city consistency verified |

## Database Integration Status
- Checked `/api/health` against `postgresql+psycopg2://postgres:***@localhost:5432/zippto_night_owl`.
- PostgreSQL 18 is listening on port `5432`, but `.env` has not been configured with the local `postgres` password (`FATAL: password authentication failed for user "postgres"`).
- Per Phase 1 protocol, database ingestion was **not** falsely claimed; raw & staging ORM schemas (`app/models/staging.py`) and idempotent loader (`app/services/db_loader.py`) are implemented and tested via transactional tests.
