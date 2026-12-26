# Zippto Night Owl — Business Metric Definitions (Phase 3)

All analytics in Phase 3 adhere strictly to the definitions below across SQL queries (`analytics/sql/`), backend services (`backend/app/services/`), and reports (`analytics/reports/`).

---

## 1. Time Windows & Population Scope

- **Normalized Timestamp:** All timestamps are evaluated in `Asia/Kolkata` (`created_at_ist`), with `legacy_pos` UTC strings converted `+05:30`.
- **Night Window:** `00 <= hour_ist < 04` (`00:00:00` inclusive to `03:59:59` inclusive IST).
- **Day Window:** All other hours (`04 <= hour_ist <= 23`; observed data spans `06:00–23:59 IST`).
- **Launch Date:** `2026-09-28 00:00:00+05:30` (`is_since_launch = TRUE`, Weeks 9–16: `2026-09-28` through `2026-11-22`).
- **Primary Analytical Population:** Cleaned, delivered orders (`fact_orders WHERE status = 'DELIVERED'`).
  - Excludes duplicate `order_id` rows (`3,702`), QA test orders (`900` unique `is_test=True`), separated `REFUNDED` rows (`10,005` in `fact_refunds`), and `CANCELLED` orders (`8,661` flagged `status = 'CANCELLED'`).
  - **Q1** spans all 16 weeks (`2026-08-03` to `2026-11-22`); **Q2–Q9** and **Q12** filter to `is_since_launch = TRUE`; **Q10** and **Q11** inspect the raw order population (`raw_orders`) and Phase 1 audit logs.

---

## 2. Core Operational & Revenue Definitions

- **Gross Delivered GMV:** `SUM(fact_orders.gmv)` across `status = 'DELIVERED'`.
- **AOV (Gross GMV):** `SUM(gmv) / COUNT(order_id)` on `DELIVERED` orders.
- **Linked Refunds:** Refund rows (`fact_refunds`, negative `refund_amount`) joined by `base_order_id = fact_orders.order_id`. Refunds inherit the parent order's `city`, `day_part`, and `is_since_launch` classification rather than the refund's `+6.0h` delayed timestamp.
- **Net GMV:** `SUM(fact_orders.gmv) + SUM(COALESCE(fact_refunds.refund_amount, 0))` (equivalent to `Delivered GMV - ABS(Linked Refunds)`), avoiding double-subtraction.
- **Refund Rate (%):** `ABS(SUM(linked_refund_amount)) / SUM(delivered_gmv) * 100`.
- **On-Time Delivery (%):** `COUNT(CASE WHEN delivered_minutes <= promised_minutes THEN 1 END) / COUNT(delivered_orders_with_non_null_delivery_time) * 100`. (In our cleaned `DELIVERED` population, `0` records have null `delivered_minutes`.)
- **Night Repeat Rate (%):** `Customers with >= 2 delivered night orders since launch / Customers with >= 1 delivered night order since launch * 100`.

---

## 3. Financial & Unit Economics Definitions

From `data/raw/cost_sheet.json` and `data/raw/cost_rider_by_hour.csv`:
- **Gross Margin on Goods:** `22%` (`0.22`)
- **Net Revenue Formula (explicit in `cost_sheet.json`):**
  $$\text{Net Revenue} = 0.22 \times (\text{GMV} - \text{Discount}) + \text{Delivery Fee}$$
  *(Because `cost_sheet.json` explicitly specifies `22% of (GMV - discount) + delivery fee`, discounts reduce the merchandise revenue base before applying the 22% gross margin rate. Sensitivity under 100% platform-absorbed discount is also reported separately for completeness.)*
- **Variable Costs:**
  - **Rider Cost:** Joined on `order_hour` (`₹58` for `00–03h`, `₹42` for `04–05h` & `22–23h`, `₹34` for `06–21h`).
  - **Packaging Cost:** `₹7.00` per delivered order.
- **Fixed Night Store Cost:**
  - `₹2,300.00` per night-enabled store (`night_enabled = TRUE`, `16` stores) per post-launch night (`56` nights = `896` store-nights = `₹2,060,800.00`), sourced from `fact_store_night_costs` so zero-order store-nights are always included.
  - **Day orders** receive `₹0.00` fixed night store cost.
  - **City / Overall Night CM:**
    $$\text{CM per Night Order} = \frac{\sum \text{Net Revenue} - \sum \text{Rider Cost} - \sum \text{Packaging Cost} - \sum \text{Store-Night Fixed Costs}}{\text{Night Delivered Orders}}$$
  - **Hourly Night Allocation:** Each delivered night order on `(store_id, order_date)` is allocated `night_store_cost_inr / night_delivered_orders`; if any store-night had `0` delivered orders, any unallocated zero-order store-night cost is distributed proportionally across night orders in that city/overall so hourly fixed costs reconcile **100% (`₹2,060,800.00`)** to total `fact_store_night_costs`.

---

## 4. Experiment Definitions (Q12)

- **Denominator:** All `42,000` assigned users in `fact_experiment_assignments` (`free_delivery`: `21,098`, `control`: `20,902`), including users with `0` orders (Intention-to-Treat).
- **Night Orders per Assigned User:** `Delivered Night Orders Since Launch in Group / Total Assigned Users in Group`.
- **Percentage Lift:** `(Treatment Rate - Control Rate) / Control Rate * 100`.
