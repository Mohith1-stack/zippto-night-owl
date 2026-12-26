# Zippto Night Owl — Late-Night Delivery Intelligence Platform

## 1. Project Overview
**Zippto Night Owl** is an end-to-end Data Analytics, Experimentation, Forecasting, and Full-Stack Business Intelligence platform built to settle an executive dispute at Zippto (a 10-minute grocery app): **are midnight-to-4 AM orders generating profitable growth, or are they burning cash?**

---

## 2. Business Problem
Eight weeks ago (`2026-09-28 IST`), Zippto launched `00:00–04:00 IST` delivery across four cities and ran a randomized free-delivery experiment waiving the `₹25` delivery fee for half of users (`21,098` `free_delivery` vs `20,902` `control`). Finance flagged heavy cash burn (`₹2,300/store-night` staffing + `₹58/order` rider premiums + waived fees), while Growth argued free delivery builds durable late-night habits.

---

## 3. Main Business Findings
- **Night Operations Currently Lose `-₹21.52/order` (`-₹631,513.43` total across `29,343` orders)** vs **`+₹97.17/order` (`+₹14,030,313.76`)** during daytime (`06:00–23:59 IST`).
- **Pre-Fixed Variable Margin Is Positive (`+₹48.71/order`) & Losses Are City-Concentrated:** Bengaluru (`-₹1.77/order`) and Mumbai (`-₹9.41/order`) sit near breakeven, whereas **Hyderabad (`-₹52.14/order`, worst per-order loss)** and **Gurugram (`-₹50.65/order`, worst total loss `-₹265,379.95`)** suffer from low night order dilution over `₹2,300/store-night` fixed overhead (`₹2,060,800.00` total).
- **Blanket Free Delivery Destroyed Margin & Failed Habit Formation:** Frequency rose `+14.86%` (`0.7467` vs `0.6501`, `p = 0.0001`), but new-buyer conversion stayed flat (`+0.35 pp`, `p = 0.3773`), variable CM fell **`-₹12.48/assigned user`** (`p = 0.0004`), and weekly lift decayed from `+36.57%` in Week 1 to **`-0.03%` (zero lift, `p = 0.994`) in Week 8**.
- **Strong Organic Night Retention Exists Without Daytime Halo:** `85.72%` (`7,687 / 8,968`) of night buyers placed `>= 2` night orders (`80.31%` on-time SLA), yet night buyers purchase at virtually identical daytime frequency (`3.4391` vs `3.4373` orders/user).
- **CFO Decision:** Stop blanket free delivery immediately (`Wk 9+`); run controlled 30–60 day pilots on MOV waivers (`₹500+`/`₹650+`), rider batching (`₹50` target), and Hyderabad/Gurugram dark-store consolidation (`4 -> 2` stores or `00:00–02:00` hours) rather than shutting down all night operations blindly.

---

## 4. Technology Stack
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Recharts, React Router, Axios (`frontend/`)
- **Backend:** Python 3.11, FastAPI, Pydantic Settings, SQLAlchemy, Pandas, NumPy, SciPy, statsmodels (`backend/`)
- **Database:** PostgreSQL 18 schema & SQL analytical views (`analytics/sql/`, local SQLite fallback strictly dev/test only)
- **Reports & PDFs:** FPDF2 + Matplotlib reproducible pipeline (`backend/scripts/generate_final_report.py`)
- **Hosting Configs:** Vercel (`frontend/vercel.json`), Render (`render.yaml`), GitHub Actions (`.github/workflows/ci.yml`)

---

## 5. System Architecture
```text
+-----------------------+      HTTPS + CORS       +----------------------------+
| React + Recharts UI   | ----------------------> | FastAPI Hardened Backend   |
| (9 Analytical Views)  |   GET/POST /api/*       | Rate Limits & Size Guards  |
+-----------------------+                         +-------------+--------------+
                                                                |
          +-----------------------------------------------------+--------------------+
          v                                                                          v
+-----------------------------------+                            +-----------------------------+
| Verified Analytics & ML Engine    |                            | Ask Zippto AI (5 Layers)    |
| Unit Econ | A/B | Cohorts | Lag-7 |                            | 11 Allowlisted Tools +      |
+-----------------+-----------------+                            | Numeric Grounding Verifier  |
                  |                                              +--------------+--------------+
                  v                                                             |
        +-----------------------------------------------------------------------+
        | Relational Warehouse (PostgreSQL 18 Prod / SQLite Dev Fallback)       |
        | raw_orders -> fact_orders (325,642) + fact_refunds + store_night_costs|
        +-----------------------------------------------------------------------+
```

---

## 6. Dashboard Sections & Screenshots
1. **Executive Overview** (`analytics/reports/ui_screenshots/01_overview_desktop.png`) — KPIs, Night vs Day margin bridge, daily/weekly trends.
2. **City Performance** (`analytics/reports/ui_screenshots/02_cities_desktop.png`) — 4-city net GMV, night losses, and drill-downs.
3. **Night vs Day** (`analytics/reports/ui_screenshots/03_night_day_desktop.png`) — 24-hour demand, AOV, SLA, and refund profiles around `00:00–04:00 IST`.
4. **Unit Economics** (`analytics/reports/ui_screenshots/04_unit_economics_desktop.png`) — Indian-formatted P&L waterfall from GMV to contribution margin.
5. **Experiment Analysis** (`analytics/reports/ui_screenshots/05_experiments_desktop.png`) — SRM/SMD balance, ITT vs conditional outcomes, Holm CIs, 8-week novelty decay.
6. **Customer Behaviour** (`analytics/reports/ui_screenshots/11_customers_phase6_desktop.png`) — Night/day overlap, behavioral segments, RFM, eligibility-masked cohorts.
7. **Forecasting** (`analytics/reports/ui_screenshots/16_forecasting_updated_desktop.png`) — Historical 28-day projection (`cutoff 2026-11-22`) with path-based 80%/95% PIs.
8. **Ask Zippto AI** (`analytics/reports/ui_screenshots/18_assistant_chat_desktop.png`) — Tool-grounded natural-language BI chat with inline charts and SQL inspection.
9. **Reports & Data Quality** (`analytics/reports/ui_screenshots/07_reports_quality_desktop.png`) — Cleaning funnel (`340,249 -> 316,981`) and embedded reports.

---

## 7. Analytical Methodologies
- **Data Quality (M1):** Removed `3,702` duplicate `order_id`s after normalizing `102,224` explicit UTC `legacy_pos` timestamps to `Asia/Kolkata` and `102,359` city variants to 4 canonical cities; excluded `900` unique QA test orders, separated `10,005` refunds into `fact_refunds`, and retained `8,661` cancelled orders outside delivered KPIs.
- **Contribution Margin (M2):** `Net Revenue = 0.22 × (GMV - Discount) + Delivery Fee`; subtracts hourly rider costs (`₹58` `00–03h`, `₹42` `04–05h`/`22–23h`, `₹34` `06–21h`), `₹7` packaging, and `₹2,300` per night-enabled store-night (`896` store-nights = `₹2,060,800.00`, zero double-counting).
- **Experimentation (M4):** ITT across all `42,000` users (`SRM p = 0.3413`), `10,000`-resample customer bootstraps, Holm-Bonferroni correction, `Treatment × Week` Wald test (`p = 5.27e-12`).
- **Forecasting (Phase 6/7):** Chronological 4-fold rolling-origin backtesting selected **Seasonal Naive (Lag-7, WAPE `3.66%`)**; cumulative intervals use quantiles across `4,000` full simulated 28-day trajectories.

---

## 8. Project Structure
```text
zippto-night-owl/
├── .github/workflows/ci.yml   # GitHub Actions backend & frontend CI
├── .env.example               # Environment variables template
├── docker-compose.yml         # Local PostgreSQL service definition
├── render.yaml                # Render FastAPI + Managed PostgreSQL config
├── scripts/download_dataset.py# Reproducible CloudFront dataset downloader
├── analytics/
│   ├── sql/                   # 00_create_app_user.sql + q01..q12 SQL files
│   └── reports/               # Final Report PDF, CFO Memo PDF, CSVs & charts
├── backend/
│   ├── app/                   # FastAPI routers, services, ORM models, hardening
│   ├── scripts/               # run_phase1..4, deploy_postgres.py, generate_final_report.py
│   └── tests/                 # Automated pytest suite (Phases 0-9)
├── docs/                      # Architecture, Data Quality, Schema, AI Audit docs
├── frontend/                  # React 19 + Vite + TypeScript + vercel.json
└── submission/                # 11 consolidated submission deliverables
```

---

## 9. Local Setup, Dataset Acquisition & Execution

### Prerequisites
- Python `3.11+`, Node.js `20+`, PostgreSQL `16+` (or Docker Desktop)

### Steps
1. **Download Public Dataset (`data/raw/`):**
   ```bash
   python scripts/download_dataset.py
   ```
2. **Environment Setup:**
   ```bash
   cp .env.example .env
   # Set DATABASE_URL in .env; for offline dev SQLite test warehouse, set ALLOW_SQLITE_FALLBACK=true
   ```
3. **Database Migration & Initial Load (PostgreSQL):**
   ```bash
   cd backend
   pip install -r requirements.txt
   python scripts/run_phase1.py
   python scripts/deploy_postgres.py
   ```
4. **Start Backend & Frontend:**
   ```bash
   # Terminal 1 (Backend)
   cd backend && uvicorn app.main:app --reload --port 8000

   # Terminal 2 (Frontend)
   cd frontend && npm install && npm run dev
   ```
5. **Run Verification & Regenerate PDFs:**
   ```bash
   cd backend && python -m pytest -v
   python scripts/generate_final_report.py
   cd ../frontend && npm run lint && npx tsc -b && npm run build
   ```

---

## 10. Deployment Links & Important Limitations
- **Public GitHub / Dashboard / PDF URLs:** Pending external repository push and Vercel/Render account deployment (`docs/deployment_guide.md` provides exact setup steps). No synthetic placeholder URLs are included.
- **Database Status:** In `APP_ENV=production`, SQLite fallback is strictly disabled and `/api/ready` requires live PostgreSQL 18 connectivity (`DATABASE_URL`). Locally without `.env` PostgreSQL credentials, development/test suites execute against the reconciled local SQLite warehouse (`local_sqlite_test_db`).
- **Ask Zippto AI:** Defaults to `AI_PROVIDER=none` (`deterministic_tools_only`), executing all 11 allowlisted tools with zero unverified LLM inference.
- **Analytical Scope:** Historical post-launch window spans `56` nights (`2026-09-28` to `2026-11-22`); forecasting represents a historical projection as of `2026-11-22`, and pilot scenarios (`₹650` MOV, `4 -> 2` store reduction, `₹46–₹50` rider costs) remain unverified hypotheses pending live field tests.
