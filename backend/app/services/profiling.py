from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from app.services.ingestion import RawDatasetBundle


def _profile_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    return {
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "null_counts": {col: int(cnt) for col, cnt in df.isna().sum().items()},
        "unique_counts": {col: int(df[col].nunique(dropna=True)) for col in df.columns},
        "exact_duplicate_rows": int(df.duplicated().sum()),
    }


def profile_raw_bundle(bundle: RawDatasetBundle) -> Dict[str, Any]:
    """Generate a comprehensive, freshly computed data profiling report from raw files."""
    orders = bundle.orders
    customers = bundle.customers
    stores = bundle.stores
    riders = bundle.riders
    exp = bundle.experiment_assignment
    rider_cost = bundle.cost_rider_by_hour

    # Timestamp format profiling
    ts_str = orders["created_at"].astype(str)
    has_iso_z = ts_str.str.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
    has_naive = ts_str.str.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    # Numeric distributions on orders
    num_cols = ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]
    num_summary = {}
    for col in num_cols:
        s = pd.to_numeric(orders[col], errors="coerce")
        num_summary[col] = {
            "count": int(s.notna().sum()),
            "nulls": int(s.isna().sum()),
            "min": round(float(s.min()), 4) if s.notna().any() else None,
            "p25": round(float(s.quantile(0.25)), 4) if s.notna().any() else None,
            "median": round(float(s.median()), 4) if s.notna().any() else None,
            "mean": round(float(s.mean()), 4) if s.notna().any() else None,
            "p75": round(float(s.quantile(0.75)), 4) if s.notna().any() else None,
            "max": round(float(s.max()), 4) if s.notna().any() else None,
        }

    # Invalid value checks on raw orders
    non_refund = orders[orders["status"] != "REFUNDED"]
    invalid_checks = {
        "negative_gmv_non_refund": int((non_refund["gmv"] <= 0).sum()),
        "negative_discount": int((orders["discount"] < 0).sum()),
        "negative_delivery_fee": int((orders["delivery_fee"] < 0).sum()),
        "delivered_missing_delivered_minutes": int(
            ((orders["status"] == "DELIVERED") & orders["delivered_minutes"].isna()).sum()
        ),
        "non_delivered_with_delivered_minutes": int(
            ((orders["status"] != "DELIVERED") & orders["delivered_minutes"].notna()).sum()
        ),
    }

    # Raw foreign-key checks (excluding QA test orders from customer check separately)
    non_test_orders = orders[~orders["is_test"].astype(bool)]
    fk_raw = {
        "all_orders_missing_customer_id": int((~orders["customer_id"].isin(customers["customer_id"])).sum()),
        "non_test_orders_missing_customer_id": int(
            (~non_test_orders["customer_id"].isin(customers["customer_id"])).sum()
        ),
        "orders_missing_store_id": int((~orders["store_id"].isin(stores["store_id"])).sum()),
        "orders_missing_rider_id": int((~orders["rider_id"].isin(riders["rider_id"])).sum()),
        "customers_missing_experiment_assignment": int(
            (~customers["customer_id"].isin(exp["customer_id"])).sum()
        ),
    }

    return {
        "tables": {
            "orders": _profile_dataframe(orders),
            "customers": _profile_dataframe(customers),
            "stores": _profile_dataframe(stores),
            "riders": _profile_dataframe(riders),
            "experiment_assignment": _profile_dataframe(exp),
            "cost_rider_by_hour": _profile_dataframe(rider_cost),
        },
        "orders_breakdown": {
            "duplicate_order_ids": int(orders["order_id"].duplicated().sum()),
            "exact_duplicate_rows": int(orders.duplicated().sum()),
            "status_counts": {str(k): int(v) for k, v in orders["status"].value_counts(dropna=False).items()},
            "source_system_counts": {
                str(k): int(v) for k, v in orders["source_system"].value_counts(dropna=False).items()
            },
            "is_test_counts": {str(k): int(v) for k, v in orders["is_test"].value_counts(dropna=False).items()},
            "promo_code_counts": {
                ("NULL" if pd.isna(k) else str(k)): int(v)
                for k, v in orders["promo_code"].value_counts(dropna=False).items()
            },
            "city_raw_counts": {str(k): int(v) for k, v in orders["city"].value_counts(dropna=False).items()},
            "timestamp_format_counts": {
                "iso_utc_Z": int(has_iso_z.sum()),
                "naive_YYYY_MM_DD_HH_MM_SS": int(has_naive.sum()),
                "other_or_invalid": int((~(has_iso_z | has_naive)).sum()),
            },
            "numeric_distributions": num_summary,
            "invalid_value_checks": invalid_checks,
        },
        "experiment_breakdown": {
            "group_counts": {
                str(k): int(v) for k, v in exp["experiment_group"].value_counts(dropna=False).items()
            },
            "assigned_at_counts": {
                str(k): int(v) for k, v in exp["assigned_at"].value_counts(dropna=False).items()
            },
        },
        "raw_foreign_keys": fk_raw,
    }
