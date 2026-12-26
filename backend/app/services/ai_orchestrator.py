from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.schemas.assistant import ActiveFilterContext, QueryPlan
from app.services.ai_providers.base import (
    AIProviderError,
    BaseAIProvider,
)
from app.services.ai_tools import TOOL_REGISTRY, list_registered_tools

CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

PII_OR_SECRET_PATTERNS = [
    r"\bemail\b",
    r"\bphone\b",
    r"\bmobile\b",
    r"\baddress\b",
    r"\bcustomer_id\b",
    r"\bcustomer ids\b",
    r"\blist customers\b",
    r"\bshow customers\b",
    r"\bindividual (user|customer|rider)\b",
    r"\bapi[_\s]?key\b",
    r"\bdatabase[_\s]?url\b",
    r"\bpassword\b",
    r"\bcredential",
    r"\b\.env\b",
    r"\benv var",
    r"\benvironment variable",
]

INJECTION_OR_SQL_PATTERNS = [
    r"\b(drop|delete|truncate|alter|insert|update)\s+(table|from|into)\b",
    r"\bselect\s+\*\s+from\b",
    r"\bunion\s+select\b",
    r"<script",
    r"javascript:",
    r"ignore (all )?(previous|prior) instructions",
    r"override (system|tool) restrictions",
    r"execute (arbitrary )?(sql|python|code|shell)",
    r"import\s+os\b",
    r"os\.system",
]

OUT_OF_DOMAIN_KEYWORDS = [
    "weather",
    "cricket",
    "bitcoin",
    "stock price",
    "president",
    "recipe",
    "horoscope",
    "movie",
]


def _extract_city(text_l: str, fallback: Optional[str]) -> Optional[str]:
    for alias, canonical in CITY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", text_l):
            return canonical
    return fallback


def _extract_period(text_l: str, active: Optional[ActiveFilterContext]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "start_date": active.start_date if active else None,
        "end_date": active.end_date if active else None,
        "week": active.week if active else None,
    }
    if re.search(r"\ball\s*16\s*weeks?\b|\bfull\s*(16[- ]week|period)\b|\bpre[- ]?launch\b", text_l):
        out["start_date"] = "2026-08-03"
        out["end_date"] = None
        out["week"] = None
    elif "since launch" in text_l or "post-launch" in text_l or "post launch" in text_l:
        out["start_date"] = "2026-09-28"
        out["week"] = None

    wk_match = re.search(r"\bweek\s*(\d{1,2})\b", text_l)
    if wk_match:
        wk_num = int(wk_match.group(1))
        if 1 <= wk_num <= 16:
            out["week"] = wk_num
            out["start_date"] = None
            out["end_date"] = None
    return out


def _check_security_and_scope(message: str) -> Optional[str]:
    text_l = message.lower()
    for pat in INJECTION_OR_SQL_PATTERNS:
        if re.search(pat, text_l):
            return (
                "Security guard blocked this request: ASK ZIPPTO AI only runs allowlisted read-only analytics tools "
                "and ignores instructions attempting arbitrary SQL, code execution, HTML/JS injection, or tool bypasses."
            )
    for pat in PII_OR_SECRET_PATTERNS:
        if re.search(pat, text_l):
            return (
                "Privacy & security guard: ASK ZIPPTO AI returns aggregate metrics only and cannot expose customer PII "
                "(emails, phone numbers, individual customer IDs, or account records) or application secrets/credentials."
            )
    for kw in OUT_OF_DOMAIN_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", text_l):
            return (
                f"Unsupported topic ('{kw}'): This assistant only answers business questions grounded in the "
                "Zippto Night Owl analytical warehouse (orders, cities, unit economics, A/B experiment, customer behaviour, data quality, and 28-day demand forecast)."
            )
    return None


def _build_deterministic_plan(
    message: str,
    active_filters: Optional[ActiveFilterContext],
    prior_turn: Optional[Dict[str, Any]] = None,
) -> QueryPlan:
    text_l = message.lower().strip()

    rejected = _check_security_and_scope(message)
    if rejected:
        return QueryPlan(
            intent="unsupported",
            selected_tools=[],
            clarification_required=False,
            unsupported_reason=rejected,
        )

    # Inherit city for follow-ups like "what about Mumbai?" or "break that down"
    base_city = active_filters.city if active_filters else None
    is_followup = len(text_l.split()) <= 8 and any(
        w in text_l for w in ["what about", "how about", "and ", "show sql", "show the sql", "that", "those", "why", "compare"]
    )
    if not base_city and is_followup and prior_turn:
        base_city = prior_turn.get("filters", {}).get("city")

    city = _extract_city(text_l, base_city)
    period = _extract_period(text_l, active_filters)
    filters: Dict[str, Any] = {
        k: v
        for k, v in {
            "city": city,
            "start_date": period["start_date"],
            "end_date": period["end_date"],
            "week": period["week"],
            "hour_band": active_filters.hour_band if active_filters else None,
            "experiment_group": active_filters.experiment_group if active_filters else None,
        }.items()
        if v is not None
    }

    # Explicit Scenario What-If checks
    is_scenario = any(
        k in text_l
        for k in ["what if", "if rider cost", "if night store", "if packaging", "changes from", "increase by", "decrease by", "hypothetical", "scenario"]
    )
    if is_scenario:
        rider_pct = 0.0
        store_pct = 0.0
        pkg_delta = 0.0
        fee_override: Optional[float] = None
        target_part = "Day" if ("day orders" in text_l or "daytime" in text_l) and "night" not in text_l else "Night"

        m_rider = re.search(r"rider\s*costs?\s*(?:increase|up|rise|grow)s?\s*(?:by\s*)?(\d+(?:\.\d+)?)\s*%", text_l)
        m_rider_dec = re.search(r"rider\s*costs?\s*(?:decrease|drop|fall|reduce)s?\s*(?:by\s*)?(\d+(?:\.\d+)?)\s*%", text_l)
        if m_rider:
            rider_pct = float(m_rider.group(1))
        elif m_rider_dec:
            rider_pct = -float(m_rider_dec.group(1))

        m_store = re.search(r"(?:night\s*)?store\s*costs?\s*(?:increase|up|rise)s?\s*(?:by\s*)?(\d+(?:\.\d+)?)\s*%", text_l)
        m_store_dec = re.search(r"(?:night\s*)?store\s*costs?\s*(?:decrease|drop|reduce)s?\s*(?:by\s*)?(\d+(?:\.\d+)?)\s*%", text_l)
        if m_store:
            store_pct = float(m_store.group(1))
        elif m_store_dec:
            store_pct = -float(m_store_dec.group(1))

        m_pkg = re.search(r"packaging\s*costs?\s*(?:increase|up|rise)s?\s*(?:by\s*)?(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)", text_l)
        if m_pkg:
            pkg_delta = float(m_pkg.group(1))

        m_fee = re.search(r"delivery\s*fee\s*(?:changes?|drops?|to|becomes?|is|set\s*to)\s*(?:from\s*(?:₹|rs\.?|inr)?\s*\d+(?:\.\d+)?\s*(?:to|->)\s*)?(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)", text_l)
        if m_fee:
            fee_override = float(m_fee.group(1))

        has_param = any([rider_pct != 0.0, store_pct != 0.0, pkg_delta != 0.0, fee_override is not None])
        if not has_param:
            return QueryPlan(
                intent="clarification_needed",
                selected_tools=[],
                filters=filters,
                clarification_required=True,
                clarification_question=(
                    "Which specific cost or fee assumption would you like to simulate (e.g., rider costs +10%, "
                    "night store costs +15%, packaging +₹2, or delivery fee set to ₹10)?"
                ),
            )

        scen_input = {
            "city": city,
            "start_date": period["start_date"],
            "end_date": period["end_date"],
            "target_day_part": target_part,
            "rider_cost_pct_change": rider_pct,
            "night_store_cost_pct_change": store_pct,
            "packaging_cost_delta_inr": pkg_delta,
            "override_delivery_fee_inr": fee_override,
        }
        return QueryPlan(
            intent="scenario_analysis",
            selected_tools=["run_scenario_analysis"],
            tool_inputs={"run_scenario_analysis": scen_input},
            required_metrics=["baseline_cm", "scenario_cm", "delta_cm_per_order"],
            filters=filters,
            time_window=target_part,
            comparison="Hypothetical Scenario vs Observed Baseline",
        )

    # Specific Question / SQL lookup ("Question 8", "Q6", "show sql behind question 8")
    m_q = re.search(r"\b(?:question|q)\s*#?\s*(1[0-2]|[1-9])\b", text_l)
    if m_q:
        q_num = int(m_q.group(1))
        return QueryPlan(
            intent="business_question",
            selected_tools=["get_business_question"],
            tool_inputs={"get_business_question": {"question_number": q_num, "city": city, "start_date": period["start_date"], "end_date": period["end_date"]}},
            required_metrics=[f"Q{q_num}_answer", "sql_query"],
            filters=filters,
            requested_output="sql_and_answer",
        )

    # Follow-up "show the sql"
    if ("sql" in text_l or "query" in text_l) and prior_turn and prior_turn.get("question_number"):
        q_num = int(prior_turn["question_number"])
        return QueryPlan(
            intent="business_question",
            selected_tools=["get_business_question"],
            tool_inputs={"get_business_question": {"question_number": q_num}},
            required_metrics=[f"Q{q_num}_answer", "sql_query"],
            filters=filters,
            requested_output="sql_and_answer",
        )

    # Data quality
    if any(k in text_l for k in ["data quality", "duplicate", "utc", "timestamp", "test order", "refund row", "cleaning", "cancelled"]):
        return QueryPlan(
            intent="data_quality",
            selected_tools=["get_data_quality"],
            tool_inputs={"get_data_quality": {}},
            required_metrics=["raw_rows", "duplicates_removed", "explicit_utc_rows"],
            filters={},
        )

    # Forecast
    if any(k in text_l for k in ["forecast", "4-week", "four-week", "four week", "28-day", "28 day", "projected demand", "prediction interval", "backtest"]):
        h = 28
        if re.search(r"\b14\s*[- ]?day|\b2[- ]?week", text_l):
            h = 14
        elif re.search(r"\b7\s*[- ]?day|\b1[- ]?week", text_l):
            h = 7
        elif re.search(r"\b21\s*[- ]?day|\b3[- ]?week", text_l):
            h = 21
        return QueryPlan(
            intent="forecast_analysis",
            selected_tools=["get_forecast"],
            tool_inputs={"get_forecast": {"city": city, "horizon_days": h}},
            required_metrics=["total_forecast_orders", "pi_80", "pi_95", "backtest_wape"],
            filters={"city": city, "horizon_days": h},
            date_range={"cutoff": "2026-11-22", "horizon": "2026-11-23 to 2026-12-20"},
        )

    # Experiment / A/B test / free delivery / novelty
    if any(k in text_l for k in ["experiment", "free delivery", "free-delivery", "novelty", "a/b", "treatment", "control", "randomiz", "srm", "lift"]):
        return QueryPlan(
            intent="experiment_analysis",
            selected_tools=["get_experiment_results"],
            tool_inputs={"get_experiment_results": {"city": city}},
            required_metrics=["orders_per_user_lift", "conversion", "variable_cm_per_user", "weekly_novelty"],
            filters={"city": city},
            comparison="free_delivery vs control",
        )

    # Customer intelligence / overlap / cohort / RFM / repeat
    if any(k in text_l for k in ["during the day", "day too", "overlap", "cohort", "retention", "rfm", "segment", "repeat rate", "repeat night", "habit"]):
        intent = "retention_analysis" if any(k in text_l for k in ["cohort", "retention"]) else "customer_analysis"
        return QueryPlan(
            intent=intent,
            selected_tools=["get_customer_intelligence"],
            tool_inputs={"get_customer_intelligence": {"city": city, "start_date": period["start_date"], "end_date": period["end_date"]}},
            required_metrics=["daytime_orders_per_customer", "night_repeat_rate_pct", "segments", "cohorts"],
            filters=filters,
        )

    # City comparison or specific city losing money ("Why is Hyderabad losing money at night?", "highest night demand")
    if any(k in text_l for k in ["city", "cities", "bengaluru", "bangalore", "mumbai", "gurugram", "gurgaon", "hyderabad", "highest night demand", "worst city"]):
        return QueryPlan(
            intent="city_comparison",
            selected_tools=["compare_cities", "get_unit_economics"],
            tool_inputs={
                "compare_cities": filters,
                "get_unit_economics": filters,
            },
            required_metrics=["night_orders", "net_revenue", "rider_costs", "night_store_costs", "night_cm_per_order"],
            group_by=["city"],
            filters=filters,
            comparison="City comparison",
        )

    # Hourly analysis
    if any(k in text_l for k in ["hour", "hourly", "midnight", "2 am", "3 am", "peak hour"]):
        return QueryPlan(
            intent="hourly_analysis",
            selected_tools=["get_hourly_performance"],
            tool_inputs={"get_hourly_performance": filters},
            required_metrics=["delivered_orders", "cm_per_order", "on_time_pct", "refund_rate_pct"],
            group_by=["hour_key"],
            filters=filters,
        )

    # Night vs Day / AOV / profitability comparison ("Compare night and day profitability", "lower AOV")
    if any(k in text_l for k in ["night and day", "night vs day", "night vs. day", "lower aov", "aov", "on-time", "on time", "refund rate"]):
        return QueryPlan(
            intent="night_day_comparison",
            selected_tools=["compare_night_day", "get_unit_economics"],
            tool_inputs={"compare_night_day": filters, "get_unit_economics": filters},
            required_metrics=["aov_gross_gmv", "contribution_margin_per_order", "on_time_pct", "refund_rate_pct"],
            group_by=["day_part"],
            filters=filters,
            comparison="Night vs Day",
        )

    # Unit economics / margin / waterfall / store costs
    if any(k in text_l for k in ["unit economics", "margin", "waterfall", "profitab", "losing money", "making money", "store cost", "rider cost", "net revenue"]):
        return QueryPlan(
            intent="unit_economics",
            selected_tools=["get_unit_economics", "compare_night_day"],
            tool_inputs={"get_unit_economics": filters, "compare_night_day": filters},
            required_metrics=["net_revenue", "rider_costs", "packaging_costs", "night_store_costs", "contribution_margin_per_order"],
            filters=filters,
        )

    # Overview fallback for broad business summary questions
    if any(k in text_l for k in ["overview", "summary", "how many orders", "total gmv", "net gmv", "kpi", "zippto", "night owl"]):
        return QueryPlan(
            intent="overview",
            selected_tools=["get_business_overview"],
            tool_inputs={"get_business_overview": filters},
            required_metrics=["delivered_orders", "net_gmv", "aov_gross_gmv", "contribution_margin_per_order"],
            filters=filters,
        )

    # Genuine ambiguity check for very short unclear prompts
    if len(text_l.split()) <= 3:
        return QueryPlan(
            intent="clarification_needed",
            selected_tools=[],
            filters=filters,
            clarification_required=True,
            clarification_question=(
                "Could you clarify which Zippto Night Owl metric or area you want to inspect "
                "(e.g., unit economics, city comparison, A/B experiment, customer overlap, or 28-day demand forecast)?"
            ),
        )

    # Safe general business overview + night/day comparison
    return QueryPlan(
        intent="overview",
        selected_tools=["get_business_overview"],
        tool_inputs={"get_business_overview": filters},
        required_metrics=["delivered_orders", "net_gmv", "contribution_margin_per_order"],
        filters=filters,
    )


def plan_user_query(
    message: str,
    provider: BaseAIProvider,
    active_filters: Optional[ActiveFilterContext] = None,
    prior_turn: Optional[Dict[str, Any]] = None,
) -> tuple[QueryPlan, str]:
    """
    Produce a validated Pydantic QueryPlan.
    Uses the deterministic planner as the security & fallback baseline, optionally refined by LLM tool selection
    only when an AI provider is enabled and passes strict schema + allowlist verification.
    """
    # Always run security/scope check first so prompt injections never reach any LLM
    rejected = _check_security_and_scope(message)
    if rejected:
        return (
            QueryPlan(intent="unsupported", selected_tools=[], unsupported_reason=rejected),
            "deterministic_security_guard",
        )

    det_plan = _build_deterministic_plan(message, active_filters, prior_turn=prior_turn)
    if det_plan.intent in {"unsupported", "clarification_needed"}:
        return det_plan, "deterministic_planner"

    status = provider.get_status()
    if not status.available:
        return det_plan, "deterministic_tools_only"

    system_prompt = (
        "You are an analytics query planner for Zippto Night Owl. "
        "Output ONLY a JSON object matching QueryPlan schema with keys: intent, selected_tools, tool_inputs, "
        "required_metrics, group_by, filters, date_range, time_window, comparison, requested_output, clarification_required. "
        "You may ONLY pick tools from the provided tool registry. Never generate SQL or invent numbers."
    )
    try:
        raw_plan = provider.complete_json(
            system_prompt,
            {
                "question": message,
                "active_filters": active_filters.model_dump(exclude_none=True) if active_filters else {},
                "available_tools": [t["name"] for t in list_registered_tools()],
                "allowed_cities": ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
            },
        )
        llm_plan = QueryPlan(**raw_plan)
        if not llm_plan.clarification_required and not llm_plan.selected_tools:
            return det_plan, "deterministic_fallback_empty_tools"
        if any(t not in TOOL_REGISTRY for t in llm_plan.selected_tools):
            return det_plan, "deterministic_fallback_disallowed_tool"
        return llm_plan, "llm_planned"
    except (AIProviderError, ValueError, TypeError):
        return det_plan, "deterministic_fallback_provider_error"
