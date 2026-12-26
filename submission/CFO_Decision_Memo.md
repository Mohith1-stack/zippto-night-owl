# CFO Decision Memo — Zippto Night Owl

**TO:** Zippto CFO and Executive Leadership  
**FROM:** Data Analytics & Experimentation Lead  
**DATE:** 2026-12-26  
**SUBJECT:** Midnight-to-4 AM Delivery — Profitability and Free-Delivery Experiment Decision  
**DATA SCOPE & SOURCE:** Cleaned delivered orders (`2026-09-28` to `2026-11-22`, 8 weeks, `173,726` orders; verified warehouse, local SQLite test DB / PostgreSQL-compatible schema)

---

## A. Executive Decision

**Discontinue blanket free-delivery fee waivers at night immediately, retain Night Owl selectively while running controlled operational pilots, and test unit-economics levers before considering any city exit.**  
Midnight-to-4 AM orders currently lose **`-₹21.52` contribution margin per order** (`-₹631,513.43` total across `29,343` orders) compared to **`+₹97.17` per order** (`+₹14,030,313.76`) during daytime. Yet `Bengaluru` (`-₹1.77/order`) and `Mumbai` (`-₹9.41/order`) sit near breakeven with an `85.72%` night repeat base. Conversely, **blanket free delivery fails both financially and behaviorally**: it destroys **`-₹12.48` variable contribution margin per assigned user** while its initial order lift collapses to **`-0.03%`** by Week 8.

---

## B. Three Pillars of Evidence

1. **Night Operations Are Underwater Due to Rider Premiums, Fixed Store Overhead & Low AOV:**  
   Night orders carry `₹58.00/order` rider payouts (`₹34.00` daytime), lower AOV (`₹475.08` vs `₹575.30`), `2.72%` refunds (`1.81%` day), and `₹2,060,800.00` in fixed store overhead (`₹2,300/store-night` across `896` store-nights = `₹70.23/order`). **Hyderabad loses `-₹52.14/order`** (`-₹263,896.17`, worst per-order loss) and **Gurugram loses `-₹50.65/order`** (`-₹265,379.95`, worst total loss), whereas Bengaluru (`-₹1.77`) and Mumbai (`-₹9.41`) cover over 93% of fixed store costs.
2. **Blanket Free Delivery Burned Cash Without Habit Formation:**  
   Across `42,000` randomized users (`21,098` `free_delivery` vs `20,902` `control`), waiving the `₹25` delivery fee lifted night orders/user by **`+14.86%`** (`0.7467` vs `0.6501`, `p = 0.0001`) solely via repeat buyers—new-buyer conversion remained flat (`21.53%` vs `21.18%`, `+0.35 pp`, `p = 0.3773`). Treatment cut variable contribution by **`-₹12.48/assigned user`** (`₹27.82` vs `₹40.30`, `p = 0.0004`) and decayed from `+36.57%` in Week 1 to **`-0.03%` in Week 8** (`p = 0.994`).
3. **Night Retention Is Strong Without Daytime Cross-Sell:**  
   **`85.72%` (`7,687 / 8,968`) of night buyers reordered at night** at `80.31%` on-time SLA (`66.58%` day). However, night buyers place nearly identical daytime order counts (`3.4391` vs `3.4373` daytime orders/user), meaning night service must justify itself on standalone unit economics.

---

## C. Business Interpretation & Sensitivity Scenarios (Unverified Pilot Hypotheses)

Because night orders generate **`+₹48.71/order` variable contribution margin before fixed store costs** (`+₹1,429,286.57` total; Control earns `+₹61.99/order`), **pricing, logistics efficiency, and fixed-cost dilution determine viability**. The sensitivity table below models three operational pilot hypotheses using the validated financial engine; **none of these levers is proven optimal by the dataset without further live testing**:

- **Scenario A (Basket Thresholds — Descriptive Only):** Historically, **`17.79%` of night orders (`5,221` orders, `31.85%` of night GMV)** had gross GMV `>= ₹650` (average variable CM `+₹130.69/order`), vs `36.71%` at `>= ₹500`. *Caveat: This describes existing large baskets; it does not estimate causal basket-stretch elasticity.*
- **Scenario B (Rider Payout Sensitivity):** Reducing night rider payouts from `₹58` to `₹50` or `₹46/order` reduces variable cost by `₹234,744.00` or `₹352,116.00`, improving total night CM from `-₹21.52/ord` to `-₹13.52/ord` (`-₹396,769`) or `-₹9.52/ord` (`-₹279,397`)—assuming SLA and rider supply hold unchanged.
- **Scenario C (Store Consolidation `4 -> 2` Fixed-Cost Sensitivity):** Halving night-enabled stores (`4 -> 2` in Hyderabad & Gurugram) yields `₹515,200.00` theoretical fixed-cost savings (`-₹52.14 -> -₹1.24/ord` Hyderabad; `-₹50.65 -> -₹1.49/ord` Gurugram), **strictly assuming unverified conditions:** demand remains serviceable, remaining stores absorb orders, delivery coverage stays viable, rider costs do not rise, and zero added capacity costs arise.

---

## D. Recommended Pilot Actions & E. Key Risks

- **Immediate Certainty (Proven by A/B Data):** Discontinue blanket `₹0` free delivery immediately (`Wk 9+`) to stop `-₹12.48/user` variable CM burn.
- **Controlled Pilot Hypotheses (30–60 Days):** (1) Pilot MOV-gated free delivery (starting test arms such as `₹650+` and `₹500+`) via store-clustered tests; (2) Pilot rider shift batching targeting `₹50/order` in Bengaluru/Mumbai; (3) Pilot dark-store consolidation (`4 -> 2` stores) or `00:00–02:00` hour concentration in Hyderabad & Gurugram while tracking SLA, cancellations, and rider utilization.
- **Key Risks:** Fee reinstatement may soften short-term frequency; shared-store user randomization introduces potential SUTVA congestion interference; `8` post-launch weeks do not cover major seasonal shifts.

---

## F. Final Management Decision Matrix

| Decision Lever | Evidence Grade | Approved Action / Pilot Hypothesis | Expected Range / Impact |
|---|---|---|---|
| **Blanket Free Delivery** | **Proven (A/B Test)** | **STOP immediately** (reinstate `₹25` base fee) | Ends `-₹12.48/user` CM burn (`Wk 8 = -0.03%`) |
| **Bengaluru & Mumbai** | **Retain + Pilot** | **RETAIN nights**; pilot rider batching (`₹50` target) + MOV test | Moves `-₹1.77` & `-₹9.41/ord` toward positive CM |
| **Hyderabad & Gurugram** | **Pilot Hypothesis** | **TEST store consolidation (`4 -> 2`)** or `00–02h` hours | Theoretical `₹515.2K` fixed savings (subject to 5 assumptions) |
| **Program Verdict** | **Data-Grounded** | **DO NOT SHUT DOWN ALL; REFORMULATE & PILOT** | Preserves `85.72%` repeat base while testing path to profit |
