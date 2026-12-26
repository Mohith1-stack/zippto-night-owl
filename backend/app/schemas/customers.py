from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class OverlapGroupStats(BaseModel):
    group: str
    customers: int
    customer_share_pct: float
    daytime_active_customers: int
    daytime_conversion_pct: float
    daytime_delivered_orders: int
    daytime_orders_per_customer: float
    daytime_gmv: float
    daytime_gmv_per_customer: float
    daytime_aov: float
    avg_daytime_order_frequency_active: float
    repeat_daytime_customers: int
    repeat_daytime_pct: float


class ChannelPartitionRow(BaseModel):
    segment: str
    customers: int
    customer_share_pct: float
    delivered_orders: int
    night_orders: int
    day_orders: int
    gmv: float
    net_gmv: float
    aov: float
    orders_per_customer: float
    night_order_share_pct: float
    day_order_share_pct: float
    variable_contribution_margin: float


class CustomerOverlapResponse(BaseModel):
    scope: Dict[str, Optional[str]]
    total_customers: int
    causal_caveat: str
    night_vs_non_night: List[OverlapGroupStats]
    channel_partition: List[ChannelPartitionRow]


class CustomerSegmentsResponse(BaseModel):
    scope: Dict[str, Optional[str]]
    total_customers: int
    high_frequency_threshold_orders: int
    night_frequency_quantiles: Dict[str, float]
    accounting_note: str
    channel_segments: List[ChannelPartitionRow]
    night_depth_segments: List[ChannelPartitionRow]


class RfmSegmentRow(BaseModel):
    rfm_segment: str
    rule_summary: str
    customers: int
    buyer_share_pct: float
    avg_recency_days: float
    avg_frequency: float
    avg_monetary: float
    total_gmv: float
    night_buyer_share_pct: float


class CustomerRfmResponse(BaseModel):
    scope: Dict[str, Optional[str]]
    as_of_date: str
    active_buyers: int
    zero_order_customers: int
    disclaimer: str
    thresholds: Dict[str, Any]
    segments: List[RfmSegmentRow]
    recency_histogram: List[Dict[str, Any]]
    frequency_histogram: List[Dict[str, Any]]


class CohortCell(BaseModel):
    cohort_week: int
    cohort_size: int
    week_offset: int
    calendar_week: int
    active_users: int
    retention_pct: float
    eligible: bool


class CohortSummaryRow(BaseModel):
    cohort_week: int
    week_start: str
    cohort_size: int
    week1_eligible: bool
    week1_retention_pct: Optional[float]
    week2_eligible: bool
    week2_retention_pct: Optional[float]
    repeat_buyers: int
    repeat_purchase_pct: float
    reactivated_users: int


class CustomerCohortsResponse(BaseModel):
    scope: Dict[str, Optional[str]]
    max_observable_week: int
    metric_distinctions: Dict[str, str]
    cohort_summaries: List[CohortSummaryRow]
    matrix: List[CohortCell]
    weekly_returning_trend: List[Dict[str, Any]]


class CustomerRetentionDetailResponse(BaseModel):
    scope: Dict[str, Optional[str]]
    summary: Dict[str, Any]
    frequency_distribution: List[Dict[str, Any]]
    overlap: CustomerOverlapResponse
    cohorts: CustomerCohortsResponse
