from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


CanonicalCity = Literal["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
TimeWindow = Literal["Night", "Day", "All"]

IntentType = Literal[
    "overview",
    "city_comparison",
    "night_day_comparison",
    "hourly_analysis",
    "unit_economics",
    "experiment_analysis",
    "customer_analysis",
    "retention_analysis",
    "forecast_analysis",
    "business_question",
    "data_quality",
    "scenario_analysis",
    "unsupported",
    "clarification_needed",
]

AnswerType = Literal[
    "observed",
    "derived",
    "statistical_inference",
    "historical_forecast",
    "hypothetical_scenario",
    "clarification",
    "unsupported",
]


class ActiveFilterContext(BaseModel):
    city: Optional[CanonicalCity] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    week: Optional[int] = Field(default=None, ge=1, le=16)
    hour_band: Optional[str] = None
    experiment_group: Optional[Literal["control", "free_delivery"]] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    active_filters: Optional[ActiveFilterContext] = None
    optional_context: Optional[Dict[str, str]] = None


class QueryPlan(BaseModel):
    intent: IntentType
    selected_tools: List[str] = Field(default_factory=list)
    tool_inputs: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    required_metrics: List[str] = Field(default_factory=list)
    group_by: List[str] = Field(default_factory=list)
    filters: Dict[str, Any] = Field(default_factory=dict)
    date_range: Dict[str, Optional[str]] = Field(default_factory=dict)
    time_window: TimeWindow = "All"
    comparison: Optional[str] = None
    requested_output: str = "summary_and_chart"
    clarification_required: bool = False
    clarification_question: Optional[str] = None
    unsupported_reason: Optional[str] = None


class EvidenceCitation(BaseModel):
    source_type: Literal["sql_query", "analytics_service", "analytical_report", "audit_log"]
    source_name: str
    metric_or_query_id: str
    reporting_period: str
    applied_filters: Dict[str, Any] = Field(default_factory=dict)
    data_source: str
    verification_status: str
    sql_query: Optional[str] = None


class ChartSeriesSpec(BaseModel):
    data_key: str
    label: str
    color: str = "#8B7CFF"


class ChartSpec(BaseModel):
    chart_id: str
    chart_type: Literal["kpi", "bar", "line", "pie", "table", "waterfall", "forecast"]
    title: str
    subtitle: Optional[str] = None
    x_key: Optional[str] = None
    y_format: Literal["number", "inr", "percent"] = "number"
    series: List[ChartSeriesSpec] = Field(default_factory=list)
    data: List[Dict[str, Any]] = Field(default_factory=list)
    columns: List[Dict[str, str]] = Field(default_factory=list)


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    answer_type: AnswerType
    query_plan: QueryPlan
    evidence: List[EvidenceCitation] = Field(default_factory=list)
    metrics: List[Dict[str, Any]] = Field(default_factory=list)
    charts: List[ChartSpec] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    executed_tools: List[str] = Field(default_factory=list)
    execution_status: str
    provider_mode: str


class FeedbackRequest(BaseModel):
    conversation_id: str = Field(..., min_length=1, max_length=64)
    message_index: int = Field(..., ge=0, le=500)
    helpful: bool
    comment: Optional[str] = Field(default=None, max_length=500)


class FeedbackResponse(BaseModel):
    status: str
    total_feedback_count: int


class SuggestionItem(BaseModel):
    category: str
    question: str


class AssistantStatusResponse(BaseModel):
    status: str
    analytics_source: str
    database: str
    provider_status: Dict[str, Any]
    available_tools: List[Dict[str, Any]]
