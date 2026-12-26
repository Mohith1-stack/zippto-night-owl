from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class BacktestMetricRow(BaseModel):
    model_name: str
    display_name: str
    scope: str
    n_eval_points: int
    mae: float
    rmse: float
    wape_pct: float
    mase: float
    bias: float
    pi_80_coverage_pct: Optional[float] = None
    pi_95_coverage_pct: Optional[float] = None


class DailyForecastPoint(BaseModel):
    date: str
    weekday: str
    horizon_day: int
    forecast_week: int
    city: str
    point_forecast: float
    point_forecast_rounded: int
    pi_80_low: float
    pi_80_high: float
    pi_95_low: float
    pi_95_high: float
    is_baseline: bool = True


class WeeklyForecastSummary(BaseModel):
    forecast_week: int
    week_start: str
    week_end: str
    total_point_forecast: float
    total_point_rounded: int
    pi_80_low: float
    pi_80_high: float
    pi_95_low: float
    pi_95_high: float
    by_city: Dict[str, float]


class ForecastOverviewResponse(BaseModel):
    model_version: str
    generated_at_utc: str
    training_start_date: str
    training_end_date: str
    training_days: int
    forecast_start_date: str
    forecast_end_date: str
    horizon_days: int
    city_scope: str
    scenario: str
    selected_model: str
    selected_model_display: str
    selection_rationale: str
    summary: Dict[str, Any]
    assumptions: List[str]
    limitations: List[str]
    daily_forecasts: List[DailyForecastPoint]
    weekly_forecasts: List[WeeklyForecastSummary]


class ForecastCitiesResponse(BaseModel):
    model_version: str
    forecast_start_date: str
    forecast_end_date: str
    horizon_days: int
    selected_model: str
    reconciled_total_equals_city_sum: bool
    city_totals: List[Dict[str, Any]]
    daily_by_city: List[DailyForecastPoint]


class ForecastModelPerformanceResponse(BaseModel):
    model_version: str
    evaluation_method: str
    min_train_days: int
    eval_horizon_days: int
    num_folds: int
    selected_model: str
    selection_rationale: str
    overall_comparison: List[BacktestMetricRow]
    city_comparison: List[BacktestMetricRow]
    fold_details: List[Dict[str, Any]]


class ForecastHistoryResponse(BaseModel):
    training_start_date: str
    training_end_date: str
    total_days: int
    total_night_orders: int
    diagnostics: List[Dict[str, Any]]
    weekday_profile: List[Dict[str, Any]]
    weekly_trend: List[Dict[str, Any]]
    daily_history: List[Dict[str, Any]]
