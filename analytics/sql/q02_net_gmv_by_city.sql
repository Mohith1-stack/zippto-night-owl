-- Q2: Net GMV by city since launch, ranked (parent order city, linked negative refunds)
WITH order_refunds AS (
    SELECT
        base_order_id,
        SUM(refund_amount) AS refund_amount_neg
    FROM fact_refunds
    GROUP BY base_order_id
)
SELECT
    o.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.gmv), 2) AS delivered_gmv,
    ROUND(ABS(SUM(COALESCE(r.refund_amount_neg, 0.0))), 2) AS refunded_gmv,
    ROUND(SUM(o.gmv) + SUM(COALESCE(r.refund_amount_neg, 0.0)), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(o.gmv) + SUM(COALESCE(r.refund_amount_neg, 0.0)) DESC) AS city_rank
FROM fact_orders o
LEFT JOIN order_refunds r ON o.order_id = r.base_order_id
WHERE o.status = 'DELIVERED'
  AND o.is_test = FALSE
  AND o.order_date >= :launch_date
  AND (:end_date IS NULL OR o.order_date <= :end_date)
GROUP BY o.city
ORDER BY net_gmv DESC;
