from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.analytics import (
    CityMetricItem,
    NightDayMetricItem,
    OverviewResponse,
    QuestionAnswerItem,
    UnitEconomicsResponse,
)
from app.schemas.customers import (
    CustomerCohortsResponse,
    CustomerOverlapResponse,
    CustomerRetentionDetailResponse,
    CustomerRfmResponse,
    CustomerSegmentsResponse,
)
from app.schemas.forecast import (
    ForecastCitiesResponse,
    ForecastHistoryResponse,
    ForecastModelPerformanceResponse,
    ForecastOverviewResponse,
)
from app.services.customer_intelligence import (
    get_customer_cohorts,
    get_customer_overlap,
    get_customer_retention_detail,
    get_customer_rfm,
    get_customer_segments,
)
from app.services.customers import get_customer_retention_metrics
from app.services.forecasting import (
    generate_night_forecast,
    get_forecast_cities_breakdown,
    get_forecast_history,
    run_rolling_origin_backtest,
)
from app.services.metrics import (
    get_city_detail,
    get_city_metrics,
    get_data_quality_metrics,
    get_hourly_metrics,
    get_night_day_metrics,
    get_overview_metrics,
    get_trends_metrics,
)
from app.services.question_answers import compute_all_12_questions
from app.services.unit_economics import compute_unit_economics

router = APIRouter(prefix="/analytics", tags=["analytics"])

CanonicalCity = Literal["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
ExpGroup = Literal["control", "free_delivery"]

PROJECT_ROOT = Path(__file__).resolve().parents[3]

ALLOWED_DOCS: Dict[str, tuple[str, Path]] = {
    "data_quality_report": ("Data Quality Report (Phase 1)", PROJECT_ROOT / "docs" / "data_quality_report.md"),
    "database_schema": ("Database Schema (Phase 2)", PROJECT_ROOT / "docs" / "database_schema.md"),
    "metric_definitions": ("Metric Definitions (Phase 3)", PROJECT_ROOT / "analytics" / "reports" / "metric_definitions.md"),
    "unit_economics": ("Unit Economics Report (Phase 3)", PROJECT_ROOT / "analytics" / "reports" / "unit_economics.md"),
    "12_questions_answers": ("12 Business Questions (Phase 3)", PROJECT_ROOT / "analytics" / "reports" / "12_questions_answers.md"),
    "experiment_analysis": ("Experiment Analysis (Phase 4)", PROJECT_ROOT / "analytics" / "reports" / "experiment_analysis.md"),
    "randomization_audit": ("Randomization Audit (Phase 4)", PROJECT_ROOT / "analytics" / "reports" / "randomization_audit.md"),
    "novelty_analysis": ("Novelty Analysis (Phase 4)", PROJECT_ROOT / "analytics" / "reports" / "novelty_analysis.md"),
    "customer_intelligence": ("Customer Intelligence (Phase 6)", PROJECT_ROOT / "analytics" / "reports" / "customer_intelligence.md"),
    "forecasting_methodology": ("Forecasting Methodology (Phase 6)", PROJECT_ROOT / "analytics" / "reports" / "forecasting_methodology.md"),
    "forecast_summary": ("4-Week Forecast Summary (Phase 6)", PROJECT_ROOT / "analytics" / "reports" / "forecast_summary.md"),
}


def _validate_date_range(start_date: Optional[date], end_date: Optional[date]) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")


@router.get("/overview", response_model=OverviewResponse)
def analytics_overview(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    hour_band: Optional[str] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> OverviewResponse:
    _validate_date_range(start_date, end_date)
    return OverviewResponse(
        **get_overview_metrics(
            db,
            city=city,
            start_date=start_date,
            end_date=end_date,
            hour_band=hour_band,
            week=week,
            experiment_group=experiment_group,
        )
    )


@router.get("/cities", response_model=List[CityMetricItem])
def analytics_cities(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    hour_band: Optional[str] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[CityMetricItem]:
    _validate_date_range(start_date, end_date)
    return [
        CityMetricItem(**r)
        for r in get_city_metrics(
            db, start_date=start_date, end_date=end_date, hour_band=hour_band, week=week, experiment_group=experiment_group
        )
    ]


@router.get("/cities/{city_name}")
def analytics_city_detail(
    city_name: CanonicalCity,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _validate_date_range(start_date, end_date)
    return get_city_detail(
        db, city=city_name, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )


@router.get("/night-day", response_model=List[NightDayMetricItem])
def analytics_night_day(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[NightDayMetricItem]:
    _validate_date_range(start_date, end_date)
    return [
        NightDayMetricItem(**r)
        for r in get_night_day_metrics(
            db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
        )
    ]


@router.get("/hourly")
def analytics_hourly(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _validate_date_range(start_date, end_date)
    return get_hourly_metrics(
        db, city=city, start_date=start_date, end_date=end_date, week=week, experiment_group=experiment_group
    )


@router.get("/trends")
def analytics_trends(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    hour_band: Optional[str] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _validate_date_range(start_date, end_date)
    return get_trends_metrics(
        db,
        city=city,
        start_date=start_date,
        end_date=end_date,
        hour_band=hour_band,
        week=week,
        experiment_group=experiment_group,
    )


@router.get("/unit-economics", response_model=UnitEconomicsResponse)
def analytics_unit_economics(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    hour_band: Optional[str] = Query(default=None),
    week: Optional[int] = Query(default=None, ge=1, le=16),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> UnitEconomicsResponse:
    _validate_date_range(start_date, end_date)
    return UnitEconomicsResponse(
        **compute_unit_economics(
            db,
            city=city,
            start_date=start_date,
            end_date=end_date,
            hour_band=hour_band,
            week=week,
            experiment_group=experiment_group,
        )
    )


@router.get("/questions", response_model=List[QuestionAnswerItem])
def analytics_questions(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[QuestionAnswerItem]:
    _validate_date_range(start_date, end_date)
    return [QuestionAnswerItem(**q) for q in compute_all_12_questions(db, city=city, start_date=start_date, end_date=end_date)]


@router.get("/data-quality")
def analytics_data_quality(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_data_quality_metrics(db)


@router.get("/customers/retention")
def analytics_customer_retention(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    experiment_group: Optional[ExpGroup] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    _validate_date_range(start_date, end_date)
    return get_customer_retention_metrics(
        db, city=city, start_date=start_date, end_date=end_date, experiment_group=experiment_group
    )


@router.get("/customers/segments", response_model=CustomerSegmentsResponse)
def analytics_customer_segments(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> CustomerSegmentsResponse:
    _validate_date_range(start_date, end_date)
    return CustomerSegmentsResponse(**get_customer_segments(db, city=city, start_date=start_date, end_date=end_date))


@router.get("/customers/overlap", response_model=CustomerOverlapResponse)
def analytics_customer_overlap(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> CustomerOverlapResponse:
    _validate_date_range(start_date, end_date)
    return CustomerOverlapResponse(**get_customer_overlap(db, city=city, start_date=start_date, end_date=end_date))


@router.get("/customers/rfm", response_model=CustomerRfmResponse)
def analytics_customer_rfm(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> CustomerRfmResponse:
    _validate_date_range(start_date, end_date)
    return CustomerRfmResponse(**get_customer_rfm(db, city=city, start_date=start_date, end_date=end_date))


@router.get("/customers/cohorts", response_model=CustomerCohortsResponse)
def analytics_customer_cohorts(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> CustomerCohortsResponse:
    _validate_date_range(start_date, end_date)
    return CustomerCohortsResponse(**get_customer_cohorts(db, city=city, start_date=start_date, end_date=end_date))


@router.get("/customers/retention-detail", response_model=CustomerRetentionDetailResponse)
def analytics_customer_retention_detail(
    city: Optional[CanonicalCity] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> CustomerRetentionDetailResponse:
    _validate_date_range(start_date, end_date)
    return CustomerRetentionDetailResponse(
        **get_customer_retention_detail(db, city=city, start_date=start_date, end_date=end_date)
    )


ForecastScenario = Literal["baseline", "promo_expiry_minus_10pct", "growth_plus_10pct"]


@router.get("/forecast", response_model=ForecastOverviewResponse)
def analytics_forecast(
    city: Optional[CanonicalCity] = Query(default=None),
    horizon_days: int = Query(default=28),
    forecast_start_date: Optional[date] = Query(default=None),
    scenario: ForecastScenario = Query(default="baseline"),
    db: Session = Depends(get_db),
) -> ForecastOverviewResponse:
    if horizon_days not in {7, 14, 21, 28}:
        raise HTTPException(status_code=422, detail="horizon_days must be one of 7, 14, 21, 28")
    fc = generate_night_forecast(
        db,
        city=city,
        horizon_days=horizon_days,
        forecast_start_date=forecast_start_date,
        scenario=scenario,
    )
    return ForecastOverviewResponse(**{k: v for k, v in fc.items() if not k.startswith("_")})


@router.get("/forecast/cities", response_model=ForecastCitiesResponse)
def analytics_forecast_cities(
    horizon_days: int = Query(default=28),
    forecast_start_date: Optional[date] = Query(default=None),
    scenario: ForecastScenario = Query(default="baseline"),
    db: Session = Depends(get_db),
) -> ForecastCitiesResponse:
    if horizon_days not in {7, 14, 21, 28}:
        raise HTTPException(status_code=422, detail="horizon_days must be one of 7, 14, 21, 28")
    return ForecastCitiesResponse(
        **get_forecast_cities_breakdown(
            db,
            horizon_days=horizon_days,
            forecast_start_date=forecast_start_date,
            scenario=scenario,
        )
    )


@router.get("/forecast/model-performance", response_model=ForecastModelPerformanceResponse)
def analytics_forecast_model_performance(db: Session = Depends(get_db)) -> ForecastModelPerformanceResponse:
    return ForecastModelPerformanceResponse(**run_rolling_origin_backtest(db))


@router.get("/forecast/history", response_model=ForecastHistoryResponse)
def analytics_forecast_history(
    city: Optional[CanonicalCity] = Query(default=None),
    db: Session = Depends(get_db),
) -> ForecastHistoryResponse:
    return ForecastHistoryResponse(**get_forecast_history(db, city=city))


@router.get("/docs")
def list_available_docs() -> List[Dict[str, Any]]:
    return [
        {"doc_id": k, "title": title, "available": path.is_file(), "relative_path": str(path.relative_to(PROJECT_ROOT))}
        for k, (title, path) in ALLOWED_DOCS.items()
    ]


@router.get("/docs/{doc_id}")
def read_doc_content(doc_id: str) -> Dict[str, Any]:
    if doc_id not in ALLOWED_DOCS:
        raise HTTPException(status_code=404, detail="Unknown document ID")
    title, path = ALLOWED_DOCS[doc_id]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Document file not found")
    return {
        "doc_id": doc_id,
        "title": title,
        "relative_path": str(path.relative_to(PROJECT_ROOT)),
        "content": path.read_text(encoding="utf-8"),
    }
