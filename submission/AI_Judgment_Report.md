# AI Judgment Report — Verification, Controls & Documented Error Analysis

**Report Scope:** Phase 1–7 Engineering & `ASK ZIPPTO AI` Assistant (`M7` Evaluation Requirement)  
**Date:** 2026-12-26  
**Runtime Assistant Mode:** `AI_PROVIDER=none` (`provider_mode="deterministic_tools_only"`, local SQLite test warehouse)

---

## A. Where AI Assisted Across the Project

We must distinguish clearly between two distinct uses of AI in Zippto Night Owl:
1. **Development-Time Coding Assistance (Antigravity):** AI assisted with data profiling scripts, SQL query drafting (`analytics/sql/q01..q12.sql`), FastAPI endpoint/schema boilerplate (`backend/app/`), vectorized NumPy/SciPy experiment statistics (`experiment.py`), React + Recharts dashboard components (`frontend/src/pages/`), and `ASK ZIPPTO AI` scaffolding.
2. **Runtime Product Intelligence (`ASK ZIPPTO AI`):** Designed as an evidence-grounded five-layer system (`UI -> AI Orchestrator -> Allowlisted Tool Registry (11 tools) -> Deterministic Python/SQL Services -> Grounded Answer Generator`) where **the LLM is explicitly barred from computing financial metrics, executing free-form SQL, or inventing unverified numbers**.

---

## B. How Every AI Output Was Independently Checked

No quantitative finding was accepted on model authority. Every figure underwent multi-layer deterministic verification:
1. **SQL vs. Pandas Reconciliation (`test_analytics.py`):** All 12 business questions in `analytics/sql/q01..q12.sql` were executed directly against the warehouse and cross-checked row-for-row against independent Pandas computations (`316,981` orders, `₹95,121,024.41` net GMV, `-₹21.52` Night CM/order, `+₹97.17` Day CM/order).
2. **Cleaning & Warehouse Integrity Tests (`test_cleaning.py`, `test_warehouse.py`):** Verified `3,702` duplicate removals, `102,224` UTC-to-IST conversions, midnight/04:00 boundaries, `900` unique QA test exclusions, `10,005` refund separations with `0` orphan refunds, `896` store-night fixed cost rows (`₹2,060,800.00`), and foreign-key constraints.
3. **Manual Financial Arithmetic & Store-Night Allocation Tie-Outs (`unit_economics.py`):** Confirmed `0.22 × (GMV - Discount) + Delivery Fee` matches `cost_sheet.json` exactly, and verified city totals (`₹515,200 × 4`) and hour-band totals sum to `100%` of `₹2,060,800.00` night store fixed costs.
4. **Statistical Robustness Checks (`test_experiment.py`):** Checked `10,000`-resample customer bootstraps against Welch t-tests, Poisson GLM (`IRR = 1.1485`), HC3 covariate-adjusted OLS (`+0.0968`), and Holm-Bonferroni corrections.
5. **Automated API, Security & Browser E2E Verification (`test_phase5_endpoints.py`, `test_phase6_intelligence_and_forecast.py`, `test_assistant_phase7.py`):** Verified `54 passed, 0 failed` backend pytest cases, `0` frontend `oxlint` warnings/errors, clean TypeScript compilation, and live headless Chrome inspection across desktop (`1440×900`) and mobile (`390×844`) viewports (`js_exceptions=[]`).

---

## C. One Real Instance Where AI-Assisted Work Was Wrong

During the **Phase 7 Pre-Flight Audit of the Phase 6 28-Day Forecast** (`backend/app/services/forecasting.py`), rigorous mathematical inspection uncovered a **real statistical error in the AI-drafted prediction interval aggregation**:

1. **The Original Mistake:**  
   When computing the 28-day cumulative 80% and 95% prediction intervals (`pi_80_total_low`, `pi_80_total_high`, `pi_95_total_low`, `pi_95_total_high`) and weekly prediction intervals in `generate_night_forecast()`, the initial implementation summed the daily marginal lower and upper prediction interval bounds across the 28 horizon days (`sum(daily pi_95_low)` to `sum(daily pi_95_high)`).
2. **Why It Was Statistically Wrong:**  
   For a sum of future daily random variables $S = \sum_{t=1}^{28} Y_t$, summing marginal 95% quantiles assumes perfect $+1.0$ rank correlation across all 28 days. Under independent or daily-seasonal stochastic variation ($\text{Var}(\sum Y_t) = \sum \text{Var}(Y_t)$, so standard deviation grows as $\sqrt{28} \approx 5.29\times$ rather than $28\times$), summing endpoint quantiles drastically overstates cumulative prediction interval width.
3. **Effect on Reported Output:**  
   Endpoint summation produced an artificially wide 28-day 95% interval of **`[12,734.0, 15,609.0]`** (`width = 2,875` orders around the `14,152` point forecast), and similarly inflated weekly bounds.
4. **How It Was Identified:**  
   Caught during the mandatory Phase 7 pre-flight forecasting verification rule requiring cumulative intervals to originate from complete simulated 28-day horizon trajectories rather than endpoint sums.
5. **Corrected Method Implemented:**  
   In `backend/app/services/forecasting.py`, `_simulate_interval_bounds()` was updated to retain full `(4,000 × horizon)` simulated count matrices (`_paths`) using empirical residual dispersion / Gamma-Poisson draws. Weekly, city-total, and 28-day cumulative 80% and 95% prediction intervals are now computed by summing each simulated path across time first and taking exact empirical percentiles (`10th/90th` and `2.5th/97.5th`) of the path sums.
6. **Validated New Output:**  
   - **Corrected 80% Cumulative Path PI:** **`[13,974.0, 14,329.0]`** (width `355` orders)
   - **Corrected 95% Cumulative Path PI:** **`[13,872.98, 14,423.02]`** (displayed `[13,873.0, 14,423.0]`, width `550` orders)
   - Regenerated `analytics/reports/forecast_summary.md` and `night_demand_forecast.csv`, and verified monotonicity and city-total reconciliation (`True`) via `pytest` (`test_phase6_intelligence_and_forecast.py` & `test_assistant_phase7.py`).

*(Additional implementation errors caught during our live UI/API verification loop included a Phase 5 `unit_economics.py` missing `discount_pct_of_gmv` field and `ExperimentAnalysisPage.tsx` key mismatch, both resolved prior to Phase 5 completion.)*

---

## D. Limitations of Runtime AI (`ASK ZIPPTO AI`) & Provider Disclosure

- **Honest Provider State:** In this submission environment, `AI_PROVIDER=none` and `AI_API_KEY` is intentionally unset. **No live external LLM inference endpoint was configured or charged.** `/api/assistant/status` and the UI badge transparently report `provider_mode="deterministic_tools_only"`, while keeping all 11 deterministic analytics tools, Intent Orchestrator, and SQL/evidence citations fully operational.
- **Provider-Independent Readiness:** Setting `AI_PROVIDER=openai_compatible`, `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` in `.env` enables `OpenAICompatibleProvider` (`ai_providers/openai_compatible.py`). Even when enabled, `answer_generator.py` enforces a strict numerical-token check (`test_mock_provider_grounding_and_resilience` verified automatic rejection of unverified LLM-hallucinated numbers plus clean fallback on `AIProviderTimeoutError` and `AIMalformedResponseError`).
- **Database Disclosure:** Live PostgreSQL 18 (`localhost:5432`) remains disconnected (`password authentication failed`); all runtime metrics run against the verified local SQLite warehouse (`local_sqlite_test_db`).
