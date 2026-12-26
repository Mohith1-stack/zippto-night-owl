# Zippto Night Owl — 8-Week Novelty Effect Analysis (Phase 4)

## 1. Weekly Breakdown (8 Equal 7-Day Windows from 2026-09-28)

| Exp Week | Dates | Control Orders | Treatment Orders | Control Rate | Treatment Rate | Abs Lift [95% CI] | Rel Lift | Raw p | Holm Adj p |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Wk 1 | 2026-09-28 to 2026-10-04 | 1,659 | 2,287 | 0.0794 | 0.1084 | +0.0290 [+0.0222, +0.0358] | +36.57% | 5.61e-17 | 4.49e-16 |
| Wk 2 | 2026-10-05 to 2026-10-11 | 1,649 | 2,117 | 0.0789 | 0.1003 | +0.0214 [+0.0149, +0.0280] | +27.19% | 1.31e-10 | 9.15e-10 |
| Wk 3 | 2026-10-12 to 2026-10-18 | 1,779 | 2,012 | 0.0851 | 0.0954 | +0.0103 [+0.0037, +0.0169] | +12.05% | 2.33e-03 | 9.33e-03 |
| Wk 4 | 2026-10-19 to 2026-10-25 | 1,652 | 1,908 | 0.0790 | 0.0904 | +0.0114 [+0.0051, +0.0177] | +14.42% | 3.79e-04 | 2.27e-03 |
| Wk 5 | 2026-10-26 to 2026-11-01 | 1,675 | 1,863 | 0.0801 | 0.0883 | +0.0082 [+0.0019, +0.0145] | +10.19% | 1.12e-02 | 3.37e-02 |
| Wk 6 | 2026-11-02 to 2026-11-08 | 1,703 | 1,934 | 0.0815 | 0.0917 | +0.0102 [+0.0038, +0.0166] | +12.51% | 1.75e-03 | 8.73e-03 |
| Wk 7 | 2026-11-09 to 2026-11-15 | 1,711 | 1,856 | 0.0819 | 0.0880 | +0.0061 [-0.0003, +0.0125] | +7.47% | 6.20e-02 | 1.24e-01 |
| Wk 8 | 2026-11-16 to 2026-11-22 | 1,761 | 1,777 | 0.0843 | 0.0842 | -0.0000 [-0.0063, +0.0063] | -0.03% | 9.94e-01 | 9.94e-01 |

## 2. Formal Time-Variation Tests (336,000 User-Weeks, Clustered by `customer_id`)
- **Joint Wald Test (`Treatment × Week` interactions = 0):** $F = 67.2623$, $p = 5.2718e-12$ — **strong statistical evidence that the treatment effect changed over time**.
- **Linear Decay Interaction Slope (`treat × week_idx`):** `-0.0034` orders/user per week ($SE = 0.0004$, $p = 5.3677e-14$).
- **Early (Weeks 1–2) vs Late (Weeks 7–8):** Lift fell from `+0.0505` orders/user in Weeks 1–2 to `+0.0061` in Weeks 7–8 (change `-0.0444`, $p = 2.3479e-14$).

## 3. Interpretation & Alternative Explanations
- Treatment orders peaked in Week 1 (`+36.57%`) and declined steadily to `-0.03%` in Week 8 (Holm $p = 1.00$), while Control remained flat/gradually rising (`+0.0005/wk` slope).
- **Alternative explanations considered:** (a) *Novelty/trial salience* at launch followed by normalization once users realize night baskets have limited utility; (b) *Intertemporal pull-forward* among existing night buyers (`+12.97%` frequency, flat conversion); (c) *Natural baseline maturation* in Control closing the gap. Under all three explanations, steady-state incremental lift by Week 8 is statistically indistinguishable from zero.
