from __future__ import annotations

import csv
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
REPORTS_DIR = PROJECT_ROOT / "analytics" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_db
from app.services.customer_intelligence import (
    get_customer_cohorts,
    get_customer_overlap,
    get_customer_rfm,
    get_customer_segments,
)
from app.services.forecasting import (
    generate_night_forecast,
    get_forecast_cities_breakdown,
    get_forecast_history,
    run_rolling_origin_backtest,
)


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    cols = fieldnames or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in cols})


def main() -> None:
    gen = get_db()
    db = next(gen)
    try:
        overlap = get_customer_overlap(db)
        segments = get_customer_segments(db)
        rfm = get_customer_rfm(db)
        cohorts = get_customer_cohorts(db)

        hist = get_forecast_history(db)
        backtest = run_rolling_origin_backtest(db)
        forecast = generate_night_forecast(db, horizon_days=28)
        fc_cities = get_forecast_cities_breakdown(db, horizon_days=28)

        # 1. customer_segments.csv
        seg_rows = [
            {**r, "segment_group": "Channel Partition (Mutually Exclusive)"}
            for r in segments["channel_segments"]
        ] + [
            {**r, "segment_group": "Night Frequency Depth"}
            for r in segments["night_depth_segments"]
        ]
        _write_csv(REPORTS_DIR / "customer_segments.csv", seg_rows)

        # 2. customer_overlap.csv
        _write_csv(REPORTS_DIR / "customer_overlap.csv", overlap["night_vs_non_night"])

        # 3. customer_cohorts.csv
        _write_csv(REPORTS_DIR / "customer_cohorts.csv", cohorts["matrix"])

        # 4. customer_intelligence.md
        n_grp, non_grp = overlap["night_vs_non_night"][0], overlap["night_vs_non_night"][1]
        ci_lines = [
            "# Zippto Night Owl — Customer Intelligence Report (Phase 6)\n",
            "## 1. Population & Metric Definitions",
            f"- **Observation Window:** Post-launch `2026-09-28` onward (`Night = 00:00-03:59 IST`, `Day = 04:00-23:59 IST`).",
            f"- **Total Customer Universe:** `{overlap['total_customers']:,}` assigned users (preserving zero-order customers).",
            "- **Causal Caveat:** Night customers self-select into night ordering; overlap metrics are descriptive correlations rather than causal impacts of night delivery on daytime ordering.\n",
            "## 2. Do Night Customers Order More During the Day Too?",
            "| Group | Customers | Share % | Daytime Active | Daytime Conv % | Day Orders / User | Day GMV / User (INR) | Day AOV (INR) | Day Repeat % |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for g in overlap["night_vs_non_night"]:
            ci_lines.append(
                f"| {g['group']} | {g['customers']:,} | {g['customer_share_pct']:.2f}% | {g['daytime_active_customers']:,} | "
                f"{g['daytime_conversion_pct']:.2f}% | {g['daytime_orders_per_customer']:.4f} | "
                f"{g['daytime_gmv_per_customer']:.2f} | {g['daytime_aov']:.2f} | {g['repeat_daytime_pct']:.2f}% |"
            )
        ci_lines.extend([
            "",
            f"- **Observation:** Night customers (`{n_grp['customers']:,}`) averaged `{n_grp['daytime_orders_per_customer']:.4f}` daytime orders/user "
            f"(daytime conversion `{n_grp['daytime_conversion_pct']:.2f}%`) vs `{non_grp['daytime_orders_per_customer']:.4f}` daytime orders/user "
            f"(`{non_grp['daytime_conversion_pct']:.2f}%` conversion) among non-night customers.",
            "\n## 3. Behavioural Customer Segmentation",
            f"- **Empirical High-Frequency Night Threshold:** `>= {segments['high_frequency_threshold_orders']}` night orders (90th percentile of active night buyers: `P25={segments['night_frequency_quantiles']['p25']}`, `P50={segments['night_frequency_quantiles']['p50']}`, `P75={segments['night_frequency_quantiles']['p75']}`, `P90={segments['night_frequency_quantiles']['p90']}`, `Max={segments['night_frequency_quantiles']['max']}`).",
            "",
            "| Group Type | Segment | Customers | Share % | Delivered Orders | Gross GMV (INR) | Net GMV (INR) | AOV (INR) | Orders/User | Var CM Before Store Fixed (INR) |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for r in seg_rows:
            ci_lines.append(
                f"| {r['segment_group']} | {r['segment']} | {r['customers']:,} | {r['customer_share_pct']:.2f}% | "
                f"{r['delivered_orders']:,} | {r['gmv']:,.2f} | {r['net_gmv']:,.2f} | {r['aov']:.2f} | {r['orders_per_customer']:.4f} | {r['variable_contribution_margin']:,.2f} |"
            )
        ci_lines.extend([
            "\n## 4. Supplementary Empirical RFM Segmentation",
            f"- **As-Of Date:** `{rfm['as_of_date']}` across `{rfm['active_buyers']:,}` active post-launch buyers (`{rfm['zero_order_customers']:,}` zero-order users excluded from buyer quintiles).",
            f"- **Derived Quintile Edges:** Recency days `{rfm['thresholds']['recency_days_quintiles']}`, Frequency `{rfm['thresholds']['frequency_quintiles']}`, Monetary INR `{rfm['thresholds']['monetary_inr_quintiles']}`.",
            "",
            "| RFM Segment | Rule | Buyers | Share % | Avg Recency (d) | Avg Freq | Avg Monetary (INR) | Night Buyer % |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for s in rfm["segments"]:
            ci_lines.append(
                f"| {s['rfm_segment']} | {s['rule_summary']} | {s['customers']:,} | {s['buyer_share_pct']:.2f}% | "
                f"{s['avg_recency_days']:.2f} | {s['avg_frequency']:.2f} | {s['avg_monetary']:,.2f} | {s['night_buyer_share_pct']:.2f}% |"
            )
        ci_lines.extend([
            "\n## 5. Weekly Night Cohort Retention (Eligibility-Aware)",
            f"- Evaluated strictly for eligible horizons (`cohort_week + offset <= Week {cohorts['max_observable_week']}`); incomplete future periods are never marked as churn.",
            "",
            "| Cohort Week | Week Start | Cohort Size | Wk 1 Retention % | Wk 2 Retention % | Repeat Buyers (>=2) | Repeat Purchase % | Reactivated Users |",
            "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for c in cohorts["cohort_summaries"]:
            w1 = f"{c['week1_retention_pct']:.1f}%" if c["week1_retention_pct"] is not None else "Not Eligible"
            w2 = f"{c['week2_retention_pct']:.1f}%" if c["week2_retention_pct"] is not None else "Not Eligible"
            ci_lines.append(
                f"| Week {c['cohort_week']} | {c['week_start']} | {c['cohort_size']:,} | {w1} | {w2} | {c['repeat_buyers']:,} | {c['repeat_purchase_pct']:.1f}% | {c['reactivated_users']:,} |"
            )
        (REPORTS_DIR / "customer_intelligence.md").write_text("\n".join(ci_lines), encoding="utf-8")

        # 5. forecast_model_comparison.csv
        comp_rows = backtest["overall_comparison"] + backtest["city_comparison"]
        _write_csv(REPORTS_DIR / "forecast_model_comparison.csv", comp_rows)

        # 6. night_demand_forecast.csv (ALL aggregate + 4 cities)
        fc_rows = forecast["daily_forecasts"] + fc_cities["daily_by_city"]
        _write_csv(REPORTS_DIR / "night_demand_forecast.csv", fc_rows)

        # 7. forecasting_methodology.md
        fm_lines = [
            "# Zippto Night Owl — Demand Forecasting Methodology (Phase 6)\n",
            "## 1. Target & Data Construction",
            "- **Target:** Daily delivered night order count (`00:00-03:59 Asia/Kolkata`, `status = 'DELIVERED'`, `is_test = FALSE`) per city (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) and company total (`sum of 4 cities`).",
            f"- **Training Period:** `{forecast['training_start_date']}` to `{forecast['training_end_date']}` (`{forecast['training_days']}` calendar days / 8 weeks). Pre-launch dates prior to `2026-09-28` are strictly excluded.",
            f"- **Forecast Horizon:** Next `{forecast['horizon_days']}` calendar days (`{forecast['forecast_start_date']}` to `{forecast['forecast_end_date']}`).\n",
            "## 2. Exploratory Time-Series Diagnostics",
            "| Scope | Days | Total Orders | Mean Daily | Std Dev | Var/Mean Dispersion | Zero Days | Lag-1 ACF | Lag-7 ACF | Linear Slope / Day (p) |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for d in hist["diagnostics"]:
            fm_lines.append(
                f"| {d['scope']} | {d['days']} | {d['total_orders']:,} | {d['mean_daily_orders']:.2f} | {d['std_daily_orders']:.2f} | "
                f"{d['dispersion_ratio_var_over_mean']:.3f} | {d['zero_demand_days']} | {d['acf_lag1']:.3f} | {d['acf_lag7']:.3f} | {d['linear_trend_slope_per_day']:.4f} (p={d['linear_trend_p_value']:.3f}) |"
            )
        fm_lines.extend([
            "\n## 3. Candidate Models & Rolling-Origin Backtesting",
            f"- **Backtesting Setup:** Chronological rolling-origin splits (`min_train = {backtest['min_train_days']} days`, `horizon = {backtest['eval_horizon_days']} days`, `{backtest['num_folds']} weekly folds`). Zero temporal leakage.",
            "",
            "| Model | Scope | Eval Pts | MAE | RMSE | WAPE % | MASE | Bias | 80% PI Cov | 95% PI Cov |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for m in backtest["overall_comparison"]:
            fm_lines.append(
                f"| {m['display_name']} | {m['scope']} | {m['n_eval_points']} | {m['mae']:.3f} | {m['rmse']:.3f} | {m['wape_pct']:.3f}% | "
                f"{m['mase']:.3f} | {m['bias']:+.3f} | {m['pi_80_coverage_pct']:.1f}% | {m['pi_95_coverage_pct']:.1f}% |"
            )
        fm_lines.extend([
            "\n## 4. Selected Model & Interval Methodology",
            f"- **Selected Model:** `{forecast['selected_model_display']}` (`{forecast['model_version']}`).",
            f"- **Rationale:** {forecast['selection_rationale']}",
            "- **Prediction Intervals:** Simulated `4,000` coherent daily predictive count draws per city using Gamma-Poisson (Negative Binomial overdispersion `Var > Mean`) / Poisson draws calibrated to each city's residual dispersion, summed across all 4 cities per draw so company intervals respect city additivity and stay strictly nonnegative.",
            "\n## 5. Assumptions & Limitations",
        ])
        fm_lines.extend([f"- {a}" for a in forecast["assumptions"]])
        fm_lines.extend([f"- **Limitation:** {l}" for l in forecast["limitations"]])
        (REPORTS_DIR / "forecasting_methodology.md").write_text("\n".join(fm_lines), encoding="utf-8")

        # 8. forecast_summary.md
        s = forecast["summary"]
        fs_lines = [
            "# Zippto Night Owl — 4-Week Night Demand Forecast Summary (Phase 6)\n",
            "- **Status:** Historical baseline projection generated as of training cutoff `2026-11-22` (not an upcoming future forecast).",
            f"- **Model Version:** `{forecast['model_version']}` (`{forecast['selected_model_display']}`)",
            f"- **Training Cutoff:** `{forecast['training_start_date']}` to `{forecast['training_end_date']}` (`{forecast['training_days']}` days)",
            f"- **Historical Projection Horizon:** `{forecast['forecast_start_date']}` to `{forecast['forecast_end_date']}` (`{forecast['horizon_days']}` days)",
            f"- **28-Day Total Expected Night Demand (Baseline):** `{s['total_forecast_orders_rounded']:,}` orders (exact: `{s['total_forecast_orders']:,.2f}`)",
            f"- **Expected Weekly Demand:** `{s['expected_weekly_orders']:,.2f}` orders/week",
            f"- **Average Daily Demand:** `{s['avg_daily_orders']:,.2f}` orders/day",
            f"- **Backtest Accuracy (Aggregate):** MAE `{s['backtest_mae']:.2f}`, RMSE `{s['backtest_rmse']:.2f}`, WAPE `{s['backtest_wape_pct']:.2f}%`, MASE `{s['backtest_mase']:.3f}`",
            f"- **Simulated Path Cumulative Intervals (across 4,000 full 28-day simulated paths):** 80% `[{s['pi_80_total_low']:,.1f}, {s['pi_80_total_high']:,.1f}]` · 95% `[{s['pi_95_total_low']:,.1f}, {s['pi_95_total_high']:,.1f}]`\n",
            "## Weekly Forecast Breakdown",
            "| Forecast Week | Period | Point Forecast (Exact) | Rounded | Simulated Path 80% PI | Simulated Path 95% PI |",
            "| ---: | --- | ---: | ---: | --- | --- |",
        ]
        for w in forecast["weekly_forecasts"]:
            fs_lines.append(
                f"| Week +{w['forecast_week']} | {w['week_start']} to {w['week_end']} | {w['total_point_forecast']:,.2f} | "
                f"{w['total_point_rounded']:,} | [{w['pi_80_low']:,.1f}, {w['pi_80_high']:,.1f}] | [{w['pi_95_low']:,.1f}, {w['pi_95_high']:,.1f}] |"
            )
        fs_lines.extend([
            "\n## 28-Day City-Wise Forecast Breakdown",
            "| City | 28-Day Point Forecast | Rounded | Avg Daily | Share % | Simulated Path 80% PI | Simulated Path 95% PI |",
            "| --- | ---: | ---: | ---: | ---: | --- | --- |",
        ])
        for c in fc_cities["city_totals"]:
            fs_lines.append(
                f"| {c['city']} | {c['total_point_forecast']:,.2f} | {c['total_point_rounded']:,} | {c['avg_daily_orders']:.2f} | "
                f"{c['share_pct']:.2f}% | [{c['pi_80_low']:,.1f}, {c['pi_80_high']:,.1f}] | [{c['pi_95_low']:,.1f}, {c['pi_95_high']:,.1f}] |"
            )
        fs_lines.append(
            f"\n**City-to-Total Reconciliation:** `{fc_cities['reconciled_total_equals_city_sum']}` "
            f"(Demand volume projection only; does not predict unit economics or profitability)."
        )
        (REPORTS_DIR / "forecast_summary.md").write_text("\n".join(fs_lines), encoding="utf-8")

        print("PHASE6_REPORTS_OK")
        print("SELECTED_MODEL:", forecast["selected_model"], "RATIONALE:", forecast["selection_rationale"])
        print("28D_TOTAL:", s["total_forecast_orders"], "WAPE:", s["backtest_wape_pct"])
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


if __name__ == "__main__":
    main()
