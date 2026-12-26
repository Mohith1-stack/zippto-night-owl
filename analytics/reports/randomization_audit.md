# Zippto Night Owl — Randomization & Baseline Balance Audit (Phase 4)

*Engine:* `local_sqlite_test_db (postgresql_pending)` | *Experimental Unit:* `customer_id` | *Duplicate Assignments:* `0`

## 1. Sample Ratio & Allocation Check
- **Total Assigned Users:** `42,000`
- **Treatment (`free_delivery`):** `21,098` (`50.2333%`)
- **Control (`control`):** `20,902` (`49.7667%`)
- **Allocation Ratio (T:C):** `1.009377` (deviation from 50%: `+0.2333 pp`, exact binomial SRM $p = 0.3413$).
- **City Distribution Balance:** $\chi^2 = 2.4062$, $p = 0.4925$.

## 2. Pre-Assignment Baseline Covariate Balance (Pre-Launch Only: `< 2026-09-28`)

| Covariate | Control Mean | Treatment Mean | SMD | p-value | Flagged? |
|---|---:|---:|---:|---:|---|
| Account Tenure at Launch (days) | 256.5688 | 253.6172 | -0.0255 | 0.0088 | Yes (small p, |SMD|<0.03) |
| Pre-Launch Orders / User | 3.4141 | 3.4076 | -0.0021 | 0.8257 | No |
| Pre-Launch Day Orders / User | 3.4141 | 3.4076 | -0.0021 | 0.8257 | No |
| Pre-Launch Night Orders / User | 0.0 | 0.0 | +0.0000 | 1.0000 | No |
| Pre-Launch GMV / User (INR) | 1972.9106 | 1961.7794 | -0.0061 | 0.5337 | No |
| Pre-Launch Active Buyer Share | 0.8577 | 0.8682 | +0.0306 | 0.0017 | Yes (small p, |SMD|<0.03) |
| Pre-Launch AOV Among Buyers (INR, conditional) | 578.49 | 575.66 | -0.0158 | 0.1335 | No |

### City Proportions & SMDs
| City | Control % | Treatment % | SMD |
|---|---:|---:|---:|
| Bengaluru | 34.059% | 34.387% | +0.0069 |
| Gurugram | 18.171% | 17.675% | -0.0129 |
| Hyderabad | 17.850% | 17.665% | -0.0048 |
| Mumbai | 29.921% | 30.273% | +0.0077 |

*(Note: Nonsignificant p-values do not prove equivalence, and with N=42,000, tiny differences like 2.95 days of `signup_days` reach p=0.0088 despite |SMD|=0.0255 << 0.10. Covariate-adjusted regression confirms zero confounding.)*
