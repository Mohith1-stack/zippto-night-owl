from __future__ import annotations

import copy
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sqlalchemy import text
from sqlalchemy.orm import Session
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest


LAUNCH_DATE = date(2026, 9, 28)

_EXP_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}


def _get_cache_key(db: Session, fn_name: str, *args: Any) -> Optional[Tuple[Any, ...]]:
    try:
        url_str = str(db.get_bind().url)
    except Exception:
        return None
    if ":memory:" in url_str or "mode=memory" in url_str:
        return None
    return (url_str, fn_name, *args)


def _compute_smd(x_t: np.ndarray, x_c: np.ndarray) -> float:
    mt, mc = float(np.mean(x_t)), float(np.mean(x_c))
    vt, vc = float(np.var(x_t, ddof=1)), float(np.var(x_c, ddof=1))
    denom = np.sqrt((vt + vc) / 2.0)
    return 0.0 if denom == 0 else (mt - mc) / denom


def bootstrap_diff_means(
    x_t: np.ndarray,
    x_c: np.ndarray,
    n_resamples: int = 10000,
    seed: int = 42,
) -> Dict[str, float]:
    """Vectorized batched customer-level bootstrap for difference in means and relative lift."""
    rng = np.random.default_rng(seed)
    nt, nc = len(x_t), len(x_c)
    mt, mc = float(x_t.mean()), float(x_c.mean())
    obs_diff = mt - mc

    diffs = np.empty(n_resamples, dtype=np.float64)
    batch = 500
    for start in range(0, n_resamples, batch):
        b = min(batch, n_resamples - start)
        idx_t = rng.integers(0, nt, size=(b, nt))
        idx_c = rng.integers(0, nc, size=(b, nc))
        diffs[start : start + b] = x_t[idx_t].mean(axis=1) - x_c[idx_c].mean(axis=1)

    ci_low, ci_high = np.percentile(diffs, [2.5, 97.5])
    rel_lift = (obs_diff / mc * 100.0) if mc != 0 else 0.0
    rel_ci_low = (ci_low / mc * 100.0) if mc != 0 else 0.0
    rel_ci_high = (ci_high / mc * 100.0) if mc != 0 else 0.0
    return {
        "control_mean": round(mc, 6),
        "treatment_mean": round(mt, 6),
        "abs_diff": round(obs_diff, 6),
        "ci_95_low": round(float(ci_low), 6),
        "ci_95_high": round(float(ci_high), 6),
        "rel_lift_pct": round(float(rel_lift), 4) if mc > 0 else round(float(rel_lift), 4),
        "rel_ci_95_low": round(float(rel_ci_low), 4),
        "rel_ci_95_high": round(float(rel_ci_high), 4),
        "bootstrap_se": round(float(diffs.std(ddof=1)), 6),
    }


def bootstrap_clustered_ratio(
    num_t: np.ndarray,
    den_t: np.ndarray,
    num_c: np.ndarray,
    den_c: np.ndarray,
    n_resamples: int = 10000,
    seed: int = 42,
) -> Dict[str, float]:
    """
    Customer-clustered bootstrap for conditional order-level ratios (e.g., AOV = sum(GMV)/sum(orders),
    variable CM/order = sum(CM)/sum(orders)) resampling customers with replacement.
    """
    rng = np.random.default_rng(seed)
    nt, nc = len(num_t), len(num_c)
    rt = float(num_t.sum() / den_t.sum())
    rc = float(num_c.sum() / den_c.sum())
    obs_diff = rt - rc

    diffs = np.empty(n_resamples, dtype=np.float64)
    batch = 500
    for start in range(0, n_resamples, batch):
        b = min(batch, n_resamples - start)
        idx_t = rng.integers(0, nt, size=(b, nt))
        idx_c = rng.integers(0, nc, size=(b, nc))
        r_t_b = num_t[idx_t].sum(axis=1) / den_t[idx_t].sum(axis=1)
        r_c_b = num_c[idx_c].sum(axis=1) / den_c[idx_c].sum(axis=1)
        diffs[start : start + b] = r_t_b - r_c_b

    ci_low, ci_high = np.percentile(diffs, [2.5, 97.5])
    rel = (obs_diff / rc * 100.0) if rc != 0 else 0.0
    return {
        "control_ratio": round(rc, 4),
        "treatment_ratio": round(rt, 4),
        "abs_diff": round(obs_diff, 4),
        "ci_95_low": round(float(ci_low), 4),
        "ci_95_high": round(float(ci_high), 4),
        "rel_diff_pct": round(float(rel), 4),
        "rel_ci_95_low": round(float(ci_low / rc * 100.0), 4) if rc != 0 else 0.0,
        "rel_ci_95_high": round(float(ci_high / rc * 100.0), 4) if rc != 0 else 0.0,
    }


def permutation_test_diff_means(
    x_t: np.ndarray,
    x_c: np.ndarray,
    n_permutations: int = 10000,
    seed: int = 42,
) -> float:
    """Two-sided customer-level randomization inference p-value."""
    rng = np.random.default_rng(seed)
    combined = np.concatenate([x_t, x_c])
    nt = len(x_t)
    total = len(combined)
    obs_abs = abs(float(x_t.mean() - x_c.mean()))
    total_sum = float(combined.sum())
    nc = total - nt

    # Permute via random scores + argpartition in batches of 250 -> super fast exact sampling without replacement
    exceed = 0
    batch = 250
    for start in range(0, n_permutations, batch):
        b = min(batch, n_permutations - start)
        rand_scores = rng.random((b, total))
        t_idx = np.argpartition(rand_scores, nt, axis=1)[:, :nt]
        sum_t = combined[t_idx].sum(axis=1)
        mean_t = sum_t / nt
        mean_c = (total_sum - sum_t) / nc
        exceed += int(np.sum(np.abs(mean_t - mean_c) >= obs_abs - 1e-12))

    return float((exceed + 1) / (n_permutations + 1))


def apply_holm_bonferroni(p_values: Dict[str, float]) -> Dict[str, float]:
    keys = list(p_values.keys())
    raw = [float(p_values[k]) for k in keys]
    _, adj, _, _ = multipletests(raw, alpha=0.05, method="holm")
    return {k: float(a) for k, a in zip(keys, adj)}


def _load_user_baseline_and_outcomes(db: Session, city: Optional[str] = None) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load all assigned customers (including zero-order users), post-launch night orders, and store-night costs."""
    city_filter_u = "WHERE c.city = :city" if city else ""
    params: Dict[str, Any] = {"launch_date": LAUNCH_DATE}
    if city:
        params["city"] = city

    users_sql = f"""
        SELECT
            e.customer_id,
            e.experiment_group,
            e.assigned_at,
            c.city,
            c.signup_date
        FROM fact_experiment_assignments e
        JOIN dim_customers c ON e.customer_id = c.customer_id
        {city_filter_u}
    """
    users_df = pd.DataFrame(db.execute(text(users_sql), params).mappings().all())

    pre_sql = """
        SELECT
            o.customer_id,
            COUNT(*) AS pre_total_orders,
            SUM(CASE WHEN o.day_part = 'Day' THEN 1 ELSE 0 END) AS pre_day_orders,
            SUM(CASE WHEN o.day_part = 'Night' THEN 1 ELSE 0 END) AS pre_night_orders,
            SUM(o.gmv) AS pre_gmv
        FROM fact_orders o
        WHERE o.status = 'DELIVERED'
          AND o.is_test = FALSE
          AND o.order_date < :launch_date
        GROUP BY o.customer_id
    """
    pre_df = pd.DataFrame(db.execute(text(pre_sql), {"launch_date": LAUNCH_DATE}).mappings().all())

    night_orders_sql = """
        SELECT
            o.order_id,
            o.customer_id,
            e.experiment_group,
            o.store_id,
            o.order_date,
            o.city,
            o.gmv,
            o.discount,
            o.delivery_fee,
            o.promo_code,
            p.gross_margin_on_goods,
            r.rider_cost_per_order AS rider_cost,
            p.packaging_cost_per_order AS packaging_cost
        FROM fact_orders o
        JOIN fact_experiment_assignments e ON o.customer_id = e.customer_id
        JOIN fact_rider_hourly_costs r ON o.hour_key = r.hour_key
        CROSS JOIN fact_packaging_costs p
        WHERE o.status = 'DELIVERED'
          AND o.is_test = FALSE
          AND o.order_date >= :launch_date
          AND o.day_part = 'Night'
    """
    if city:
        night_orders_sql += " AND o.city = :city"
    night_orders_df = pd.DataFrame(db.execute(text(night_orders_sql), params).mappings().all())

    snc_sql = """
        SELECT store_id, night_date, city, night_store_cost_inr, night_delivered_orders
        FROM fact_store_night_costs
        WHERE night_date >= :launch_date
    """
    if city:
        snc_sql += " AND city = :city"
    snc_df = pd.DataFrame(db.execute(text(snc_sql), params).mappings().all())

    # Convert Decimal/numeric columns to float cleanly
    if not pre_df.empty:
        for col in ["pre_total_orders", "pre_day_orders", "pre_night_orders"]:
            pre_df[col] = pre_df[col].astype(int)
        pre_df["pre_gmv"] = pre_df["pre_gmv"].astype(float)

    if not night_orders_df.empty:
        for col in ["gmv", "discount", "delivery_fee", "gross_margin_on_goods", "rider_cost", "packaging_cost"]:
            night_orders_df[col] = night_orders_df[col].astype(float)
        night_orders_df["order_date"] = pd.to_datetime(night_orders_df["order_date"])
        night_orders_df["goods_margin"] = night_orders_df["gross_margin_on_goods"] * (
            night_orders_df["gmv"] - night_orders_df["discount"]
        )
        night_orders_df["net_revenue"] = night_orders_df["goods_margin"] + night_orders_df["delivery_fee"]
        night_orders_df["variable_cost"] = night_orders_df["rider_cost"] + night_orders_df["packaging_cost"]
        night_orders_df["variable_cm"] = night_orders_df["net_revenue"] - night_orders_df["variable_cost"]

    if not snc_df.empty:
        snc_df["night_store_cost_inr"] = snc_df["night_store_cost_inr"].astype(float)
        snc_df["night_delivered_orders"] = snc_df["night_delivered_orders"].astype(int)
        snc_df["night_date"] = pd.to_datetime(snc_df["night_date"])

    users_df["signup_date"] = pd.to_datetime(users_df["signup_date"])
    users_df["assigned_at"] = pd.to_datetime(users_df["assigned_at"])
    users_df["signup_days"] = (pd.Timestamp(LAUNCH_DATE) - users_df["signup_date"]).dt.days.astype(float)
    users_df["treat"] = (users_df["experiment_group"] == "free_delivery").astype(int)

    if not pre_df.empty:
        users_df = users_df.merge(pre_df, on="customer_id", how="left")
    else:
        for col in ["pre_total_orders", "pre_day_orders", "pre_night_orders", "pre_gmv"]:
            users_df[col] = 0.0
    users_df[["pre_total_orders", "pre_day_orders", "pre_night_orders", "pre_gmv"]] = users_df[
        ["pre_total_orders", "pre_day_orders", "pre_night_orders", "pre_gmv"]
    ].fillna(0.0)
    users_df["pre_active"] = (users_df["pre_total_orders"] > 0).astype(float)

    return users_df, night_orders_df, snc_df


def get_randomization_audit(db: Session, city: Optional[str] = None) -> Dict[str, Any]:
    """Audit 50:50 allocation ratio (SRM) and pre-assignment covariate balance (SMDs)."""
    ck = _get_cache_key(db, "randomization_audit", city)
    if ck and ck in _EXP_CACHE:
        return copy.deepcopy(_EXP_CACHE[ck])
    users_df, _, _ = _load_user_baseline_and_outcomes(db, city=city)
    n_total = len(users_df)
    n_trt = int((users_df["treat"] == 1).sum())
    n_ctrl = int((users_df["treat"] == 0).sum())
    srm_test = stats.binomtest(n_trt, n_total, p=0.5, alternative="two-sided")

    # Categorical city balance
    ct_city = pd.crosstab(users_df["city"], users_df["experiment_group"])
    if ct_city.shape[0] > 1 and ct_city.shape[1] == 2:
        chi2_city, p_city, _, _ = stats.chi2_contingency(ct_city)
    else:
        chi2_city, p_city = 0.0, 1.0

    city_breakdown = []
    for c_name in sorted(users_df["city"].unique()):
        c_ind = (users_df["city"] == c_name).astype(float).values
        xt = c_ind[users_df["treat"].values == 1]
        xc = c_ind[users_df["treat"].values == 0]
        city_breakdown.append({
            "city": c_name,
            "treatment_pct": round(float(xt.mean() * 100), 3),
            "control_pct": round(float(xc.mean() * 100), 3),
            "smd": round(_compute_smd(xt, xc), 4),
        })

    # Numeric baseline covariates (pre-assignment only!)
    covariates: List[Dict[str, Any]] = []
    cov_specs = [
        ("signup_days", "Account Tenure at Launch (days)"),
        ("pre_total_orders", "Pre-Launch Orders / User"),
        ("pre_day_orders", "Pre-Launch Day Orders / User"),
        ("pre_night_orders", "Pre-Launch Night Orders / User"),
        ("pre_gmv", "Pre-Launch GMV / User (INR)"),
        ("pre_active", "Pre-Launch Active Buyer Share"),
    ]
    for col, label in cov_specs:
        xt = users_df.loc[users_df["treat"] == 1, col].values.astype(float)
        xc = users_df.loc[users_df["treat"] == 0, col].values.astype(float)
        smd = _compute_smd(xt, xc)
        if np.std(xt) == 0 and np.std(xc) == 0:
            p_val = 1.0
        else:
            _, p_val = stats.ttest_ind(xt, xc, equal_var=False)
        covariates.append({
            "covariate": col,
            "label": label,
            "control_mean": round(float(xc.mean()), 4),
            "treatment_mean": round(float(xt.mean()), 4),
            "smd": round(float(smd), 4),
            "abs_smd": round(abs(float(smd)), 4),
            "p_value": float(p_val),
            "notable_imbalance": bool(abs(smd) >= 0.1 or p_val < 0.05),
        })

    # Conditional pre-launch AOV among pre-launch active buyers
    pre_buyers = users_df[users_df["pre_total_orders"] > 0].copy()
    pre_buyers["pre_aov"] = pre_buyers["pre_gmv"] / pre_buyers["pre_total_orders"]
    xt_aov = pre_buyers.loc[pre_buyers["treat"] == 1, "pre_aov"].values
    xc_aov = pre_buyers.loc[pre_buyers["treat"] == 0, "pre_aov"].values
    _, p_aov = stats.ttest_ind(xt_aov, xc_aov, equal_var=False) if (len(xt_aov) > 1 and len(xc_aov) > 1) else (0.0, 1.0)
    covariates.append({
        "covariate": "pre_aov_buyers",
        "label": "Pre-Launch AOV Among Buyers (INR, conditional)",
        "control_mean": round(float(xc_aov.mean()), 2) if len(xc_aov) else 0.0,
        "treatment_mean": round(float(xt_aov.mean()), 2) if len(xt_aov) else 0.0,
        "smd": round(_compute_smd(xt_aov, xc_aov), 4) if (len(xt_aov) > 1 and len(xc_aov) > 1) else 0.0,
        "abs_smd": round(abs(_compute_smd(xt_aov, xc_aov)), 4) if (len(xt_aov) > 1 and len(xc_aov) > 1) else 0.0,
        "p_value": float(p_aov),
        "notable_imbalance": bool(p_aov < 0.05),
    })

    res = {
        "experimental_unit": "customer_id",
        "total_assigned_users": n_total,
        "treatment_users": n_trt,
        "control_users": n_ctrl,
        "treatment_pct": round(100.0 * n_trt / n_total, 4),
        "control_pct": round(100.0 * n_ctrl / n_total, 4),
        "allocation_ratio_t_to_c": round(n_trt / n_ctrl, 6),
        "diff_from_50_50_pp": round(100.0 * n_trt / n_total - 50.0, 4),
        "srm_binomial_p_value": round(float(srm_test.pvalue), 4),
        "city_chi2": round(float(chi2_city), 4),
        "city_chi2_p_value": round(float(p_city), 4),
        "city_balance": city_breakdown,
        "baseline_covariates": covariates,
        "duplicate_assignments": int(users_df["customer_id"].duplicated().sum()),
    }
    if ck:
        _EXP_CACHE[ck] = copy.deepcopy(res)
    return res


def _attach_user_outcomes(users_df: pd.DataFrame, night_orders_df: pd.DataFrame) -> pd.DataFrame:
    if night_orders_df.empty:
        out = users_df.copy()
        for col in ["night_orders", "night_gmv", "night_discount", "night_delivery_fee", "night_goods_margin", "night_net_revenue", "night_rider_cost", "night_packaging_cost", "variable_cm"]:
            out[col] = 0.0
        out["converted_night"] = 0
        return out

    u_agg = (
        night_orders_df.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_discount=("discount", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_goods_margin=("goods_margin", "sum"),
            night_net_revenue=("net_revenue", "sum"),
            night_rider_cost=("rider_cost", "sum"),
            night_packaging_cost=("packaging_cost", "sum"),
            variable_cm=("variable_cm", "sum"),
        )
    )
    out = users_df.merge(u_agg, on="customer_id", how="left")
    fill_cols = [
        "night_orders", "night_gmv", "night_discount", "night_delivery_fee",
        "night_goods_margin", "night_net_revenue", "night_rider_cost",
        "night_packaging_cost", "variable_cm",
    ]
    out[fill_cols] = out[fill_cols].fillna(0.0)
    out["converted_night"] = (out["night_orders"] > 0).astype(int)
    return out


def get_experiment_summary(
    db: Session,
    city: Optional[str] = None,
    n_resamples: int = 10000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Full ITT statistical analysis for Primary + Secondary outcomes + Compliance + Robustness."""
    ck = _get_cache_key(db, "experiment_summary", city, n_resamples, seed)
    if ck and ck in _EXP_CACHE:
        return copy.deepcopy(_EXP_CACHE[ck])
    users_df, night_orders_df, snc_df = _load_user_baseline_and_outcomes(db, city=city)
    u = _attach_user_outcomes(users_df, night_orders_df)

    trt_mask = u["treat"].values == 1
    ctrl_mask = u["treat"].values == 0
    nt = int(trt_mask.sum())
    nc = int(ctrl_mask.sum())

    # 1. Primary Outcome: Night delivered orders per assigned user
    ord_t = u.loc[trt_mask, "night_orders"].values.astype(float)
    ord_c = u.loc[ctrl_mask, "night_orders"].values.astype(float)
    freq_boot = bootstrap_diff_means(ord_t, ord_c, n_resamples=n_resamples, seed=seed)
    freq_perm_p = permutation_test_diff_means(ord_t, ord_c, n_permutations=n_resamples, seed=seed)
    _, freq_welch_p = stats.ttest_ind(ord_t, ord_c, equal_var=False)

    # Secondary robustness models for frequency: Poisson GLM (HC3) + Covariate-adjusted OLS (HC3)
    X_pois = sm.add_constant(u[["treat"]].astype(float))
    pois_mod = sm.GLM(ord_t_all := u["night_orders"].values.astype(float), X_pois, family=sm.families.Poisson()).fit(cov_type="HC3")
    cov_df = pd.get_dummies(u[["treat", "signup_days", "pre_total_orders", "city"]], columns=["city"], drop_first=True, dtype=float)
    X_adj = sm.add_constant(cov_df)
    ols_adj = sm.OLS(ord_t_all, X_adj).fit(cov_type="HC3")

    primary_outcome = {
        "name": "night_orders_per_assigned_user",
        "hypothesis": {
            "h0": "Mean delivered night orders per assigned user is equal in free_delivery and control (diff = 0).",
            "h1": "Mean delivered night orders per assigned user differs between free_delivery and control (two-sided).",
        },
        **freq_boot,
        "treatment_total_orders": int(ord_t.sum()),
        "control_total_orders": int(ord_c.sum()),
        "permutation_p_value": freq_perm_p,
        "welch_p_value": float(freq_welch_p),
        "poisson_irr": round(float(np.exp(pois_mod.params["treat"])), 4),
        "poisson_p_value": float(pois_mod.pvalues["treat"]),
        "covariate_adjusted_ols_diff": round(float(ols_adj.params["treat"]), 6),
        "covariate_adjusted_ols_se": round(float(ols_adj.bse["treat"]), 6),
        "covariate_adjusted_ols_p_value": float(ols_adj.pvalues["treat"]),
    }

    # 2. Secondary Outcome A: Night Conversion Rate
    conv_t = u.loc[trt_mask, "converted_night"].values
    conv_c = u.loc[ctrl_mask, "converted_night"].values
    kt, kc = int(conv_t.sum()), int(conv_c.sum())
    pt, pc = kt / nt, kc / nc
    z_conv, p_conv_z = proportions_ztest([kt, kc], [nt, nc], alternative="two-sided")
    ci_conv_low, ci_conv_high = confint_proportions_2indep(kt, nt, kc, nc, method="newcombe")
    _, p_conv_fisher = stats.fisher_exact([[kt, nt - kt], [kc, nc - kc]], alternative="two-sided")

    conversion = {
        "name": "night_conversion_rate",
        "treatment_users": nt,
        "control_users": nc,
        "treatment_converters": kt,
        "control_converters": kc,
        "treatment_non_converters": nt - kt,
        "control_non_converters": nc - kc,
        "treatment_rate": round(pt, 6),
        "control_rate": round(pc, 6),
        "abs_diff_pp": round((pt - pc) * 100.0, 4),
        "ci_95_newcombe_low_pp": round(float(ci_conv_low) * 100.0, 4),
        "ci_95_newcombe_high_pp": round(float(ci_conv_high) * 100.0, 4),
        "rel_lift_pct": round(((pt - pc) / pc) * 100.0, 4) if pc else 0.0,
        "z_stat": round(float(z_conv), 4),
        "p_value": float(p_conv_z),
        "fisher_p_value": float(p_conv_fisher),
    }

    # 3. Secondary Outcome B/C: Conditional Night AOV (clustered bootstrap) & ITT Gross GMV/user
    buyers = u[u["converted_night"] == 1]
    bt = buyers[buyers["treat"] == 1]
    bc = buyers[buyers["treat"] == 0]
    aov_clustered = bootstrap_clustered_ratio(
        bt["night_gmv"].values, bt["night_orders"].values,
        bc["night_gmv"].values, bc["night_orders"].values,
        n_resamples=n_resamples, seed=seed,
    )
    # Also Welch test on order-level GMV for descriptive comparison (with explicit selection caveat)
    no_t = night_orders_df[night_orders_df["experiment_group"] == "free_delivery"]
    no_c = night_orders_df[night_orders_df["experiment_group"] == "control"]
    _, p_aov_perm = (
        0.0,
        permutation_test_diff_means(
            no_t["gmv"].values, no_c["gmv"].values, n_permutations=min(n_resamples, 2000), seed=seed
        ),
    )

    gmv_u_t = u.loc[trt_mask, "night_gmv"].values.astype(float)
    gmv_u_c = u.loc[ctrl_mask, "night_gmv"].values.astype(float)
    itt_gmv_boot = bootstrap_diff_means(gmv_u_t, gmv_u_c, n_resamples=n_resamples, seed=seed)
    itt_gmv_p = permutation_test_diff_means(gmv_u_t, gmv_u_c, n_permutations=n_resamples, seed=seed)

    aov_analysis = {
        "conditional_aov_descriptive": {
            "note": "Conditional on placing >=1 night order; susceptible to post-treatment selection, not an unconditional causal effect.",
            **aov_clustered,
            "order_level_permutation_p_value": float(p_aov_perm),
        },
        "itt_gross_gmv_per_user": {
            **itt_gmv_boot,
            "p_value": float(itt_gmv_p),
        },
    }

    # 4. Secondary Outcome D: Variable Contribution Margin (before fixed store costs)
    vcm_u_t = u.loc[trt_mask, "variable_cm"].values.astype(float)
    vcm_u_c = u.loc[ctrl_mask, "variable_cm"].values.astype(float)
    vcm_user_boot = bootstrap_diff_means(vcm_u_t, vcm_u_c, n_resamples=n_resamples, seed=seed)
    vcm_user_p = permutation_test_diff_means(vcm_u_t, vcm_u_c, n_permutations=n_resamples, seed=seed)

    vcm_order_clustered = bootstrap_clustered_ratio(
        bt["variable_cm"].values, bt["night_orders"].values,
        bc["variable_cm"].values, bc["night_orders"].values,
        n_resamples=n_resamples, seed=seed,
    )

    # Delivery fee per user & per order
    dfee_u_t = u.loc[trt_mask, "night_delivery_fee"].values.astype(float)
    dfee_u_c = u.loc[ctrl_mask, "night_delivery_fee"].values.astype(float)
    dfee_p = permutation_test_diff_means(dfee_u_t, dfee_u_c, n_permutations=n_resamples, seed=seed)

    # Multiple-testing correction (Holm-Bonferroni) across secondary outcomes
    raw_secondary_p = {
        "night_conversion_rate": conversion["p_value"],
        "itt_gross_gmv_per_user": itt_gmv_p,
        "variable_cm_per_user": vcm_user_p,
        "delivery_fee_per_user": dfee_p,
    }
    holm_p = apply_holm_bonferroni(raw_secondary_p)

    # 5. Compliance & Promo checks
    compliance = {
        "treatment_night_orders": int(len(no_t)),
        "treatment_waived_zero_fee": int((no_t["delivery_fee"] == 0).sum()),
        "treatment_non_waived_gt_zero": int((no_t["delivery_fee"] > 0).sum()),
        "treatment_compliance_pct": round(100.0 * float((no_t["delivery_fee"] == 0).mean()), 4) if len(no_t) else 0.0,
        "control_night_orders": int(len(no_c)),
        "control_charged_expected_25": int((no_c["delivery_fee"] == 25.0).sum()),
        "control_unexpected_zero_fee": int((no_c["delivery_fee"] == 0).sum()),
        "control_compliance_pct": round(100.0 * float((no_c["delivery_fee"] == 25.0).mean()), 4) if len(no_c) else 0.0,
        "treatment_night15_promo_pct": round(100.0 * float((no_t["promo_code"] == "NIGHT15").mean()), 2) if len(no_t) else 0.0,
        "control_night15_promo_pct": round(100.0 * float((no_c["promo_code"] == "NIGHT15").mean()), 2) if len(no_c) else 0.0,
    }

    # 6. Robustness checks (Winsorized & Top-1% spender trimmed frequency + CM)
    cap_ord_t, cap_ord_c = np.percentile(ord_t, 99), np.percentile(ord_c, 99)
    cap_ord = max(cap_ord_t, cap_ord_c)
    wins_diff = float(np.minimum(ord_t, cap_ord).mean() - np.minimum(ord_c, cap_ord).mean())
    _, wins_p = stats.ttest_ind(np.minimum(ord_t, cap_ord), np.minimum(ord_c, cap_ord), equal_var=False)

    gmv_99 = float(np.percentile(u["night_gmv"].values, 99))
    no_top1 = u[u["night_gmv"] <= gmv_99]
    _, top1_p = stats.ttest_ind(
        no_top1.loc[no_top1["treat"] == 1, "night_orders"].values,
        no_top1.loc[no_top1["treat"] == 0, "night_orders"].values,
        equal_var=False,
    )
    top1_diff = float(
        no_top1.loc[no_top1["treat"] == 1, "night_orders"].mean()
        - no_top1.loc[no_top1["treat"] == 0, "night_orders"].mean()
    )

    robustness = {
        "winsorized_99_orders_diff": round(wins_diff, 4),
        "winsorized_99_p_value": float(wins_p),
        "excluding_top1pct_gmv_orders_diff": round(top1_diff, 4),
        "excluding_top1pct_gmv_p_value": float(top1_p),
        "pre_assignment_night_orders": int((u["pre_night_orders"] > 0).sum()),
        "equal_observation_days": int(night_orders_df["order_date"].nunique()) if not night_orders_df.empty else 0,
    }

    margin_summary = get_experiment_margin(db, city=city, n_resamples=n_resamples, seed=seed, _preloaded=(u, night_orders_df, snc_df, vcm_user_boot, vcm_user_p, vcm_order_clustered))

    res = {
        "population": {
            "scope_city": city or "ALL",
            "total_assigned_users": nt + nc,
            "treatment_users": nt,
            "control_users": nc,
            "observation_start": str(LAUNCH_DATE),
            "observation_end": str(night_orders_df["order_date"].max().date()) if not night_orders_df.empty else None,
        },
        "primary_outcome": primary_outcome,
        "secondary_outcomes": {
            "conversion": conversion,
            "aov_and_itt_gmv": aov_analysis,
            "variable_cm_per_user": {**vcm_user_boot, "p_value": float(vcm_user_p)},
            "variable_cm_per_order": vcm_order_clustered,
        },
        "multiple_testing_holm_bonferroni": {
            "raw_p_values": raw_secondary_p,
            "holm_adjusted_p_values": holm_p,
        },
        "margin_summary": margin_summary,
        "compliance": compliance,
        "robustness": robustness,
    }
    if ck:
        _EXP_CACHE[ck] = copy.deepcopy(res)
    return res


def get_experiment_margin(
    db: Session,
    city: Optional[str] = None,
    n_resamples: int = 10000,
    seed: int = 42,
    _preloaded: Optional[Tuple[Any, ...]] = None,
) -> Dict[str, Any]:
    """Group-level variable contribution margin + descriptive store-night cost allocation + company total."""
    ck = _get_cache_key(db, "experiment_margin", city, n_resamples, seed) if _preloaded is None else None
    if ck and ck in _EXP_CACHE:
        return copy.deepcopy(_EXP_CACHE[ck])
    if _preloaded is not None:
        u, night_orders_df, snc_df, vcm_user_boot, vcm_user_p, vcm_order_clustered = _preloaded
    else:
        users_df, night_orders_df, snc_df = _load_user_baseline_and_outcomes(db, city=city)
        u = _attach_user_outcomes(users_df, night_orders_df)
        trt_mask = u["treat"].values == 1
        ctrl_mask = u["treat"].values == 0
        vcm_u_t = u.loc[trt_mask, "variable_cm"].values.astype(float)
        vcm_u_c = u.loc[ctrl_mask, "variable_cm"].values.astype(float)
        vcm_user_boot = bootstrap_diff_means(vcm_u_t, vcm_u_c, n_resamples=n_resamples, seed=seed)
        vcm_user_p = permutation_test_diff_means(vcm_u_t, vcm_u_c, n_permutations=n_resamples, seed=seed)
        buyers = u[u["converted_night"] == 1]
        bt = buyers[buyers["treat"] == 1]
        bc = buyers[buyers["treat"] == 0]
        vcm_order_clustered = bootstrap_clustered_ratio(
            bt["variable_cm"].values, bt["night_orders"].values,
            bc["variable_cm"].values, bc["night_orders"].values,
            n_resamples=n_resamples, seed=seed,
        )

    # Descriptive proportional allocation of shared fixed store-night costs within each (store_id, night_date)
    if not night_orders_df.empty and not snc_df.empty:
        sn_grp = (
            night_orders_df.groupby(["store_id", "order_date", "experiment_group"], as_index=False)
            .size()
            .rename(columns={"size": "grp_orders", "order_date": "night_date"})
        )
        sn_merged = sn_grp.merge(snc_df, on=["store_id", "night_date"], how="left")
        sn_merged["alloc_store_cost"] = np.where(
            sn_merged["night_delivered_orders"] > 0,
            sn_merged["night_store_cost_inr"] * sn_merged["grp_orders"] / sn_merged["night_delivered_orders"],
            0.0,
        )
        alloc_by_grp = sn_merged.groupby("experiment_group")["alloc_store_cost"].sum().to_dict()
    else:
        alloc_by_grp = {}

    total_fixed_store_cost = float(snc_df["night_store_cost_inr"].sum()) if not snc_df.empty else 0.0

    groups = []
    for grp in ["control", "free_delivery"]:
        ug = u[u["experiment_group"] == grp]
        og = night_orders_df[night_orders_df["experiment_group"] == grp] if not night_orders_df.empty else night_orders_df
        n_users = int(len(ug))
        n_orders = int(len(og))
        gmv = float(og["gmv"].sum())
        disc = float(og["discount"].sum())
        gm = float(og["goods_margin"].sum())
        dfee = float(og["delivery_fee"].sum())
        net_rev = float(og["net_revenue"].sum())
        rc = float(og["rider_cost"].sum())
        pk = float(og["packaging_cost"].sum())
        vcm = float(og["variable_cm"].sum())
        desc_sc = float(alloc_by_grp.get(grp, 0.0))
        desc_full_cm = vcm - desc_sc

        groups.append({
            "experiment_group": grp,
            "assigned_users": n_users,
            "night_delivered_orders": n_orders,
            "gmv": round(gmv, 2),
            "goods_margin": round(gm, 2),
            "discounts": round(disc, 2),
            "delivery_fee_revenue": round(dfee, 2),
            "net_revenue": round(net_rev, 2),
            "rider_costs": round(rc, 2),
            "packaging_costs": round(pk, 2),
            "variable_contribution_margin": round(vcm, 2),
            "variable_cm_per_assigned_user": round(vcm / n_users, 4) if n_users else 0.0,
            "variable_cm_per_night_order": round(vcm / n_orders, 2) if n_orders else 0.0,
            "descriptive_allocated_store_cost": round(desc_sc, 2),
            "descriptive_fully_loaded_cm": round(desc_full_cm, 2),
            "descriptive_fully_loaded_cm_per_order": round(desc_full_cm / n_orders, 2) if n_orders else 0.0,
        })

    company_vcm = sum(g["variable_contribution_margin"] for g in groups)
    company_full_cm = company_vcm - total_fixed_store_cost

    res = {
        "accounting_note": (
            "Variable contribution (before fixed store costs) isolates the causal margin impact of the delivery-fee waiver. "
            "Fixed store-night costs (INR 2,300/store-night) are shared operating costs; group-level allocation is strictly descriptive."
        ),
        "groups": groups,
        "causal_variable_cm_per_user_diff": {**vcm_user_boot, "p_value": float(vcm_user_p)},
        "variable_cm_per_order_diff": vcm_order_clustered,
        "company_wide_night_totals": {
            "total_night_orders": sum(g["night_delivered_orders"] for g in groups),
            "total_variable_cm": round(company_vcm, 2),
            "total_fixed_store_night_cost_counted_once": round(total_fixed_store_cost, 2),
            "company_fully_loaded_night_cm": round(company_full_cm, 2),
        },
    }
    if ck:
        _EXP_CACHE[ck] = copy.deepcopy(res)
    return res


def get_weekly_novelty_analysis(db: Session, city: Optional[str] = None) -> Dict[str, Any]:
    """8 equal 7-day windows from 2026-09-28 with Treatment x Week cluster-robust panel regression."""
    ck = _get_cache_key(db, "weekly_novelty", city)
    if ck and ck in _EXP_CACHE:
        return copy.deepcopy(_EXP_CACHE[ck])
    users_df, night_orders_df, _ = _load_user_baseline_and_outcomes(db, city=city)
    n_trt = int((users_df["treat"] == 1).sum())
    n_ctrl = int((users_df["treat"] == 0).sum())

    if not night_orders_df.empty:
        night_orders_df = night_orders_df.copy()
        night_orders_df["exp_week"] = ((night_orders_df["order_date"] - pd.Timestamp(LAUNCH_DATE)).dt.days // 7) + 1
        night_orders_df = night_orders_df[(night_orders_df["exp_week"] >= 1) & (night_orders_df["exp_week"] <= 8)]

    # Build 42,000 x 8 user-week panel cleanly
    uw_counts = (
        night_orders_df.groupby(["customer_id", "exp_week"], as_index=False)
        .size()
        .rename(columns={"size": "orders"})
        if not night_orders_df.empty
        else pd.DataFrame(columns=["customer_id", "exp_week", "orders"])
    )

    weeks_base = pd.DataFrame({"exp_week": list(range(1, 9))})
    panel = users_df[["customer_id", "treat"]].merge(weeks_base, how="cross")
    panel = panel.merge(uw_counts, on=["customer_id", "exp_week"], how="left")
    panel["orders"] = panel["orders"].fillna(0.0).astype(float)

    weekly_rows: List[Dict[str, Any]] = []
    raw_p_list: List[float] = []
    for wk in range(1, 9):
        pw = panel[panel["exp_week"] == wk]
        xt = pw.loc[pw["treat"] == 1, "orders"].values
        xc = pw.loc[pw["treat"] == 0, "orders"].values
        mt, mc = float(xt.mean()), float(xc.mean())
        diff = mt - mc
        se = float(np.sqrt(xt.var(ddof=1) / len(xt) + xc.var(ddof=1) / len(xc)))
        ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
        _, p_val = stats.ttest_ind(xt, xc, equal_var=False)
        raw_p_list.append(float(p_val))
        rel = (diff / mc * 100.0) if mc > 0 else 0.0
        weekly_rows.append({
            "exp_week": wk,
            "dataset_week": wk + 8,
            "week_start": str((pd.Timestamp(LAUNCH_DATE) + pd.Timedelta(days=(wk - 1) * 7)).date()),
            "week_end": str((pd.Timestamp(LAUNCH_DATE) + pd.Timedelta(days=wk * 7 - 1)).date()),
            "treatment_users": n_trt,
            "control_users": n_ctrl,
            "treatment_orders": int(xt.sum()),
            "control_orders": int(xc.sum()),
            "treatment_orders_per_user": round(mt, 4),
            "control_orders_per_user": round(mc, 4),
            "abs_lift": round(diff, 4),
            "abs_ci_95_low": round(ci_low, 4),
            "abs_ci_95_high": round(ci_high, 4),
            "rel_lift_pct": round(rel, 2),
            "rel_ci_95_low": round((ci_low / mc * 100.0), 2) if mc > 0 else 0.0,
            "rel_ci_95_high": round((ci_high / mc * 100.0), 2) if mc > 0 else 0.0,
            "raw_p_value": float(p_val),
        })

    _, holm_wk_p, _, _ = multipletests(raw_p_list, alpha=0.05, method="holm")
    for row, hp in zip(weekly_rows, holm_wk_p):
        row["holm_adjusted_p_value"] = float(hp)

    # Cluster-robust Treatment x Week categorical interaction OLS on 336,000 user-weeks
    y = panel["orders"].values
    treat_col = panel["treat"].values
    wk_vals = panel["exp_week"].values
    groups_cid = panel["customer_id"].values

    X_cols = [np.ones(len(panel)), treat_col]
    col_names = ["const", "treat"]
    for wk in range(2, 9):
        w_ind = (wk_vals == wk).astype(float)
        X_cols.append(w_ind)
        col_names.append(f"week_{wk}")
    for wk in range(2, 9):
        inter = treat_col * (wk_vals == wk).astype(float)
        X_cols.append(inter)
        col_names.append(f"treat_x_week_{wk}")

    X_mat = np.column_stack(X_cols)
    cat_model = sm.OLS(y, X_mat).fit(cov_type="cluster", cov_kwds={"groups": groups_cid})

    # Joint Wald F-test on all 7 treat_x_week interaction terms
    R = np.zeros((7, len(col_names)))
    for i in range(7):
        R[i, 9 + i] = 1.0
    wald_res = cat_model.wald_test(R, scalar=True)

    interactions = []
    for i, wk in enumerate(range(2, 9)):
        idx = 9 + i
        coef = float(cat_model.params[idx])
        se_c = float(cat_model.bse[idx])
        interactions.append({
            "exp_week": wk,
            "interaction_coef_vs_wk1": round(coef, 4),
            "cluster_se": round(se_c, 4),
            "ci_95_low": round(coef - 1.96 * se_c, 4),
            "ci_95_high": round(coef + 1.96 * se_c, 4),
            "p_value": float(cat_model.pvalues[idx]),
        })

    # Linear trend interaction model: orders ~ treat + week_idx + treat*week_idx (week_idx = 0..7)
    wk_idx = (wk_vals - 1).astype(float)
    X_lin = np.column_stack([np.ones(len(panel)), treat_col, wk_idx, treat_col * wk_idx])
    lin_model = sm.OLS(y, X_lin).fit(cov_type="cluster", cov_kwds={"groups": groups_cid})

    # Early (Weeks 1-2) vs Late (Weeks 7-8) user-level difference-in-differences
    early = panel[panel["exp_week"].isin([1, 2])].groupby(["customer_id", "treat"], as_index=False)["orders"].sum()
    late = panel[panel["exp_week"].isin([7, 8])].groupby(["customer_id", "treat"], as_index=False)["orders"].sum()
    merged_el = early.merge(late, on=["customer_id", "treat"], suffixes=("_early", "_late"))
    merged_el["decay"] = merged_el["orders_late"] - merged_el["orders_early"]

    early_diff = float(
        merged_el.loc[merged_el["treat"] == 1, "orders_early"].mean()
        - merged_el.loc[merged_el["treat"] == 0, "orders_early"].mean()
    )
    late_diff = float(
        merged_el.loc[merged_el["treat"] == 1, "orders_late"].mean()
        - merged_el.loc[merged_el["treat"] == 0, "orders_late"].mean()
    )
    _, p_decay = stats.ttest_ind(
        merged_el.loc[merged_el["treat"] == 1, "decay"].values,
        merged_el.loc[merged_el["treat"] == 0, "decay"].values,
        equal_var=False,
    )

    res = {
        "weekly_effects": weekly_rows,
        "interaction_model_clustered": {
            "baseline_week1_lift": round(float(cat_model.params[1]), 4),
            "baseline_week1_p_value": float(cat_model.pvalues[1]),
            "joint_wald_stat": round(float(wald_res.statistic), 4),
            "joint_wald_p_value": float(wald_res.pvalue),
            "week_interactions_vs_week1": interactions,
        },
        "linear_decay_model_clustered": {
            "intercept_week1_lift": round(float(lin_model.params[1]), 4),
            "control_weekly_slope": round(float(lin_model.params[2]), 4),
            "treat_x_week_slope": round(float(lin_model.params[3]), 4),
            "treat_x_week_se": round(float(lin_model.bse[3]), 4),
            "treat_x_week_p_value": float(lin_model.pvalues[3]),
        },
        "early_vs_late_comparison": {
            "early_wks_1_2_orders_per_user_lift": round(early_diff, 4),
            "late_wks_7_8_orders_per_user_lift": round(late_diff, 4),
            "change_late_minus_early": round(late_diff - early_diff, 4),
            "decay_p_value": float(p_decay),
        },
    }
    if ck:
        _EXP_CACHE[ck] = copy.deepcopy(res)
    return res
