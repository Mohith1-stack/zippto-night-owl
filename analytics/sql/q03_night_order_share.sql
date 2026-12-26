-- Q3: Night order share (%) among delivered orders since launch
SELECT
    COUNT(*) AS total_delivered_orders,
    SUM(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END) AS night_delivered_orders,
    SUM(CASE WHEN day_part = 'Day' THEN 1 ELSE 0 END) AS day_delivered_orders,
    ROUND(100.0 * SUM(CASE WHEN day_part = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM fact_orders
WHERE status = 'DELIVERED'
  AND is_test = FALSE
  AND order_date >= :launch_date
  AND (:city IS NULL OR city = :city);
