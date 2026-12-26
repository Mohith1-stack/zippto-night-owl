-- Q6: Contribution margin per delivered order for Night and Day since launch
-- Includes every eligible night-enabled store-night from fact_store_night_costs (even 0-order nights)
WITH order_economics AS (
    SELECT
        o.day_part,
        COUNT(*) AS delivered_orders,
        SUM(o.gmv) AS gross_gmv,
        SUM(o.discount) AS total_discounts,
        SUM(p.gross_margin_on_goods * o.gmv) AS gross_profit_before_discount,
        SUM(p.gross_margin_on_goods * (o.gmv - o.discount)) AS goods_margin_after_discount,
        SUM(o.delivery_fee) AS delivery_fee_revenue,
        SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
        SUM(r.rider_cost_per_order) AS rider_costs,
        SUM(p.packaging_cost_per_order) AS packaging_costs
    FROM fact_orders o
    JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
    CROSS JOIN fact_packaging_costs p
    WHERE o.status = 'DELIVERED'
      AND o.is_test = FALSE
      AND o.order_date >= :launch_date
      AND (:city IS NULL OR o.city = :city)
    GROUP BY o.day_part
),
store_fixed AS (
    SELECT
        'Night' AS day_part,
        SUM(night_store_cost_inr) AS night_store_costs
    FROM fact_store_night_costs
    WHERE night_date >= :launch_date
      AND (:city IS NULL OR city = :city)
)
SELECT
    oe.day_part,
    oe.delivered_orders,
    ROUND(oe.gross_gmv, 2) AS gmv,
    ROUND(oe.goods_margin_after_discount, 2) AS gross_profit,
    ROUND(oe.total_discounts, 2) AS discounts,
    ROUND(oe.delivery_fee_revenue, 2) AS delivery_fee_revenue,
    ROUND(oe.net_revenue, 2) AS net_revenue,
    ROUND(oe.rider_costs, 2) AS rider_costs,
    ROUND(oe.packaging_costs, 2) AS packaging_costs,
    ROUND(COALESCE(sf.night_store_costs, 0.0), 2) AS night_store_costs,
    ROUND(oe.net_revenue - oe.rider_costs - oe.packaging_costs - COALESCE(sf.night_store_costs, 0.0), 2) AS contribution_margin,
    ROUND((oe.net_revenue - oe.rider_costs - oe.packaging_costs - COALESCE(sf.night_store_costs, 0.0)) / oe.delivered_orders, 2) AS contribution_margin_per_order
FROM order_economics oe
LEFT JOIN store_fixed sf ON oe.day_part = sf.day_part
ORDER BY oe.day_part DESC;
