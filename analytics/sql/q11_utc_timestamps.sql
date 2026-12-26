-- Q11: Raw order rows whose original timestamps were explicitly UTC-stamped
SELECT
    COUNT(*) AS total_raw_rows,
    SUM(CASE WHEN created_at LIKE '%Z' OR created_at LIKE '%+00:00' THEN 1 ELSE 0 END) AS explicit_utc_raw_rows,
    SUM(CASE WHEN created_at NOT LIKE '%Z' AND created_at NOT LIKE '%+00:00' THEN 1 ELSE 0 END) AS naive_ist_raw_rows
FROM raw_orders;
