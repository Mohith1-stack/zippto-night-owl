-- Migration 001: Create Normalized Star-Schema Tables & Audit Tables (PostgreSQL)
-- Repeatable via CREATE TABLE IF NOT EXISTS in dependency order.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(32) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Raw Audit Source Table (retains original timestamps & duplicates for Q10/Q11)
CREATE TABLE IF NOT EXISTS raw_orders (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(32) NOT NULL,
    customer_id VARCHAR(32) NOT NULL,
    store_id VARCHAR(32) NOT NULL,
    rider_id VARCHAR(32) NOT NULL,
    city VARCHAR(64) NOT NULL,
    created_at VARCHAR(64) NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    gmv DOUBLE PRECISION NOT NULL,
    discount DOUBLE PRECISION NOT NULL,
    delivery_fee DOUBLE PRECISION NOT NULL,
    promo_code VARCHAR(32),
    promised_minutes INTEGER NOT NULL,
    delivered_minutes DOUBLE PRECISION,
    is_test BOOLEAN NOT NULL
);

-- A. Dimensions
CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id VARCHAR(32) PRIMARY KEY,
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    signup_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_stores (
    store_id VARCHAR(32) PRIMARY KEY,
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    night_enabled BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_riders (
    rider_id VARCHAR(32) PRIMARY KEY,
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'))
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key DATE PRIMARY KEY,
    year SMALLINT NOT NULL,
    month SMALLINT NOT NULL,
    day SMALLINT NOT NULL,
    day_of_week SMALLINT NOT NULL,
    day_name VARCHAR(16) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    week_num SMALLINT NOT NULL,
    is_since_launch BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_hour (
    hour_key SMALLINT PRIMARY KEY CHECK (hour_key >= 0 AND hour_key <= 23),
    hour_label VARCHAR(16) NOT NULL,
    day_part VARCHAR(16) NOT NULL CHECK (day_part IN ('Night', 'Day')),
    hour_band VARCHAR(32) NOT NULL
);

-- B. Transaction Fact Tables
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id VARCHAR(32) PRIMARY KEY,
    customer_id VARCHAR(32) NOT NULL REFERENCES dim_customers(customer_id),
    store_id VARCHAR(32) NOT NULL REFERENCES dim_stores(store_id),
    rider_id VARCHAR(32) NOT NULL REFERENCES dim_riders(rider_id),
    order_date DATE NOT NULL REFERENCES dim_date(date_key),
    hour_key SMALLINT NOT NULL REFERENCES dim_hour(hour_key),
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    created_at_raw VARCHAR(64) NOT NULL,
    created_at_ist TIMESTAMPTZ NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    was_explicit_utc BOOLEAN NOT NULL,
    is_test BOOLEAN NOT NULL DEFAULT FALSE CHECK (is_test = FALSE),
    status VARCHAR(32) NOT NULL CHECK (status IN ('DELIVERED', 'CANCELLED')),
    gmv NUMERIC(12, 2) NOT NULL CHECK (gmv >= 0),
    discount NUMERIC(12, 2) NOT NULL CHECK (discount >= 0),
    delivery_fee NUMERIC(10, 2) NOT NULL CHECK (delivery_fee >= 0),
    promo_code VARCHAR(32),
    promised_minutes SMALLINT NOT NULL CHECK (promised_minutes > 0),
    delivered_minutes SMALLINT,
    is_on_time BOOLEAN,
    is_since_launch BOOLEAN NOT NULL,
    day_part VARCHAR(16) NOT NULL CHECK (day_part IN ('Night', 'Day')),
    hour_band VARCHAR(32) NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_refunds (
    refund_id VARCHAR(32) PRIMARY KEY,
    base_order_id VARCHAR(32) NOT NULL REFERENCES fact_orders(order_id),
    customer_id VARCHAR(32) NOT NULL REFERENCES dim_customers(customer_id),
    store_id VARCHAR(32) NOT NULL REFERENCES dim_stores(store_id),
    refund_date DATE NOT NULL REFERENCES dim_date(date_key),
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    created_at_raw VARCHAR(64) NOT NULL,
    created_at_ist TIMESTAMPTZ NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    refund_amount NUMERIC(12, 2) NOT NULL CHECK (refund_amount < 0)
);

CREATE TABLE IF NOT EXISTS fact_experiment_assignments (
    customer_id VARCHAR(32) PRIMARY KEY REFERENCES dim_customers(customer_id),
    experiment_group VARCHAR(32) NOT NULL CHECK (experiment_group IN ('control', 'free_delivery')),
    assigned_at DATE NOT NULL REFERENCES dim_date(date_key)
);

-- C. Cost Tables
CREATE TABLE IF NOT EXISTS fact_rider_hourly_costs (
    hour_key SMALLINT PRIMARY KEY REFERENCES dim_hour(hour_key),
    rider_cost_per_order NUMERIC(10, 2) NOT NULL CHECK (rider_cost_per_order >= 0)
);

CREATE TABLE IF NOT EXISTS fact_store_night_costs (
    store_id VARCHAR(32) NOT NULL REFERENCES dim_stores(store_id),
    night_date DATE NOT NULL REFERENCES dim_date(date_key),
    city VARCHAR(32) NOT NULL CHECK (city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')),
    night_store_cost_inr NUMERIC(10, 2) NOT NULL CHECK (night_store_cost_inr >= 0),
    night_delivered_orders INTEGER NOT NULL CHECK (night_delivered_orders >= 0),
    is_zero_order_night BOOLEAN NOT NULL,
    PRIMARY KEY (store_id, night_date)
);

CREATE TABLE IF NOT EXISTS fact_packaging_costs (
    cost_id INTEGER PRIMARY KEY,
    effective_from DATE NOT NULL REFERENCES dim_date(date_key),
    gross_margin_on_goods NUMERIC(6, 4) NOT NULL CHECK (gross_margin_on_goods >= 0 AND gross_margin_on_goods <= 1),
    packaging_cost_per_order NUMERIC(10, 2) NOT NULL CHECK (packaging_cost_per_order >= 0),
    night_store_cost_per_store_per_night_inr NUMERIC(10, 2) NOT NULL CHECK (night_store_cost_per_store_per_night_inr >= 0),
    notes TEXT NOT NULL
);

-- D. Audit Tables
CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id VARCHAR(64) PRIMARY KEY,
    started_at_utc TIMESTAMPTZ NOT NULL,
    completed_at_utc TIMESTAMPTZ,
    status VARCHAR(32) NOT NULL,
    raw_dir TEXT NOT NULL,
    source_files_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_quality_audit (
    audit_id SERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL REFERENCES ingestion_runs(run_id),
    stage VARCHAR(128) NOT NULL,
    rows_before INTEGER NOT NULL,
    rows_affected INTEGER NOT NULL,
    rows_after INTEGER NOT NULL,
    details_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_load_audit (
    load_audit_id SERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL REFERENCES ingestion_runs(run_id),
    table_name VARCHAR(64) NOT NULL,
    inserted_rows INTEGER NOT NULL,
    updated_rows INTEGER NOT NULL,
    skipped_rows INTEGER NOT NULL,
    target_row_count INTEGER NOT NULL,
    logged_at_utc TIMESTAMPTZ NOT NULL
);
