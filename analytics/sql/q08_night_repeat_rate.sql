-- Q8: Night repeat rate (% of post-launch night buyers with >= 2 delivered night orders)
WITH user_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM fact_orders
    WHERE status = 'DELIVERED'
      AND is_test = FALSE
      AND order_date >= :launch_date
      AND day_part = 'Night'
      AND (:city IS NULL OR city = :city)
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_ge_1,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers_ge_2,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM user_night_orders;
