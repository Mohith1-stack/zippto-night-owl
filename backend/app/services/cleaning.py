from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Tuple

import pandas as pd


CANONICAL_CITY_MAP: Dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

LAUNCH_TIMESTAMP_IST = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")


@dataclass
class CleaningResult:
    cleaned_orders: pd.DataFrame
    refunds: pd.DataFrame
    cleaned_customers: pd.DataFrame
    cleaned_stores: pd.DataFrame
    cleaned_riders: pd.DataFrame
    cleaned_experiment_assignments: pd.DataFrame
    unresolved_orders: pd.DataFrame
    unresolved_refunds: pd.DataFrame
    audit: Dict[str, Any]


def normalize_cities(df: pd.DataFrame, city_col: str = "city") -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Map raw city strings into 4 canonical cities and flag any unknown values."""
    out = df.copy()
    raw_series = out[city_col].astype(str)
    normalized_key = raw_series.str.strip().str.lower()
    canonical = normalized_key.map(CANONICAL_CITY_MAP)

    out["city_raw"] = raw_series
    out["is_unknown_city"] = canonical.isna()
    out["city"] = canonical.fillna("UNKNOWN")

    mapping_rows = (
        out.groupby(["city_raw", "city", "is_unknown_city"], dropna=False)
        .size()
        .reset_index(name="row_count")
        .sort_values(["city", "row_count"], ascending=[True, False])
    )
    non_canonical_count = int((out["city_raw"] != out["city"]).sum())
    unknown_count = int(out["is_unknown_city"].sum())

    return out, {
        "canonical_cities": sorted(set(CANONICAL_CITY_MAP.values())),
        "raw_variant_count": int(mapping_rows["city_raw"].nunique()),
        "non_canonical_rows_normalized": non_canonical_count,
        "unknown_city_rows": unknown_count,
        "mapping_breakdown": mapping_rows.to_dict(orient="records"),
    }


def normalize_timestamps_to_ist(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Convert mixed UTC (explicit Z / offset) and naive IST timestamps into tz-aware Asia/Kolkata."""
    out = df.copy()
    raw_ts = out["created_at"].astype(str).str.strip()
    out["created_at_raw"] = raw_ts

    # Distinguish explicit timezone-aware strings (e.g. ending in Z or +HH:MM/-HH:MM) from naive strings
    has_tz_indicator = raw_ts.str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", regex=True, na=False)
    is_utc_z = raw_ts.str.endswith("Z", na=False)

    ist_series = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns, Asia/Kolkata]")

    if has_tz_indicator.any():
        parsed_tz = pd.to_datetime(raw_ts[has_tz_indicator], utc=True, errors="coerce")
        ist_series.loc[has_tz_indicator] = parsed_tz.dt.tz_convert("Asia/Kolkata")

    if (~has_tz_indicator).any():
        parsed_naive = pd.to_datetime(raw_ts[~has_tz_indicator], errors="coerce")
        # Naive timestamps in `app` source_system are documented as IST
        ist_series.loc[~has_tz_indicator] = parsed_naive.dt.tz_localize("Asia/Kolkata")

    invalid_mask = ist_series.isna()
    out["created_at_ist"] = ist_series
    out["is_invalid_timestamp"] = invalid_mask
    out["was_explicit_utc"] = has_tz_indicator

    # Derive IST calendar attributes on valid timestamps
    valid = ~invalid_mask
    out["order_date_ist"] = out.loc[valid, "created_at_ist"].dt.strftime("%Y-%m-%d")
    out["hour_ist"] = pd.Series(pd.NA, index=out.index, dtype="Int64")
    out.loc[valid, "hour_ist"] = out.loc[valid, "created_at_ist"].dt.hour.astype("Int64")

    # Night window: 00:00 <= IST hour < 04:00
    out["day_part"] = pd.NA
    out.loc[valid, "day_part"] = out.loc[valid, "hour_ist"].apply(
        lambda h: "Night" if 0 <= int(h) < 4 else "Day"
    )
    out["is_since_launch"] = False
    out.loc[valid, "is_since_launch"] = out.loc[valid, "created_at_ist"] >= LAUNCH_TIMESTAMP_IST

    # Quantify UTC -> IST classification flips for explicitly UTC-stamped rows
    utc_sub_raw = pd.to_datetime(
        raw_ts[is_utc_z].str.replace("T", " ", regex=False).str.replace("Z", "", regex=False),
        errors="coerce",
    )
    utc_sub_ist = out.loc[is_utc_z, "created_at_ist"]
    raw_night = utc_sub_raw.dt.hour < 4
    ist_night = utc_sub_ist.dt.hour < 4
    launch_naive = pd.Timestamp("2026-09-28 00:00:00")

    flips = {
        "utc_raw_night_actually_ist_day": int((raw_night & (~ist_night)).sum()),
        "utc_raw_day_actually_ist_night": int(((~raw_night) & ist_night).sum()),
        "utc_raw_prelaunch_actually_ist_postlaunch": int(
            ((utc_sub_raw < launch_naive) & (utc_sub_ist >= LAUNCH_TIMESTAMP_IST)).sum()
        ),
    }

    # Check source_system alignment with explicit UTC indicator
    source_vs_utc = (
        pd.crosstab(out["source_system"], out["was_explicit_utc"])
        .rename(columns={False: "naive_ist", True: "explicit_utc"})
        .to_dict(orient="index")
    )

    return out, {
        "explicit_utc_rows": int(has_tz_indicator.sum()),
        "naive_ist_rows": int((~has_tz_indicator).sum()),
        "invalid_timestamp_rows": int(invalid_mask.sum()),
        "source_system_vs_timezone": source_vs_utc,
        "utc_to_ist_boundary_flips": flips,
        "min_ist": str(out.loc[valid, "created_at_ist"].min()) if valid.any() else None,
        "max_ist": str(out.loc[valid, "created_at_ist"].max()) if valid.any() else None,
    }


def detect_and_resolve_duplicates(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Detect exact and conflicting duplicate order_ids.
    Must be executed AFTER city and timestamp normalization so cross-system representations
    (e.g., app IST vs legacy_pos UTC or city spelling variants) can be compared fairly.
    """
    total_raw = len(df)
    unique_order_ids = int(df["order_id"].nunique())
    exact_row_dups = int(df.drop(columns=["city_raw", "created_at_raw", "was_explicit_utc"], errors="ignore").duplicated().sum())

    # Raw exact duplicates before any column additions
    raw_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_raw", "created_at_raw",
        "source_system", "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test",
    ]
    raw_exact_dups = int(df.duplicated(subset=[c for c in raw_cols if c in df.columns]).sum())

    dup_mask = df["order_id"].duplicated(keep=False)
    dup_subset = df[dup_mask].copy()

    # Check raw conflicts (before normalization) via vectorized drop_duplicates
    raw_biz_cols = [c for c in raw_cols if c in df.columns]
    raw_conflicting_ids = (
        int((dup_subset.drop_duplicates(subset=raw_biz_cols)["order_id"].value_counts() > 1).sum())
        if not dup_subset.empty
        else 0
    )

    # Check canonical conflicts (after IST + city normalization, ignoring source_system/raw formatting)
    canonical_biz_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city", "created_at_ist",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test",
    ]
    true_conflicting_ids = (
        int((dup_subset.drop_duplicates(subset=canonical_biz_cols)["order_id"].value_counts() > 1).sum())
        if not dup_subset.empty
        else 0
    )

    # Deterministic retention policy: prefer `app` (native IST) over `legacy_pos`, then earliest raw timestamp
    work = df.copy()
    work["_source_priority"] = work["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    work = work.sort_values(["order_id", "_source_priority", "created_at_raw"], kind="mergesort")

    removed = work[work.duplicated(subset=["order_id"], keep="first")]
    deduped = work.drop_duplicates(subset=["order_id"], keep="first").drop(columns=["_source_priority"]).copy()

    audit = {
        "total_raw_rows": int(total_raw),
        "unique_order_ids": unique_order_ids,
        "exact_raw_duplicate_rows": raw_exact_dups,
        "total_duplicate_rows_removed": int(len(removed)),
        "raw_conflicting_duplicate_order_ids": raw_conflicting_ids,
        "post_normalization_conflicting_order_ids": true_conflicting_ids,
        "remaining_unique_records": int(len(deduped)),
        "removed_by_status": {str(k): int(v) for k, v in removed["status"].value_counts(dropna=False).items()},
        "removed_by_is_test": {str(k): int(v) for k, v in removed["is_test"].value_counts(dropna=False).items()},
        "retention_policy": (
            "Normalize city and IST timestamps first; sort deterministically by source_system "
            "(app before legacy_pos), then created_at_raw; retain first row per order_id."
        ),
        "post_norm_exact_check_count": exact_row_dups,
    }
    return deduped, audit


def run_cleaning_pipeline(
    raw_orders: pd.DataFrame,
    raw_customers: pd.DataFrame,
    raw_stores: pd.DataFrame,
    raw_riders: pd.DataFrame,
    raw_experiment: pd.DataFrame,
) -> CleaningResult:
    """Execute full deterministic Phase 1 cleaning pipeline on raw datasets."""
    # Step 4: City normalization on orders (and validate dimension tables too)
    orders_city, city_audit = normalize_cities(raw_orders, city_col="city")

    # Step 5: Timestamp normalization to Asia/Kolkata
    orders_ts, ts_audit = normalize_timestamps_to_ist(orders_city)

    # Step 3: Duplicate detection & deterministic resolution
    orders_dedup, dup_audit = detect_and_resolve_duplicates(orders_ts)

    # Step 7a: Test order separation
    is_test_mask = orders_dedup["is_test"].astype(bool)
    test_orders_removed = int(is_test_mask.sum())
    non_test = orders_dedup[~is_test_mask].copy()

    # Step 6: Refund separation & reconciliation
    is_refund_mask = non_test["status"] == "REFUNDED"
    refund_rows = non_test[is_refund_mask].copy()
    base_orders = non_test[~is_refund_mask].copy()

    refund_rows["refund_id"] = refund_rows["order_id"]
    refund_rows["base_order_id"] = refund_rows["order_id"].astype(str).str.replace(r"-R.*$", "", regex=True)
    refund_rows["refund_amount"] = refund_rows["gmv"].astype(float)  # preserved as negative value

    delivered_ids = set(base_orders.loc[base_orders["status"] == "DELIVERED", "order_id"])
    all_base_ids = set(base_orders["order_id"])
    refund_rows["has_matching_order"] = refund_rows["base_order_id"].isin(all_base_ids)
    refund_rows["has_matching_delivered_order"] = refund_rows["base_order_id"].isin(delivered_ids)

    orphan_refunds = refund_rows[~refund_rows["has_matching_order"]].copy()
    valid_refunds = refund_rows[refund_rows["has_matching_order"]].copy()

    # Aggregate refunds by base_order_id (supports 1 or multiple refund rows per parent order)
    refund_agg = (
        valid_refunds.groupby("base_order_id", as_index=False)
        .agg(
            refund_count=("refund_id", "count"),
            total_refund_gmv=("refund_amount", "sum"),  # negative sum
        )
    )

    base_orders = base_orders.merge(
        refund_agg, left_on="order_id", right_on="base_order_id", how="left"
    ).drop(columns=["base_order_id"], errors="ignore")
    base_orders["refund_count"] = base_orders["refund_count"].fillna(0).astype(int)
    base_orders["refund_amount_abs"] = (-base_orders["total_refund_gmv"].fillna(0.0)).astype(float)
    base_orders["net_gmv"] = base_orders["gmv"] - base_orders["refund_amount_abs"]
    base_orders["is_delivered"] = base_orders["status"] == "DELIVERED"
    base_orders["is_cancelled"] = base_orders["status"] == "CANCELLED"

    # Flag any unresolved base orders (unknown city or invalid timestamp)
    unresolved_orders = base_orders[base_orders["is_unknown_city"] | base_orders["is_invalid_timestamp"]].copy()
    cleaned_orders = base_orders[~(base_orders["is_unknown_city"] | base_orders["is_invalid_timestamp"])].copy()

    # Clean dimension copies (preserving originals, normalizing whitespace/city)
    cleaned_customers, cust_city_audit = normalize_cities(raw_customers, city_col="city")
    cleaned_customers["signup_date"] = pd.to_datetime(cleaned_customers["signup_date"]).dt.strftime("%Y-%m-%d")

    cleaned_stores, store_city_audit = normalize_cities(raw_stores, city_col="city")
    cleaned_stores["night_enabled"] = cleaned_stores["night_enabled"].astype(bool)

    cleaned_riders, rider_city_audit = normalize_cities(raw_riders, city_col="city")

    cleaned_exp = raw_experiment.copy()
    cleaned_exp["experiment_group"] = cleaned_exp["experiment_group"].astype(str).str.strip()
    cleaned_exp["assigned_at"] = pd.to_datetime(cleaned_exp["assigned_at"]).dt.strftime("%Y-%m-%d")

    # Format created_at_ist cleanly as ISO-8601 +05:30 strings for CSV portability
    for frame in (cleaned_orders, valid_refunds, unresolved_orders, orphan_refunds):
        if not frame.empty and "created_at_ist" in frame.columns:
            frame["created_at_ist"] = frame["created_at_ist"].dt.strftime("%Y-%m-%dT%H:%M:%S%z").str.replace(
                r"(\d{2})(\d{2})$", r"\1:\2", regex=True
            )

    delivered_count = int((cleaned_orders["status"] == "DELIVERED").sum())
    cancelled_count = int((cleaned_orders["status"] == "CANCELLED").sum())

    # Check refund timestamp lag vs parent order
    if not valid_refunds.empty:
        parent_ts = base_orders.set_index("order_id")["created_at_ist"]
        ref_raw_ts = pd.to_datetime(valid_refunds["created_at_ist"])
        par_raw_ts = pd.to_datetime(valid_refunds["base_order_id"].map(parent_ts))
        lag_hours = (ref_raw_ts - par_raw_ts).dt.total_seconds() / 3600.0
        refund_lag_summary = {
            "min_hours": round(float(lag_hours.min()), 2),
            "median_hours": round(float(lag_hours.median()), 2),
            "max_hours": round(float(lag_hours.max()), 2),
        }
    else:
        refund_lag_summary = {}

    refund_audit = {
        "total_unique_refund_rows": int(len(refund_rows)),
        "matched_to_orders": int(len(valid_refunds)),
        "matched_to_delivered_orders": int(refund_rows["has_matching_delivered_order"].sum()),
        "orphan_refunds_without_order": int(len(orphan_refunds)),
        "orders_with_multiple_refunds": int((refund_agg["refund_count"] > 1).sum()),
        "total_refund_amount_negative_inr": round(float(valid_refunds["refund_amount"].sum()), 2),
        "refund_timestamp_lag_vs_parent": refund_lag_summary,
    }

    counts_funnel = [
        {"stage": "Raw orders.csv rows", "before": int(len(raw_orders)), "removed_or_separated": 0, "after": int(len(raw_orders))},
        {"stage": "Duplicate order_id removal", "before": int(len(raw_orders)), "removed_or_separated": dup_audit["total_duplicate_rows_removed"], "after": int(len(orders_dedup))},
        {"stage": "QA test order exclusion (is_test=True)", "before": int(len(orders_dedup)), "removed_or_separated": test_orders_removed, "after": int(len(non_test))},
        {"stage": "Refund row separation (status=REFUNDED -> refunds.csv)", "before": int(len(non_test)), "removed_or_separated": int(len(refund_rows)), "after": int(len(base_orders))},
        {"stage": "Unresolved invalid city/timestamp separation", "before": int(len(base_orders)), "removed_or_separated": int(len(unresolved_orders)), "after": int(len(cleaned_orders))},
        {"stage": "Cancelled orders flagged (excluded from delivered metrics)", "before": int(len(cleaned_orders)), "removed_or_separated": cancelled_count, "after": delivered_count},
    ]

    audit = {
        "counts_funnel": counts_funnel,
        "duplicates": dup_audit,
        "city_normalization": {
            "orders": city_audit,
            "customers": cust_city_audit,
            "stores": store_city_audit,
            "riders": rider_city_audit,
        },
        "timestamp_normalization": ts_audit,
        "test_and_cancelled": {
            "unique_test_orders_excluded": test_orders_removed,
            "unique_cancelled_orders_retained_flagged": cancelled_count,
            "unique_delivered_orders": delivered_count,
        },
        "refunds": refund_audit,
        "unresolved_records": {
            "unresolved_orders": int(len(unresolved_orders)),
            "orphan_refunds": int(len(orphan_refunds)),
        },
    }

    return CleaningResult(
        cleaned_orders=cleaned_orders,
        refunds=valid_refunds,
        cleaned_customers=cleaned_customers,
        cleaned_stores=cleaned_stores,
        cleaned_riders=cleaned_riders,
        cleaned_experiment_assignments=cleaned_exp,
        unresolved_orders=unresolved_orders,
        unresolved_refunds=orphan_refunds,
        audit=audit,
    )
