-- Q4: Gross GMV Average Order Value (AOV) for Night and Day delivered orders since launch
SELECT
    day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(SUM(gmv) * 1.0 / COUNT(*), 2) AS aov_gross_gmv
FROM fact_orders
WHERE status = 'DELIVERED'
  AND is_test = FALSE
  AND order_date >= :launch_date
  AND (:city IS NULL OR city = :city)
GROUP BY day_part
ORDER BY day_part DESC;
