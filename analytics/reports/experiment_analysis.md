# Zippto Night Owl — Experiment Analysis Report (Phase 4)

*Execution Engine:* `local_sqlite_test_db (postgresql_pending)` | *Observation Window:* `2026-09-28` to `2026-11-22` (8 weeks / 56 nights)

## 1. Executive Summary
Waiving the INR 25 night delivery fee increased delivered night orders per assigned user by **+14.86%** (`0.7467` vs `0.6501`, diff `+0.0966`, 95% CI `[+0.0671, +0.1265]`, permutation $p = 9.9990e-05$). However, it **failed to expand new-buyer conversion** (`+0.35 pp`, $p = 0.3773$), **decayed to zero lift by Week 8 (`-0.03%`)**, and **destroyed INR 12.48 of variable contribution margin per assigned user** (`INR 27.82` vs `INR 40.30`, Holm $p = 3.9996e-04$).

## 2. Experimental Design & Randomization Assessment
- Assigned users: `21,098` `free_delivery` (`50.23%`) vs `20,902` `control` (`49.77%`), SRM binomial $p = 0.3413$, city $\chi^2\ p = 0.4925$, `0` duplicate assignments.
- All baseline SMDs satisfy `|SMD| < 0.03` (including `signup_days` `SMD = -0.0255`, $p = 0.0088$; pre-orders `SMD = -0.0022`, $p = 0.8257$; pre-GMV `SMD = -0.0061`, $p = 0.5337$).
- See [randomization_audit.md](randomization_audit.md) and `charts/01_baseline_balance_smd.png`.

## 3. Core Outcomes, Effect Sizes, CIs, P-Values & Holm-Bonferroni Correction

| Outcome | Control | Free Delivery | Abs Diff [95% CI] | Rel Lift | Raw p-value | Holm Adj p |
|---|---:|---:|---|---:|---:|---:|
| **Night Orders / User (Primary)** | 0.6501 | 0.7467 | **+0.0966** `[+0.0671, +0.1265]` | +14.86% | 9.9990e-05 | Primary |
| **Night Conversion Rate** | 21.18% | 21.53% | +0.35 pp `[-0.43, +1.14]` | +1.67% | 0.3773 | 0.3773 |
| **ITT Gross Night GMV / User (INR)** | 308.51 | 355.09 | +46.57 `[+32.14, +61.48]` | +15.10% | 9.9990e-05 | 3.9996e-04 |
| **Variable CM / User (INR)** | 40.30 | 27.82 | **-12.48** `[-14.14, -10.78]` | -30.96% | 9.9990e-05 | 3.9996e-04 |
| **Conditional Night AOV (INR, desc.)** | 474.54 | 475.54 | +0.99 `[-4.26, +6.10]` | +0.21% | 0.7091 | Descriptive |
| **Variable CM / Order (INR, desc.)** | 61.99 | 37.26 | -24.73 `[-25.87, -23.61]` | -39.89% | — | Descriptive |

## 4. Financial & Margin Comparison (Shared Store Costs Not Double-Counted)

| Metric | Control | Free Delivery | Company Night Total |
|---|---:|---:|---:|
| Assigned Users | 20,902 | 21,098 | 42,000 |
| Delivered Night Orders | 13,589 | 15,754 | 29,343 |
| Gross GMV (INR) | 6,448,561.05 | 7,491,593.21 | 13,940,154.26 |
| Goods Margin 22% (INR) | 1,385,877.99 | 1,610,978.58 | 2,996,856.57 |
| Delivery Fee Revenue (INR) | 339,725.00 | 0.00 | 339,725.00 |
| Rider + Packaging Costs (INR) | 883,285.00 | 1,024,010.00 | 1,907,295.00 |
| **Variable CM (Before Store Cost, INR)** | **842,317.99** | **586,968.58** | **1,429,286.57** |
| **Variable CM / Assigned User (INR)** | **+40.30** | **+27.82** | — |
| **Variable CM / Order (INR)** | **+61.99** | **+37.26** | — |
| *Descriptive Store Cost Share (INR)* | *955,309.47* | *1,105,490.53* | *2,060,800.00* |
| *Company Fully Loaded Night CM (INR)* | — | — | **-631,513.43** |

## 5. Treatment Compliance & Robustness
- **Delivery Fee Compliance:** `100.0%` (`15,754 / 15,754` treatment orders had `INR 0.00` fee; `13,589 / 13,589` control orders paid `INR 25.00`; `0` violations).
- **Promo Contamination Check:** `NIGHT15` used on `18.01%` of treatment vs `18.25%` of control night orders.
- **Outlier & Model Robustness:** Poisson IRR = `1.1485` ($p = 1.5100e-10$); HC3 covariate-adjusted OLS diff = `+0.0968` ($p = 1.5003e-10$); 99th-pct Winsorized diff = `+0.0934` ($p = 3.4760e-10$); excluding top-1% GMV spenders diff = `+0.0660` ($p = 2.2453e-06$).

## 6. Novelty Effect & Limitations
- Joint Wald test of `Treatment × Week` interactions: $F = 67.2623$, $p = 5.2718e-12$; linear weekly decay slope = `-0.0034` ($p = 5.3677e-14$). See [novelty_analysis.md](novelty_analysis.md).
- **Limitations:** (1) Customer-level randomization within shared dark stores could theoretically cause minor rider-capacity congestion, though night SLA remained >80%. (2) 8-week duration cannot observe behavior after fee reinstatement.

## 7. AI Judgment Evidence (Phase 4)
- **Where AI Assisted:** Vectorized 10,000-resample NumPy bootstrap & permutation engines, cluster-robust 336,000-row panel regression matrices, and Newcombe Wilson proportion CIs.
- **Independent Verification:** Reconciled all bootstrap/permutation outputs against analytical Welch t-tests, Poisson GLMs, and HC3 covariate-adjusted OLS; verified 100% compliance and zero-order user denominators.
- **Error Identified & Corrected:** An initial draft summary sentence accidentally referenced `variable_cm_per_assigned_user` in place of `orders_per_user`; caught during verification and corrected so primary order-rate metrics and margin metrics remain strictly separated. Also ensured shared fixed store costs are excluded from causal group-diff tests and counted once at company level.
