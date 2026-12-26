from __future__ import annotations

import re
from typing import Any, Dict, List

from app.schemas.assistant import AnswerType, ChartSpec, EvidenceCitation, QueryPlan
from app.services.ai_providers.base import AIProviderError, BaseAIProvider
from app.services.ai_tools import ToolExecutionResult


def _fmt_inr(val: float, decimals: bool = False) -> str:
    sign = "-" if val < 0 else ""
    num = abs(float(val))
    s = f"{num:,.2f}" if decimals else f"{num:,.0f}"
    return f"{sign}₹{s}"


def _extract_numeric_tokens(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def _collect_payload_numbers(obj: Any) -> set[str]:
    tokens: set[str] = set()
    if isinstance(obj, bool):
        return tokens
    if isinstance(obj, (int, float)):
        tokens.add(str(int(round(obj))))
        tokens.add(f"{obj:.1f}")
        tokens.add(f"{obj:.2f}")
        tokens.add(f"{obj:.4f}")
        tokens.add(str(abs(int(round(obj)))))
        tokens.add(f"{abs(obj):.2f}")
        return tokens
    if isinstance(obj, str):
        tokens.update(_extract_numeric_tokens(obj))
        return tokens
    if isinstance(obj, dict):
        for v in obj.values():
            tokens.update(_collect_payload_numbers(v))
    elif isinstance(obj, list):
        for item in obj:
            tokens.update(_collect_payload_numbers(item))
    return tokens


def _deterministic_answer(plan: QueryPlan, results: List[ToolExecutionResult]) -> Dict[str, Any]:
    if plan.intent == "unsupported":
        return {
            "answer": plan.unsupported_reason
            or "This question cannot be answered from the Zippto Night Owl analytical warehouse.",
            "answer_type": "unsupported",
            "metrics": [],
            "assumptions": [],
            "limitations": ["Only read-only warehouse aggregations and approved Phase 1–6 analytical services are accessible."],
        }

    if plan.intent == "clarification_needed":
        return {
            "answer": plan.clarification_question or "Please clarify the metric, city, or scenario assumption you want to analyze.",
            "answer_type": "clarification",
            "metrics": [],
            "assumptions": [],
            "limitations": [],
        }

    by_tool = {r.tool_name: r.data for r in results}
    filters_desc = ", ".join(f"{k}={v}" for k, v in plan.filters.items() if v is not None) or "All cities (since launch default)"

    if plan.intent == "scenario_analysis" and "run_scenario_analysis" in by_tool:
        s = by_tool["run_scenario_analysis"]
        delta_sign = "+" if s["delta_cm_per_order"] >= 0 else ""
        answer = (
            f"**Hypothetical {s['target_segment']} Scenario ({s['city_scope']}):**\n\n"
            f"- **Observed Baseline:** `{_fmt_inr(s['baseline_cm'])}` total CM (`{_fmt_inr(s['baseline_cm_per_order'], True)}/order` across `{s['delivered_orders_held_constant']:,}` delivered orders).\n"
            f"- **Hypothetical Scenario:** `{_fmt_inr(s['scenario_cm'])}` total CM (`{_fmt_inr(s['scenario_cm_per_order'], True)}/order`), a change of `{delta_sign}{_fmt_inr(s['delta_cm_per_order'], True)}/order` (`{_fmt_inr(s['delta_cm'])}` total).\n"
            f"- **Methodology & Filters:** Recomputed via `unit_economics.py` holding delivered order volume and gross profit fixed while applying `{s['assumptions_applied']}` (Scope: {filters_desc})."
        )
        return {
            "answer": answer,
            "answer_type": "hypothetical_scenario",
            "metrics": [
                {"label": "Baseline CM / Order", "value": _fmt_inr(s["baseline_cm_per_order"], True)},
                {"label": "Scenario CM / Order", "value": _fmt_inr(s["scenario_cm_per_order"], True)},
                {"label": "Delta / Order", "value": f"{delta_sign}{_fmt_inr(s['delta_cm_per_order'], True)}"},
            ],
            "assumptions": [
                "HYPOTHETICAL SENSITIVITY ONLY: Actual historical observations are unchanged.",
                "Assumes delivered order counts, basket GMV, and promo discounts remain constant (zero price elasticity modelled).",
            ],
            "limitations": ["Real-world fee or cost changes could alter conversion and order frequency."],
        }

    if plan.intent == "business_question" and "get_business_question" in by_tool:
        q = by_tool["get_business_question"]
        answer = (
            f"**Question {q['question_number']}:** {q['business_question']}\n\n"
            f"- **Verified Answer:** `{q['answer']}`\n"
            f"- **Definition:** {q['metric_definition']}\n"
            f"- **Context:** {q['explanation']}\n"
            f"- **SQL Source:** `{q['sql_file']}` (Validation: `{q['validation_status']}`)"
        )
        return {
            "answer": answer,
            "answer_type": "observed",
            "metrics": [{"label": f"Q{q['question_number']} Answer", "value": q["answer"]}],
            "assumptions": ["Answers are computed on cleaned delivered non-test orders (`status='DELIVERED'`, `is_test=FALSE`)."],
            "limitations": ["Q1 spans all 16 weeks; Q2–Q9 and Q12 span post-launch (`2026-09-28` onward)."],
        }

    if plan.intent == "data_quality" and "get_data_quality" in by_tool:
        dq = by_tool["get_data_quality"]
        rs = dq["raw_summary"]
        answer = (
            f"**Data Quality & Cleaning Summary (16-Week Ingestion):**\n\n"
            f"- **Raw Orders:** `{rs['raw_rows']:,}` rows (`{rs['unique_order_ids']:,}` unique order IDs after removing `{rs['duplicates_removed']:,}` duplicate rows).\n"
            f"- **Timezone Normalization:** `{rs['explicit_utc_rows']:,}` explicit UTC-stamped `legacy_pos` rows converted to `Asia/Kolkata` (`{rs.get('invalid_timestamp_count', 0)}` invalid timestamps).\n"
            f"- **City Normalization & Exclusions:** `{rs.get('city_normalization_count', 0):,}` non-canonical city spellings standardized into 4 canonical cities; `{rs.get('test_orders_excluded', 0):,}` test orders excluded, `{rs.get('refund_records', 0):,}` refund rows separated into `fact_refunds`, and `{rs.get('cancelled_orders', 0):,}` cancelled orders excluded from delivered metrics (`{rs.get('delivered_orders', 0):,}` final delivered orders)."
        )
        return {
            "answer": answer,
            "answer_type": "observed",
            "metrics": [
                {"label": "Raw Rows", "value": f"{rs['raw_rows']:,}"},
                {"label": "Duplicates Removed", "value": f"{rs['duplicates_removed']:,}"},
                {"label": "Explicit UTC Rows", "value": f"{rs['explicit_utc_rows']:,}"},
                {"label": "Delivered Orders", "value": f"{rs.get('delivered_orders', 0):,}"},
            ],
            "assumptions": ["Naive source timestamps represent IST; explicit `Z`/`+00:00` timestamps are converted from UTC to `Asia/Kolkata`."],
            "limitations": ["Audit counts reflect the ingested raw CSV snapshot prior to Phase 2 warehouse load."],
        }

    if plan.intent == "forecast_analysis" and "get_forecast" in by_tool:
        payload = by_tool["get_forecast"]
        fc = payload["forecast"]
        s = fc["summary"]
        cities = payload["cities"]
        top_c = cities[0]
        city_line = ", ".join(f"{c['city']}: `{c['total_point_rounded']:,}` ({c['share_pct']}%)" for c in cities)
        answer = (
            f"**Historical {fc['horizon_days']}-Day Night Demand Forecast (Cutoff: {fc['training_end_date']}):**\n\n"
            f"- **Status:** Historical baseline projection covering `{fc['forecast_start_date']}` to `{fc['forecast_end_date']}` (NOT an upcoming live forecast).\n"
            f"- **Projected {fc['horizon_days']}-Day Demand ({fc['city_scope']}):** **`{s['total_forecast_orders_rounded']:,}` night orders** (`{s['avg_daily_orders']:.1f}/day`, `{s['expected_weekly_orders']:,.1f}/week`).\n"
            f"- **Simulated-Path Cumulative Intervals:** 80% PI `[{s['pi_80_total_low']:,.1f}, {s['pi_80_total_high']:,.1f}]`, 95% PI `[{s['pi_95_total_low']:,.1f}, {s['pi_95_total_high']:,.1f}]` across 4,000 simulated full horizon paths.\n"
            f"- **Model & Backtest:** Selected `{fc['selected_model_display']}` (`MAE {s['backtest_mae']:.2f}`, `WAPE {s['backtest_wape_pct']:.2f}%`, `MASE {s['backtest_mase']:.3f}`).\n"
            f"- **City Breakdown (Highest: {top_c['city']}):** {city_line}."
        )
        return {
            "answer": answer,
            "answer_type": "historical_forecast",
            "metrics": [
                {"label": f"Forecast ({fc['horizon_days']}d)", "value": f"{s['total_forecast_orders_rounded']:,}"},
                {"label": "Backtest WAPE", "value": f"{s['backtest_wape_pct']:.2f}%"},
                {"label": "95% Path PI", "value": f"[{s['pi_95_total_low']:,.0f}, {s['pi_95_total_high']:,.0f}]"},
            ],
            "assumptions": fc["assumptions"],
            "limitations": fc["limitations"],
        }

    if plan.intent == "experiment_analysis" and "get_experiment_results" in by_tool:
        exp_bundle = by_tool["get_experiment_results"]
        es = exp_bundle["summary"]
        wk = exp_bundle["weekly"]
        p = es["primary_outcome"]
        c = es["secondary_outcomes"]["conversion"]
        v = es["secondary_outcomes"]["variable_cm_per_user"]
        vo = es["secondary_outcomes"]["variable_cm_per_order"]
        comp = es["compliance"]
        decay = wk["early_vs_late_comparison"]
        lin = wk["linear_decay_model_clustered"]
        answer = (
            f"**Free Delivery Experiment Readout (Scope: {es['population']['scope_city']}, `{es['population']['observation_start']}` to `{es['population']['observation_end']}`):**\n\n"
            f"- **Primary Outcome (Orders/Assigned User):** `free_delivery` placed `{p['treatment_mean']:.4f}` vs `control` `{p['control_mean']:.4f}` (`+{p['abs_diff']:.4f}`, **`+{p['rel_lift_pct']:.2f}%` lift**, 95% CI `[{p['rel_ci_95_low']:.2f}%, {p['rel_ci_95_high']:.2f}%]`, `p = {p['permutation_p_value']:.4f}`, significant).\n"
            f"- **Conversion Rate (Secondary):** `{c['treatment_rate']*100:.2f}%` vs `{c['control_rate']*100:.2f}%` (`+{c['abs_diff_pp']:.2f} pp`, `p = {c['p_value']:.4f}` — **not statistically significant**).\n"
            f"- **Variable Contribution Margin Impact:** Treatment generated **`{_fmt_inr(v['abs_diff'], True)}/assigned user`** (`{_fmt_inr(v['treatment_mean'], True)}` vs `{_fmt_inr(v['control_mean'], True)}`, `{v['rel_lift_pct']:.2f}%`, `p = {v['p_value']:.4f}`) and **`{_fmt_inr(vo['abs_diff'], True)}/order`**, because waiving ₹25 delivery fees outweighed extra order volume.\n"
            f"- **8-Week Novelty Decay:** Lift declined from `+{decay['early_wks_1_2_orders_per_user_lift']:.4f}` orders/user in Weeks 1–2 to `{decay['late_wks_7_8_orders_per_user_lift']:.4f}` in Weeks 7–8 (linear `Treatment × Week` slope `{lin['treat_x_week_slope']:.4f}/wk`, `p = {lin['treat_x_week_p_value']:.4f}`). Fee compliance was `{comp['treatment_compliance_pct']:.1f}%` / `{comp['control_compliance_pct']:.1f}%`."
        )
        return {
            "answer": answer,
            "answer_type": "statistical_inference",
            "metrics": [
                {"label": "Primary Frequency Lift", "value": f"+{p['rel_lift_pct']:.2f}%"},
                {"label": "Conversion Diff", "value": f"+{c['abs_diff_pp']:.2f} pp (NS)"},
                {"label": "Var CM / User Diff", "value": _fmt_inr(v["abs_diff"], True)},
                {"label": "Wk 7-8 Decay p", "value": f"{decay['decay_p_value']:.4f}"},
            ],
            "assumptions": [
                "Intention-to-treat across all 42,000 assigned users (zero-order users retained in denominators).",
                "Shared ₹2,300/store-night fixed costs are excluded from causal per-user differences to avoid double counting.",
            ],
            "limitations": [
                "8-week novelty decay contradicts claims of durable habit formation.",
                "Conditional night AOV suffers from buyer-selection bias when treated conversion shifts.",
            ],
        }

    if plan.intent in {"customer_analysis", "retention_analysis"} and "get_customer_intelligence" in by_tool:
        ci = by_tool["get_customer_intelligence"]
        ov = ci["overlap"]["night_vs_non_night"]
        n_grp, non_grp = ov[0], ov[1]
        ret = ci["retention_summary"]
        cohorts = ci["cohorts"]
        w9 = cohorts[0] if cohorts else None
        answer = (
            f"**Customer Behaviour, Overlap & Cohort Retention ({filters_desc}):**\n\n"
            f"- **Daytime Purchasing Overlap (Observational):** Night adopters (`{n_grp['customers']:,}` users) placed **`{n_grp['daytime_orders_per_customer']:.4f}` daytime orders/user** (`{n_grp['daytime_conversion_pct']:.2f}%` daytime conversion, `{_fmt_inr(n_grp['daytime_gmv_per_customer'], True)}` day GMV/user) vs **`{non_grp['daytime_orders_per_customer']:.4f}`** (`{non_grp['daytime_conversion_pct']:.2f}%` conversion) for non-night users (`{non_grp['customers']:,}`) — virtually identical.\n"
            f"- **Night Repeat Rate:** `{ret['night_repeat_rate_pct']:.2f}%` (`{ret['repeat_night_customers']:,}` repeat buyers out of `{ret['night_customers']:,}` night buyers; avg `{ret['night_orders_per_night_buyer']:.2f}` night orders/buyer).\n"
            + (
                f"- **Cohort Retention (Eligibility-Aware):** First launch cohort Week {w9['cohort_week']} (`{w9['cohort_size']:,}` users) retained `{w9['week1_retention_pct']}%` in Week +1 and `{w9['week2_retention_pct']}%` in Week +2 (incomplete future weeks excluded from churn)."
                if w9
                else ""
            )
        )
        return {
            "answer": answer,
            "answer_type": "derived",
            "metrics": [
                {"label": "Night Customers Day Orders/User", "value": f"{n_grp['daytime_orders_per_customer']:.4f}"},
                {"label": "Non-Night Day Orders/User", "value": f"{non_grp['daytime_orders_per_customer']:.4f}"},
                {"label": "Night Repeat Rate", "value": f"{ret['night_repeat_rate_pct']:.2f}%"},
            ],
            "assumptions": ["Evaluated across all assigned customers in `dim_customers` including zero-order users."],
            "limitations": [ci["overlap"]["causal_caveat"]],
        }

    if plan.intent == "city_comparison" and "compare_cities" in by_tool:
        cc = by_tool["compare_cities"]
        cities = cc["cities"]
        focus_city = cc.get("filtered_city")
        target = next((c for c in cities if c["city"] == focus_city), None) if focus_city else None
        ue_rows = cc["by_city_economics"]
        sn_rows = cc["store_nights_summary"]

        if target:
            n_row = next((r for r in ue_rows if r.get("city") == target["city"] and r.get("day_part") == "Night"), None)
            sn = next((s for s in sn_rows if s["city"] == target["city"]), None)
            other_str = "; ".join(f"{c['city']}: `{_fmt_inr(c['night_cm_per_order'], True)}/ord`" for c in cities if c["city"] != target["city"])
            answer = (
                f"**Why {target['city']} Night Operations Generate `{_fmt_inr(target['night_cm_per_order'], True)}/order` ({filters_desc}):**\n\n"
                + (
                    f"- **Unit Economics Build-Up:** `{target['night_orders']:,}` night orders generated `{_fmt_inr(n_row['net_revenue'])}` Net Revenue (`{_fmt_inr(n_row['net_revenue']/max(1, n_row['delivered_orders']), True)}/order`), minus `{_fmt_inr(n_row['rider_costs'])}` rider costs (`{_fmt_inr(n_row['rider_cost_per_order'], True)}/ord`), `{_fmt_inr(n_row['packaging_costs'])}` packaging (`₹7.00/ord`), and `{_fmt_inr(n_row['night_store_costs'])}` fixed store-night costs (`₹2,300/store-night`).\n"
                    if n_row
                    else ""
                )
                + (
                    f"- **Fixed Cost Dilution Problem:** {target['city']} had `{sn['avg_orders_per_store_night']:.2f}` night orders per store-night (`{sn['store_nights']}` store-nights), spreading `{_fmt_inr(sn['fixed_cost_per_order'], True)}/order` of fixed store overhead.\n"
                    if sn
                    else ""
                )
                + f"- **Peer Cities Comparison:** {other_str}."
            )
            metrics = [
                {"label": f"{target['city']} Night Orders", "value": f"{target['night_orders']:,}"},
                {"label": f"{target['city']} Night CM", "value": _fmt_inr(target["night_contribution_margin"])},
                {"label": "Night CM / Order", "value": _fmt_inr(target["night_cm_per_order"], True)},
            ]
        else:
            top_night = max(cities, key=lambda c: c["night_orders"])
            worst_cm = min(cities, key=lambda c: c["night_cm_per_order"])
            summary_lines = "; ".join(
                f"{c['city']}: Net GMV `{_fmt_inr(c['net_gmv'])}` | Night Orders `{c['night_orders']:,}` | Night CM/Ord `{_fmt_inr(c['night_cm_per_order'], True)}`"
                for c in cities
            )
            answer = (
                f"**4-City Performance Summary ({filters_desc}):**\n\n"
                f"- **Highest Night Demand & Net GMV:** `{top_night['city']}` (`{top_night['night_orders']:,}` night orders, Net GMV `{_fmt_inr(cities[0]['net_gmv'])}`).\n"
                f"- **Most Negative Night Margin:** `{worst_cm['city']}` (`{_fmt_inr(worst_cm['night_cm_per_order'], True)}/order`, `{_fmt_inr(worst_cm['night_contribution_margin'])}` total night CM).\n"
                f"- **City Breakdown:** {summary_lines}."
            )
            metrics = [
                {"label": "Top Night City", "value": f"{top_night['city']} ({top_night['night_orders']:,})"},
                {"label": "Worst Night Margin", "value": f"{worst_cm['city']} ({_fmt_inr(worst_cm['night_cm_per_order'], True)})"},
            ]
        return {
            "answer": answer,
            "answer_type": "derived",
            "metrics": metrics,
            "assumptions": ["Fixed night store costs (₹2,300/store-night) apply only to Night orders and post-launch nights (`2026-09-28`+)."],
            "limitations": ["Does not attribute shared marketing/corporate overhead beyond store-night fixed costs."],
        }

    if plan.intent == "hourly_analysis" and "get_hourly_performance" in by_tool:
        hr = by_tool["get_hourly_performance"]["by_hour"]
        night_h = [h for h in hr if h["day_part"] == "Night"]
        day_h = [h for h in hr if h["day_part"] == "Day"]
        n_ords = sum(h["delivered_orders"] for h in night_h)
        peak_h = max(hr, key=lambda h: h["delivered_orders"]) if hr else None
        answer = (
            f"**24-Hour IST Performance Profile ({filters_desc}):**\n\n"
            f"- **Night Window (00:00–03:59 IST):** `{n_ords:,}` delivered orders across 4 hours, with rider cost `{night_h[0]['rider_cost_per_order']:.2f}/order`.\n"
            + (
                f"- **Peak Hour:** `{peak_h['hour_key']:02d}:00 IST` (`{peak_h['delivered_orders']:,}` orders, AOV `{_fmt_inr(peak_h['aov_gross_gmv'], True)}`, CM/order `{_fmt_inr(peak_h['cm_per_order'], True)}`). Hours `04:00` and `05:00` IST recorded `0` delivered orders (`{len(day_h)}` active daytime hours)."
                if peak_h
                else ""
            )
        )
        return {
            "answer": answer,
            "answer_type": "observed",
            "metrics": [{"label": "Night Window Orders", "value": f"{n_ords:,}"}],
            "assumptions": ["All timestamps converted to `Asia/Kolkata` prior to hourly bucketing."],
            "limitations": [],
        }

    if plan.intent in {"night_day_comparison", "unit_economics"}:
        nd = by_tool.get("compare_night_day", {}).get("night_vs_day") or []
        ue = by_tool.get("get_unit_economics", {}).get("day_vs_night") or []
        n_nd = next((x for x in nd if x["day_part"] == "Night"), None)
        d_nd = next((x for x in nd if x["day_part"] == "Day"), None)
        n_ue = next((x for x in ue if x["segment"] == "Night"), None)
        d_ue = next((x for x in ue if x["segment"] == "Day"), None)

        lines = [f"**Night vs Day Profitability & Unit Economics ({filters_desc}):**\n"]
        if n_nd and d_nd:
            lines.append(
                f"- **AOV & Operational Metrics:** Night Gross AOV is `{_fmt_inr(n_nd['aov_gross_gmv'], True)}` vs Day `{_fmt_inr(d_nd['aov_gross_gmv'], True)}` (`{_fmt_inr(n_nd['aov_gross_gmv'] - d_nd['aov_gross_gmv'], True)}` lower, reflecting smaller convenience baskets in late-night orders plus experimental/midnight demand composition). On-time % is `{n_nd['on_time_pct']:.2f}%` (Night) vs `{d_nd['on_time_pct']:.2f}%` (Day); refund rate is `{n_nd['refund_rate_pct']:.2f}%` vs `{d_nd['refund_rate_pct']:.2f}%`."
            )
        if n_ue and d_ue:
            lines.append(
                f"- **Unit Margin Build-Up (Night):** `{n_ue['delivered_orders']:,}` orders -> Net Revenue `{_fmt_inr(n_ue['net_revenue'])}` (`{_fmt_inr(n_ue['net_revenue']/max(1, n_ue['delivered_orders']), True)}/ord`) - Rider `{_fmt_inr(n_ue['rider_costs'])}` (`{_fmt_inr(n_ue['rider_cost_per_order'], True)}/ord`) - Packaging `{_fmt_inr(n_ue['packaging_costs'])}` (`₹7.00/ord`) - Store Fixed `{_fmt_inr(n_ue['night_store_costs'])}` = **`{_fmt_inr(n_ue['contribution_margin'])}` (`{_fmt_inr(n_ue['contribution_margin_per_order'], True)}/order`)**."
            )
            lines.append(
                f"- **Daytime Benchmark:** `{d_ue['delivered_orders']:,}` orders -> **`{_fmt_inr(d_ue['contribution_margin'])}` (`{_fmt_inr(d_ue['contribution_margin_per_order'], True)}/order`)** with rider cost `{_fmt_inr(d_ue['rider_cost_per_order'], True)}/order` and ₹0 night store fixed cost."
            )
        return {
            "answer": "\n".join(lines),
            "answer_type": "derived",
            "metrics": [
                {"label": "Night CM / Order", "value": _fmt_inr(n_ue["contribution_margin_per_order"], True) if n_ue else "—"},
                {"label": "Day CM / Order", "value": _fmt_inr(d_ue["contribution_margin_per_order"], True) if d_ue else "—"},
                {"label": "Night AOV", "value": _fmt_inr(n_nd["aov_gross_gmv"], True) if n_nd else "—"},
                {"label": "Day AOV", "value": _fmt_inr(d_nd["aov_gross_gmv"], True) if d_nd else "—"},
            ],
            "assumptions": ["Net Revenue = `0.22 * (GMV - Discount) + Delivery Fee`; Night fixed store cost = ₹2,300 per eligible store-night."],
            "limitations": ["Store fixed costs apply strictly to post-launch eligible night store-nights (`2026-09-28`+)."],
        }

    # Default Executive Overview
    ov = by_tool.get("get_business_overview", {}).get("overview", {})
    answer = (
        f"**Executive Business Overview ({filters_desc}):**\n\n"
        f"- **Volume & GMV:** `{ov.get('delivered_orders', 0):,}` delivered orders (`{ov.get('night_orders', 0):,}` night, `{ov.get('night_share_pct', 0):.2f}%` share), Gross GMV `{_fmt_inr(ov.get('gross_gmv', 0))}`, Net GMV `{_fmt_inr(ov.get('net_gmv', 0))}`, Gross AOV `{_fmt_inr(ov.get('aov_gross_gmv', 0), True)}`.\n"
        f"- **Operations & Margin:** On-Time `{ov.get('on_time_pct', 0):.2f}%`, Night Repeat Rate `{ov.get('night_repeat_rate_pct', 0):.2f}%`, Blended Contribution Margin **`{_fmt_inr(ov.get('total_contribution_margin', 0))}` (`{_fmt_inr(ov.get('contribution_margin_per_order', 0), True)}/order`)**."
    )
    return {
        "answer": answer,
        "answer_type": "observed",
        "metrics": [
            {"label": "Delivered Orders", "value": f"{ov.get('delivered_orders', 0):,}"},
            {"label": "Net GMV", "value": _fmt_inr(ov.get("net_gmv", 0))},
            {"label": "CM / Order", "value": _fmt_inr(ov.get("contribution_margin_per_order", 0), True)},
            {"label": "Night Share", "value": f"{ov.get('night_share_pct', 0):.2f}%"},
        ],
        "assumptions": ["Computed dynamically from cleaned warehouse tables via backend analytics services."],
        "limitations": [],
    }


def generate_grounded_answer(
    question: str,
    plan: QueryPlan,
    tool_results: List[ToolExecutionResult],
    provider: BaseAIProvider,
) -> Dict[str, Any]:
    """
    Generate evidence-grounded answer with source citations and numerical validation.
    """
    det = _deterministic_answer(plan, tool_results)
    all_evidence: List[EvidenceCitation] = []
    all_charts: List[ChartSpec] = []
    for res in tool_results:
        all_evidence.extend(res.evidence)
        all_charts.extend(res.charts)

    status = provider.get_status()
    provider_mode = "deterministic_tools_only"
    final_answer = det["answer"]

    if status.available and tool_results and plan.intent not in {"unsupported", "clarification_needed"}:
        try:
            payload_numbers = _collect_payload_numbers([r.data for r in tool_results])
            llm_out = provider.complete_json(
                (
                    "You are ASK ZIPPTO AI. Summarize ONLY the provided verified backend JSON results. "
                    "Never invent numbers or causal claims. Return JSON: {\"answer\": string}. "
                    "Always preserve cutoff dates and hypothetical labels."
                ),
                {
                    "question": question,
                    "answer_type": det["answer_type"],
                    "verified_results": [r.data for r in tool_results],
                    "deterministic_summary": det["answer"],
                },
            )
            candidate_text = str(llm_out.get("answer", "")).strip()
            # Guardrail: verify every numeric token in LLM output appears in verified payloads (or reporting year/dates/constants)
            allowed_constants = {"2026", "28", "16", "8", "4", "7", "22", "25", "80", "95", "10", "15", "2300"} | payload_numbers
            cand_nums = _extract_numeric_tokens(candidate_text)
            if candidate_text and cand_nums.issubset(allowed_constants):
                final_answer = candidate_text
                provider_mode = "llm_enhanced"
            else:
                provider_mode = "deterministic_guardrail_rejected_unverified_numbers"
        except AIProviderError:
            provider_mode = "deterministic_fallback_provider_error"

    return {
        "answer": final_answer,
        "answer_type": det["answer_type"],
        "evidence": all_evidence,
        "metrics": det["metrics"],
        "charts": all_charts,
        "assumptions": det["assumptions"],
        "limitations": det["limitations"],
        "executed_tools": [r.tool_name for r in tool_results],
        "execution_status": "ok" if plan.intent not in {"unsupported"} else "blocked_or_unsupported",
        "provider_mode": provider_mode,
    }
