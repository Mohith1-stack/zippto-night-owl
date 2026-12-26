from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RawOrderRecord(Base):
    __tablename__ = "raw_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(32), index=True)
    customer_id: Mapped[str] = mapped_column(String(32))
    store_id: Mapped[str] = mapped_column(String(32))
    rider_id: Mapped[str] = mapped_column(String(32))
    city: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[str] = mapped_column(String(64))
    source_system: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32))
    gmv: Mapped[float] = mapped_column(Float)
    discount: Mapped[float] = mapped_column(Float)
    delivery_fee: Mapped[float] = mapped_column(Float)
    promo_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    promised_minutes: Mapped[int] = mapped_column(Integer)
    delivered_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_test: Mapped[bool] = mapped_column(Boolean)


class StagingCustomer(Base):
    __tablename__ = "staging_customers"

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), index=True)
    signup_date: Mapped[str] = mapped_column(String(16))


class StagingStore(Base):
    __tablename__ = "staging_stores"

    store_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), index=True)
    night_enabled: Mapped[bool] = mapped_column(Boolean)


class StagingRider(Base):
    __tablename__ = "staging_riders"

    rider_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32), index=True)


class StagingExperimentAssignment(Base):
    __tablename__ = "staging_experiment_assignments"

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    experiment_group: Mapped[str] = mapped_column(String(32), index=True)
    assigned_at: Mapped[str] = mapped_column(String(16))


class StagingOrder(Base):
    __tablename__ = "staging_orders"

    order_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(32), index=True)
    store_id: Mapped[str] = mapped_column(String(32), index=True)
    rider_id: Mapped[str] = mapped_column(String(32), index=True)
    city: Mapped[str] = mapped_column(String(32), index=True)
    city_raw: Mapped[str] = mapped_column(String(64))
    created_at_raw: Mapped[str] = mapped_column(String(64))
    created_at_ist: Mapped[str] = mapped_column(String(40), index=True)
    order_date_ist: Mapped[str] = mapped_column(String(16), index=True)
    hour_ist: Mapped[int] = mapped_column(Integer)
    day_part: Mapped[str] = mapped_column(String(16), index=True)
    is_since_launch: Mapped[bool] = mapped_column(Boolean, index=True)
    source_system: Mapped[str] = mapped_column(String(32))
    was_explicit_utc: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String(32), index=True)
    is_delivered: Mapped[bool] = mapped_column(Boolean)
    is_cancelled: Mapped[bool] = mapped_column(Boolean)
    gmv: Mapped[float] = mapped_column(Float)
    discount: Mapped[float] = mapped_column(Float)
    delivery_fee: Mapped[float] = mapped_column(Float)
    promo_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    promised_minutes: Mapped[int] = mapped_column(Integer)
    delivered_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    refund_count: Mapped[int] = mapped_column(Integer)
    refund_amount_abs: Mapped[float] = mapped_column(Float)
    net_gmv: Mapped[float] = mapped_column(Float)


class StagingRefund(Base):
    __tablename__ = "staging_refunds"

    refund_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    base_order_id: Mapped[str] = mapped_column(String(32), index=True)
    customer_id: Mapped[str] = mapped_column(String(32))
    store_id: Mapped[str] = mapped_column(String(32))
    city: Mapped[str] = mapped_column(String(32))
    created_at_raw: Mapped[str] = mapped_column(String(64))
    created_at_ist: Mapped[str] = mapped_column(String(40))
    refund_amount: Mapped[float] = mapped_column(Float)


class DataQualityAuditLog(Base):
    __tablename__ = "data_quality_audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    stage: Mapped[str] = mapped_column(String(128))
    rows_before: Mapped[int] = mapped_column(Integer)
    rows_affected: Mapped[int] = mapped_column(Integer)
    rows_after: Mapped[int] = mapped_column(Integer)
    details_json: Mapped[str] = mapped_column(Text)
