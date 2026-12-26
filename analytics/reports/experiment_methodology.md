# Zippto Night Owl — Experiment Statistical Methodology (Phase 4)

- **Design & Unit:** Customer-level 50:50 RCT (`42,000` users randomized on `2026-09-28`), analyzed strictly under Intention-to-Treat (including all zero-order users).
- **Primary Outcome:** Delivered night orders per assigned user (`n_resamples = 10,000` customer-level bootstrap CIs + `10,000`-permutation randomization inference p-value + Poisson GLM & HC3 covariate-adjusted OLS robustness).
- **Secondary Outcomes:** Conversion (two-proportion z-test, Newcombe hybrid Wilson 95% CI, Fisher exact), ITT Gross GMV/user (customer bootstrap), Variable CM/user (customer bootstrap), Conditional Night AOV & CM/order (customer-clustered bootstrap, flagged as conditional descriptive).
- **Multiple Testing:** Holm-Bonferroni step-down adjustment across secondary outcomes and across the 8 weekly tests.
- **Fixed Store Cost Accounting:** Shared night store costs (`INR 2,060,800`) are excluded from causal variable CM comparisons and counted once in company-wide fully loaded totals; per-group store-night allocation is strictly descriptive.
