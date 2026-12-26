-- Migration 002: Create Analytical Indexes (PostgreSQL)
-- Purpose: Accelerate city, date/week, hour_band, experiment_group, and FK join queries.

CREATE INDEX IF NOT EXISTS idx_dim_customers_city ON dim_customers(city);
CREATE INDEX IF NOT EXISTS idx_dim_stores_city ON dim_stores(city);
CREATE INDEX IF NOT EXISTS idx_dim_riders_city ON dim_riders(city);
CREATE INDEX IF NOT EXISTS idx_dim_date_since_launch ON dim_date(is_since_launch, week_num);
CREATE INDEX IF NOT EXISTS idx_dim_hour_band ON dim_hour(hour_band);

-- Fact Orders analytical indexes
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_id ON fact_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_store_id ON fact_orders(store_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_rider_id ON fact_orders(rider_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_city ON fact_orders(city);
CREATE INDEX IF NOT EXISTS idx_fact_orders_created_at_ist ON fact_orders(created_at_ist);
CREATE INDEX IF NOT EXISTS idx_fact_orders_order_date ON fact_orders(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_orders_hour_band ON fact_orders(hour_band);
CREATE INDEX IF NOT EXISTS idx_fact_orders_launch_part ON fact_orders(is_since_launch, day_part);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status_launch ON fact_orders(status, is_since_launch);
CREATE INDEX IF NOT EXISTS idx_fact_orders_city_date ON fact_orders(city, order_date);

-- Fact Refunds indexes
CREATE INDEX IF NOT EXISTS idx_fact_refunds_base_order_id ON fact_refunds(base_order_id);
CREATE INDEX IF NOT EXISTS idx_fact_refunds_customer_id ON fact_refunds(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_refunds_city ON fact_refunds(city);
CREATE INDEX IF NOT EXISTS idx_fact_refunds_refund_date ON fact_refunds(refund_date);

-- Experiment & Store Cost indexes
CREATE INDEX IF NOT EXISTS idx_fact_exp_group ON fact_experiment_assignments(experiment_group);
CREATE INDEX IF NOT EXISTS idx_fact_store_night_city_date ON fact_store_night_costs(city, night_date);
