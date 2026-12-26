from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


# ============================================================
# A. DIMENSIONS
# ============================================================


class DimCustomer(Base):
    """Customer master dimension. Grain: one row per unique customer_id."""

    __tablename__ = "dim_customers"
    __table_args__ = (
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')",
            name="ck_dim_customers_city",
        ),
    )

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    signup_date: Mapped[date] = mapped_column(Date, nullable=False)


class DimStore(Base):
    """Dark-store dimension. Grain: one row per unique store_id."""

    __tablename__ = "dim_stores"
    __table_args__ = (
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')",
            name="ck_dim_stores_city",
        ),
    )

    store_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    night_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)


class DimRider(Base):
    """Delivery partner dimension. Grain: one row per unique rider_id."""

    __tablename__ = "dim_riders"
    __table_args__ = (
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')",
            name="ck_dim_riders_city",
        ),
    )

    rider_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)


class DimDate(Base):
    """Calendar date dimension (IST). Grain: one row per calendar date."""

    __tablename__ = "dim_date"

    date_key: Mapped[date] = mapped_column(Date, primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    month: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_name: Mapped[str] = mapped_column(String(16), nullable=False)
    is_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
    week_num: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_since_launch: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)


class DimHour(Base):
    """Hour-of-day dimension (IST). Grain: one row per hour (0..23)."""

    __tablename__ = "dim_hour"
    __table_args__ = (
        CheckConstraint("hour_key >= 0 AND hour_key <= 23", name="ck_dim_hour_range"),
        CheckConstraint("day_part IN ('Night', 'Day')", name="ck_dim_hour_day_part"),
    )

    hour_key: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    hour_label: Mapped[str] = mapped_column(String(16), nullable=False)
    day_part: Mapped[str] = mapped_column(String(16), nullable=False)
    hour_band: Mapped[str] = mapped_column(String(32), nullable=False, index=True)


# ============================================================
# B. TRANSACTION FACT TABLES
# ============================================================


class FactOrder(Base):
    """Canonical order facts. Grain: one non-test order per order_id (DELIVERED or CANCELLED)."""

    __tablename__ = "fact_orders"
    __table_args__ = (
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')",
            name="ck_fact_orders_city",
        ),
        CheckConstraint("status IN ('DELIVERED', 'CANCELLED')", name="ck_fact_orders_status"),
        CheckConstraint("day_part IN ('Night', 'Day')", name="ck_fact_orders_day_part"),
        CheckConstraint("is_test = false", name="ck_fact_orders_not_test"),
        CheckConstraint("gmv >= 0", name="ck_fact_orders_gmv_nonneg"),
        CheckConstraint("discount >= 0", name="ck_fact_orders_discount_nonneg"),
        CheckConstraint("delivery_fee >= 0", name="ck_fact_orders_fee_nonneg"),
        CheckConstraint("promised_minutes > 0", name="ck_fact_orders_promised_pos"),
        Index("ix_fact_orders_city_date", "city", "order_date"),
        Index("ix_fact_orders_launch_part", "is_since_launch", "day_part"),
    )

    order_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_customers.customer_id"), nullable=False, index=True)
    store_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_stores.store_id"), nullable=False, index=True)
    rider_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_riders.rider_id"), nullable=False, index=True)
    order_date: Mapped[date] = mapped_column(Date, ForeignKey("dim_date.date_key"), nullable=False, index=True)
    hour_key: Mapped[int] = mapped_column(SmallInteger, ForeignKey("dim_hour.hour_key"), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    created_at_raw: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_ist: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_system: Mapped[str] = mapped_column(String(32), nullable=False)
    was_explicit_utc: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_test: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    gmv: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    discount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    delivery_fee: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    promo_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    promised_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    delivered_minutes: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    is_on_time: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_since_launch: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    day_part: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    hour_band: Mapped[str] = mapped_column(String(32), nullable=False, index=True)


class FactRefund(Base):
    """Refund transactions. Grain: one refund row per refund_id linked to parent order_id."""

    __tablename__ = "fact_refunds"
    __table_args__ = (
        CheckConstraint("refund_amount < 0", name="ck_fact_refunds_negative"),
        CheckConstraint(
            "city IN ('Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad')",
            name="ck_fact_refunds_city",
        ),
    )

    refund_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    base_order_id: Mapped[str] = mapped_column(String(32), ForeignKey("fact_orders.order_id"), nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_customers.customer_id"), nullable=False, index=True)
    store_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_stores.store_id"), nullable=False, index=True)
    refund_date: Mapped[date] = mapped_column(Date, ForeignKey("dim_date.date_key"), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    created_at_raw: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at_ist: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_system: Mapped[str] = mapped_column(String(32), nullable=False)
    refund_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)


class FactExperimentAssignment(Base):
    """Experiment assignments. Grain: one row per assigned customer_id."""

    __tablename__ = "fact_experiment_assignments"
    __table_args__ = (
        CheckConstraint(
            "experiment_group IN ('control', 'free_delivery')",
            name="ck_fact_exp_group",
        ),
    )

    customer_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_customers.customer_id"), primary_key=True)
    experiment_group: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    assigned_at: Mapped[date] = mapped_column(Date, ForeignKey("dim_date.date_key"), nullable=False)


# ============================================================
# C. COST TABLES
# ============================================================


class FactRiderHourlyCost(Base):
    """Hourly rider payout schedule. Grain: one row per hour_key (0..23)."""

    __tablename__ = "fact_rider_hourly_costs"
    __table_args__ = (
        CheckConstraint("rider_cost_per_order >= 0", name="ck_rider_cost_nonneg"),
    )

    hour_key: Mapped[int] = mapped_column(SmallInteger, ForeignKey("dim_hour.hour_key"), primary_key=True)
    rider_cost_per_order: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)


class FactStoreNightCost(Base):
    """
    Fixed nightly dark-store cost.
    Grain: one row per night-enabled store_id x post-launch night_date (including zero-order nights).
    """

    __tablename__ = "fact_store_night_costs"
    __table_args__ = (
        CheckConstraint("night_store_cost_inr >= 0", name="ck_store_night_cost_nonneg"),
        CheckConstraint("night_delivered_orders >= 0", name="ck_store_night_orders_nonneg"),
        Index("ix_store_night_city_date", "city", "night_date"),
    )

    store_id: Mapped[str] = mapped_column(String(32), ForeignKey("dim_stores.store_id"), primary_key=True)
    night_date: Mapped[date] = mapped_column(Date, ForeignKey("dim_date.date_key"), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    night_store_cost_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    night_delivered_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    is_zero_order_night: Mapped[bool] = mapped_column(Boolean, nullable=False)


class FactPackagingCost(Base):
    """Cost sheet parameters. Grain: one active cost-sheet version row."""

    __tablename__ = "fact_packaging_costs"
    __table_args__ = (
        CheckConstraint("packaging_cost_per_order >= 0", name="ck_pkg_cost_nonneg"),
        CheckConstraint("gross_margin_on_goods >= 0 AND gross_margin_on_goods <= 1", name="ck_gross_margin_pct"),
    )

    cost_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    effective_from: Mapped[date] = mapped_column(Date, ForeignKey("dim_date.date_key"), nullable=False)
    gross_margin_on_goods: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    packaging_cost_per_order: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    night_store_cost_per_store_per_night_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False)


# ============================================================
# D. AUDIT TABLES
# ============================================================


class IngestionRun(Base):
    """Pipeline execution metadata. Grain: one row per run_id."""

    __tablename__ = "ingestion_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_dir: Mapped[str] = mapped_column(Text, nullable=False)
    source_files_json: Mapped[str] = mapped_column(Text, nullable=False)


class DataQualityAudit(Base):
    """Phase 1 cleaning funnel log. Grain: one row per cleaning stage per run_id."""

    __tablename__ = "data_quality_audit"

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("ingestion_runs.run_id"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(128), nullable=False)
    rows_before: Mapped[int] = mapped_column(Integer, nullable=False)
    rows_affected: Mapped[int] = mapped_column(Integer, nullable=False)
    rows_after: Mapped[int] = mapped_column(Integer, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False)


class DataLoadAudit(Base):
    """Warehouse load audit log. Grain: one row per loaded table per run_id."""

    __tablename__ = "data_load_audit"

    load_audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("ingestion_runs.run_id"), nullable=False, index=True)
    table_name: Mapped[str] = mapped_column(String(64), nullable=False)
    inserted_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    skipped_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    target_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    logged_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
