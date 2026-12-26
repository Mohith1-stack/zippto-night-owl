# Zippto Night Owl — Customer Intelligence Report (Phase 6)

## 1. Population & Metric Definitions
- **Observation Window:** Post-launch `2026-09-28` onward (`Night = 00:00-03:59 IST`, `Day = 04:00-23:59 IST`).
- **Total Customer Universe:** `42,000` assigned users (preserving zero-order customers).
- **Causal Caveat:** Night customers self-select into night ordering; overlap metrics are descriptive correlations rather than causal impacts of night delivery on daytime ordering.

## 2. Do Night Customers Order More During the Day Too?
| Group | Customers | Share % | Daytime Active | Daytime Conv % | Day Orders / User | Day GMV / User (INR) | Day AOV (INR) | Day Repeat % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Night Customers (>=1 Night Order) | 8,968 | 21.35% | 7,740 | 86.31% | 3.4391 | 1976.54 | 574.72 | 80.41% |
| Non-Night Customers (0 Night Orders) | 33,032 | 78.65% | 28,612 | 86.62% | 3.4373 | 1978.02 | 575.46 | 80.14% |

- **Observation:** Night customers (`8,968`) averaged `3.4391` daytime orders/user (daytime conversion `86.31%`) vs `3.4373` daytime orders/user (`86.62%` conversion) among non-night customers.

## 3. Behavioural Customer Segmentation
- **Empirical High-Frequency Night Threshold:** `>= 6` night orders (90th percentile of active night buyers: `P25=2.0`, `P50=3.0`, `P75=4.0`, `P90=6.0`, `Max=11.0`).

| Group Type | Segment | Customers | Share % | Delivered Orders | Gross GMV (INR) | Net GMV (INR) | AOV (INR) | Orders/User | Var CM Before Store Fixed (INR) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Channel Partition (Mutually Exclusive) | Night-only customers | 1,228 | 2.92% | 4,013 | 1,891,266.02 | 1,837,996.19 | 471.28 | 3.2679 | 191,534.04 |
| Channel Partition (Mutually Exclusive) | Day-only customers | 28,612 | 68.12% | 113,541 | 65,337,998.50 | 64,163,630.11 | 575.46 | 3.9683 | 11,036,060.49 |
| Channel Partition (Mutually Exclusive) | Night-and-day customers | 7,740 | 18.43% | 56,172 | 29,774,540.92 | 29,119,398.11 | 530.06 | 7.2574 | 4,232,005.81 |
| Channel Partition (Mutually Exclusive) | No delivered purchases | 4,420 | 10.52% | 0 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.00 |
| Night Frequency Depth | One-time night customers (=1) | 1,281 | 3.05% | 5,669 | 3,117,226.25 | 3,053,589.23 | 549.87 | 4.4254 | 489,411.97 |
| Night Frequency Depth | Repeat night customers (>=2) | 7,687 | 18.30% | 54,516 | 28,548,580.69 | 27,903,805.07 | 523.67 | 7.0920 | 3,934,127.87 |
| Night Frequency Depth | High-frequency night customers (>=6, >=P90) | 925 | 2.20% | 9,429 | 4,807,340.63 | 4,683,750.52 | 509.85 | 10.1935 | 607,977.48 |

## 4. Supplementary Empirical RFM Segmentation
- **As-Of Date:** `2026-11-22` across `37,580` active post-launch buyers (`4,420` zero-order users excluded from buyer quintiles).
- **Derived Quintile Edges:** Recency days `[0.0, 2.0, 6.0, 12.0, 23.0, 55.0]`, Frequency `[1.0, 2.0, 3.0, 5.0, 7.0, 30.0]`, Monetary INR `[74.6, 948.25, 1698.78, 2592.06, 3954.04, 19610.53]`.

| RFM Segment | Rule | Buyers | Share % | Avg Recency (d) | Avg Freq | Avg Monetary (INR) | Night Buyer % |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Champions | R >= 4 & F >= 4 & M >= 4 | 8,210 | 21.85% | 2.32 | 8.66 | 4,886.34 | 41.47% |
| Loyal Customers | F >= 4 & R >= 3 (excluding Champions) | 4,250 | 11.31% | 7.48 | 6.99 | 3,742.47 | 42.14% |
| Potential Loyalists | R >= 4 & F in {2,3} (or R>=4 & F>=4 & M<4) | 4,806 | 12.79% | 2.71 | 3.34 | 1,870.03 | 18.56% |
| Recent Customers | R >= 4 & F == 1 | 1,157 | 3.08% | 2.96 | 1.35 | 775.73 | 6.22% |
| At Risk | R <= 2 & F >= 3 | 5,501 | 14.64% | 19.86 | 5.02 | 2,797.75 | 28.38% |
| Hibernating | Remaining low-recency / low-frequency active buyers | 13,656 | 36.34% | 23.29 | 2.02 | 1,150.13 | 9.13% |

## 5. Weekly Night Cohort Retention (Eligibility-Aware)
- Evaluated strictly for eligible horizons (`cohort_week + offset <= Week 16`); incomplete future periods are never marked as churn.

| Cohort Week | Week Start | Cohort Size | Wk 1 Retention % | Wk 2 Retention % | Repeat Buyers (>=2) | Repeat Purchase % | Reactivated Users |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Week 9 | 2026-09-28 | 3,191 | 34.0% | 33.2% | 3,037 | 95.2% | 2,774 |
| Week 10 | 2026-10-05 | 2,042 | 31.7% | 32.8% | 1,889 | 92.5% | 1,681 |
| Week 11 | 2026-10-12 | 1,393 | 31.2% | 30.2% | 1,210 | 86.9% | 999 |
| Week 12 | 2026-10-19 | 870 | 33.2% | 31.5% | 703 | 80.8% | 501 |
| Week 13 | 2026-10-26 | 602 | 31.1% | 32.2% | 439 | 72.9% | 264 |
| Week 14 | 2026-11-02 | 406 | 32.8% | 27.3% | 254 | 62.6% | 70 |
| Week 15 | 2026-11-09 | 289 | 32.5% | Not Eligible | 129 | 44.6% | 0 |
| Week 16 | 2026-11-16 | 175 | Not Eligible | Not Eligible | 26 | 14.9% | 0 |