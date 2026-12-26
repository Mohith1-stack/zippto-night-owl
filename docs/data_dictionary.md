# Zippto Night Owl — Data Dictionary (Phase 2)

## `dim_customers`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `customer_id` | `VARCHAR(32)` PK | No | Canonical customer identifier |
| `city` | `VARCHAR(32)` | No | Canonical city (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) |
| `signup_date` | `DATE` | No | Customer registration date |

## `dim_stores`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `store_id` | `VARCHAR(32)` PK | No | Store identifier (28 stores; 7 per city) |
| `city` | `VARCHAR(32)` | No | Canonical city |
| `night_enabled` | `BOOLEAN` | No | Whether store operates `00:00–04:00 IST` since launch (`16` stores `TRUE`) |

## `dim_riders`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `rider_id` | `VARCHAR(32)` PK | No | Delivery partner identifier (240 riders; 60 per city) |
| `city` | `VARCHAR(32)` | No | Canonical city |

## `dim_date`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `date_key` | `DATE` PK | No | Calendar date in IST |
| `year`, `month`, `day` | `SMALLINT` | No | Calendar components |
| `day_of_week` | `SMALLINT` | No | `0=Monday .. 6=Sunday` |
| `day_name` | `VARCHAR(16)` | No | Weekday name |
| `is_weekend` | `BOOLEAN` | No | Friday–Sunday indicator |
| `week_num` | `SMALLINT` | No | Sequential week index from `2026-08-03` (Weeks 1–16 for orders) |
| `is_since_launch` | `BOOLEAN` | No | `TRUE` if `date_key >= 2026-09-28` |

## `dim_hour`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `hour_key` | `SMALLINT` PK | No | IST hour `0..23` |
| `hour_label` | `VARCHAR(16)` | No | e.g. `00:00-00:59` |
| `day_part` | `VARCHAR(16)` | No | `Night` (`0 <= hour_key < 4`) or `Day` |
| `hour_band` | `VARCHAR(32)` | No | Analytical hour band label |

## `fact_orders`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `order_id` | `VARCHAR(32)` PK | No | Unique deduplicated non-test order ID |
| `customer_id`, `store_id`, `rider_id` | `VARCHAR(32)` FK | No | Dimension foreign keys |
| `order_date` | `DATE` FK | No | IST order date (`dim_date.date_key`) |
| `hour_key` | `SMALLINT` FK | No | IST hour (`dim_hour.hour_key`) |
| `city` | `VARCHAR(32)` | No | Normalized canonical city |
| `created_at_raw` | `VARCHAR(64)` | No | Preserved raw timestamp string from source |
| `created_at_ist` | `TIMESTAMPTZ` | No | Normalized `Asia/Kolkata` timestamp |
| `source_system` | `VARCHAR(32)` | No | `app` or `legacy_pos` |
| `was_explicit_utc` | `BOOLEAN` | No | `TRUE` when raw string carried explicit `Z`/offset |
| `is_test` | `BOOLEAN` | No | `FALSE` (test orders excluded from fact table) |
| `status` | `VARCHAR(32)` | No | `DELIVERED` or `CANCELLED` |
| `gmv`, `discount`, `delivery_fee` | `NUMERIC(12,2)` / `(10,2)` | No | Non-negative monetary values (INR) |
| `promo_code` | `VARCHAR(32)` | Yes | `SAVE15`, `NIGHT15`, or `NULL` |
| `promised_minutes`, `delivered_minutes` | `SMALLINT` | No / Yes | Promised SLA and actual delivery minutes (`NULL` when `CANCELLED`) |
| `is_on_time` | `BOOLEAN` | Yes | `delivered_minutes <= promised_minutes` |
| `is_since_launch` | `BOOLEAN` | No | `created_at_ist >= 2026-09-28 00:00:00+05:30` |
| `day_part`, `hour_band` | `VARCHAR` | No | Night/Day and hour-band classifications |

## `fact_refunds`
| Column | Type | Nullable | Description |
|---|---|---|---|
| `refund_id` | `VARCHAR(32)` PK | No | Refund identifier (`<order_id>-R`) |
| `base_order_id` | `VARCHAR(32)` FK | No | Parent order in `fact_orders(order_id)` |
| `customer_id`, `store_id` | `VARCHAR(32)` FK | No | Dimension foreign keys |
| `refund_date` | `DATE` FK | No | Refund timestamp date in IST |
| `city` | `VARCHAR(32)` | No | Canonical city |
| `created_at_raw`, `created_at_ist` | `VARCHAR` / `TIMESTAMPTZ` | No | Raw and IST-normalized refund timestamps |
| `source_system` | `VARCHAR(32)` | No | Source system |
| `refund_amount` | `NUMERIC(12,2)` | No | Negative refund amount (`< 0`, INR) |

## `fact_experiment_assignments` & Cost Tables
- `fact_experiment_assignments`: `customer_id` (PK/FK), `experiment_group` (`control` / `free_delivery`), `assigned_at` (`DATE` FK).
- `fact_rider_hourly_costs`: `hour_key` (PK/FK), `rider_cost_per_order` (`NUMERIC(10,2)`).
- `fact_store_night_costs`: `(store_id, night_date)` (PK/FKs), `city`, `night_store_cost_inr` (`2300.00`), `night_delivered_orders`, `is_zero_order_night`.
- `fact_packaging_costs`: `cost_id` (PK), `effective_from` (FK), `gross_margin_on_goods` (`0.2200`), `packaging_cost_per_order` (`7.00`), `night_store_cost_per_store_per_night_inr` (`2300.00`), `notes`.
