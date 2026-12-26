from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.unit_economics import DEFAULT_LAUNCH_DATE

MODEL_VERSION = "zippto-night-forecast-v1.0"
CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
SUPPORTED_HORIZONS = {7, 14, 21, 28}
MIN_TRAIN_DAYS = 28
BACKTEST_HORIZON = 7

MODEL_LABELS = {
    "seasonal_naive": "Model A: Seasonal Naive (Lag-7)",
    "dow_baseline": "Model B: Day-of-Week Mean Baseline",
    "poisson_glm": "Model C: Poisson GLM (DoW + Trend)",
    "negbin_glm": "Model D: Negative Binomial GLM (DoW + Trend)",
}

SCENARIO_MULTIPLIERS = {
    "baseline": (1.0, "Baseline operational projection assuming historical fee & promo mix persists."),
    "promo_expiry_minus_10pct": (0.90, "Supplementary non-causal sensitivity: -10% demand shock illustrating promo pull-back."),
    "growth_plus_10pct": (1.10, "Supplementary non-causal sensitivity: +10% demand uplift illustrating city awareness growth."),
}

_FORECAST_CACHE: Dict[Tuple[Any, ...], Any] = {}


def _get_series_signature(db: Session) -> Tuple[str, Optional[str], int]:
    try:
        url_str = str(db.get_bind().url)
    except Exception:
        url_str = "unknown"
    if ":memory:" in url_str or "mode=memory" in url_str:
        return (url_str, None, -1)
    row = db.execute(
        text(
            "SELECT MAX(order_date) AS max_d, COUNT(*) AS cnt FROM fact_orders "
            "WHERE status = 'DELIVERED' AND is_test = FALSE AND day_part = 'Night' AND order_date >= :ld"
        ),
        {"ld": DEFAULT_LAUNCH_DATE},
    ).mappings().one()
    return (url_str, str(row["max_d"]) if row["max_d"] else None, int(row["cnt"] or 0))


def _build_daily_city_series(db: Session) -> pd.DataFrame:
    """
    Construct complete daily post-launch panel (2026-09-28 to max valid date) x night-enabled cities.
    Strictly excludes pre-launch dates so pre-launch zero nights never pollute model training.
    """
    sql = """
        SELECT
            o.order_date,
            o.city,
            COUNT(*) AS night_orders
        FROM fact_orders o
        WHERE o.status = 'DELIVERED'
          AND o.is_test = FALSE
          AND o.day_part = 'Night'
          AND o.order_date >= :launch_date
        GROUP BY o.order_date, o.city
        ORDER BY o.order_date, o.city
    """
    rows = db.execute(text(sql), {"launch_date": DEFAULT_LAUNCH_DATE}).mappings().all()
    obs_df = pd.DataFrame([dict(r) for r in rows])

    city_rows = db.execute(
        text("SELECT DISTINCT city FROM dim_stores WHERE night_enabled = TRUE ORDER BY city")
    ).fetchall()
    cities = sorted([str(r[0]) for r in city_rows]) if city_rows else list(CANONICAL_CITIES)

    if obs_df.empty:
        return pd.DataFrame(
            columns=["date", "city", "night_orders", "weekday", "weekday_idx", "week_num", "demand_observation_status"]
        )

    obs_df["date"] = pd.to_datetime(obs_df["order_date"]).dt.date
    max_obs_date: date = max(obs_df["date"])
    min_obs_date: date = DEFAULT_LAUNCH_DATE

    calendar = [min_obs_date + timedelta(days=i) for i in range((max_obs_date - min_obs_date).days + 1)]
    grid = pd.MultiIndex.from_product([calendar, cities], names=["date", "city"]).to_frame(index=False)

    panel = grid.merge(obs_df[["date", "city", "night_orders"]], on=["date", "city"], how="left")
    panel["night_orders"] = panel["night_orders"].fillna(0).astype(int)
    dt_idx = pd.to_datetime(panel["date"])
    panel["weekday"] = dt_idx.dt.day_name()
    panel["weekday_idx"] = dt_idx.dt.dayofweek.astype(int)
    panel["week_num"] = (((dt_idx - pd.Timestamp(DEFAULT_LAUNCH_DATE)).dt.days) // 7) + 9
    panel["demand_observation_status"] = "observed"
    return panel.sort_values(["date", "city"]).reset_index(drop=True)


def _acf_at_lag(values: np.ndarray, lag: int) -> float:
    if len(values) <= lag + 2:
        return 0.0
    x = values[:-lag]
    y = values[lag:]
    if np.std(x) < 1e-9 or np.std(y) < 1e-9:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def get_forecast_history(db: Session, city: Optional[str] = None) -> Dict[str, Any]:
    """Exploratory time-series diagnostics across post-launch daily night demand."""
    panel = _build_daily_city_series(db)
    if panel.empty:
        return {
            "training_start_date": str(DEFAULT_LAUNCH_DATE),
            "training_end_date": str(DEFAULT_LAUNCH_DATE),
            "total_days": 0,
            "total_night_orders": 0,
            "diagnostics": [],
            "weekday_profile": [],
            "weekly_trend": [],
            "daily_history": [],
        }

    scoped = panel[panel["city"] == city].copy() if city else panel.copy()
    all_daily = (
        scoped.groupby(["date", "weekday", "weekday_idx", "week_num"], as_index=False)["night_orders"]
        .sum()
        .sort_values("date")
    )

    series_map: List[Tuple[str, pd.Series]] = []
    if not city:
        series_map.append(("ALL", all_daily["night_orders"]))
    for c in sorted(scoped["city"].unique()):
        sub = scoped[scoped["city"] == c].sort_values("date")
        series_map.append((c, sub["night_orders"]))

    diagnostics: List[Dict[str, Any]] = []
    for label, s in series_map:
        arr = s.to_numpy(dtype=float)
        mean_v = float(np.mean(arr))
        var_v = float(np.var(arr, ddof=1)) if len(arr) > 1 else 0.0
        q1, q3 = np.percentile(arr, [25, 75])
        iqr = q3 - q1
        outliers = int(np.sum((arr < q1 - 1.5 * iqr) | (arr > q3 + 1.5 * iqr)))
        t_idx = np.arange(len(arr), dtype=float)
        slope, _, _, p_trend, _ = stats.linregress(t_idx, arr) if len(arr) > 2 else (0.0, 0.0, 0.0, 1.0, 0.0)
        diagnostics.append({
            "scope": label,
            "days": int(len(arr)),
            "total_orders": int(arr.sum()),
            "mean_daily_orders": round(mean_v, 2),
            "std_daily_orders": round(float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0, 2),
            "variance": round(var_v, 2),
            "dispersion_ratio_var_over_mean": round(var_v / mean_v, 3) if mean_v > 0 else 0.0,
            "min_daily": int(arr.min()),
            "max_daily": int(arr.max()),
            "zero_demand_days": int(np.sum(arr == 0)),
            "iqr_outlier_days": outliers,
            "acf_lag1": round(_acf_at_lag(arr, 1), 3),
            "acf_lag7": round(_acf_at_lag(arr, 7), 3),
            "linear_trend_slope_per_day": round(float(slope), 4),
            "linear_trend_p_value": round(float(p_trend), 4),
        })

    weekday_profile = [
        {
            "weekday_idx": int(idx),
            "weekday": str(wk),
            "avg_night_orders": round(float(grp["night_orders"].mean()), 2),
            "std_night_orders": round(float(grp["night_orders"].std(ddof=1)) if len(grp) > 1 else 0.0, 2),
        }
        for (idx, wk), grp in all_daily.groupby(["weekday_idx", "weekday"], sort=True)
    ]

    weekly_rows = (
        all_daily.groupby("week_num", as_index=False)
        .agg(
            week_start=("date", "min"),
            week_end=("date", "max"),
            night_orders=("night_orders", "sum"),
            avg_daily_orders=("night_orders", "mean"),
        )
        .sort_values("week_num")
    )
    weekly_rows["wow_change_pct"] = weekly_rows["night_orders"].pct_change() * 100.0
    weekly_trend = [
        {
            "week_num": int(r["week_num"]),
            "week_start": str(r["week_start"]),
            "week_end": str(r["week_end"]),
            "night_orders": int(r["night_orders"]),
            "avg_daily_orders": round(float(r["avg_daily_orders"]), 2),
            "wow_change_pct": round(float(r["wow_change_pct"]), 2) if pd.notna(r["wow_change_pct"]) else None,
        }
        for _, r in weekly_rows.iterrows()
    ]

    daily_history = [
        {
            "date": str(r["date"]),
            "weekday": str(r["weekday"]),
            "week_num": int(r["week_num"]),
            "night_orders": int(r["night_orders"]),
        }
        for _, r in all_daily.iterrows()
    ]

    return {
        "training_start_date": str(all_daily["date"].min()),
        "training_end_date": str(all_daily["date"].max()),
        "total_days": int(len(all_daily)),
        "total_night_orders": int(all_daily["night_orders"].sum()),
        "diagnostics": diagnostics,
        "weekday_profile": weekday_profile,
        "weekly_trend": weekly_trend,
        "daily_history": daily_history,
    }


def _design_matrix(dates: List[date], origin_date: date) -> pd.DataFrame:
    df = pd.DataFrame({"date": pd.to_datetime(dates)})
    df["t"] = ((df["date"] - pd.Timestamp(origin_date)).dt.days / 7.0).astype(float)
    df["wd"] = df["date"].dt.dayofweek.astype(int)
    cols: Dict[str, Any] = {"const": np.ones(len(df), dtype=float), "t": df["t"].to_numpy()}
    for d in range(1, 7):
        cols[f"wd_{d}"] = (df["wd"] == d).astype(float).to_numpy()
    return pd.DataFrame(cols)


def _predict_single_city(
    train_city: pd.DataFrame,
    target_dates: List[date],
    model_name: str,
) -> Tuple[np.ndarray, float]:
    """
    Predict mean daily night orders for one city over `target_dates`, returning `(mu_hat, dispersion_alpha)`.
    """
    tc = train_city.sort_values("date").reset_index(drop=True)
    y = tc["night_orders"].to_numpy(dtype=float)
    train_dates = list(tc["date"])
    origin_date = train_dates[0]

    mean_y = max(1e-6, float(np.mean(y)))
    var_y = float(np.var(y, ddof=1)) if len(y) > 1 else mean_y
    emp_alpha = max(0.0, (var_y - mean_y) / (mean_y ** 2))

    if model_name == "seasonal_naive":
        # Last observed 7-day cycle indexed by weekday
        last7 = tc.tail(7).set_index("weekday_idx")["night_orders"].to_dict()
        preds = np.array([float(last7.get(pd.Timestamp(d).dayofweek, mean_y)) for d in target_dates], dtype=float)
        return np.maximum(0.0, preds), emp_alpha

    if model_name == "dow_baseline":
        dow_means = tc.groupby("weekday_idx")["night_orders"].mean().to_dict()
        preds = np.array([float(dow_means.get(pd.Timestamp(d).dayofweek, mean_y)) for d in target_dates], dtype=float)
        return np.maximum(0.0, preds), emp_alpha

    X_train = _design_matrix(train_dates, origin_date)
    X_pred = _design_matrix(target_dates, origin_date)

    if model_name == "poisson_glm":
        try:
            fit = sm.GLM(y, X_train, family=sm.families.Poisson()).fit()
            preds = fit.predict(X_pred).to_numpy(dtype=float)
            resid_var = float(np.var(y - fit.predict(X_train).to_numpy(dtype=float), ddof=1)) if len(y) > 8 else var_y
            alpha_p = max(0.0, (resid_var - mean_y) / (mean_y ** 2))
            return np.clip(preds, 0.0, mean_y * 5.0 + 50.0), alpha_p
        except Exception:
            preds = np.full(len(target_dates), mean_y, dtype=float)
            return preds, 0.0

    if model_name == "negbin_glm":
        try:
            p_fit = sm.GLM(y, X_train, family=sm.families.Poisson()).fit()
            mu_tr = np.maximum(1e-3, p_fit.predict(X_train).to_numpy(dtype=float))
            # Method-of-moments dispersion from Pearson residuals
            pearson = (y - mu_tr) / np.sqrt(mu_tr)
            chi2_p = float(np.sum(pearson ** 2))
            df_r = max(1, len(y) - X_train.shape[1])
            alpha_nb = max(1e-4, ((chi2_p / df_r) - 1.0) / float(np.mean(mu_tr)))
            nb_fit = sm.GLM(y, X_train, family=sm.families.NegativeBinomial(alpha=alpha_nb)).fit()
            preds = nb_fit.predict(X_pred).to_numpy(dtype=float)
            return np.clip(preds, 0.0, mean_y * 5.0 + 50.0), alpha_nb
        except Exception:
            preds = np.full(len(target_dates), mean_y, dtype=float)
            return preds, emp_alpha

    raise ValueError(f"Unsupported forecast model: {model_name}")


def _simulate_interval_bounds(
    city_mus: Dict[str, np.ndarray],
    city_alphas: Dict[str, float],
    model_name: str,
    n_sims: int = 3000,
    seed: int = 42,
) -> Dict[str, Dict[str, np.ndarray]]:
    """
    Generate coherent nonnegative count prediction intervals (80% & 95%) per city and for ALL cities combined
    by simulating predictive draws per city and summing simulated city paths.
    """
    rng = np.random.default_rng(seed)
    cities = sorted(city_mus.keys())
    horizon = len(city_mus[cities[0]])
    sim_by_city: Dict[str, np.ndarray] = {}

    for c in cities:
        mu = np.maximum(1e-6, city_mus[c])
        alpha = max(0.0, float(city_alphas[c]))
        if model_name == "poisson_glm" or alpha <= 1e-5:
            draws = rng.poisson(lam=mu[None, :], size=(n_sims, horizon)).astype(float)
        else:
            # NegBin parameterized as Gamma-Poisson mixture: lambda ~ Gamma(shape=1/alpha, scale=alpha*mu)
            shape = 1.0 / alpha
            scale = alpha * mu[None, :]
            lam = rng.gamma(shape=shape, scale=scale, size=(n_sims, horizon))
            draws = rng.poisson(lam=lam).astype(float)
        sim_by_city[c] = draws

    sim_total = np.sum([sim_by_city[c] for c in cities], axis=0)
    out: Dict[str, Dict[str, Any]] = {}
    for scope_key, mat in [(c, sim_by_city[c]) for c in cities] + [("ALL", sim_total)]:
        out[scope_key] = {
            "pi_95_low": np.maximum(0.0, np.percentile(mat, 2.5, axis=0)),
            "pi_80_low": np.maximum(0.0, np.percentile(mat, 10.0, axis=0)),
            "pi_80_high": np.percentile(mat, 90.0, axis=0),
            "pi_95_high": np.percentile(mat, 97.5, axis=0),
            "_paths": mat,
        }
    return out


def _compute_error_metrics(y_true: np.ndarray, y_pred: np.ndarray, scale_mae: float) -> Dict[str, float]:
    err = y_pred - y_true
    abs_err = np.abs(err)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    sum_y = float(np.sum(y_true))
    wape = (float(np.sum(abs_err)) / sum_y * 100.0) if sum_y > 0 else 0.0
    mase = (mae / scale_mae) if scale_mae > 1e-9 else 0.0
    bias = float(np.mean(err))
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "wape_pct": round(wape, 3),
        "mase": round(mase, 3),
        "bias": round(bias, 3),
    }


def run_rolling_origin_backtest(db: Session) -> Dict[str, Any]:
    """
    Evaluate all 4 candidate models using strictly chronological rolling-origin folds
    (min_train=28 days, horizon=7 days). Selects the best model out-of-sample.
    """
    sig = _get_series_signature(db)
    ck = (*sig, "backtest")
    if sig[2] >= 0 and ck in _FORECAST_CACHE:
        return _FORECAST_CACHE[ck]

    panel = _build_daily_city_series(db)
    if panel.empty:
        raise ValueError("No post-launch night orders available for forecasting.")

    all_dates = sorted(panel["date"].unique())
    cities = sorted(panel["city"].unique())
    n_days = len(all_dates)

    min_train = min(MIN_TRAIN_DAYS, max(14, n_days - BACKTEST_HORIZON))
    folds: List[Tuple[int, List[date], List[date]]] = []
    origin_idx = min_train
    fold_num = 1
    while origin_idx + BACKTEST_HORIZON <= n_days:
        train_d = all_dates[:origin_idx]
        eval_d = all_dates[origin_idx : origin_idx + BACKTEST_HORIZON]
        folds.append((fold_num, train_d, eval_d))
        fold_num += 1
        origin_idx += BACKTEST_HORIZON

    if not folds and n_days >= 14:
        split = n_days - min(7, n_days // 3)
        folds.append((1, all_dates[:split], all_dates[split:]))

    # Seasonal naive in-sample MAE scale per city & aggregate (for MASE)
    all_agg = panel.groupby("date", as_index=False)["night_orders"].sum().sort_values("date")
    agg_arr = all_agg["night_orders"].to_numpy(dtype=float)
    agg_scale = float(np.mean(np.abs(agg_arr[7:] - agg_arr[:-7]))) if len(agg_arr) > 7 else float(np.std(agg_arr))
    city_scales: Dict[str, float] = {}
    for c in cities:
        c_arr = panel[panel["city"] == c].sort_values("date")["night_orders"].to_numpy(dtype=float)
        city_scales[c] = float(np.mean(np.abs(c_arr[7:] - c_arr[:-7]))) if len(c_arr) > 7 else float(np.std(c_arr))

    models = ["seasonal_naive", "dow_baseline", "poisson_glm", "negbin_glm"]
    overall_rows: List[Dict[str, Any]] = []
    city_rows: List[Dict[str, Any]] = []
    fold_details: List[Dict[str, Any]] = []

    for m in models:
        agg_y_true_list: List[float] = []
        agg_y_pred_list: List[float] = []
        cov80_hits = 0
        cov95_hits = 0
        cov_total = 0
        per_city_true: Dict[str, List[float]] = {c: [] for c in cities}
        per_city_pred: Dict[str, List[float]] = {c: [] for c in cities}

        for f_idx, train_d, eval_d in folds:
            train_sub = panel[panel["date"].isin(train_d)]
            eval_sub = panel[panel["date"].isin(eval_d)]

            city_mus: Dict[str, np.ndarray] = {}
            city_alphas: Dict[str, float] = {}
            for c in cities:
                mu_c, alpha_c = _predict_single_city(train_sub[train_sub["city"] == c], eval_d, m)
                city_mus[c] = mu_c
                city_alphas[c] = alpha_c

            bounds = _simulate_interval_bounds(city_mus, city_alphas, m, n_sims=1500, seed=42 + f_idx)
            agg_pred = np.sum([city_mus[c] for c in cities], axis=0)
            agg_actual = (
                eval_sub.groupby("date")["night_orders"].sum().reindex(eval_d, fill_value=0).to_numpy(dtype=float)
            )
            agg_y_true_list.extend(agg_actual.tolist())
            agg_y_pred_list.extend(agg_pred.tolist())

            b_all = bounds["ALL"]
            cov80_hits += int(np.sum((agg_actual >= b_all["pi_80_low"]) & (agg_actual <= b_all["pi_80_high"])))
            cov95_hits += int(np.sum((agg_actual >= b_all["pi_95_low"]) & (agg_actual <= b_all["pi_95_high"])))
            cov_total += len(eval_d)

            fold_err = _compute_error_metrics(agg_actual, agg_pred, agg_scale)
            fold_details.append({
                "fold": f_idx,
                "model_name": m,
                "train_start": str(train_d[0]),
                "train_end": str(train_d[-1]),
                "eval_start": str(eval_d[0]),
                "eval_end": str(eval_d[-1]),
                **fold_err,
            })

            for c in cities:
                c_actual = (
                    eval_sub[eval_sub["city"] == c]
                    .set_index("date")["night_orders"]
                    .reindex(eval_d, fill_value=0)
                    .to_numpy(dtype=float)
                )
                per_city_true[c].extend(c_actual.tolist())
                per_city_pred[c].extend(city_mus[c].tolist())

        y_t = np.array(agg_y_true_list, dtype=float)
        y_p = np.array(agg_y_pred_list, dtype=float)
        agg_metrics = _compute_error_metrics(y_t, y_p, agg_scale)
        overall_rows.append({
            "model_name": m,
            "display_name": MODEL_LABELS[m],
            "scope": "ALL",
            "n_eval_points": int(len(y_t)),
            **agg_metrics,
            "pi_80_coverage_pct": round(100.0 * cov80_hits / cov_total, 1) if cov_total else 0.0,
            "pi_95_coverage_pct": round(100.0 * cov95_hits / cov_total, 1) if cov_total else 0.0,
        })

        for c in cities:
            cm = _compute_error_metrics(
                np.array(per_city_true[c], dtype=float),
                np.array(per_city_pred[c], dtype=float),
                city_scales[c],
            )
            city_rows.append({
                "model_name": m,
                "display_name": MODEL_LABELS[m],
                "scope": c,
                "n_eval_points": int(len(per_city_true[c])),
                **cm,
                "pi_80_coverage_pct": None,
                "pi_95_coverage_pct": None,
            })

    # Model selection rule: lowest aggregate WAPE, tie-break MAE, prefer simple baseline if within 0.25pp WAPE of baseline
    best_row = min(overall_rows, key=lambda r: (r["wape_pct"], r["mae"]))
    naive_row = next(r for r in overall_rows if r["model_name"] == "seasonal_naive")
    dow_row = next(r for r in overall_rows if r["model_name"] == "dow_baseline")

    selected_row = best_row
    if best_row["model_name"] in {"poisson_glm", "negbin_glm"} and (dow_row["wape_pct"] - best_row["wape_pct"]) < 0.25:
        selected_row = dow_row
        rationale = (
            f"Selected {selected_row['display_name']} (WAPE {selected_row['wape_pct']:.2f}%, MAE {selected_row['mae']:.2f}). "
            f"Complex GLMs ({best_row['model_name']}: WAPE {best_row['wape_pct']:.2f}%) did not beat the simpler weekday baseline by >=0.25pp out-of-sample."
        )
    else:
        others = [
            f"{r['model_name']} ({r['wape_pct']:.2f}%)"
            for r in overall_rows
            if r["model_name"] != selected_row["model_name"]
        ]
        rationale = (
            f"Selected {selected_row['display_name']} based on lowest out-of-sample rolling-origin WAPE "
            f"({selected_row['wape_pct']:.2f}% vs {', '.join(others)}) and MAE ({selected_row['mae']:.2f})."
        )

    res = {
        "model_version": MODEL_VERSION,
        "evaluation_method": "Chronological rolling-origin weekly backtesting",
        "min_train_days": min_train,
        "eval_horizon_days": BACKTEST_HORIZON,
        "num_folds": len(folds),
        "selected_model": selected_row["model_name"],
        "selection_rationale": rationale,
        "overall_comparison": sorted(overall_rows, key=lambda r: (r["wape_pct"], r["mae"])),
        "city_comparison": city_rows,
        "fold_details": fold_details,
    }
    if sig[2] >= 0:
        _FORECAST_CACHE[ck] = res
    return res


def generate_night_forecast(
    db: Session,
    city: Optional[str] = None,
    horizon_days: int = 28,
    forecast_start_date: Optional[date] = None,
    scenario: str = "baseline",
) -> Dict[str, Any]:
    """
    Train selected model on post-launch night history up to dynamic training cutoff,
    produce city-level & additive company totals for `horizon_days` with calibrated 80%/95% prediction intervals.
    """
    if horizon_days not in SUPPORTED_HORIZONS:
        raise ValueError(f"Unsupported horizon_days={horizon_days}; supported values: {sorted(SUPPORTED_HORIZONS)}")
    if scenario not in SCENARIO_MULTIPLIERS:
        raise ValueError(f"Unsupported scenario={scenario}; supported values: {list(SCENARIO_MULTIPLIERS.keys())}")

    sig = _get_series_signature(db)
    ck = (*sig, "forecast", city, horizon_days, str(forecast_start_date), scenario)
    if sig[2] >= 0 and ck in _FORECAST_CACHE:
        return _FORECAST_CACHE[ck]

    panel = _build_daily_city_series(db)
    if panel.empty:
        raise ValueError("No post-launch night order observations found.")

    max_obs_date: date = max(panel["date"])
    min_obs_date: date = min(panel["date"])
    f_start: date = forecast_start_date or (max_obs_date + timedelta(days=1))
    if f_start <= max_obs_date:
        # Strict temporal guardrail: restrict training data strictly prior to forecast_start_date if backdated
        panel = panel[panel["date"] < f_start].copy()
        if panel.empty:
            raise ValueError("No training observations exist prior to requested forecast_start_date.")
        max_obs_date = max(panel["date"])

    backtest = run_rolling_origin_backtest(db)
    selected_model = backtest["selected_model"]
    mult, scenario_note = SCENARIO_MULTIPLIERS[scenario]
    is_baseline = scenario == "baseline"

    target_dates = [f_start + timedelta(days=i) for i in range(horizon_days)]
    cities = sorted(panel["city"].unique())

    city_mus: Dict[str, np.ndarray] = {}
    city_alphas: Dict[str, float] = {}
    for c in cities:
        mu_c, alpha_c = _predict_single_city(panel[panel["city"] == c], target_dates, selected_model)
        city_mus[c] = np.maximum(0.0, mu_c * mult)
        city_alphas[c] = alpha_c

    bounds = _simulate_interval_bounds(city_mus, city_alphas, selected_model, n_sims=4000, seed=42)
    agg_mu = np.sum([city_mus[c] for c in cities], axis=0)

    daily_by_city: List[Dict[str, Any]] = []
    daily_total: List[Dict[str, Any]] = []

    for idx, d in enumerate(target_dates):
        wd_name = pd.Timestamp(d).day_name()
        f_week = (idx // 7) + 1
        city_rounded_sum = 0
        for c in cities:
            pt = float(city_mus[c][idx])
            b = bounds[c]
            daily_by_city.append({
                "date": str(d),
                "weekday": wd_name,
                "horizon_day": idx + 1,
                "forecast_week": f_week,
                "city": c,
                "point_forecast": round(pt, 4),
                "point_forecast_rounded": int(round(pt)),
                "pi_80_low": round(float(b["pi_80_low"][idx]), 2),
                "pi_80_high": round(float(b["pi_80_high"][idx]), 2),
                "pi_95_low": round(float(b["pi_95_low"][idx]), 2),
                "pi_95_high": round(float(b["pi_95_high"][idx]), 2),
                "is_baseline": is_baseline,
            })
            city_rounded_sum += int(round(pt))

        pt_all = float(agg_mu[idx])
        b_all = bounds["ALL"]
        daily_total.append({
            "date": str(d),
            "weekday": wd_name,
            "horizon_day": idx + 1,
            "forecast_week": f_week,
            "city": "ALL",
            "point_forecast": round(pt_all, 4),
            "point_forecast_rounded": int(round(pt_all)),
            "pi_80_low": round(float(b_all["pi_80_low"][idx]), 2),
            "pi_80_high": round(float(b_all["pi_80_high"][idx]), 2),
            "pi_95_low": round(float(b_all["pi_95_low"][idx]), 2),
            "pi_95_high": round(float(b_all["pi_95_high"][idx]), 2),
            "is_baseline": is_baseline,
        })

    scoped_daily = (
        [r for r in daily_by_city if r["city"] == city] if city else daily_total
    )

    # Weekly reconciliation with path-level cumulative prediction intervals (summing full 7-day simulated paths)
    scoped_paths: np.ndarray = bounds[city]["_paths"] if city else bounds["ALL"]["_paths"]
    weekly_forecasts: List[Dict[str, Any]] = []
    num_weeks = horizon_days // 7
    for fw in range(1, num_weeks + 1):
        sub_tot = [r for r in scoped_daily if r["forecast_week"] == fw]
        sub_city = [r for r in daily_by_city if r["forecast_week"] == fw and (not city or r["city"] == city)]
        by_c: Dict[str, float] = {}
        for c in ([city] if city else cities):
            by_c[c] = round(sum(r["point_forecast"] for r in sub_city if r["city"] == c), 2)
        tot_pt = sum(r["point_forecast"] for r in sub_tot)
        wk_path_sums = scoped_paths[:, (fw - 1) * 7 : fw * 7].sum(axis=1)
        weekly_forecasts.append({
            "forecast_week": fw,
            "week_start": sub_tot[0]["date"],
            "week_end": sub_tot[-1]["date"],
            "total_point_forecast": round(tot_pt, 2),
            "total_point_rounded": int(round(tot_pt)),
            "pi_80_low": round(max(0.0, float(np.percentile(wk_path_sums, 10.0))), 2),
            "pi_80_high": round(float(np.percentile(wk_path_sums, 90.0)), 2),
            "pi_95_low": round(max(0.0, float(np.percentile(wk_path_sums, 2.5))), 2),
            "pi_95_high": round(float(np.percentile(wk_path_sums, 97.5)), 2),
            "by_city": by_c,
        })

    # City totals for summary & cities endpoint (path-level cumulative intervals)
    city_totals: List[Dict[str, Any]] = []
    for c in cities:
        sub_c = [r for r in daily_by_city if r["city"] == c]
        tot_c = sum(r["point_forecast"] for r in sub_c)
        c_path_sums = bounds[c]["_paths"].sum(axis=1)
        city_totals.append({
            "city": c,
            "total_point_forecast": round(tot_c, 2),
            "total_point_rounded": int(round(tot_c)),
            "avg_daily_orders": round(tot_c / horizon_days, 2),
            "share_pct": round(100.0 * tot_c / max(1e-9, sum(r["point_forecast"] for r in daily_total)), 2),
            "pi_80_low": round(max(0.0, float(np.percentile(c_path_sums, 10.0))), 2),
            "pi_80_high": round(float(np.percentile(c_path_sums, 90.0)), 2),
            "pi_95_low": round(max(0.0, float(np.percentile(c_path_sums, 2.5))), 2),
            "pi_95_high": round(float(np.percentile(c_path_sums, 97.5)), 2),
        })
    city_totals.sort(key=lambda x: x["total_point_forecast"], reverse=True)

    highest_city = city_totals[0]["city"] if not city else city
    total_horizon = sum(r["point_forecast"] for r in scoped_daily)
    horizon_path_sums = scoped_paths.sum(axis=1)
    sel_perf = next(
        (r for r in (backtest["city_comparison"] if city else backtest["overall_comparison"])
         if r["model_name"] == selected_model and (not city or r["scope"] == city)),
        backtest["overall_comparison"][0],
    )

    reconciled_cities = abs(
        sum(x["total_point_forecast"] for x in city_totals) - sum(r["point_forecast"] for r in daily_total)
    ) < 0.05

    assumptions = [
        f"Historical forecast projection generated using cutoff date {max_obs_date} (horizon {target_dates[0]} to {target_dates[-1]}); not an upcoming live forecast unless refreshed with newer observations.",
        scenario_note,
        "Assumes historical post-launch allocation (~50% free_delivery / ~50% control) and ₹25 base fee policy remain unchanged.",
        "Assumes 00:00–03:59 Asia/Kolkata operating hours and the 16 night-enabled stores remain unchanged.",
        "Assumes no external supply shocks, weather disruptions, or unannounced promotional campaigns.",
        "Predicts order demand volume only; does not forecast unit margin or store profitability.",
    ]
    limitations = [
        f"Short history: only {len(panel['date'].unique())} post-launch days (8 weeks) exist after 2026-09-28; seasonal cycles beyond 7 days cannot be learned.",
        "80%/95% cumulative intervals are derived from quantiles of complete simulated multi-day paths rather than naive sums of daily bounds.",
        "Experiment novelty decay in treatment cohorts creates mild downward drift risk if fee subsidies expire.",
    ]

    result = {
        "model_version": MODEL_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "training_start_date": str(min_obs_date),
        "training_end_date": str(max_obs_date),
        "training_days": int(len(panel["date"].unique())),
        "forecast_start_date": str(target_dates[0]),
        "forecast_end_date": str(target_dates[-1]),
        "horizon_days": horizon_days,
        "city_scope": city or "ALL",
        "scenario": scenario,
        "selected_model": selected_model,
        "selected_model_display": MODEL_LABELS[selected_model],
        "selection_rationale": backtest["selection_rationale"],
        "summary": {
            "total_forecast_orders": round(total_horizon, 2),
            "total_forecast_orders_rounded": int(round(total_horizon)),
            "expected_weekly_orders": round(total_horizon / num_weeks, 2),
            "avg_daily_orders": round(total_horizon / horizon_days, 2),
            "highest_demand_city": highest_city,
            "backtest_mae": sel_perf["mae"],
            "backtest_rmse": sel_perf["rmse"],
            "backtest_wape_pct": sel_perf["wape_pct"],
            "backtest_mase": sel_perf["mase"],
            "backtest_bias": sel_perf["bias"],
            "pi_80_total_low": round(max(0.0, float(np.percentile(horizon_path_sums, 10.0))), 2),
            "pi_80_total_high": round(float(np.percentile(horizon_path_sums, 90.0)), 2),
            "pi_95_total_low": round(max(0.0, float(np.percentile(horizon_path_sums, 2.5))), 2),
            "pi_95_total_high": round(float(np.percentile(horizon_path_sums, 97.5)), 2),
        },
        "assumptions": assumptions,
        "limitations": limitations,
        "daily_forecasts": scoped_daily,
        "weekly_forecasts": weekly_forecasts,
        # Auxiliary fields reused by /cities endpoint without duplicate computation
        "_city_totals": city_totals,
        "_daily_by_city": daily_by_city,
        "_reconciled_total_equals_city_sum": reconciled_cities,
    }
    if sig[2] >= 0:
        _FORECAST_CACHE[ck] = result
    return result


def get_forecast_cities_breakdown(
    db: Session,
    horizon_days: int = 28,
    forecast_start_date: Optional[date] = None,
    scenario: str = "baseline",
) -> Dict[str, Any]:
    fc = generate_night_forecast(
        db,
        city=None,
        horizon_days=horizon_days,
        forecast_start_date=forecast_start_date,
        scenario=scenario,
    )
    return {
        "model_version": fc["model_version"],
        "forecast_start_date": fc["forecast_start_date"],
        "forecast_end_date": fc["forecast_end_date"],
        "horizon_days": fc["horizon_days"],
        "selected_model": fc["selected_model"],
        "reconciled_total_equals_city_sum": fc["_reconciled_total_equals_city_sum"],
        "city_totals": fc["_city_totals"],
        "daily_by_city": fc["_daily_by_city"],
    }
