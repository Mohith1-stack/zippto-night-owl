-- Q10: Duplicate order rows removed from original raw orders population
WITH raw_counts AS (
    SELECT
        COUNT(*) AS total_raw_rows,
        COUNT(DISTINCT order_id) AS unique_order_ids,
        COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
    FROM raw_orders
),
audit_check AS (
    SELECT
        rows_before AS audit_rows_before,
        rows_affected AS audit_duplicate_rows_removed,
        rows_after AS audit_rows_after
    FROM data_quality_audit
    WHERE stage = 'Duplicate order_id removal'
    ORDER BY audit_id DESC
    LIMIT 1
)
SELECT
    r.total_raw_rows,
    r.unique_order_ids,
    r.duplicate_rows_removed,
    a.audit_duplicate_rows_removed
FROM raw_counts r
LEFT JOIN audit_check a ON 1 = 1;
