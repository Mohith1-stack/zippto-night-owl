from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.experiment import (
    ExperimentMarginResponse,
    ExperimentRandomizationResponse,
    ExperimentSummaryResponse,
    ExperimentWeeklyResponse,
)
from app.services.experiment import (
    get_experiment_margin,
    get_experiment_summary,
    get_randomization_audit,
    get_weekly_novelty_analysis,
)

router = APIRouter(prefix="/analytics/experiment", tags=["experiment"])

CanonicalCity = Literal["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


@router.get("", response_model=ExperimentSummaryResponse)
def experiment_summary(
    city: Optional[CanonicalCity] = Query(default=None, description="Optional stratified city subgroup"),
    n_resamples: int = Query(default=10000, ge=200, le=20000),
    db: Session = Depends(get_db),
) -> ExperimentSummaryResponse:
    return ExperimentSummaryResponse(**get_experiment_summary(db, city=city, n_resamples=n_resamples))


@router.get("/randomization", response_model=ExperimentRandomizationResponse)
def experiment_randomization(
    city: Optional[CanonicalCity] = Query(default=None),
    db: Session = Depends(get_db),
) -> ExperimentRandomizationResponse:
    return ExperimentRandomizationResponse(**get_randomization_audit(db, city=city))


@router.get("/weekly", response_model=ExperimentWeeklyResponse)
def experiment_weekly(
    city: Optional[CanonicalCity] = Query(default=None),
    db: Session = Depends(get_db),
) -> ExperimentWeeklyResponse:
    return ExperimentWeeklyResponse(**get_weekly_novelty_analysis(db, city=city))


@router.get("/margin", response_model=ExperimentMarginResponse)
def experiment_margin(
    city: Optional[CanonicalCity] = Query(default=None),
    n_resamples: int = Query(default=10000, ge=200, le=20000),
    db: Session = Depends(get_db),
) -> ExperimentMarginResponse:
    return ExperimentMarginResponse(**get_experiment_margin(db, city=city, n_resamples=n_resamples))
