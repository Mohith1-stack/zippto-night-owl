# Zippto Night Owl — Consolidated Submission Package

**Submission Date:** 2026-12-26  
**Public Hosting / Repository Status:** Prepared for public GitHub (`zippto-night-owl`), Vercel frontend, and Render backend + Managed PostgreSQL (`docs/deployment_guide.md`). Live public URLs remain pending user GitHub/Vercel/Render authentication and provisioning—no fabricated links are listed.  
**Production Database Status:** Strict PostgreSQL 18 configuration active in `APP_ENV=production` (`SQLite` fallback disabled). Automated local verification runs against reconciled `local_sqlite_test_db` because local PostgreSQL password authentication is pending.  
**Ask Zippto AI Provider Mode:** `AI_PROVIDER=none` (`deterministic_tools_only` — all 11 allowlisted analytical tools operational without external LLM inference).

## Key Verified Findings
- **Night Profitability:** `-₹21.52/order` (`-₹631,513.43` total across `29,343` orders) vs `+₹97.17/order` (`+₹14,030,313.76`) daytime; worst city per order is **Hyderabad (`-₹52.14/order`)** and worst total loss is **Gurugram (`-₹265,379.95`)**.
- **Free-Delivery Experiment:** `+14.86%` frequency lift (`0.7467` vs `0.6501`, `p = 0.0001`), flat conversion (`+0.35 pp`, `p = 0.3773`), **`-₹12.48` variable CM/assigned user** (`p = 0.0004`), and Week 8 novelty decay to `-0.03%` (`p = 0.994`).
- **Retention & Demand:** `85.72%` (`7,687 / 8,968`) night repeat rate; historical 28-day forecast `14,152` orders (`cutoff 2026-11-22`, 95% path PI `[13,873.0, 14,423.0]`).

## Package Contents
- `Zippto_Night_Owl_Final_Report.pdf` & `CFO_Decision_Memo.pdf` (1-page A4 brief)
- `CFO_Decision_Memo.md`, `12_Questions_Answers.md/.csv`, `Data_Quality_Report.md`, `Unit_Economics_Report.md`, `Experiment_Analysis.md`, `AI_Judgment_Report.md`, `Forecasting_Report.md`

## Dataset Reproducibility & Verification Commands
```powershell
python scripts/download_dataset.py
cd backend
python -m pytest -v
python scripts/generate_final_report.py
python scripts/security_and_secrets_scan.py
```
