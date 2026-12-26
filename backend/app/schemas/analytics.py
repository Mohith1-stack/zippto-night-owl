from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class OverviewResponse(BaseModel):
    filters: Dict[str, Optional[str]]
    delivered_orders: int
    unique_customers: int
    night_orders: int
    day_orders: int
    night_share_pct: float
    gross_gmv: float
    refunded_gmv: float
    net_gmv: float
    refund_rate_pct: float
    aov_gross_gmv: float
    on_time_pct: float
    repeat_rate_pct: float
    night_repeat_rate_pct: float = 0.0
    total_contribution_margin: float
    contribution_margin_per_order: float


class CityMetricItem(BaseModel):
    rank_by_net_gmv: int
    city: str
    delivered_orders: int
    night_orders: int
    gross_gmv: float
    refunded_gmv: float
    net_gmv: float
    refund_rate_pct: float = 0.0
    aov_gross_gmv: float
    night_aov: float = 0.0
    on_time_pct: float
    total_contribution_margin: float
    day_cm_per_order: float = 0.0
    night_contribution_margin: float
    night_cm_per_order: float


class NightDayMetricItem(BaseModel):
    day_part: str
    delivered_orders: int
    unique_customers: int
    gross_gmv: float
    refunded_gmv: float
    refund_count: int
    refund_rate_pct: float
    net_gmv: float
    aov_gross_gmv: float
    on_time_pct: float
    contribution_margin: float
    contribution_margin_per_order: float


class UnitEconomicsResponse(BaseModel):
    day_vs_night: List[Dict[str, Any]]
    by_city: List[Dict[str, Any]]
    by_hour_band: List[Dict[str, Any]]
    by_city_hour_band: List[Dict[str, Any]]
    store_nights_summary: List[Dict[str, Any]] = []
    reconciliation: Dict[str, Any]


class QuestionAnswerItem(BaseModel):
    question_number: int
    business_question: str
    metric_definition: str
    sql_file: str
    sql_query: str
    answer: str
    data: List[Dict[str, Any]]
    source_tables: List[str]
    explanation: str
    validation_status: str
