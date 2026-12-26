-- Q7: City contribution margin per delivered night order since launch (worst city first)
WITH city_night_orders AS (
    SELECT
        o.city,
        COUNT(*) AS night_delivered_orders,
        SUM(p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
        SUM(r.rider_cost_per_order) AS rider_costs,
        SUM(p.packaging_cost_per_order) AS packaging_costs
    FROM fact_orders o
    JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
    CROSS JOIN fact_packaging_costs p
    WHERE o.status = 'DELIVERED'
      AND o.is_test = FALSE
      AND o.order_date >= :launch_date
      AND o.day_part = 'Night'
    GROUP BY o.city
),
city_store_costs AS (
    SELECT
        city,
        SUM(night_store_cost_inr) AS fixed_store_costs
    FROM fact_store_night_costs
    WHERE night_date >= :launch_date
    GROUP BY city
)
SELECT
    c.city,
    c.night_delivered_orders,
    ROUND(c.net_revenue, 2) AS net_revenue,
    ROUND(c.rider_costs, 2) AS rider_costs,
    ROUND(c.packaging_costs, 2) AS packaging_costs,
    ROUND(s.fixed_store_costs, 2) AS fixed_store_costs,
    ROUND(c.net_revenue - c.rider_costs - c.packaging_costs - s.fixed_store_costs, 2) AS total_contribution_margin,
    ROUND((c.net_revenue - c.rider_costs - c.packaging_costs - s.fixed_store_costs) / c.night_delivered_orders, 2) AS cm_per_night_order
FROM city_night_orders c
JOIN city_store_costs s ON c.city = s.city
ORDER BY cm_per_night_order ASC;
