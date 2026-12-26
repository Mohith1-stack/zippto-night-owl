-- Q1: Total cleaned delivered orders across all 16 weeks
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM fact_orders
WHERE status = 'DELIVERED'
  AND is_test = FALSE
  AND (:city IS NULL OR city = :city)
  AND (:start_date IS NULL OR order_date >= :start_date)
  AND (:end_date IS NULL OR order_date <= :end_date);
