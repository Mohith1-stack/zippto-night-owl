# Ask Zippto AI — Verification & Validation Report

**Status:** Verified — all Phase 0–7 backend tests, frontend lint/build checks, and live headless Chrome E2E checks passed.  
**Data Warehouse Mode:** Verified `local_sqlite_test_db` (`data/processed/zippto_test_warehouse.db`), because local PostgreSQL (`localhost:5432`) returns password authentication failure (`database="disconnected"`).  
**AI Provider Default Mode:** `AI_PROVIDER=none` (`provider_mode="deterministic_tools_only"`).

---

## 1. Pre-Flight Phase 6 Forecast Validation Results

- **Forecast Cutoff Alignment:** `generate_night_forecast()` (`backend/app/services/forecasting.py`) explicitly outputs `training_period_end="2026-11-22"` and labels the `2026-11-23` to `2026-12-20` horizon as a **historical projection as of cutoff `2026-11-22`**.
- **Cumulative Path Prediction Intervals (`4,000` simulated paths):**
  - 28-Day Total Point Forecast: `14,152.0` orders
  - 80% Cumulative Path PI: `[13,974.0, 14,329.0]` (replaces prior naive endpoint sum `[13,221.0, 15,109.0]` / 95% `[12,734.0, 15,609.0]`)
  - 95% Cumulative Path PI: `[13,873.0, 14,423.0]`
  - Weekly Cumulative Path 95% PIs (`Weeks 1–4`): `[3,404.0, 3,681.0]` per week
  - City Totals Reconciliation: `True` (`sum(city_totals) == total_forecast_orders`).

---

## 2. Numerical Reconciliation Against Phases 1–6

| Domain | Sample Prompt | Expected Tool | Verified Metric Benchmark |
|---|---|---|---|
| Data Quality | Raw & cleaning audit | `get_data_quality` | `340,249` raw rows, `3,702` duplicates removed, `102,224` UTC rows |
| Q1 (All 16 wks) | Delivered orders after cleaning | `get_business_question` (`q=1`) | `316,981` delivered orders |
| Night vs Day | Compare night and day profitability | `compare_night_day`, `get_unit_economics` | Night CM `-₹21.52/order`, Day CM `+₹97.17/order` |
| City Economics | Why is Hyderabad losing money at night? | `compare_cities`, `get_unit_economics` | Hyderabad Night CM `-₹52.14/order` (worst city) |
| Experiment | Is free delivery generating profitable growth? | `get_experiment_results` | `+14.86%` frequency lift (`0.7467` vs `0.6501`), variable CM/user `-₹12.48` (`p = 0.0001`), CM/order `-₹24.73` |
| Customer Overlap | Do night customers also order during the day? | `get_customer_intelligence` | `3.4391` vs `3.4373` daytime orders/user (observational only) |
| Forecast | Four-week historical forecast | `get_forecast` | `14,152` orders (`2026-11-23` to `2026-12-20`), cutoff `2026-11-22`, WAPE `3.66%` |
| Scenario | Rider costs increase by 10% | `run_scenario_analysis` | Hypothetical sensitivity leaving observed warehouse metrics unchanged |

---

## 3. Security, Provider Fallback & Verification Matrix

- **Automated Backend Regression Suite (`pytest -v` across Phases 0–7):** `54 passed, 0 failed in 197.25s (0:03:17)` — including all `26` test items in `backend/tests/test_assistant_phase7.py` covering all 12 analytical intents, `clarification_needed`, `unsupported` security/PII/secret/XSS/out-of-domain blocks, Pydantic `extra="forbid"` allowlist enforcement, exact numerical ties (`316,981`, `-₹52.14`, `+14.86%`, `-₹12.48`, `3.4391` vs `3.4373`, `14,152` forecast, `340,249` / `3,702` / `102,224` data quality), hypothetical `run_scenario_analysis`, multi-turn Q8 SQL follow-up, feedback logging, and mocked LLM provider resilience (`llm_enhanced`, `deterministic_guardrail_rejected_unverified_numbers`, `deterministic_fallback_disallowed_tool`, `deterministic_fallback_provider_error`).
- **Frontend Static Verification (`zippto-night-owl/frontend/`):**
  - `npm run lint` (`oxlint` across 33 files): `0 warnings, 0 errors` (`65ms`)
  - `npx tsc -b && npm run build`: exited `0`, Vite production bundle built in `1.30s`
- **Live Browser E2E Verification (Headless Chrome CDP `1440×900` Desktop & `390×844` Mobile):**
  - `GET /api/assistant/status` -> `analytics_source="local_sqlite_test_db"`, `database="disconnected"`, `provider_mode="deterministic_tools_only"`, `tool_count=11`
  - `GET /api/assistant/suggestions` -> `10` categorized prompts
  - Live UI checks: `forecast_cutoff_visible=True`, `assistant_empty_loaded=True`, `hyderabad_grounded=True` (`-₹52.14/order`, 2 charts, 2 citations), `q8_sql_revealed=True`, `feedback_recorded_ui=True`, `mobile_horizontal_overflow=False`, `js_exceptions=[]` (0 console/page errors).
  - Visual screenshots saved in `analytics/reports/ui_screenshots/` (`16_forecasting_updated_desktop.png` through `20_assistant_mobile.png`).
