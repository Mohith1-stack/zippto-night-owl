# Zippto Night Owl — 4-Week Night Demand Forecast Summary (Phase 6)

- **Status:** Historical baseline projection generated as of training cutoff `2026-11-22` (not an upcoming future forecast).
- **Model Version:** `zippto-night-forecast-v1.0` (`Model A: Seasonal Naive (Lag-7)`)
- **Training Cutoff:** `2026-09-28` to `2026-11-22` (`56` days)
- **Historical Projection Horizon:** `2026-11-23` to `2026-12-20` (`28` days)
- **28-Day Total Expected Night Demand (Baseline):** `14,152` orders (exact: `14,152.00`)
- **Expected Weekly Demand:** `3,538.00` orders/week
- **Average Daily Demand:** `505.43` orders/day
- **Backtest Accuracy (Aggregate):** MAE `18.64`, RMSE `24.96`, WAPE `3.65%`, MASE `0.707`
- **Simulated Path Cumulative Intervals (across 4,000 full 28-day simulated paths):** 80% `[13,974.0, 14,329.0]` · 95% `[13,873.0, 14,423.0]`

## Weekly Forecast Breakdown
| Forecast Week | Period | Point Forecast (Exact) | Rounded | Simulated Path 80% PI | Simulated Path 95% PI |
| ---: | --- | ---: | ---: | --- | --- |
| Week +1 | 2026-11-23 to 2026-11-29 | 3,538.00 | 3,538 | [3,451.0, 3,631.0] | [3,404.0, 3,681.0] |
| Week +2 | 2026-11-30 to 2026-12-06 | 3,538.00 | 3,538 | [3,447.0, 3,623.0] | [3,403.0, 3,676.0] |
| Week +3 | 2026-12-07 to 2026-12-13 | 3,538.00 | 3,538 | [3,445.0, 3,631.0] | [3,403.0, 3,678.0] |
| Week +4 | 2026-12-14 to 2026-12-20 | 3,538.00 | 3,538 | [3,448.0, 3,625.0] | [3,402.0, 3,678.0] |

## 28-Day City-Wise Forecast Breakdown
| City | 28-Day Point Forecast | Rounded | Avg Daily | Share % | Simulated Path 80% PI | Simulated Path 95% PI |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Bengaluru | 4,892.00 | 4,892 | 174.71 | 34.57% | [4,783.0, 4,999.0] | [4,717.0, 5,057.0] |
| Mumbai | 4,444.00 | 4,444 | 158.71 | 31.40% | [4,345.0, 4,542.0] | [4,292.0, 4,595.0] |
| Gurugram | 2,476.00 | 2,476 | 88.43 | 17.50% | [2,412.0, 2,540.0] | [2,383.0, 2,576.0] |
| Hyderabad | 2,340.00 | 2,340 | 83.57 | 16.53% | [2,266.0, 2,415.0] | [2,227.0, 2,455.0] |

**City-to-Total Reconciliation:** `True` (Demand volume projection only; does not predict unit economics or profitability).