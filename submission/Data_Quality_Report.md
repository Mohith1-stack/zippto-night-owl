# Zippto Night Owl — Data Quality Report (Phase 1)

*Generated directly from `data/raw/` via `backend/scripts/run_phase1.py` (`data/processed/data_quality_summary.json`).*

---

## 1. Original Dataset Inventory

| File | Rows | Columns | Exact Row Duplicates | Primary Key | Notes |
|---|---:|---:|---:|---|---|
| `orders.csv` | 340,249 | 15 | 1,133 | `order_id` (336,547 unique) | Mixed `app`/`legacy_pos` systems, messy cities, test & refund rows |
| `customers.csv` | 42,000 | 3 | 0 | `customer_id` (42,000 unique) | Canonical cities; 400 distinct `signup_date`s |
| `stores.csv` | 28 | 3 | 0 | `store_id` (28 unique) | 7 stores per city (4 `night_enabled=True`, 3 `False`) |
| `riders.csv` | 240 | 2 | 0 | `rider_id` (240 unique) | 60 riders per city |
| `experiment_assignment.csv` | 42,000 | 3 | 0 | `customer_id` (42,000 unique) | `free_delivery`: 21,098; `control`: 20,902; all `assigned_at = 2026-09-28` |
| `cost_rider_by_hour.csv` | 24 | 2 | 0 | `hour` (0–23) | ₹58 (00–03h), ₹42 (04–05h, 22–23h), ₹34 (06–21h) |
| `cost_sheet.json` | — | 4 keys | — | — | `gross_margin_on_goods=0.22`, `packaging=7.0`, `night_store_cost=2300.0` |

### Raw Orders Numeric & Null Profile
- `promo_code`: `280,899` nulls (`SAVE15`: `53,726`; `NIGHT15`: `5,624`).
- `delivered_minutes`: `18,921` nulls (exact sum of `10,128` `REFUNDED` + `8,793` `CANCELLED` rows; `0` nulls among `DELIVERED` rows).
- `gmv`: min `-3,166.67` (refund rows), max `4,088.40`, mean `538.10`, median `501.25`. No non-refund row has `gmv <= 0`, `discount < 0`, or `delivery_fee < 0`.

---

## 2. Identified Data-Quality Issues & Affected Rows

| # | Issue | Affected Rows (Raw) | Severity | Root Cause / Details |
|---|---|---:|---|---|
| 1 | **Duplicate `order_id` records** | **3,702** duplicate rows | High | `1,133` exact row duplicates + `2,569` cross-system/spelling duplicates where the same `order_id` appeared once in `legacy_pos` (UTC) and once in `app` (IST) or with different city casing. |
| 2 | **Mixed UTC & IST timestamps** | **102,224** UTC rows | Critical | All `legacy_pos` rows (`102,224`) carry `YYYY-MM-DDTHH:MM:SSZ` (UTC), while `app` rows (`238,025`) carry naive `YYYY-MM-DD HH:MM:SS` in IST. Ignoring UTC shifts `17,710` Day/Night classifications and `201` Launch classifications. |
| 3 | **Non-canonical city spellings** | **102,359** rows | Medium | 13 raw strings across 4 canonical cities (`Bombay`, `mumbai`, `bengaluru `, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad `, `Hyd`). |
| 4 | **QA test orders (`is_test=True`)** | **917** raw (`900` unique) | High | `customer_id = C_TEST_QA` (`T0*` order IDs); causes all `917` raw customer FK misses against `customers.csv`. |
| 5 | **Refund negative rows (`REFUNDED`)** | **10,128** raw (`10,005` unique) | High | Negative `gmv` (`-3,374,553.45` INR unique total), `-R` suffix on `order_id`, stamped exactly **+6.0 hours** after the parent `DELIVERED` order. |
| 6 | **Cancelled orders (`CANCELLED`)** | **8,793** raw (`8,661` unique) | Medium | Unfulfilled orders (`delivered_minutes` is null); must be excluded from delivered-order KPIs while retained for cancellation diagnostics. |

---

## 3. Cleaning Methodology

1. **City Normalization (`normalize_cities`):** Trims whitespace, lowercases, and maps to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`. Unknown strings are flagged (`is_unknown_city=True`) and routed to unresolved records rather than silently coerced.
2. **Timestamp Normalization (`normalize_timestamps_to_ist`):** Detects explicit timezone suffixes (`Z` / `±HH:MM`), parses them as UTC and converts to `Asia/Kolkata`; parses naive `app` timestamps directly in `Asia/Kolkata`. Preserves `created_at_raw` and adds tz-aware `created_at_ist`, `hour_ist`, `day_part` (`Night` iff `0 <= hour_ist < 4`), and `is_since_launch` (`>= 2026-09-28 00:00:00+05:30`).
3. **Duplicate Resolution (`detect_and_resolve_duplicates`):** Executed **after** city and IST normalization. Across all `3,702` duplicate `order_id`s, `2,569` showed raw differences, and **0** showed canonical business conflicts after normalization. Deterministic retention keeps `app` over `legacy_pos`, then earliest `created_at_raw`.
4. **Test Exclusion & Refund Separation:** Excludes `900` unique `is_test=True` orders; separates `10,005` unique `REFUNDED` rows into `refunds.csv`, strips `-R` to link `base_order_id` to parent orders, preserves negative `refund_amount`, and aggregates multiple refunds if present (`0` multi-refund orders observed, `0` orphan refunds).
5. **Cancelled Orders:** Retained in `cleaned_orders.csv` with `status='CANCELLED'`, `is_delivered=False`, `is_cancelled=True` so downstream delivered metrics cleanly filter `is_delivered == True`.

---

## 4. Before-and-After Counts Funnel

| Pipeline Stage | Before | Removed / Separated | After |
|---|---:|---:|---:|
| Raw `orders.csv` rows | 340,249 | 0 | 340,249 |
| Duplicate `order_id` removal | 340,249 | 3,702 | 336,547 |
| QA test order exclusion (`is_test=True`) | 336,547 | 900 | 335,647 |
| Refund row separation (`REFUNDED` → `refunds.csv`) | 335,647 | 10,005 | 325,642 |
| Unresolved invalid city / timestamp separation | 325,642 | 0 | 325,642 |
| Cancelled orders flagged (excluded from delivered metrics) | 325,642 | 8,661 | **316,981** |

---

## 5. Unresolved Records & Assumptions

- **Unresolved Orders:** `0` (`0` unknown cities, `0` invalid timestamps).
- **Orphan Refunds:** `0` (`10,005 / 10,005` matched `DELIVERED` parent orders).
- **Assumptions:** Naive `app` timestamps represent `Asia/Kolkata` wall-clock time (confirmed by identical 06:00–23:59 hourly distribution vs converted `legacy_pos` and zero 04:00–05:59 orders in both systems).

---

## 6. Validation Results

All primary-key, label, and referential-integrity checks in `backend/app/services/validation.py` **PASSED (`all_checks_passed = true`)**:
- `0` missing or duplicate primary keys across `cleaned_customers` (`42,000`), `cleaned_stores` (`28`), `cleaned_riders` (`240`), `cleaned_experiment_assignments` (`42,000`), and `cleaned_orders` (`325,642`).
- `0` invalid experiment group labels (only `control` and `free_delivery`).
- `0` missing foreign keys (`customer_id`, `store_id`, `rider_id`, `base_order_id`).
- `0` city mismatches between `cleaned_orders` and `customers`, `stores`, or `riders`.
