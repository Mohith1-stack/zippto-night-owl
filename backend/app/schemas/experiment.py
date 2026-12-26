from __future__ import annotations

from typing import Any, Dict, List
from pydantic import BaseModel


class ExperimentRandomizationResponse(BaseModel):
    experimental_unit: str
    total_assigned_users: int
    treatment_users: int
    control_users: int
    treatment_pct: float
    control_pct: float
    allocation_ratio_t_to_c: float
    diff_from_50_50_pp: float
    srm_binomial_p_value: float
    city_chi2: float
    city_chi2_p_value: float
    city_balance: List[Dict[str, Any]]
    baseline_covariates: List[Dict[str, Any]]
    duplicate_assignments: int


class ExperimentWeeklyResponse(BaseModel):
    weekly_effects: List[Dict[str, Any]]
    interaction_model_clustered: Dict[str, Any]
    linear_decay_model_clustered: Dict[str, Any]
    early_vs_late_comparison: Dict[str, Any]


class ExperimentMarginResponse(BaseModel):
    accounting_note: str
    groups: List[Dict[str, Any]]
    causal_variable_cm_per_user_diff: Dict[str, Any]
    variable_cm_per_order_diff: Dict[str, Any]
    company_wide_night_totals: Dict[str, Any]


class ExperimentSummaryResponse(BaseModel):
    population: Dict[str, Any]
    primary_outcome: Dict[str, Any]
    secondary_outcomes: Dict[str, Any]
    multiple_testing_holm_bonferroni: Dict[str, Any]
    margin_summary: ExperimentMarginResponse
    compliance: Dict[str, Any]
    robustness: Dict[str, Any]
