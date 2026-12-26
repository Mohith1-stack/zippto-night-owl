-- Rollback 003: Drop Analytical Views
DROP VIEW IF EXISTS vw_experiment_populations;
DROP VIEW IF EXISTS vw_store_night_fixed_costs;
DROP VIEW IF EXISTS vw_hourly_rider_costs;
DROP VIEW IF EXISTS vw_customer_daytime_behaviour;
DROP VIEW IF EXISTS vw_customer_night_frequency;
DROP VIEW IF EXISTS vw_refund_aggregation;
DROP VIEW IF EXISTS vw_city_performance;
DROP VIEW IF EXISTS vw_weekly_order_aggregates;
DROP VIEW IF EXISTS vw_daily_order_aggregates;
DROP VIEW IF EXISTS vw_night_day_classification;
DROP VIEW IF EXISTS vw_delivered_orders;
