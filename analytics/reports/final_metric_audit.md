# Zippto Night Owl — Final Numerical Consistency & Metric Audit

**Audit Date:** 2026-12-26  
**Analytical Source Verified:** `local_sqlite_test_db` (`data/processed/zippto_test_warehouse.db`), because local PostgreSQL 18 (`localhost:5432`) returns `FATAL: password authentication failed for user "postgres"`.  
**Rounding Policy:** Currency values are displayed to 2 decimal places (`₹`) or rounded to whole INR for summary totals; order counts are exact integers; percentages use 2 decimal places (4 decimal places for `night_share_pct` `16.8904%` to preserve numerator/denominator exactness); per-user rates use 4 decimal places (`0.7467` vs `0.6501`).

---

## 1. Cross-Phase Numerical Audit Matrix (22 Checklist Benchmarks)

| # | Metric / Benchmark | Target Benchmark | Verified Observed Value | SQL Query / Python Module | Audit Status |
|---:|---|---:|---:|---|---|
| 1 | Delivered Orders (All 16 Weeks) | `316,981` | `316,981` | `q01_delivered_orders.sql` / `fact_orders` | **MATCH** |
| 2 | Since-Launch Delivered Orders (`>= 2026-09-28`) | `173,726` | `173,726` | `q03_night_order_share.sql` / `metrics.py` | **MATCH** |
| 3 | Post-Launch Night Orders (`00:00–03:59 IST`) | `29,343` | `29,343` | `q03_night_order_share.sql` / `unit_economics.py` | **MATCH** |
| 4 | Post-Launch Night Order Share | `16.8904%` | `16.8904%` | `q03_night_order_share.sql` / `metrics.py` | **MATCH** |
| 5 | Night Gross AOV (Since Launch) | `₹475.08` | `₹475.08` | `q04_night_day_aov.sql` / `metrics.py` | **MATCH** |
| 6 | Day Gross AOV (Since Launch) | `₹575.30` | `₹575.30` | `q04_night_day_aov.sql` / `metrics.py` | **MATCH** |
| 7 | Night On-Time Delivery % | `80.31%` | `80.31%` | `q05_on_time_delivery.sql` / `metrics.py` | **MATCH** |
| 8 | Day On-Time Delivery % | `66.58%` | `66.58%` | `q05_on_time_delivery.sql` / `metrics.py` | **MATCH** |
| 9 | Night Contribution Margin / Order | `-₹21.52` | `-₹21.52` (`-₹631,513.43` total) | `q06_contribution_margin.sql` / `unit_economics.py` | **MATCH** |
| 10 | Day Contribution Margin / Order | `+₹97.17` | `+₹97.17` (`₹14,030,313.76` total) | `q06_contribution_margin.sql` / `unit_economics.py` | **MATCH** |
| 11 | Worst City Night CM / Order (Hyderabad) | `-₹52.14` | `-₹52.14` (`-₹263,896.17` total) | `q07_worst_night_city.sql` / `unit_economics.py` | **MATCH** |
| 12 | Night Repeat Rate (`>=2` / `>=1` night buyers) | `85.72%` | `85.72%` (`7,687 / 8,968`) | `q08_night_repeat_rate.sql` / `metrics.py` | **MATCH** |
| 13 | Night Refund Rate (% of Delivered GMV) | `2.72%` | `2.72%` | `q09_refund_rate.sql` / `metrics.py` | **MATCH** |
| 14 | Day Refund Rate (% of Delivered GMV) | `1.81%` | `1.81%` | `q09_refund_rate.sql` / `metrics.py` | **MATCH** |
| 15 | Duplicate Order Rows Removed | `3,702` | `3,702` (`1,133` exact + `2,569` cross-system) | `q10_duplicate_rows.sql` / `cleaning.py` | **MATCH** |
| 16 | Raw Rows Explicitly Stamped in UTC | `102,224` | `102,224` (`legacy_pos`) | `q11_utc_timestamps.sql` / `cleaning.py` | **MATCH** |
| 17 | Free-Delivery Night Orders / Assigned User | `0.7467` | `0.7467` (`15,754 / 21,098`) | `q12_experiment_orders.sql` / `experiment.py` | **MATCH** |
| 18 | Control Night Orders / Assigned User | `0.6501` | `0.6501` (`13,589 / 20,902`) | `q12_experiment_orders.sql` / `experiment.py` | **MATCH** |
| 19 | Experiment Night Frequency Lift | `+14.86%` | `+14.85%` (Q12 SQL) / `+14.86%` (Phase 4) | See Reconciliation Note below | **RECONCILED** |
| 20 | Free-Delivery Variable CM / Assigned User Impact | `-₹12.48` | `-₹12.48` (`₹27.82` vs `₹40.30`, `p = 9.999e-5`) | `experiment.py` | **MATCH** |
| 21 | Historical 28-Day Forecast Night Orders | `14,152` | `14,152` (`3,538.0/wk`, `505.43/day`) | `forecasting.py` (Cutoff `2026-11-22`) | **MATCH** |
| 22 | Cumulative Path Prediction Intervals (80% / 95%) | Path-based PI | 80%: `[13,974.0, 14,329.0]`; 95%: `[13,872.98, 14,423.02]` | `forecasting.py` (`4,000` simulated paths) | **MATCH** |

---

## 2. Documented Precision Reconciliation Note (`+14.85%` vs `+14.86%`)

- **Unrounded Calculation (`q12_experiment_orders.sql`):**
  - Treatment rate = `15,754 / 21,098 = 0.74670584889563`
  - Control rate = `13,589 / 20,902 = 0.65012917424170`
  - Exact unrounded relative lift = `(0.74670584889563 - 0.65012917424170) / 0.65012917424170 * 100 = 14.8549978%` -> **`+14.85%`** at 2 decimal places (`ROUND(..., 2)`).
- **Phase 4 Intermediate Rounding (`experiment.py`):**
  - `experiment.py` stores `control_mean = 0.650129` and `treatment_mean = 0.746706` (6 decimal places), yielding `rel_lift_pct = 14.8550%` -> **`+14.86%`** when formatted to 2 decimal places in `experiment_analysis.md` and `AnswerGenerator`.
- **Policy:** Both figures originate from the exact same underlying numerator and denominator (`15,754 / 21,098` vs `13,589 / 20,902`). Neither definition was silently altered; reports preserve `14.85%` for SQL Q12 and `14.86%` (`14.8550%`) for Phase 4 statistical outputs with this explicit `0.005 pp` rounding explanation.

---

## 3. Fixed Cost & Net GMV Integrity Checks

- **Store-Night Fixed Cost Allocation:** `16` night-enabled stores × `56` post-launch nights = `896` store-nights × `₹2,300` = **`₹2,060,800.00`**. City sum (`₹515,200 × 4 = ₹2,060,800.00`), hour-band sum (`₹2,060,800.00`), and overall night fixed cost all reconcile identically with zero double-counting. Day orders carry `₹0.00` night store cost.
- **City Net GMV Sum (`Q2`):** Bengaluru `₹32,123,771.74` + Mumbai `₹29,164,027.49` + Gurugram `₹17,017,372.66` + Hyderabad `₹16,815,852.52` = **`₹95,121,024.41`** (matches `metrics.py::get_overview_metrics` exact `net_gmv = 95,121,024.41`).
