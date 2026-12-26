-- Q5: On-time delivery % (delivered_minutes <= promised_minutes) for Night and Day since launch
SELECT
    day_part,
    COUNT(delivered_minutes) AS eligible_delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    SUM(CASE WHEN delivered_minutes > promised_minutes THEN 1 ELSE 0 END) AS late_orders,
    SUM(CASE WHEN delivered_minutes IS NULL THEN 1 ELSE 0 END) AS missing_delivery_time_records,
    ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(delivered_minutes), 2) AS on_time_pct
FROM fact_orders
WHERE status = 'DELIVERED'
  AND is_test = FALSE
  AND order_date >= :launch_date
  AND (:city IS NULL OR city = :city)
GROUP BY day_part
ORDER BY day_part DESC;
