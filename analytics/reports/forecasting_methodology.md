# Zippto Night Owl — Demand Forecasting Methodology (Phase 6)

## 1. Target & Data Construction
- **Target:** Daily delivered night order count (`00:00-03:59 Asia/Kolkata`, `status = 'DELIVERED'`, `is_test = FALSE`) per city (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) and company total (`sum of 4 cities`).
- **Training Period:** `2026-09-28` to `2026-11-22` (`56` calendar days / 8 weeks). Pre-launch dates prior to `2026-09-28` are strictly excluded.
- **Forecast Horizon:** Next `28` calendar days (`2026-11-23` to `2026-12-20`).

## 2. Exploratory Time-Series Diagnostics
| Scope | Days | Total Orders | Mean Daily | Std Dev | Var/Mean Dispersion | Zero Days | Lag-1 ACF | Lag-7 ACF | Linear Slope / Day (p) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ALL | 56 | 29,343 | 523.98 | 30.57 | 1.784 | 0 | 0.173 | 0.210 | -1.0385 (p=0.000) |
| Bengaluru | 56 | 10,070 | 179.82 | 16.60 | 1.532 | 0 | 0.095 | 0.096 | -0.4861 (p=0.000) |
| Gurugram | 56 | 5,239 | 93.55 | 7.40 | 0.585 | 0 | -0.122 | 0.065 | -0.0909 (p=0.139) |
| Hyderabad | 56 | 5,061 | 90.38 | 11.49 | 1.460 | 0 | -0.094 | 0.152 | -0.2447 (p=0.009) |
| Mumbai | 56 | 8,973 | 160.23 | 14.75 | 1.358 | 0 | 0.143 | 0.178 | -0.2168 (p=0.075) |

## 3. Candidate Models & Rolling-Origin Backtesting
- **Backtesting Setup:** Chronological rolling-origin splits (`min_train = 28 days`, `horizon = 7 days`, `4 weekly folds`). Zero temporal leakage.

| Model | Scope | Eval Pts | MAE | RMSE | WAPE % | MASE | Bias | 80% PI Cov | 95% PI Cov |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Model A: Seasonal Naive (Lag-7) | ALL | 28 | 18.643 | 24.959 | 3.655% | 0.707 | +0.786 | 78.6% | 92.9% |
| Model D: Negative Binomial GLM (DoW + Trend) | ALL | 28 | 22.003 | 26.022 | 4.314% | 0.834 | -15.523 | 71.4% | 96.4% |
| Model C: Poisson GLM (DoW + Trend) | ALL | 28 | 22.053 | 26.068 | 4.324% | 0.836 | -15.610 | 71.4% | 92.9% |
| Model B: Day-of-Week Mean Baseline | ALL | 28 | 23.201 | 29.494 | 4.549% | 0.880 | +21.383 | 75.0% | 92.9% |

## 4. Selected Model & Interval Methodology
- **Selected Model:** `Model A: Seasonal Naive (Lag-7)` (`zippto-night-forecast-v1.0`).
- **Rationale:** Selected Model A: Seasonal Naive (Lag-7) based on lowest out-of-sample rolling-origin WAPE (3.65% vs dow_baseline (4.55%), poisson_glm (4.32%), negbin_glm (4.31%)) and MAE (18.64).
- **Prediction Intervals:** Simulated `4,000` coherent daily predictive count draws per city using Gamma-Poisson (Negative Binomial overdispersion `Var > Mean`) / Poisson draws calibrated to each city's residual dispersion, summed across all 4 cities per draw so company intervals respect city additivity and stay strictly nonnegative.

## 5. Assumptions & Limitations
- Historical forecast projection generated using cutoff date 2026-11-22 (horizon 2026-11-23 to 2026-12-20); not an upcoming live forecast unless refreshed with newer observations.
- Baseline operational projection assuming historical fee & promo mix persists.
- Assumes historical post-launch allocation (~50% free_delivery / ~50% control) and ₹25 base fee policy remain unchanged.
- Assumes 00:00–03:59 Asia/Kolkata operating hours and the 16 night-enabled stores remain unchanged.
- Assumes no external supply shocks, weather disruptions, or unannounced promotional campaigns.
- Predicts order demand volume only; does not forecast unit margin or store profitability.
- **Limitation:** Short history: only 56 post-launch days (8 weeks) exist after 2026-09-28; seasonal cycles beyond 7 days cannot be learned.
- **Limitation:** 80%/95% cumulative intervals are derived from quantiles of complete simulated multi-day paths rather than naive sums of daily bounds.
- **Limitation:** Experiment novelty decay in treatment cohorts creates mild downward drift risk if fee subsidies expire.