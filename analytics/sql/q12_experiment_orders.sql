-- Q12: Free delivery experiment — delivered night orders per assigned user since launch & % lift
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
),
group_stats AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        SUM(CASE WHEN COALESCE(u.night_orders, 0) > 0 THEN 1 ELSE 0 END) AS night_ordering_users,
        SUM(COALESCE(u.night_orders, 0)) AS night_delivered_orders,
        1.0 * SUM(COALESCE(u.night_orders, 0)) / COUNT(*) AS orders_per_assigned_user
    FROM fact_experiment_assignments e
    JOIN dim_customers c ON e.customer_id = c.customer_id
    LEFT JOIN user_night_orders u ON e.customer_id = u.customer_id
    WHERE (:city IS NULL OR c.city = :city)
    GROUP BY e.experiment_group
),
control_rate AS (
    SELECT orders_per_assigned_user AS ctrl_rate
    FROM group_stats
    WHERE experiment_group = 'control'
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.night_ordering_users,
    g.night_delivered_orders,
    ROUND(g.orders_per_assigned_user, 4) AS orders_per_assigned_user,
    ROUND(g.orders_per_assigned_user - c.ctrl_rate, 4) AS abs_diff_vs_control,
    ROUND(100.0 * (g.orders_per_assigned_user - c.ctrl_rate) / c.ctrl_rate, 2) AS pct_lift_vs_control
FROM group_stats g
CROSS JOIN control_rate c
ORDER BY g.experiment_group;
