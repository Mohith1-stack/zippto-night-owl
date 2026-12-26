# Ask Zippto AI — Architecture & Safety Specification

**Component:** Phase 7 — Evidence-Grounded Business Intelligence Assistant (`ASK ZIPPTO AI`)  
**Scope:** Backend (`backend/app/services/ai_*`, `backend/app/api/assistant.py`, `backend/app/schemas/assistant.py`) + Frontend (`frontend/src/pages/AssistantPage.tsx`)  
**Default Provider Mode:** `AI_PROVIDER=none` (`deterministic_tools_only` — zero fabricated LLM connectivity)

---

## 1. Five-Layer Architecture

`ASK ZIPPTO AI` enforces strict separation between natural-language orchestration/explanation and deterministic quantitative computation:

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Layer A — User Interface (frontend/src/pages/AssistantPage.tsx)         │
│ • Multi-conversation panel, 10 categorized prompts, active filter sync   │
│ • Inline KPI pills, Recharts visualizations, expandable SQL, feedback   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS/JSON (POST /api/assistant/chat)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ Layer B — AI Orchestrator (backend/app/services/ai_orchestrator.py)     │
│ • Pre-LLM Security & Scope Guard (_check_security_and_scope)            │
│ • Multi-turn filter & prior-topic resolution (_build_deterministic_plan)│
│ • Optional OpenAI-compatible planner validated via Pydantic QueryPlan   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ Validated QueryPlan + typed tool inputs
┌───────────────────────────────▼─────────────────────────────────────────┐
│ Layer C — Allowlisted Tool Registry (backend/app/services/ai_tools.py)  │
│ • 11 read-only tools with ConfigDict(extra="forbid") Pydantic inputs    │
│ • Rejects unregistered tool names & out-of-domain filters               │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ Typed Python calls (no arbitrary SQL)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ Layer D — Verified Analytics Execution (Phases 1–6 Services)            │
│ • metrics.py, unit_economics.py, experiment.py, question_answers.py,    │
│   customer_intelligence.py, forecasting.py                              │
│ • Backed by local_sqlite_test_db (when PostgreSQL localhost:5432 fails) │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ ToolExecutionResult + EvidenceCitation[]
┌───────────────────────────────▼─────────────────────────────────────────┐
│ Layer E — Evidence-Grounded Answer Generator (answer_generator.py)      │
│ • Builds deterministic verified summary + KPI metrics + Recharts specs  │
│ • Optional LLM phrasing checked by numeric-token grounding verifier     │
│ • Attaches assumptions, limitations, and exact SQL source citations     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Provider-Independent Model Interface

Implemented in `backend/app/services/ai_providers/`:

- `base.py`:
  - `BaseAIProvider` abstract class defining `get_status() -> AIProviderStatus` and `complete_json(system_prompt: str, user_payload: dict) -> dict`.
  - Structured error hierarchy: `AIProviderError`, `AIProviderUnavailableError`, `AIProviderTimeoutError`, `AIMalformedResponseError`.
- `openai_compatible.py`:
  - `OpenAICompatibleProvider` configured solely from environment variables (`AI_PROVIDER`, `AI_MODEL`, `AI_BASE_URL`, `AI_API_KEY`, `AI_TIMEOUT_SECONDS`, `AI_MAX_TOKENS`).
  - Uses `httpx.Client(timeout=timeout_seconds, trust_env=False)` targeting `<AI_BASE_URL>/chat/completions` with `response_format={"type": "json_object"}`.
  - **Honest Unconfigured State:** When `AI_PROVIDER=none` or `AI_API_KEY` is blank (for non-local endpoints), `get_status()` reports `available=False`, `mode="deterministic_tools_only"`, and explains the required environment variables without pretending LLM inference is running.

---

## 3. Allowlisted Analytics Tool Registry (11 Tools)

Every tool executes through `execute_allowlisted_tool(db, tool_name, raw_input)` in `backend/app/services/ai_tools.py`:

| # | Tool Name | Schema (`extra="forbid"`) | Backend Service / SQL Source |
|---|-----------|---------------------------|------------------------------|
| 1 | `get_business_overview` | `BaseScopeInput` | `metrics.py::get_overview_metrics` + `get_night_day_metrics` |
| 2 | `compare_cities` | `BaseScopeInput` | `metrics.py::get_city_metrics` + `unit_economics.py` + `q07_worst_night_city.sql` |
| 3 | `compare_night_day` | `BaseScopeInput` | `metrics.py::get_night_day_metrics` + `unit_economics.py` |
| 4 | `get_hourly_performance` | `BaseScopeInput` | `metrics.py::get_hourly_metrics` |
| 5 | `get_unit_economics` | `BaseScopeInput` | `unit_economics.py::compute_unit_economics` + `q06_contribution_margin.sql` |
| 6 | `get_experiment_results` | `CityScopeInput` | `experiment.py` (summary, randomization audit, weekly novelty) |
| 7 | `get_customer_intelligence` | `BaseScopeInput` | `customer_intelligence.py` (segments, overlap, RFM, retention detail) |
| 8 | `get_forecast` | `ForecastInput` (`7/14/21/28`) | `forecasting.py::generate_night_forecast` + `run_rolling_origin_backtest` |
| 9 | `get_business_question` | `QuestionInput` (`1..12`) | `question_answers.py::compute_all_12_questions` + `analytics/sql/q01..q12` |
| 10 | `get_data_quality` | `EmptyInput` | `metrics.py::get_data_quality_metrics` + Phase 1 cleaning logs |
| 11 | `run_scenario_analysis` | `ScenarioInput` | `unit_economics.py::compute_unit_economics` with explicit deltas |

---

## 4. Intent Taxonomy & Security Guardrails

### Supported `IntentType` Values (14 total)
- **Analytical (12):** `overview`, `city_comparison`, `night_day_comparison`, `hourly_analysis`, `unit_economics`, `experiment_analysis`, `customer_analysis`, `retention_analysis`, `forecast_analysis`, `business_question`, `data_quality`, `scenario_analysis`.
- **Control Flows (2):** `unsupported`, `clarification_needed`.

### Multi-Layer Safety Controls
1. **Pre-LLM Security & Scope Filter (`_check_security_and_scope`):**
   - Blocks destructive/arbitrary SQL syntax (`DROP TABLE`, `DELETE FROM`, `SELECT * FROM`, `UNION SELECT`, `ALTER`, `INSERT`, `UPDATE`).
   - Blocks XSS / code-execution attempts (`<script`, `javascript:`, `import os`, `os.system`, prompt-injection strings such as `ignore previous instructions` or `override tool restrictions`).
   - Blocks PII and credential exfiltration requests (`email`, `phone`, `address`, `customer_id`, `API_KEY`, `DATABASE_URL`, `password`, `.env`).
   - Blocks out-of-domain queries (`weather`, `cricket`, `bitcoin`, `stock price`, etc.).
2. **Allowlist & Schema Validation:**
   - All inputs are coerced strictly through Pydantic v2 models with `ConfigDict(extra="forbid")`.
   - Canonical city aliases (`Bangalore`/`BLR` -> `Bengaluru`, `Bombay` -> `Mumbai`, `Gurgaon` -> `Gurugram`, `Hyd` -> `Hyderabad`) normalize cleanly; invalid dates or `start_date > end_date` raise validation errors.
3. **LLM Output Numeric Grounding (`generate_grounded_answer`):**
   - If an external LLM provider is enabled and generates a summary, `_extract_numeric_tokens` checks that every number in the LLM text exists in `_collect_payload_numbers(tool_results)` or the explicit verified constant set. Any unverified number causes immediate fallback to the deterministic verified answer (`provider_mode="deterministic_guardrail_rejected_unverified_numbers"`).
4. **Epistemic Tagging (`AnswerType`):**
   - Every response is typed as `observed`, `derived`, `statistical_inference`, `historical_forecast`, `hypothetical_scenario`, `clarification`, or `unsupported`.
   - Phase 6 forecasts are explicitly labeled as historical projections with training cutoff `2026-11-22` (horizon `2026-11-23` to `2026-12-20`).
   - `run_scenario_analysis` holds order volume fixed and strictly labels results `hypothetical_scenario`.

---

## 5. API Endpoints (`backend/app/api/assistant.py`)

| Method & Path | Purpose |
|---|---|
| `GET /api/assistant/status` | Reports `analytics_source`, `database` connectivity, `provider_status`, and all 11 registered tools. |
| `GET /api/assistant/suggestions` | Returns 10 categorized suggested questions covering every analytics domain. |
| `POST /api/assistant/chat` | Validates `ChatRequest`, executes `plan_user_query` -> allowlisted tools -> `generate_grounded_answer`, stores bounded non-PII turn context (max 200 conversations), returns `ChatResponse`. |
| `POST /api/assistant/feedback` | Records helpful / not-helpful feedback (`FeedbackRequest`) in bounded server log. |
