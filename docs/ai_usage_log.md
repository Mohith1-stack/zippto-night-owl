# AI Usage & Engineering Judgment Log (Phases 1–7)

This log documents honestly where AI/LLM tooling assisted in building **Zippto Night Owl**, how every quantitative claim was independently verified against deterministic Python/SQL computations, and specific real AI mistakes caught during engineering review and runtime verification.

---

## 1. Division of Responsibility: Deterministic Analytics vs AI Assistance

| Task Area | Role of Deterministic Code / SQL | Role of AI / LLM | Verification Control |
|---|---|---|---|
| **Data Cleaning (Phase 1)** | Python (`ingestion.py`, `cleaning.py`) detected 3,702 duplicates, 102,224 UTC rows, 13 city variants, 10,128 refund rows, 917 raw test rows. | AI assisted in scaffolding profiling scripts and documentation formatting. | Verified via `pytest` (`test_cleaning.py`) and `data_quality_summary.json` reconciliation. |
| **Warehouse & Views (Phase 2)** | SQLite/PostgreSQL DDL, foreign keys, views, and `fact_store_night_costs` zero-order store-night generation. | AI generated migration templates and view boilerplate. | Checked exact row reconciliation (316,981 delivered, 10,005 cleaned refunds, 42,000 users). |
| **12 Business Questions & Margin (Phase 3)** | `unit_economics.py`, `question_answers.py`, and `analytics/sql/q01..q12.sql` computed all answers. | **Zero AI calculations at runtime.** AI assisted with SQL drafting, cross-checked row-for-row against Pandas/SQLite. | Both SQL queries and Python services tested against exact tie-outs. |
| **A/B Experiment (Phase 4)** | `scipy.stats` and 10,000-resample vectorized NumPy bootstraps in `experiment.py`. | **Zero AI p-value/CI fabrication.** | Unit tests verify Wilson CIs, permutation tests, SRM check, and Holm-Bonferroni correction. |
| **Dashboard UI (Phase 5)** | React + TypeScript + Recharts rendering live JSON payloads from FastAPI. | AI generated component layouts and styling. | Browser E2E Playwright/CDP inspection across all pages in desktop (`1440x900`) and mobile (`390x844`). |
| **Customer & Forecast (Phase 6)** | Empirical segments, eligibility-aware cohorts, Seasonal Naive / DoW / Poisson / NegBin rolling-origin backtests. | AI initially drafted daily PI summation code (later caught as wrong — see Section 2). | Fixed via 4,000 simulated 28-day horizon paths; validated with `test_phase6_intelligence_and_forecast.py`. |
| **Ask Zippto AI (Phase 7)** | All 11 `ai_tools.py` execute deterministic Python/SQL services; `ai_orchestrator.py` and `answer_generator.py` operate deterministically even when `AI_PROVIDER=none`. | Optional `OpenAICompatibleProvider` only structures `QueryPlan` or summarizes retrieved JSON after passing Pydantic & numeric grounding checks. | Mocked LLM provider tests verify rejection of unlisted tools, malformed JSON, timeouts, and hallucinated numbers. |

---

## 2. Specific AI / Agent Mistakes Caught and Fixed

1. **Cumulative Prediction Interval Endpoint Summation Error (Phase 6 -> Fixed in Phase 7 Pre-Flight):**
   - *What happened:* When implementing 28-day uncertainty bounds in `backend/app/services/forecasting.py`, the initial AI-authored aggregation computed the 28-day cumulative 80% and 95% prediction intervals by summing daily lower/upper endpoints (`sum(pi_95_low)` = `12,734.0`, `sum(pi_95_high)` = `15,609.0`). Summing marginal quantiles ignores sub-additive variance across independent/daily draws ($\sqrt{28}$ vs $28$) and dramatically overstates cumulative interval width.
   - *How it was caught:* Phase 7 pre-flight auditing explicitly checked cumulative interval logic against complete trajectory simulation.
   - *Fix applied:* Updated `_simulate_interval_bounds` to retain full `(4000, horizon)` simulated trajectory matrices (`_paths`) and computed weekly, city-total, and 28-day cumulative 80%/95% intervals directly from empirical quantiles of summed simulated paths (`95% PI` = `[13,873.0, 14,423.0]` for `14,152` forecasted orders).

2. **Temporal Framing of the 28-Day Forecast (Phase 6 -> Fixed in Phase 7 Pre-Flight):**
   - *What happened:* Default forecast copy could be misread as an active future forecast (`Next 28 Days`) even though the static dataset ends at `2026-11-22` (`2026-11-23` to `2026-12-20` horizon).
   - *Fix applied:* Updated `forecasting.py`, `ForecastingPage.tsx`, `ai_tools.py`, and `answer_generator.py` to label the horizon explicitly as a **historical projection generated as of cutoff `2026-11-22`**.

3. **Frontend Schema Mismatch & Missing Cost Percentage Field (Phase 5):**
   - *What happened:* During initial Phase 5 dashboard generation, `ExperimentAnalysisPage.tsx` read `conditional_night_aov` and `itt_gmv_per_assigned_user` while `experiment.py` returned `conditional_aov_descriptive` and `itt_gross_gmv_per_user`, and `unit_economics.py` omitted `discount_pct_of_gmv` (causing `0.00%` display instead of `2.28%`).
   - *How it was caught:* Live browser inspection + DOM text assertions across every page caught `₹0` and `0.00%` cells immediately before Phase 5 sign-off.
   - *Fix applied:* Aligned Pydantic/service keys and TypeScript interfaces, and verified against live API responses.

4. **Headless Recharts Animation Race Condition (Phase 5):**
   - *What happened:* Default Recharts `isAnimationActive={true}` caused SVG chart bars/lines to capture mid-animation or blank in fast automated screenshots and created a loading race in `NightDayPage.tsx`.
   - *Fix applied:* Set `isAnimationActive={false}` across chart components (including Phase 7 `AssistantChartRenderer`) and synchronized query loading states.

---

## 3. Unsupported Capabilities & Guardrail Boundaries

`ASK ZIPPTO AI` refuses and logs attempts to:
- Execute free-form SQL (`SELECT *`, `DROP`, `DELETE`, `UNION`) or Python code.
- Retrieve customer PII (`email`, `phone`, `address`, `customer_id` lists) or server secrets (`AI_API_KEY`, `DATABASE_URL`, `.env`).
- Produce ungrounded causal claims (e.g., claiming night ordering *causes* daytime ordering, or calling promotional lift *net profitability* when variable CM per user fell).
- Fabricate numbers outside verified backend tool outputs.
