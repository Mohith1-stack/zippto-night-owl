from __future__ import annotations

from datetime import date
from typing import Any, Callable, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.core.database import get_analytics_source
from app.schemas.assistant import ChartSeriesSpec, ChartSpec, EvidenceCitation
from app.services.customer_intelligence import (
    get_customer_retention_detail,
    get_customer_rfm,
    get_customer_segments,
)
from app.services.experiment import (
    get_experiment_summary,
    get_randomization_audit,
    get_weekly_novelty_analysis,
)
from app.services.forecasting import (
    generate_night_forecast,
    get_forecast_cities_breakdown,
    run_rolling_origin_backtest,
)
from app.services.metrics import (
    get_city_metrics,
    get_data_quality_metrics,
    get_hourly_metrics,
    get_night_day_metrics,
    get_overview_metrics,
)
from app.services.question_answers import compute_all_12_questions
from app.services.unit_economics import DEFAULT_LAUNCH_DATE, compute_unit_economics

CanonicalCity = Literal["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
ExpGroup = Literal["control", "free_delivery"]


def _parse_opt_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    return date.fromisoformat(val)


def _period_label(start_date: Optional[str], end_date: Optional[str], week: Optional[int] = None) -> str:
    if week is not None:
        return f"Week {week}"
    sd = start_date or str(DEFAULT_LAUNCH_DATE)
    ed = end_date or "2026-11-22"
    return f"{sd} to {ed}"


class BaseScopeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Optional[CanonicalCity] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    hour_band: Optional[str] = None
    week: Optional[int] = Field(default=None, ge=1, le=16)
    experiment_group: Optional[ExpGroup] = None

    @model_validator(mode="after")
    def _check_dates(self) -> "BaseScopeInput":
        s = _parse_opt_date(self.start_date)
        e = _parse_opt_date(self.end_date)
        if s and e and s > e:
            raise ValueError("start_date must be <= end_date")
        return self


class CityScopeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Optional[CanonicalCity] = None


class QuestionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_number: int = Field(..., ge=1, le=12)
    city: Optional[CanonicalCity] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class ForecastInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Optional[CanonicalCity] = None
    horizon_days: Literal[7, 14, 21, 28] = 28


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: Optional[CanonicalCity] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    target_day_part: Literal["Night", "Day"] = "Night"
    rider_cost_pct_change: float = Field(default=0.0, ge=-80.0, le=300.0)
    night_store_cost_pct_change: float = Field(default=0.0, ge=-100.0, le=300.0)
    packaging_cost_delta_inr: float = Field(default=0.0, ge=-7.0, le=100.0)
    override_delivery_fee_inr: Optional[float] = Field(default=None, ge=0.0, le=200.0)


class EmptyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolExecutionResult(BaseModel):
    tool_name: str
    source_reference: str
    data: Dict[str, Any]
    evidence: List[EvidenceCitation]
    charts: List[ChartSpec] = Field(default_factory=list)


class ToolSpec(BaseModel):
    name: str
    description: str
    source_reference: str
    allowed_filters: List[str]
    input_schema: Dict[str, Any]


def _run_get_business_overview(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    ov = get_overview_metrics(
        db, city=inp.city, start_date=sd, end_date=ed, hour_band=inp.hour_band, week=inp.week, experiment_group=inp.experiment_group
    )
    nd = get_night_day_metrics(
        db, city=inp.city, start_date=sd, end_date=ed, week=inp.week, experiment_group=inp.experiment_group
    )
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date, inp.week)
    return ToolExecutionResult(
        tool_name="get_business_overview",
        source_reference="backend/app/services/metrics.py::get_overview_metrics",
        data={"overview": ov, "night_vs_day": nd},
        evidence=[
            EvidenceCitation(
                source_type="analytics_service",
                source_name="backend/app/services/metrics.py (get_overview_metrics)",
                metric_or_query_id="KPI_OVERVIEW",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="overview_night_day_cm",
                chart_type="bar",
                title="Night vs Day Contribution Margin per Order",
                subtitle=f"Scope: {inp.city or 'All 4 Cities'} ({period})",
                x_key="day_part",
                y_format="inr",
                series=[ChartSeriesSpec(data_key="contribution_margin_per_order", label="CM / Order (INR)", color="#8B7CFF")],
                data=nd,
            )
        ],
    )


def _run_compare_cities(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    cities = get_city_metrics(
        db, start_date=sd, end_date=ed, hour_band=inp.hour_band, week=inp.week, experiment_group=inp.experiment_group
    )
    ue = compute_unit_economics(
        db, city=inp.city, start_date=sd, end_date=ed, hour_band=inp.hour_band, week=inp.week, experiment_group=inp.experiment_group
    )
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date, inp.week)
    return ToolExecutionResult(
        tool_name="compare_cities",
        source_reference="backend/app/services/metrics.py::get_city_metrics & analytics/sql/q02_net_gmv_by_city.sql",
        data={
            "cities": cities,
            "by_city_economics": ue["by_city"],
            "store_nights_summary": ue["store_nights_summary"],
            "filtered_city": inp.city,
        },
        evidence=[
            EvidenceCitation(
                source_type="sql_query",
                source_name="analytics/sql/q07_worst_night_city.sql & metrics.py::get_city_metrics",
                metric_or_query_id="CITY_NIGHT_ECONOMICS",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="city_night_cm_bar",
                chart_type="bar",
                title="Night Contribution Margin per Order by City",
                subtitle=f"Includes ₹2,300/night fixed store cost ({period})",
                x_key="city",
                y_format="inr",
                series=[ChartSeriesSpec(data_key="night_cm_per_order", label="Night CM / Order", color="#F87171")],
                data=cities,
            )
        ],
    )


def _run_compare_night_day(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    nd = get_night_day_metrics(
        db, city=inp.city, start_date=sd, end_date=ed, week=inp.week, experiment_group=inp.experiment_group
    )
    ue = compute_unit_economics(
        db, city=inp.city, start_date=sd, end_date=ed, week=inp.week, experiment_group=inp.experiment_group
    )
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date, inp.week)
    return ToolExecutionResult(
        tool_name="compare_night_day",
        source_reference="backend/app/services/metrics.py::get_night_day_metrics & unit_economics.py",
        data={"night_vs_day": nd, "unit_economics_segments": ue["day_vs_night"]},
        evidence=[
            EvidenceCitation(
                source_type="analytics_service",
                source_name="analytics/sql/q04_night_day_aov.sql & q06_contribution_margin.sql",
                metric_or_query_id="NIGHT_VS_DAY_COMPARISON",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="night_day_cm_bar",
                chart_type="bar",
                title="Night vs Day Contribution Margin per Order & AOV",
                x_key="day_part",
                y_format="inr",
                series=[
                    ChartSeriesSpec(data_key="contribution_margin_per_order", label="CM / Order", color="#22C55E"),
                    ChartSeriesSpec(data_key="aov_gross_gmv", label="Gross AOV", color="#8B7CFF"),
                ],
                data=nd,
            )
        ],
    )


def _run_get_hourly_performance(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    hr = get_hourly_metrics(
        db, city=inp.city, start_date=sd, end_date=ed, week=inp.week, experiment_group=inp.experiment_group
    )
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date, inp.week)
    return ToolExecutionResult(
        tool_name="get_hourly_performance",
        source_reference="backend/app/services/metrics.py::get_hourly_metrics",
        data=hr,
        evidence=[
            EvidenceCitation(
                source_type="analytics_service",
                source_name="backend/app/services/metrics.py (get_hourly_metrics)",
                metric_or_query_id="HOURLY_IST_BREAKDOWN",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="hourly_cm_line",
                chart_type="bar",
                title="Hourly Contribution Margin per Order (IST)",
                x_key="hour_key",
                y_format="inr",
                series=[ChartSeriesSpec(data_key="cm_per_order", label="CM / Order (INR)", color="#38BDF8")],
                data=hr["by_hour"],
            )
        ],
    )


def _run_get_unit_economics(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    ue = compute_unit_economics(
        db, city=inp.city, start_date=sd, end_date=ed, hour_band=inp.hour_band, week=inp.week, experiment_group=inp.experiment_group
    )
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date, inp.week)
    return ToolExecutionResult(
        tool_name="get_unit_economics",
        source_reference="backend/app/services/unit_economics.py::compute_unit_economics",
        data=ue,
        evidence=[
            EvidenceCitation(
                source_type="analytical_report",
                source_name="analytics/reports/unit_economics.md & analytics/sql/q06_contribution_margin.sql",
                metric_or_query_id="UNIT_ECONOMICS_WATERFALL",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="ue_city_table",
                chart_type="table",
                title="City & Day/Night Unit Economics Breakdown",
                data=ue["by_city"],
                columns=[
                    {"key": "segment", "label": "Segment"},
                    {"key": "delivered_orders", "label": "Orders"},
                    {"key": "net_revenue", "label": "Net Revenue (₹)"},
                    {"key": "rider_costs", "label": "Rider Cost (₹)"},
                    {"key": "night_store_costs", "label": "Store Fixed (₹)"},
                    {"key": "contribution_margin_per_order", "label": "CM/Order (₹)"},
                ],
            )
        ],
    )


def _run_get_experiment_results(db: Session, inp: CityScopeInput) -> ToolExecutionResult:
    summary = get_experiment_summary(db, city=inp.city)
    rand = get_randomization_audit(db, city=inp.city)
    weekly = get_weekly_novelty_analysis(db, city=inp.city)
    src = get_analytics_source()
    return ToolExecutionResult(
        tool_name="get_experiment_results",
        source_reference="backend/app/services/experiment.py & analytics/reports/experiment_analysis.md",
        data={"summary": summary, "randomization": rand, "weekly": weekly},
        evidence=[
            EvidenceCitation(
                source_type="analytical_report",
                source_name="analytics/reports/experiment_analysis.md & novelty_analysis.md",
                metric_or_query_id="FREE_DELIVERY_AB_EXPERIMENT",
                reporting_period="2026-09-28 to 2026-11-22 (8 post-launch weeks)",
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="exp_weekly_lift",
                chart_type="line",
                title="8-Week Free-Delivery Experiment Orders per Assigned User",
                subtitle="Weekly ITT treatment vs control trajectories",
                x_key="exp_week",
                y_format="number",
                series=[
                    ChartSeriesSpec(data_key="treatment_orders_per_user", label="free_delivery", color="#8B7CFF"),
                    ChartSeriesSpec(data_key="control_orders_per_user", label="control", color="#38BDF8"),
                ],
                data=weekly["weekly_effects"],
            )
        ],
    )


def _run_get_customer_intelligence(db: Session, inp: BaseScopeInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    ret = get_customer_retention_detail(db, city=inp.city, start_date=sd, end_date=ed)
    segs = get_customer_segments(db, city=inp.city, start_date=sd, end_date=ed)
    rfm = get_customer_rfm(db, city=inp.city, start_date=sd, end_date=ed)
    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date)
    return ToolExecutionResult(
        tool_name="get_customer_intelligence",
        source_reference="backend/app/services/customer_intelligence.py & analytics/reports/customer_intelligence.md",
        data={
            "retention_summary": ret["summary"],
            "overlap": ret["overlap"],
            "segments": segs,
            "cohorts": ret["cohorts"]["cohort_summaries"],
            "rfm_summary": rfm["segments"],
        },
        evidence=[
            EvidenceCitation(
                source_type="analytical_report",
                source_name="analytics/reports/customer_intelligence.md",
                metric_or_query_id="CUSTOMER_OVERLAP_AND_RETENTION",
                reporting_period=period,
                applied_filters={"city": inp.city, "start_date": str(sd or DEFAULT_LAUNCH_DATE)},
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="cust_overlap_bar",
                chart_type="bar",
                title="Channel Overlap Partition (Post-Launch Customers)",
                x_key="segment",
                y_format="number",
                series=[ChartSeriesSpec(data_key="customers", label="Customers", color="#8B7CFF")],
                data=segs["channel_segments"],
            )
        ],
    )


def _run_get_forecast(db: Session, inp: ForecastInput) -> ToolExecutionResult:
    fc = generate_night_forecast(db, city=inp.city, horizon_days=inp.horizon_days)
    cities = get_forecast_cities_breakdown(db, horizon_days=inp.horizon_days)
    bt = run_rolling_origin_backtest(db)
    src = get_analytics_source()
    fc_clean = {k: v for k, v in fc.items() if not k.startswith("_")}
    return ToolExecutionResult(
        tool_name="get_forecast",
        source_reference="backend/app/services/forecasting.py & analytics/reports/forecast_summary.md",
        data={
            "historical_cutoff_note": "Generated using historical training cutoff 2026-11-22 (horizon 2026-11-23 to 2026-12-20; not an upcoming live forecast).",
            "forecast": fc_clean,
            "cities": cities["city_totals"],
            "reconciled_total_equals_city_sum": cities["reconciled_total_equals_city_sum"],
            "backtest_overall": bt["overall_comparison"],
        },
        evidence=[
            EvidenceCitation(
                source_type="analytical_report",
                source_name="analytics/reports/forecast_summary.md & forecasting_methodology.md",
                metric_or_query_id="HISTORICAL_NIGHT_DEMAND_FORECAST",
                reporting_period=f"Cutoff {fc['training_end_date']} | Projection {fc['forecast_start_date']} to {fc['forecast_end_date']}",
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="forecast_daily_line",
                chart_type="forecast",
                title=f"Historical Night Demand Projection ({inp.horizon_days}d from cutoff {fc['training_end_date']})",
                subtitle=f"Selected: {fc['selected_model_display']} (Backtest WAPE {fc['summary']['backtest_wape_pct']}%)",
                x_key="date",
                y_format="number",
                series=[
                    ChartSeriesSpec(data_key="point_forecast", label="Point Forecast", color="#8B7CFF"),
                    ChartSeriesSpec(data_key="pi_95_low", label="95% PI Low", color="#38BDF8"),
                    ChartSeriesSpec(data_key="pi_95_high", label="95% PI High", color="#38BDF8"),
                ],
                data=fc["daily_forecasts"],
            )
        ],
    )


def _run_get_business_question(db: Session, inp: QuestionInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    all_q = compute_all_12_questions(db, city=inp.city, start_date=sd, end_date=ed)
    match = next(q for q in all_q if q["question_number"] == inp.question_number)
    src = get_analytics_source()
    return ToolExecutionResult(
        tool_name="get_business_question",
        source_reference=match["sql_file"],
        data=match,
        evidence=[
            EvidenceCitation(
                source_type="sql_query",
                source_name=match["sql_file"],
                metric_or_query_id=f"Q{match['question_number']:02d}",
                reporting_period="All 16 weeks" if match["question_number"] == 1 else _period_label(inp.start_date, inp.end_date),
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status=match["validation_status"],
                sql_query=match["sql_query"],
            )
        ],
        charts=[
            ChartSpec(
                chart_id=f"q{match['question_number']:02d}_table",
                chart_type="table",
                title=f"Q{match['question_number']}: {match['business_question']}",
                data=match["data"],
                columns=[{"key": k, "label": k} for k in (match["data"][0].keys() if match["data"] else [])],
            )
        ],
    )


def _run_get_data_quality(db: Session, _inp: EmptyInput) -> ToolExecutionResult:
    dq = get_data_quality_metrics(db)
    src = get_analytics_source()
    return ToolExecutionResult(
        tool_name="get_data_quality",
        source_reference="docs/data_quality_report.md & data_quality_audit",
        data=dq,
        evidence=[
            EvidenceCitation(
                source_type="audit_log",
                source_name="docs/data_quality_report.md & data_quality_audit",
                metric_or_query_id="PHASE1_DATA_QUALITY_AUDIT",
                reporting_period="All 16 weeks (raw_orders ingestion)",
                applied_filters={},
                data_source=src,
                verification_status="verified",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="dq_funnel_table",
                chart_type="table",
                title="Data Cleaning Audit Funnel",
                data=dq["cleaning_funnel"],
                columns=[
                    {"key": "stage", "label": "Cleaning Stage"},
                    {"key": "rows_before", "label": "Before"},
                    {"key": "rows_affected", "label": "Affected"},
                    {"key": "rows_after", "label": "After"},
                ],
            )
        ],
    )


def _run_scenario_analysis(db: Session, inp: ScenarioInput) -> ToolExecutionResult:
    sd, ed = _parse_opt_date(inp.start_date), _parse_opt_date(inp.end_date)
    ue = compute_unit_economics(db, city=inp.city, start_date=sd, end_date=ed)
    seg = next((r for r in ue["day_vs_night"] if r["segment"] == inp.target_day_part), None)
    if seg is None:
        raise ValueError(f"No {inp.target_day_part} segment orders found in selected scope.")

    orders = int(seg["delivered_orders"])
    base_gross_profit = float(seg["gross_profit"])
    base_deliv_fee = float(seg["delivery_fee_revenue"])
    base_net_rev = float(seg["net_revenue"])
    base_rider = float(seg["rider_costs"])
    base_pkg = float(seg["packaging_costs"])
    base_store = float(seg["night_store_costs"])
    base_cm = float(seg["contribution_margin"])
    base_cm_ord = float(seg["contribution_margin_per_order"])

    scen_deliv_fee = (
        float(inp.override_delivery_fee_inr) * orders
        if inp.override_delivery_fee_inr is not None
        else base_deliv_fee
    )
    scen_net_rev = base_gross_profit + scen_deliv_fee
    scen_rider = base_rider * (1.0 + inp.rider_cost_pct_change / 100.0)
    scen_pkg = base_pkg + inp.packaging_cost_delta_inr * orders
    scen_store = (
        base_store * (1.0 + inp.night_store_cost_pct_change / 100.0)
        if inp.target_day_part == "Night"
        else base_store
    )
    scen_cm = scen_net_rev - scen_rider - scen_pkg - scen_store
    scen_cm_ord = scen_cm / orders if orders > 0 else 0.0

    comparison_rows = [
        {"case": "Observed Baseline", "net_revenue": round(base_net_rev, 2), "rider_costs": round(base_rider, 2), "packaging_costs": round(base_pkg, 2), "night_store_costs": round(base_store, 2), "contribution_margin": round(base_cm, 2), "cm_per_order": round(base_cm_ord, 2)},
        {"case": "Hypothetical Scenario", "net_revenue": round(scen_net_rev, 2), "rider_costs": round(scen_rider, 2), "packaging_costs": round(scen_pkg, 2), "night_store_costs": round(scen_store, 2), "contribution_margin": round(scen_cm, 2), "cm_per_order": round(scen_cm_ord, 2)},
    ]

    src = get_analytics_source()
    period = _period_label(inp.start_date, inp.end_date)
    return ToolExecutionResult(
        tool_name="run_scenario_analysis",
        source_reference="backend/app/services/unit_economics.py (hypothetical sensitivity)",
        data={
            "is_hypothetical": True,
            "target_segment": inp.target_day_part,
            "city_scope": inp.city or "ALL",
            "delivered_orders_held_constant": orders,
            "assumptions_applied": inp.model_dump(exclude_none=True),
            "baseline_cm": round(base_cm, 2),
            "baseline_cm_per_order": round(base_cm_ord, 2),
            "scenario_cm": round(scen_cm, 2),
            "scenario_cm_per_order": round(scen_cm_ord, 2),
            "delta_cm": round(scen_cm - base_cm, 2),
            "delta_cm_per_order": round(scen_cm_ord - base_cm_ord, 2),
            "comparison": comparison_rows,
        },
        evidence=[
            EvidenceCitation(
                source_type="analytics_service",
                source_name="unit_economics.py (Hypothetical What-If Sensitivity)",
                metric_or_query_id="SCENARIO_SENSITIVITY",
                reporting_period=period,
                applied_filters=inp.model_dump(exclude_none=True),
                data_source=src,
                verification_status="hypothetical_sensitivity_on_verified_baseline",
            )
        ],
        charts=[
            ChartSpec(
                chart_id="scenario_cm_comparison",
                chart_type="bar",
                title=f"Hypothetical {inp.target_day_part} Contribution Margin per Order vs Baseline",
                subtitle="Assumes order volume and gross profit held constant",
                x_key="case",
                y_format="inr",
                series=[ChartSeriesSpec(data_key="cm_per_order", label="CM / Order (INR)", color="#FBBF24")],
                data=comparison_rows,
            )
        ],
    )


class _RegisteredTool:
    def __init__(
        self,
        spec: ToolSpec,
        model_cls: type[BaseModel],
        runner: Callable[[Session, Any], ToolExecutionResult],
    ) -> None:
        self.spec = spec
        self.model_cls = model_cls
        self.runner = runner


TOOL_REGISTRY: Dict[str, _RegisteredTool] = {
    "get_business_overview": _RegisteredTool(
        ToolSpec(
            name="get_business_overview",
            description="Retrieve delivered orders, Net GMV, Gross AOV, Contribution Margin, night order share, repeat rate, and on-time %.",
            source_reference="backend/app/services/metrics.py::get_overview_metrics",
            allowed_filters=["city", "start_date", "end_date", "hour_band", "week", "experiment_group"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_get_business_overview,
    ),
    "compare_cities": _RegisteredTool(
        ToolSpec(
            name="compare_cities",
            description="Compare Bengaluru, Mumbai, Gurugram, and Hyderabad by Net GMV, Night CM/order, fixed store costs, and ranking.",
            source_reference="backend/app/services/metrics.py::get_city_metrics",
            allowed_filters=["city", "start_date", "end_date", "hour_band", "week", "experiment_group"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_compare_cities,
    ),
    "compare_night_day": _RegisteredTool(
        ToolSpec(
            name="compare_night_day",
            description="Compare 00:00-03:59 IST Night vs 04:00-23:59 IST Day on orders, AOV, on-time %, refund rate, and contribution margin.",
            source_reference="backend/app/services/metrics.py::get_night_day_metrics",
            allowed_filters=["city", "start_date", "end_date", "week", "experiment_group"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_compare_night_day,
    ),
    "get_hourly_performance": _RegisteredTool(
        ToolSpec(
            name="get_hourly_performance",
            description="Retrieve hourly (00:00-23:00 IST) order counts, AOV, rider cost, refund rate, on-time %, and CM/order.",
            source_reference="backend/app/services/metrics.py::get_hourly_metrics",
            allowed_filters=["city", "start_date", "end_date", "week", "experiment_group"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_get_hourly_performance,
    ),
    "get_unit_economics": _RegisteredTool(
        ToolSpec(
            name="get_unit_economics",
            description="Retrieve P&L build-up from GMV -> 22% goods margin -> discounts -> fees -> rider -> packaging -> fixed night store costs.",
            source_reference="backend/app/services/unit_economics.py::compute_unit_economics",
            allowed_filters=["city", "start_date", "end_date", "hour_band", "week", "experiment_group"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_get_unit_economics,
    ),
    "get_experiment_results": _RegisteredTool(
        ToolSpec(
            name="get_experiment_results",
            description="Retrieve Free Delivery vs Control randomized readout: conversion, frequency lift, AOV, variable CM, CIs, p-values, novelty, and compliance.",
            source_reference="backend/app/services/experiment.py",
            allowed_filters=["city"],
            input_schema=CityScopeInput.model_json_schema(),
        ),
        CityScopeInput,
        _run_get_experiment_results,
    ),
    "get_customer_intelligence": _RegisteredTool(
        ToolSpec(
            name="get_customer_intelligence",
            description="Retrieve night repeat rate, day/night customer overlap, behavioural segments, empirical RFM summary, and eligibility-aware cohorts.",
            source_reference="backend/app/services/customer_intelligence.py",
            allowed_filters=["city", "start_date", "end_date"],
            input_schema=BaseScopeInput.model_json_schema(),
        ),
        BaseScopeInput,
        _run_get_customer_intelligence,
    ),
    "get_forecast": _RegisteredTool(
        ToolSpec(
            name="get_forecast",
            description="Retrieve the historical 28-day night demand projection generated as of cutoff 2026-11-22 (horizon 2026-11-23 to 2026-12-20) and backtest performance.",
            source_reference="backend/app/services/forecasting.py",
            allowed_filters=["city", "horizon_days"],
            input_schema=ForecastInput.model_json_schema(),
        ),
        ForecastInput,
        _run_get_forecast,
    ),
    "get_business_question": _RegisteredTool(
        ToolSpec(
            name="get_business_question",
            description="Retrieve exact answer, definition, and verified SQL query for any of the 12 core business questions (Q1-Q12).",
            source_reference="backend/app/services/question_answers.py",
            allowed_filters=["question_number", "city", "start_date", "end_date"],
            input_schema=QuestionInput.model_json_schema(),
        ),
        QuestionInput,
        _run_get_business_question,
    ),
    "get_data_quality": _RegisteredTool(
        ToolSpec(
            name="get_data_quality",
            description="Retrieve raw row counts, duplicate removals, UTC timestamp rows, city normalizations, test exclusions, refunds, and cancelled orders.",
            source_reference="backend/app/services/metrics.py::get_data_quality_metrics",
            allowed_filters=[],
            input_schema=EmptyInput.model_json_schema(),
        ),
        EmptyInput,
        _run_get_data_quality,
    ),
    "run_scenario_analysis": _RegisteredTool(
        ToolSpec(
            name="run_scenario_analysis",
            description="Run hypothetical unit-economics what-if sensitivity (rider %, store fixed %, packaging delta INR, or delivery fee override INR) holding order volume fixed.",
            source_reference="backend/app/services/unit_economics.py",
            allowed_filters=[
                "city",
                "start_date",
                "end_date",
                "target_day_part",
                "rider_cost_pct_change",
                "night_store_cost_pct_change",
                "packaging_cost_delta_inr",
                "override_delivery_fee_inr",
            ],
            input_schema=ScenarioInput.model_json_schema(),
        ),
        ScenarioInput,
        _run_scenario_analysis,
    ),
}


def list_registered_tools() -> List[Dict[str, Any]]:
    return [entry.spec.model_dump() for entry in TOOL_REGISTRY.values()]


def execute_allowlisted_tool(db: Session, tool_name: str, raw_input: Dict[str, Any]) -> ToolExecutionResult:
    if tool_name not in TOOL_REGISTRY:
        raise ValueError(f"Tool '{tool_name}' is not in the allowlisted analytics registry.")
    entry = TOOL_REGISTRY[tool_name]
    # Filter raw_input to keys allowed by the tool's Pydantic schema to strip unrelated global filters safely
    valid_keys = set(entry.model_cls.model_fields.keys())
    filtered_input = {k: v for k, v in raw_input.items() if k in valid_keys and v is not None}
    validated = entry.model_cls(**filtered_input)
    return entry.runner(db, validated)
