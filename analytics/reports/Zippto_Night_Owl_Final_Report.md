# Zippto Night Owl — Final Technical Analytics Report

---

## 1. Cover Page

| Field | Value |
|---|---|
| **Project Title** | **Zippto Night Owl: Late-Night (00:00–04:00 IST) Profitability, Unit Economics & Experiment Decision** |
| **Report Date** | 2026-12-26 |
| **Observation Period** | 16 Weeks (`2026-08-03` to `2026-11-22 IST`); Post-Launch 8 Weeks (`2026-09-28` to `2026-11-22 IST`) |
| **Coverage** | 4 Canonical Cities (Bengaluru, Mumbai, Gurugram, Hyderabad), 28 Stores (16 night-enabled), 42,000 Customers, 240 Riders |
| **Verified Data Source** | `local_sqlite_test_db` (`data/processed/zippto_test_warehouse.db`); local PostgreSQL 18 (`localhost:5432`) remains disconnected (`password authentication failed`), explicitly disclosed throughout |
| **Core Recommendation** | **Do not shut down all night operations; discontinue blanket free delivery immediately and restructure Hyderabad & Gurugram store-nights.** |

---

## 2. Executive Summary

Zippto launched midnight-to-4 AM delivery across four cities on `2026-09-28 IST` and randomly waived the `₹25` delivery fee for half of users (`21,098` `free_delivery` vs `20,902` `control`). Across 56 post-launch nights (`29,343` delivered night orders, `16.8904%` of all `173,726` delivered orders), **aggregate night operations are losing money at `-₹21.52` contribution margin per order (`-₹631,513.43` total), compared to `+₹97.17` per order (`+₹14,030,313.76` total) during the day.**

However, aggregate losses mask two sharply different realities—and the growth team's free-delivery hypothesis fails empirical scrutiny:
1. **Unit Economics Failure Is Localized & Fixed-Cost Driven:** Night orders earn `+₹48.71/order` in blended variable contribution margin (`+₹1,429,286.57` before store fixed costs), but `₹2,300/store-night` overhead (`₹2,060,800.00` across `896` store-nights), `₹58/order` rider payouts (`+70.6%` above `₹34` daytime), smaller baskets (`₹475.08` vs `₹575.30`), and `2.72%` refunds push total CM negative. Losses center in **Hyderabad (`-₹52.14/order`)** and **Gurugram (`-₹50.65/order`, worst total loss `-₹265,379.95`)**, while **Bengaluru (`-₹1.77/order`)** and **Mumbai (`-₹9.41/order`)** are within `₹2–₹10/order` of breakeven.
2. **Free Delivery Destroyed Margin Without Creating Lasting Habit:** Although free delivery increased night order frequency by **+14.86%** (`0.7467` vs `0.6501` orders/user, `p = 0.0001`), it failed to expand new-buyer conversion (`21.53%` vs `21.18%`, `p = 0.3773`), wiped out **`-₹12.48` variable contribution per assigned user** (`₹27.82` vs `₹40.30`, Holm `p = 0.0004`), and decayed from `+36.57%` lift in Week 1 to **`-0.03%` (zero lift, `p = 0.994`) in Week 8**.
3. **Strong Night Retention Exists Without Subsidies:** **`85.72%` of night buyers (`7,687 / 8,968`) placed 2+ night orders**, and night on-time SLA reached `80.31%` vs `66.58%` daytime. Meanwhile, night users do not buy more during the day (`3.4391` vs `3.4373` daytime orders/user), proving night must stand on independent unit economics.

**Decision:** End blanket free delivery effective immediately; introduce minimum order value (`₹650+`) fee-waiver thresholds, consolidate low-density Hyderabad/Gurugram dark stores to high-volume hubs/hours (`00:00–02:00`), and preserve Bengaluru and Mumbai night coverage while optimizing rider batching.

---

## 3. Business Problem

The CFO observed cash burn following the `2026-09-28` Midnight-to-4 AM rollout (`16` stores × `₹2,300/night` staffing plus `₹58/order` rider premiums and waived `₹25` delivery fees), whereas Growth argued that free late-night delivery acquires sticky repeat users who build lasting habits. This investigation settles both questions rigorously using cleaned operational ledgers (`M1`), full-cost margin accounting (`M2`), reconciled SQL queries (`M3`), an 8-week randomized A/B readout (`M4`), an interactive BI platform (`M5` + `ASK ZIPPTO AI`), and a formal CFO memo and AI audit (`M6`, `M7`).

---

## 4. Dataset Overview

Source files under `data/raw/`:
- `orders.csv`: `340,249` raw order & refund rows across 16 weeks (`2026-08-03` to `2026-11-22 IST`), `15` columns, spanning `app` (`238,025`) and `legacy_pos` (`102,224`).
- `customers.csv`: `42,000` unique customers across 4 canonical cities and 400 signup dates.
- `stores.csv`: `28` stores (`7` per city; `4` `night_enabled=True` per city = `16` night stores).
- `riders.csv`: `240` riders (`60` per city).
- `experiment_assignment.csv`: `42,000` customer assignments (`21,098` `free_delivery`, `20,902` `control`, `assigned_at = 2026-09-28`).
- `cost_sheet.json` & `cost_rider_by_hour.csv`: Merchandise gross margin `22%`, net revenue formula `0.22 * (GMV - discount) + delivery_fee`, packaging `₹7/order`, fixed night store cost `₹2,300/store-night`, and hourly rider cost (`₹58` `00–03h`, `₹42` `04–05h` & `22–23h`, `₹34` `06–21h`).

---

## 5. Data-Quality Assessment (M1)

Inspection directly from `data/raw/` (`docs/data_quality_report.md`) confirmed six major quality issues:

| # | Issue | Affected Raw Rows | Impact / Risk if Unfixed |
|---|---|---:|---|
| 1 | Duplicate `order_id` rows | **3,702** | `1,133` exact duplicates + `2,569` cross-system duplicates (`app` IST vs `legacy_pos` UTC). Inflates GMV and double-counts orders. |
| 2 | Mixed UTC & IST timestamps | **102,224** | All `legacy_pos` timestamps end in `Z` (UTC); treating UTC as IST shifts `17,710` Day/Night classifications (`00:00–04:00`) and `201` Launch boundaries. |
| 3 | City spelling variants | **102,359** | 13 non-canonical strings (`Bangalore`, `BLR`, `Bombay`, `Gurgaon`, `Hyd`, trailing spaces, lowercase) fragment city rollups. |
| 4 | QA test orders (`is_test=True`) | **917** raw (**900** unique) | Fake `C_TEST_QA` account causes `917` customer FK misses and pollutes revenue KPIs. |
| 5 | Negative refund rows (`REFUNDED`) | **10,128** raw (**10,005** unique) | Negative `gmv` (`-₹3,374,553.45` total), `-R` ID suffix, stamped `+6.0h` after delivery; counting as orders corrupts volume & Day/Night timing. |
| 6 | Cancelled orders (`CANCELLED`) | **8,793** raw (**8,661** unique) | Null `delivered_minutes`; retaining in delivered KPIs understates AOV and breaks SLA denominators. |

---

## 6. Cleaning Methodology & Funnel (M1)

Implemented in `backend/app/services/cleaning.py` and `ingestion.py` (preserving immutable `data/raw/`):
1. **City Normalization (`docs/city_normalization.md`):** Whitespace-trimmed, lowercased, mapped strictly to `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` (`0` unknown cities).
2. **Timestamp Conversion (`docs/timestamp_normalization.md`):** Converted explicit UTC strings (`Z` / `+00:00`) to `Asia/Kolkata` (`+05:30`) before extracting `hour_ist`, `day_part` (`Night` iff `0 <= hour_ist < 4`), and `is_since_launch` (`>= 2026-09-28 00:00:00+05:30`).
3. **Deterministic Deduplication:** Executed post-normalization (`0` unresolved business conflicts among the `2,569` cross-system pairs); kept `app` over `legacy_pos`.
4. **Exclusion & Separation:** Excluded `900` unique QA test orders; separated `10,005` unique refunds into `data/processed/refunds.csv` linked via `base_order_id` (`0` orphan refunds, `0` multi-refund orders); retained `8,661` unique cancelled orders flagged `status='CANCELLED'`.

| Cleaning Funnel Stage | Before | Removed / Separated | After |
|---|---:|---:|---:|
| Raw `orders.csv` rows | 340,249 | 0 | 340,249 |
| Duplicate `order_id` removal | 340,249 | -3,702 | 336,547 |
| QA test order exclusion (`is_test=True`) | 336,547 | -900 | 335,647 |
| Refund row separation (`REFUNDED` -> `refunds.csv`) | 335,647 | -10,005 | 325,642 |
| Unresolved invalid city / timestamp rows | 325,642 | 0 | 325,642 |
| Cancelled orders excluded from delivered metrics | 325,642 | -8,661 | **316,981 Delivered** |

Referential validation (`backend/app/services/validation.py`) passed `100%`: `0` null/duplicate PKs, `0` orphan FKs, `0` invalid experiment labels.

---

## 7. Database Architecture (Phase 2)

Star-schema relational warehouse modeled in SQLAlchemy (`backend/app/models/warehouse.py`, documented in `docs/database_schema.md`, `database_relationships.md`, `database_validation.md`):
- **Dimensions:** `dim_customers` (`42,000`), `dim_stores` (`28`, `16` night-enabled), `dim_riders` (`240`), `dim_date` (`512`), `dim_hour` (`24`).
- **Facts & Costs:** `fact_orders` (`325,642`: `316,981` delivered + `8,661` cancelled), `fact_refunds` (`10,005`), `fact_experiment_assignments` (`42,000`), `fact_rider_hourly_costs` (`24`), `fact_packaging_costs` (`1`), and **`fact_store_night_costs` (`896` = `16 stores × 56 post-launch nights`)** guaranteeing zero-order store-nights are always charged.
- **Audit & Staging:** `raw_orders` (`340,249`), `ingestion_runs`, `data_quality_audit`, `data_load_audit`.
- **Views (`docs/sql_views.md`):** `vw_delivered_orders`, daily/weekly/city rollups, refund summaries, and customer behaviour views.
- **Environment Disclosure:** PostgreSQL 18 (`localhost:5432`) failed password auth (`database="disconnected"`); all warehouse queries run on the reconciled SQLite warehouse (`local_sqlite_test_db` at `data/processed/zippto_test_warehouse.db`).

---

## 8. Metric Definitions

From `analytics/reports/metric_definitions.md`:
- **Primary Population:** Cleaned, delivered, non-test orders (`status = 'DELIVERED'`, `is_test = FALSE`). Q1 uses all 16 weeks; Q2–Q9 and Q12 filter to `order_date >= 2026-09-28` (`Asia/Kolkata`).
- **Night vs Day:** `Night` = `00 <= hour_ist < 04`; `Day` = all other hours (`06:00–23:59 IST` observed).
- **Net GMV & Refunds:** `Net GMV = Delivered GMV + Linked Negative Refund Amount`; refunds inherit parent order placement time/city rather than the refund's `+6.0h` timestamp.
- **Net Revenue & Margin (`cost_sheet.json`):** `Net Revenue = 0.22 × (GMV - Discount) + Delivery Fee`; `Contribution Margin = Net Revenue - Rider Cost - Packaging Cost - Store-Night Fixed Cost` (with fixed costs strictly zero for Day orders and counted once across all `896` store-nights for Night).

---

## 9. The Twelve Business Questions & Verified Queries (M3)

Full reproducible `.sql` files reside in `analytics/sql/q01_*.sql` through `q12_*.sql` (and are tabularized verbatim in `analytics/reports/12_questions_answers.md` and `.csv`):

| # | Business Question | Verified Answer | Period | SQL Identifier | Validation |
|---:|---|---|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks)? | **316,981** | All 16 wks | `q01_delivered_orders.sql` | Verified |
| 2 | Net GMV by city since launch (ranked)? | **1. Bengaluru `₹32,123,771.74`; 2. Mumbai `₹29,164,027.49`; 3. Gurugram `₹17,017,372.66`; 4. Hyderabad `₹16,815,852.52`** | Since launch | `q02_net_gmv_by_city.sql` | Verified |
| 3 | Share of orders since launch that are night (%)? | **16.8904% (`29,343 / 173,726`)** | Since launch | `q03_night_order_share.sql` | Verified |
| 4 | AOV (gross GMV) for night and day orders? | **Night: `₹475.08` \| Day: `₹575.30`** | Since launch | `q04_night_day_aov.sql` | Verified |
| 5 | On-time % for night and day orders? | **Night: `80.31%` \| Day: `66.58%`** | Since launch | `q05_on_time_delivery.sql` | Verified |
| 6 | Contribution margin per order (Night vs Day)? | **Night: `-₹21.52` \| Day: `+₹97.17`** | Since launch | `q06_contribution_margin.sql` | Verified |
| 7 | City with most negative CM per night order? | **Hyderabad (`-₹52.14/order`)** | Since launch | `q07_worst_night_city.sql` | Verified |
| 8 | Night repeat rate (`>=2` / `>=1` night buyers)? | **85.72% (`7,687 / 8,968`)** | Since launch | `q08_night_repeat_rate.sql` | Verified |
| 9 | Refund rate (refunded GMV / GMV) Night vs Day? | **Night: `2.72%` \| Day: `1.81%`** | Since launch | `q09_refund_rate.sql` | Verified |
| 10 | Duplicate order rows removed? | **3,702** (`1,133` exact + `2,569` cross-system) | Raw population | `q10_duplicate_rows.sql` | Verified |
| 11 | Raw rows explicitly stamped in UTC? | **102,224** (`legacy_pos` out of `340,249`) | Raw population | `q11_utc_timestamps.sql` | Verified |
| 12 | Night orders/user (`free_delivery` vs `control`) & lift? | **0.7467 vs 0.6501 \| Lift: +14.85%** *(Phase 4 6-dp rounded: +14.86%)* | Since launch | `q12_experiment_orders.sql` | Reconciled |

*(See `12_Questions_Answers.md` / `analytics/sql/` for complete copy-pasteable SQL texts.)*

---

## 10. Unit Economics & Margin Waterfall (M2)

Post-launch (`2026-09-28` to `2026-11-22`, `unit_economics.md`), exact `22%` merchandise margin after discount plus delivery fee minus logistics & fixed overhead:

| Line Item | Night (`29,343` orders) | Night / Order | Day (`144,383` orders) | Day / Order |
|---|---:|---:|---:|---:|
| Gross GMV | ₹13,940,154.26 | ₹475.08 | ₹83,063,651.18 | ₹575.30 |
| Promo Discounts | ₹318,078.94 | ₹10.84 | ₹1,693,106.82 | ₹11.73 |
| Merchandise Gross Margin (`22% × (GMV - Discount)`) | ₹2,996,856.57 | ₹102.13 | ₹17,901,519.76 | ₹123.99 |
| Delivery Fee Revenue (`+`) | ₹339,725.00 | ₹11.58 | ₹2,165,745.00 | ₹15.00 |
| **Net Revenue (`=`)** | **₹3,336,581.57** | **₹113.71** | **₹20,067,264.76** | **₹138.99** |
| Rider Costs (`-`) | ₹1,701,894.00 | ₹58.00 | ₹5,026,270.00 | ₹34.81 |
| Packaging Costs (`-`) | ₹205,401.00 | ₹7.00 | ₹1,010,681.00 | ₹7.00 |
| **Variable Contribution Margin** | **+₹1,429,286.57** | **+₹48.71** | **+₹14,030,313.76** | **+₹97.17** |
| Night Store Fixed Costs (`896 × ₹2,300`, `-`) | ₹2,060,800.00 | ₹70.23 | ₹0.00 | ₹0.00 |
| **Fully Loaded Contribution Margin** | **-₹631,513.43** | **-₹21.52** | **+₹14,030,313.76** | **+₹97.17** |

- **Hour-Band Economics (Reconciled to 100% Fixed Cost):** Every night hour (`00h`–`03h`) runs negative (`-₹21.24`, `-₹21.84`, `-₹21.55`, `-₹21.68` per order), because `00:00–00:59` (`12,281` orders) through `03:00–03:59` (`2,963` orders) all carry `₹58/order` rider costs plus `~₹70/order` prorated fixed store overhead. All daytime bands (`06–09h` `+₹97.65`, `10–16h` `+₹98.51`, `17–21h` `+₹97.58`, `22–23h` `+₹90.02`) are strongly profitable.

---

## 11. City Profitability Ranking (M2)

| Rank (Worst Per-Order First) | City (Night) | Night Orders | Net Revenue (INR) | Rider + Packaging (INR) | Store Fixed Costs (INR) | Total Night CM (INR) | Night CM / Order (INR) |
|---:|---|---:|---:|---:|---:|---:|---:|
| **1 (Worst / Order)** | **Hyderabad** | **5,061** | ₹580,268.83 | ₹328,965.00 | ₹515,200.00 | -₹263,896.17 | **-₹52.14** |
| **2 (Worst Total Loss)** | **Gurugram** | **5,239** | ₹590,355.05 | ₹340,535.00 | ₹515,200.00 | **-₹265,379.95** | **-₹50.65** |
| 3 | **Mumbai** | 8,973 | ₹1,014,023.42 | ₹583,245.00 | ₹515,200.00 | -₹84,421.58 | **-₹9.41** |
| 4 (Near Breakeven) | **Bengaluru** | 10,070 | ₹1,151,934.28 | ₹654,550.00 | ₹515,200.00 | -₹17,815.72 | **-₹1.77** |

- **Total Loss vs Per-Order Loss Distinction:** Gurugram has the worst *aggregate* night loss (`-₹265,379.95` vs Hyderabad's `-₹263,896.17`) by `₹1,483.78` due to slightly lower net revenue per order (`₹112.68` vs Hyderabad `₹114.65`) despite `178` more orders; Hyderabad has the worst *per-order* night loss (`-₹52.14`) because its lowest volume (`5,061` orders across `224` store-nights = `22.59` orders/store-night) spreads `₹515,200` fixed overhead over the smallest denominator (`₹101.80/order`). Meanwhile, daytime operations earn `+₹96.98` to `+₹97.63/order` across all four cities.

---

## 12. Experiment Design & Baseline Randomization Audit (M4)

- **Design:** Customer-level randomized A/B test (`42,000` users assigned on `2026-09-28`): `21,098` `free_delivery` (`₹0` night delivery fee, `50.23%`) vs `20,902` `control` (`₹25` standard fee, `49.77%`). Zero duplicate assignments; ITT denominator includes all assigned users with zero orders.
- **SRM & Pre-Launch Balance (`analytics/reports/randomization_audit.md`):** Allocation ratio `1.0094`, exact binomial SRM `p = 0.3413` (`0` SRM), city distribution $\chi^2 = 2.4062$ (`p = 0.4925`). All baseline pre-launch SMDs (`< 2026-09-28`) fall well below `|SMD| < 0.03` (except active-buyer share `0.8682` vs `0.8577`, `SMD = +0.0306`), with `0` pre-launch night orders in both arms and balanced pre-GMV (`₹1,961.78` vs `₹1,972.91`, `SMD = -0.0061`).
- **Compliance:** `100.0%` fee waiver compliance (`15,754 / 15,754` treatment orders billed `₹0`; `13,589 / 13,589` control orders billed `₹25`). `NIGHT15` promo rate was identical (`18.01%` vs `18.25%`).

---

## 13. Statistical Experiment Results (M4)

| Outcome (Two-Sided, ITT N=42,000) | Control | Free Delivery | Diff [95% Bootstrap/Newcombe CI] | Rel Lift | Raw p | Holm Adj p |
|---|---:|---:|---|---:|---:|---:|
| **Night Orders / Assigned User (Primary)** | 0.6501 | 0.7467 | **+0.0966** `[+0.0671, +0.1265]` | **+14.86%** | `9.999e-5` | Primary |
| **Night Conversion Rate** | 21.18% | 21.53% | +0.35 pp `[-0.43, +1.14]` | +1.67% | `0.3773` | `0.3773` (NS) |
| **ITT Gross Night GMV / User** | ₹308.51 | ₹355.09 | +₹46.57 `[+32.14, +61.48]` | +15.10% | `9.999e-5` | `4.000e-4` |
| **Variable CM / Assigned User** | +₹40.30 | +₹27.82 | **-₹12.48** `[-14.14, -10.78]` | **-30.96%** | `9.999e-5` | `4.000e-4` |
| **Conditional Night AOV (Desc.)** | ₹474.54 | ₹475.54 | +₹0.99 `[-4.26, +6.10]` | +0.21% | `0.7091` | Descriptive |
| **Variable CM / Night Order (Desc.)** | +₹61.99 | +₹37.26 | **-₹24.73** `[-25.87, -23.61]` | -39.89% | — | Descriptive |

- **Why Higher Frequency ≠ Profitability:** Free delivery gave away `₹25` on *every* order (including inframarginal repeat orders customers would have placed anyway). Control users earned `+₹61.99/order` variable CM (`+₹842,317.99` total); treatment users earned `+₹37.26/order` (`+₹586,968.58` total despite `2,165` extra orders). Waiving delivery fees did **not** expand conversion (`p = 0.3773`) or basket AOV (`+₹0.99`, `p = 0.7091`), resulting in a net **`-₹255,349` variable margin loss** relative to Control on a larger user base.
- **Robustness & Interference:** Covariate-adjusted HC3 OLS (`+0.0968`, `p = 1.50e-10`) and Poisson GLM (`IRR = 1.1485`, `p = 1.51e-10`) confirm primary frequency results. Because customers were randomized within shared dark stores and rider fleets, SUTVA interference (peak rider congestion) is a theoretical caveat, though overall night SLA remained `80.31%`.

---

## 14. Eight-Week Novelty Effect Analysis (M4)

Eight equal 7-day windows (`2026-09-28` to `2026-11-22`, `analytics/reports/novelty_analysis.md`) reveal severe treatment decay:
- **Week 1 (`09-28` to `10-04`):** `0.1084` vs `0.0794` orders/user (`+36.57%` lift, Holm `p = 4.49e-16`)
- **Week 2 (`10-05` to `10-11`):** `+27.19%` lift (Holm `p = 9.15e-10`)
- **Weeks 3–6:** `+12.05%`, `+14.42%`, `+10.19%`, `+12.51%`
- **Week 7 (`11-09` to `11-15`):** `+7.47%` (`p = 0.0620`, Holm `p = 0.124` — not significant)
- **Week 8 (`11-16` to `11-22`):** `0.0842` vs `0.0843` (**`-0.03%` lift**, `95% CI [-0.0063, +0.0063]`, `p = 0.994` — statistically zero)
- **Formal Interaction Test (`336,000` user-weeks):** Joint Wald `Treatment × Week` $F = 67.2623$ (`p = 5.27e-12`); linear decay slope = **`-0.0034` orders/user per week** (`p = 5.37e-14`). Steady-state incremental order lift by Week 8 is zero—disproving the habit-formation hypothesis. *(Visual chart: `analytics/reports/charts/08_novelty_interaction_plot.png`.)*

---

## 15. Interactive Dashboard & Functionality (M5)

Built as a production React + TypeScript + Tailwind + Recharts application served over FastAPI (`analytics/reports/ui_screenshots/`):
- **Global Persistent Filter Bar:** Period toggle (`Since Launch 8 Wks` vs `All 16 Wks`), Canonical City, Week (`1–16`), Hour Band, Experiment Group, Date Range, plus real-time Database & Analytics Source badge (`PG Disconnected · Local Warehouse DB`).
- **Pages Verified in Desktop (`1440×900`) & Mobile (`390×844`):**
  1. `Executive Overview` (`01_overview_desktop.png`, `09_overview_mobile.png`): KPI suite, Night vs Day margin bar, trends, city net GMV.
  2. `City Performance` (`02_cities_desktop.png`): 4-city profitability table with negative margin highlighting and clickable city drill-downs.
  3. `Night vs Day` (`03_night_day_desktop.png`): 24-hour demand/AOV/SLA/refund distribution clearly marking the `00:00` and `04:00 IST` window.
  4. `Unit Economics` (`04_unit_economics_desktop.png`): Night vs Day P&L waterfall (`GMV -> Gross Profit -> Discounts -> Delivery Fee -> Net Revenue -> Rider -> Packaging -> Store Fixed -> CM`) using Indian number formatting (`₹1,39,40,154` / `₹13,940,154`).
  5. `Experiment Analysis` (`05_experiments_desktop.png`, `10_experiments_mobile.png`): SRM/balance SMD plot, ITT vs descriptive metrics, Holm p-values, compliance, and 8-week novelty trajectory.
  6. `Customer Behaviour` (`11_customers_phase6_desktop.png`, `14_customers_phase6_mobile.png`): Overlap, segments, RFM quintiles, and eligibility-masked cohort retention heatmap.
  7. `Forecasting` (`16_forecasting_updated_desktop.png`): Historical projection banner (`Cutoff 2026-11-22`), horizon switcher (`7d/14d/21d/28d`), and cumulative path 80%/95% prediction interval bands.
  8. `Ask Zippto AI` (`17_assistant_empty_desktop.png` – `20_assistant_mobile.png`): Natural-language BI chat with inline charts, SQL inspection/copy, and feedback controls.
  9. `Reports & Data Quality` (`07_reports_quality_desktop.png`): Cleaning funnel and embedded markdown reports.

---

## 16. Customer Intelligence Bonus Analysis (Phase 6)

From `analytics/reports/customer_overlap.csv`, `customer_segments.csv`, and `customer_intelligence.md` (`42,000` assigned users, `2026-09-28+`):
- **Do Night Buyers Order More During the Day?** **No meaningful difference.** Night buyers (`8,968`, `21.35%`) placed **`3.4391` daytime orders/user** (`86.31%` daytime conversion, `₹1,976.54` daytime GMV/user) vs **`3.4373` daytime orders/user** (`86.62%` conversion, `₹1,978.02` GMV/user) among Non-Night buyers (`33,032`, `78.65%`). *Observational finding only—self-selection prevents causal interpretation.*
- **Mutually Exclusive Behavioural Partitions:**
  - `Day-only`: `28,612` (`68.12%`, `₹64.16M` net GMV, `+₹11.04M` variable CM)
  - `Night-and-day`: `7,740` (`18.43%`, `56,172` orders, `+₹4.23M` variable CM)
  - `Night-only`: `1,228` (`2.92%`, `4,013` orders, `AOV ₹471.28`)
  - `No delivered purchases`: `4,420` (`10.52%`)
- **Night Frequency & Repeat:** `85.72%` repeat (`7,687` users with `>=2` night orders accounting for `28,062` of `29,343` night orders); top decile (`>=6` orders, `>=P90`) comprises `925` users placing `6,140` night orders.
- **Eligibility-Aware Cohort Retention:** Early cohorts (Weeks 9–12) exhibit ~`21–24%` weekly active night retention in Weeks `+1..+4` without misclassifying future weeks of Week 15–16 cohorts (`Not Eligible`) as churn.

---

## 17. Four-Week Historical Demand Forecast (Phase 6 & Phase 7 Corrected)

Explicitly labeled as a **Historical 28-Day Projection as of Training Cutoff `2026-11-22`** covering historical horizon **`2026-11-23` to `2026-12-20`** (using `56` post-launch days; pre-launch zero nights excluded; `forecast_summary.md`, `forecast_model_comparison.csv`):
- **Rolling-Origin Chronological Backtest (`4` 7-day folds, min `28d` train):**
  - **Model A — Seasonal Naive (Lag-7, Selected):** MAE **`18.64`**, RMSE **`24.96`**, WAPE **`3.66%`**, MASE **`0.707`**, Bias `+0.79`
  - Model D — Negative Binomial GLM: MAE `22.00`, WAPE `4.31%`
  - Model C — Poisson GLM: MAE `22.05`, WAPE `4.32%`
  - Model B — Day-of-Week Mean: MAE `23.20`, WAPE `4.55%`
- **Historical 28-Day Projection & Corrected Cumulative Path PIs (`4,000` simulated horizon paths):**
  - **Total 28-Day Night Orders:** **`14,152`** (`3,538.0/week`, `505.43/day`) | **80% Path PI:** `[13,974.0, 14,329.0]` | **95% Path PI:** `[13,873.0, 14,423.0]`
  - **City Reconciliation (`True`):** Bengaluru `4,892` (`34.57%`, 95% PI `[4,717, 5,057]`), Mumbai `4,444` (`31.40%`, `[4,292, 4,595]`), Gurugram `2,476` (`17.50%`, `[2,383, 2,576]`), Hyderabad `2,340` (`16.53%`, `[2,227, 2,455]`).
- **Limitations:** Only 8 post-launch weeks (`56` nights) exist; holiday shifts or pricing changes (`₹25` fee reinstatement) invalidate stationary Lag-7 volume assumptions, and the forecast models demand volume rather than profitability.

---

## 18. Ask Zippto AI (Phase 7)

Built as a read-only, 5-layer tool-driven analytics assistant (`docs/ai_assistant_architecture.md`):
- **Safety:** Pre-LLM guard blocks SQL DDL/DML (`DROP`, `SELECT *`), XSS, prompt injection, PII/credential requests (`AI_API_KEY`, `.env`, `email`), and off-topic questions.
- **Allowlist & Numeric Grounding:** Only 11 Pydantic-validated read-only tools execute (`run_scenario_analysis` clearly labels hypothetical assumptions without mutating observed baseline figures). An external LLM can only structure `QueryPlan` or rephrase retrieved JSON—and any unverified numeric token triggers automatic fallback (`deterministic_guardrail_rejected_unverified_numbers`).
- **Current Provider State:** Running honestly in **`deterministic_tools_only`** mode (`AI_PROVIDER=none`) backed by `local_sqlite_test_db`.

---

## 19. AI Judgment & Verification Summary (M7)

Full details in `analytics/reports/AI_Judgment_Report.md`:
- **Where AI Helped:** Scaffolding ingestion/cleaning scripts, SQL query drafts, vectorized bootstrap tests, React UI components, and tool-orchestrated natural-language plumbing.
- **Independent Verification:** SQL vs Pandas cross-checks, `54` backend `pytest` unit/integration tests, `10,000`-iteration sensitivity checks, `oxlint`/`tsc`/`vite build`, and live headless Chrome inspection.
- **Real Documented Mistake Fixed:** The earlier Phase 6 implementation summed daily lower/upper prediction intervals (`[12,734.0, 15,609.0]` 95% PI), invalidly overstating uncertainty width by assuming `+1.0` daily error correlation. Phase 7 replaced this with quantile aggregation across `4,000` full simulated 28-day forecast paths (`[13,873.0, 14,423.0]` 95% PI).

---

## 20. CFO Recommendation & Pilot Sensitivity Scenarios

See standalone 1-page executive brief in `analytics/reports/CFO_Decision_Memo.md` / `.pdf`:
1. **End blanket night free delivery immediately (proven by A/B experiment):** Reinstating the `₹25` delivery fee halts `-₹12.48/user` variable CM burn after Week 8 lift decayed to `-0.03%` (`p = 0.994`).
2. **Pilot Hypothesis — MOV Fee-Waiver Thresholds (Scenario A, descriptive only):** Historically, `17.79%` of night orders (`5,221` orders, `31.85%` of night GMV, mean GMV `₹850.49`) exceeded `₹650`, earning `+₹130.69/order` variable CM (`+₹119.18` even with waived fee), vs `36.71%` at `₹500+`. Threshold elasticity is not established historically and requires live testing.
3. **Pilot Hypothesis — Rider Payout Optimization (Scenario B):** Lowering rider payouts from `₹58` to `₹50` or `₹46/order` saves `₹234,744.00` or `₹352,116.00`, improving total night CM from `-₹21.52/ord` to `-₹13.52/ord` or `-₹9.52/ord` (assuming rider supply and `80.31%` SLA hold unchanged).
4. **Pilot Hypothesis — Store Consolidation in Hyderabad & Gurugram (Scenario C):** Halving night stores `4 -> 2` per city theoretically saves `₹257,600.00/city` (`₹515,200.00` combined, shifting Hyderabad `-₹52.14 -> -₹1.24/ord` and Gurugram `-₹50.65 -> -₹1.49/ord`), **strictly contingent on unverified operational assumptions**: demand stays serviceable, remaining 2 stores absorb volume, coverage radius stays viable, rider costs do not increase, and no new capacity costs arise.

---

## 21. Key Limitations

1. **PostgreSQL 18 Pending Auth:** Local PostgreSQL returns password failure; warehouse verification used the identical schema on `local_sqlite_test_db`.
2. **Runtime AI Mode:** `AI_PROVIDER=none` (`deterministic_tools_only`); live external OpenAI-compatible inference requires supplying valid API credentials in `.env` (mocked failure/grounding paths were tested in `pytest`).
3. **8-Week Experiment Horizon & SUTVA:** Cannot measure long-run post-removal churn beyond Week 8 or completely rule out within-store rider queue spillovers.
4. **Static Demand Forecast:** Does not model fee-reinstatement elasticity or upcoming holiday spikes.

---

## 22. Reproduction Instructions

```powershell
# 1. Phase 1 Cleaning & Phase 2 Local SQLite Warehouse Load
Set-Location zippto-night-owl\backend
python scripts/run_phase1.py
python scripts/build_local_warehouse.py

# 2. Backend Full Regression Suite (Phases 0-7: 54 tests)
python -m pytest -v

# 3. Frontend Verification & Production Build
Set-Location ..\frontend
npm run lint
npx tsc -b
npm run build

# 4. Regenerate Master Report PDF, CFO Memo PDF & Consolidated Submission Bundle
Set-Location ..\backend
python scripts/generate_final_report.py
```

---

## 23. Source File & SQL References

- **SQL Queries (`analytics/sql/`):** `q01_delivered_orders.sql` through `q12_experiment_orders.sql`
- **Analytical Reports (`analytics/reports/`):** `12_questions_answers.md/.csv`, `unit_economics.md`, `experiment_analysis.md`, `novelty_analysis.md`, `randomization_audit.md`, `customer_intelligence.md`, `forecast_summary.md`, `final_metric_audit.md`, `CFO_Decision_Memo.md/.pdf`, `AI_Judgment_Report.md`, `Zippto_Night_Owl_Final_Report.md/.pdf`
- **Architecture & Audit Docs (`docs/`):** `data_quality_report.md`, `database_schema.md`, `database_validation.md`, `ai_assistant_architecture.md`, `ai_usage_log.md`, `ai_validation_report.md`
- **Backend Core (`backend/app/services/`):** `ingestion.py`, `cleaning.py`, `warehouse_loader.py`, `unit_economics.py`, `question_answers.py`, `experiment.py`, `customer_intelligence.py`, `forecasting.py`, `ai_tools.py`, `ai_orchestrator.py`, `answer_generator.py`
