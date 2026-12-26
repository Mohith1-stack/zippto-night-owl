-- Rollback 001: Drop Warehouse & Audit Tables in Reverse Dependency Order
DROP TABLE IF EXISTS data_load_audit;
DROP TABLE IF EXISTS data_quality_audit;
DROP TABLE IF EXISTS ingestion_runs;
DROP TABLE IF EXISTS fact_packaging_costs;
DROP TABLE IF EXISTS fact_store_night_costs;
DROP TABLE IF EXISTS fact_rider_hourly_costs;
DROP TABLE IF EXISTS fact_experiment_assignments;
DROP TABLE IF EXISTS fact_refunds;
DROP TABLE IF EXISTS fact_orders;
DROP TABLE IF EXISTS dim_hour;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_riders;
DROP TABLE IF EXISTS dim_stores;
DROP TABLE IF EXISTS dim_customers;
DROP TABLE IF EXISTS schema_migrations;
