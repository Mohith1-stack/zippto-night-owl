-- Q9: Refund rate (ABS linked refunded GMV as % of delivered GMV) classified by parent order IST timestamp
WITH order_refunds AS (
    SELECT
        base_order_id,
        COUNT(*) AS refund_cnt,
        ABS(SUM(refund_amount)) AS refund_abs
    FROM fact_refunds
    GROUP BY base_order_id
)
SELECT
    o.day_part,
    ROUND(SUM(o.gmv), 2) AS delivered_gmv,
    ROUND(SUM(COALESCE(r.refund_abs, 0.0)), 2) AS refunded_gmv,
    SUM(COALESCE(r.refund_cnt, 0)) AS refund_count,
    ROUND(100.0 * SUM(COALESCE(r.refund_abs, 0.0)) / SUM(o.gmv), 2) AS refund_rate_pct
FROM fact_orders o
LEFT JOIN order_refunds r ON o.order_id = r.base_order_id
WHERE o.status = 'DELIVERED'
  AND o.is_test = FALSE
  AND o.order_date >= :launch_date
  AND (:city IS NULL OR o.city = :city)
GROUP BY o.day_part
ORDER BY o.day_part DESC;
