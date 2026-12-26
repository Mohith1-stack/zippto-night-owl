from __future__ import annotations

from typing import Any, Dict

from app.services.cleaning import CleaningResult


VALID_EXPERIMENT_GROUPS = {"control", "free_delivery"}


def validate_dimensions_and_integrity(res: CleaningResult) -> Dict[str, Any]:
    """Validate dimension primary keys, valid labels, and referential integrity without fabricating records."""
    cust = res.cleaned_customers
    stores = res.cleaned_stores
    riders = res.cleaned_riders
    exp = res.cleaned_experiment_assignments
    orders = res.cleaned_orders
    refunds = res.refunds

    cust_ids = set(cust["customer_id"])
    store_ids = set(stores["store_id"])
    rider_ids = set(riders["rider_id"])
    order_ids = set(orders["order_id"])

    # Primary key & label checks
    pk_checks = {
        "customers_rows": int(len(cust)),
        "customers_missing_id": int(cust["customer_id"].isna().sum()),
        "customers_duplicate_id": int(cust["customer_id"].duplicated().sum()),
        "customers_unknown_city": int(cust["is_unknown_city"].sum()),
        "stores_rows": int(len(stores)),
        "stores_missing_id": int(stores["store_id"].isna().sum()),
        "stores_duplicate_id": int(stores["store_id"].duplicated().sum()),
        "stores_unknown_city": int(stores["is_unknown_city"].sum()),
        "riders_rows": int(len(riders)),
        "riders_missing_id": int(riders["rider_id"].isna().sum()),
        "riders_duplicate_id": int(riders["rider_id"].duplicated().sum()),
        "riders_unknown_city": int(riders["is_unknown_city"].sum()),
        "experiment_rows": int(len(exp)),
        "experiment_missing_customer_id": int(exp["customer_id"].isna().sum()),
        "experiment_duplicate_customer_id": int(exp["customer_id"].duplicated().sum()),
        "experiment_invalid_group_labels": int((~exp["experiment_group"].isin(VALID_EXPERIMENT_GROUPS)).sum()),
        "cleaned_orders_duplicate_id": int(orders["order_id"].duplicated().sum()),
    }

    # Referential integrity checks
    ord_cust_m = orders.merge(cust[["customer_id", "city"]], on="customer_id", how="left", suffixes=("", "_cust"))
    ord_store_m = orders.merge(stores[["store_id", "city"]], on="store_id", how="left", suffixes=("", "_store"))
    ord_rider_m = orders.merge(riders[["rider_id", "city"]], on="rider_id", how="left", suffixes=("", "_rider"))

    fk_checks = {
        "orders_missing_customer": int((~orders["customer_id"].isin(cust_ids)).sum()),
        "orders_missing_store": int((~orders["store_id"].isin(store_ids)).sum()),
        "orders_missing_rider": int((~orders["rider_id"].isin(rider_ids)).sum()),
        "experiment_missing_customer": int((~exp["customer_id"].isin(cust_ids)).sum()),
        "customers_missing_experiment": int((~cust["customer_id"].isin(set(exp["customer_id"]))).sum()),
        "refunds_missing_parent_order": int((~refunds["base_order_id"].isin(order_ids)).sum()) if not refunds.empty else 0,
        "orders_city_mismatch_customer": int((ord_cust_m["city"] != ord_cust_m["city_cust"]).sum()),
        "orders_city_mismatch_store": int((ord_store_m["city"] != ord_store_m["city_store"]).sum()),
        "orders_city_mismatch_rider": int((ord_rider_m["city"] != ord_rider_m["city_rider"]).sum()),
    }

    all_passed = (
        pk_checks["customers_duplicate_id"] == 0
        and pk_checks["stores_duplicate_id"] == 0
        and pk_checks["riders_duplicate_id"] == 0
        and pk_checks["experiment_duplicate_customer_id"] == 0
        and pk_checks["experiment_invalid_group_labels"] == 0
        and pk_checks["cleaned_orders_duplicate_id"] == 0
        and all(v == 0 for v in fk_checks.values())
    )

    return {
        "primary_key_and_label_checks": pk_checks,
        "referential_integrity_checks": fk_checks,
        "all_checks_passed": bool(all_passed),
    }
