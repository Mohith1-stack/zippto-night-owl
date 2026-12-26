-- Migration 003: Create Reusable SQL Analytical Views (PostgreSQL)
-- Night definition: 00:00 IST <= hour_key < 04:00 IST (day_part = 'Night')
-- Launch date: 2026-09-28 00:00:00+05:30 (is_since_launch = TRUE)
-- NOTE: Views provide reusable analytical abstractions without publishing final 12-question answers.

-- 1. Delivered Orders (with linked refunds, date/hour attributes, and experiment group)
CREATE OR REPLACE VIEW vw_delivered_orders AS
WITH refund_agg AS (
    SELECT
        base_order_id,
        COUNT(*) AS refund_count,
        SUM(refund_amount) AS refund_amount_neg,
        ABS(SUM(refund_amount)) AS refund_amount_abs
    FROM fact_refunds
    GROUP BY base_order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.order_date,
    d.week_num,
    d.day_name,
    d.is_weekend,
    o.hour_key,
    o.created_at_ist,
    o.day_part,
    o.hour_band,
    o.is_since_launch,
    o.source_system,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    o.is_on_time,
    COALESCE(r.refund_count, 0) AS refund_count,
    COALESCE(r.refund_amount_abs, 0.00) AS refund_amount_abs,
    (o.gmv - COALESCE(r.refund_amount_abs, 0.00)) AS net_gmv,
    e.experiment_group,
    s.night_enabled
FROM fact_orders o
JOIN dim_date d ON o.order_date = d.date_key
JOIN dim_stores s ON o.store_id = s.store_id
LEFT JOIN refund_agg r ON o.order_id = r.base_order_id
LEFT JOIN fact_experiment_assignments e ON o.customer_id = e.customer_id
WHERE o.status = 'DELIVERED';

-- 2. Night vs Day Classification Summary (Delivered Orders)
CREATE OR REPLACE VIEW vw_night_day_classification AS
SELECT
    is_since_launch,
    day_part,
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(gmv) AS gross_gmv,
    SUM(refund_amount_abs) AS refunded_gmv,
    SUM(net_gmv) AS net_gmv,
    AVG(gmv) AS avg_order_value,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders
FROM vw_delivered_orders
GROUP BY is_since_launch, day_part;

-- 3. Daily Order Aggregates
CREATE OR REPLACE VIEW vw_daily_order_aggregates AS
SELECT
    order_date,
    week_num,
    is_since_launch,
    city,
    day_part,
    COUNT(*) AS delivered_orders,
    SUM(gmv) AS gross_gmv,
    SUM(refund_amount_abs) AS refunded_gmv,
    SUM(net_gmv) AS net_gmv,
    SUM(discount) AS total_discount,
    SUM(delivery_fee) AS total_delivery_fee
FROM vw_delivered_orders
GROUP BY order_date, week_num, is_since_launch, city, day_part;

-- 4. Weekly Order Aggregates
CREATE OR REPLACE VIEW vw_weekly_order_aggregates AS
SELECT
    week_num,
    is_since_launch,
    city,
    day_part,
    experiment_group,
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT customer_id) AS active_customers,
    SUM(gmv) AS gross_gmv,
    SUM(net_gmv) AS net_gmv,
    AVG(gmv) AS avg_order_value
FROM vw_delivered_orders
GROUP BY week_num, is_since_launch, city, day_part, experiment_group;

-- 5. City Performance
CREATE OR REPLACE VIEW vw_city_performance AS
SELECT
    city,
    is_since_launch,
    day_part,
    COUNT(*) AS delivered_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(gmv) AS gross_gmv,
    SUM(refund_amount_abs) AS refunded_gmv,
    SUM(net_gmv) AS net_gmv,
    AVG(gmv) AS avg_order_value,
    AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END) AS on_time_rate
FROM vw_delivered_orders
GROUP BY city, is_since_launch, day_part;

-- 6. Refund Aggregation by Parent Order Attributes
CREATE OR REPLACE VIEW vw_refund_aggregation AS
SELECT
    o.city,
    o.is_since_launch,
    o.day_part,
    COUNT(r.refund_id) AS refund_transactions,
    COUNT(DISTINCT r.base_order_id) AS refunded_orders,
    SUM(r.refund_amount) AS total_refund_amount_neg,
    ABS(SUM(r.refund_amount)) AS total_refund_amount_abs
FROM fact_refunds r
JOIN fact_orders o ON r.base_order_id = o.order_id
GROUP BY o.city, o.is_since_launch, o.day_part;

-- 7. Customer Night-Order Frequency
CREATE OR REPLACE VIEW vw_customer_night_frequency AS
SELECT
    c.customer_id,
    c.city,
    e.experiment_group,
    COUNT(o.order_id) AS night_delivered_orders,
    COALESCE(SUM(o.gmv), 0.00) AS night_gross_gmv,
    COALESCE(SUM(o.net_gmv), 0.00) AS night_net_gmv
FROM dim_customers c
LEFT JOIN fact_experiment_assignments e ON c.customer_id = e.customer_id
LEFT JOIN vw_delivered_orders o
    ON c.customer_id = o.customer_id
   AND o.is_since_launch = TRUE
   AND o.day_part = 'Night'
GROUP BY c.customer_id, c.city, e.experiment_group;

-- 8. Customer Daytime Purchasing Behaviour (Pre vs Post Launch)
CREATE OR REPLACE VIEW vw_customer_daytime_behaviour AS
SELECT
    c.customer_id,
    c.city,
    e.experiment_group,
    SUM(CASE WHEN o.is_since_launch = FALSE AND o.day_part = 'Day' THEN 1 ELSE 0 END) AS pre_launch_day_orders,
    SUM(CASE WHEN o.is_since_launch = TRUE AND o.day_part = 'Day' THEN 1 ELSE 0 END) AS post_launch_day_orders,
    SUM(CASE WHEN o.is_since_launch = TRUE AND o.day_part = 'Night' THEN 1 ELSE 0 END) AS post_launch_night_orders
FROM dim_customers c
LEFT JOIN fact_experiment_assignments e ON c.customer_id = e.customer_id
LEFT JOIN vw_delivered_orders o ON c.customer_id = o.customer_id
GROUP BY c.customer_id, c.city, e.experiment_group;

-- 9. Hourly Rider Costs
CREATE OR REPLACE VIEW vw_hourly_rider_costs AS
SELECT
    h.hour_key,
    h.hour_label,
    h.day_part,
    h.hour_band,
    rc.rider_cost_per_order
FROM dim_hour h
JOIN fact_rider_hourly_costs rc ON h.hour_key = rc.hour_key;

-- 10. Store-Night Fixed Costs (includes zero-order eligible nights)
CREATE OR REPLACE VIEW vw_store_night_fixed_costs AS
SELECT
    snc.store_id,
    snc.city,
    snc.night_date,
    d.week_num,
    snc.night_store_cost_inr,
    snc.night_delivered_orders,
    snc.is_zero_order_night
FROM fact_store_night_costs snc
JOIN dim_date d ON snc.night_date = d.date_key;

-- 11. Experiment Assignment Populations
CREATE OR REPLACE VIEW vw_experiment_populations AS
SELECT
    e.experiment_group,
    c.city,
    COUNT(*) AS assigned_customers,
    MIN(e.assigned_at) AS min_assigned_at,
    MAX(e.assigned_at) AS max_assigned_at
FROM fact_experiment_assignments e
JOIN dim_customers c ON e.customer_id = c.customer_id
GROUP BY e.experiment_group, c.city;
