from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd


EXPECTED_CSV_SCHEMAS: Dict[str, List[str]] = {
    "orders.csv": [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at",
        "source_system",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ],
    "customers.csv": ["customer_id", "city", "signup_date"],
    "stores.csv": ["store_id", "city", "night_enabled"],
    "riders.csv": ["rider_id", "city"],
    "experiment_assignment.csv": ["customer_id", "experiment_group", "assigned_at"],
    "cost_rider_by_hour.csv": ["hour", "rider_cost_per_order"],
}

EXPECTED_COST_JSON_KEYS = {
    "gross_margin_on_goods",
    "packaging_cost_per_order",
    "night_store_cost_per_store_per_night_inr",
}

REQUIRED_FILES = list(EXPECTED_CSV_SCHEMAS.keys()) + ["cost_sheet.json", "questions.md"]


class IngestionError(RuntimeError):
    """Raised when raw files are missing, unreadable, or fail schema validation."""


@dataclass
class RawDatasetBundle:
    raw_dir: Path
    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _validate_columns(df: pd.DataFrame, filename: str, expected_cols: List[str]) -> None:
    missing = [c for c in expected_cols if c not in df.columns]
    if missing:
        raise IngestionError(f"{filename} is missing required columns: {missing}")
    if df.empty:
        raise IngestionError(f"{filename} is empty (0 rows).")


def ingest_raw_datasets(raw_dir: Path) -> RawDatasetBundle:
    """Load and schema-validate all raw CSV/JSON files without mutating originals."""
    if not raw_dir.exists() or not raw_dir.is_dir():
        raise IngestionError(f"Raw data directory does not exist: {raw_dir}")

    missing_files = [f for f in REQUIRED_FILES if not (raw_dir / f).is_file()]
    if missing_files:
        raise IngestionError(f"Missing required raw files in {raw_dir}: {missing_files}")

    ingested_at = datetime.now(timezone.utc).isoformat()
    file_metadata: Dict[str, Any] = {}
    frames: Dict[str, pd.DataFrame] = {}

    for filename, expected_cols in EXPECTED_CSV_SCHEMAS.items():
        path = raw_dir / filename
        try:
            df = pd.read_csv(path, low_memory=False)
        except Exception as exc:
            raise IngestionError(f"Failed to parse CSV {filename}: {exc}") from exc

        _validate_columns(df, filename, expected_cols)
        frames[filename] = df
        file_metadata[filename] = {
            "path": str(path),
            "size_bytes": path.stat().st_size,
            "sha256": _sha256_file(path),
            "rows": int(len(df)),
            "columns": list(df.columns),
            "schema_valid": True,
        }

    cost_path = raw_dir / "cost_sheet.json"
    try:
        with cost_path.open("r", encoding="utf-8") as f:
            cost_sheet = json.load(f)
    except Exception as exc:
        raise IngestionError(f"Failed to parse JSON cost_sheet.json: {exc}") from exc

    if not isinstance(cost_sheet, dict) or not EXPECTED_COST_JSON_KEYS.issubset(cost_sheet.keys()):
        missing_keys = sorted(EXPECTED_COST_JSON_KEYS - set(cost_sheet.keys() if isinstance(cost_sheet, dict) else []))
        raise IngestionError(f"cost_sheet.json missing expected keys: {missing_keys}")

    file_metadata["cost_sheet.json"] = {
        "path": str(cost_path),
        "size_bytes": cost_path.stat().st_size,
        "sha256": _sha256_file(cost_path),
        "keys": list(cost_sheet.keys()),
        "schema_valid": True,
    }

    q_path = raw_dir / "questions.md"
    file_metadata["questions.md"] = {
        "path": str(q_path),
        "size_bytes": q_path.stat().st_size,
        "sha256": _sha256_file(q_path),
        "schema_valid": True,
    }

    return RawDatasetBundle(
        raw_dir=raw_dir,
        orders=frames["orders.csv"],
        customers=frames["customers.csv"],
        stores=frames["stores.csv"],
        riders=frames["riders.csv"],
        experiment_assignment=frames["experiment_assignment.csv"],
        cost_rider_by_hour=frames["cost_rider_by_hour.csv"],
        cost_sheet=cost_sheet,
        metadata={
            "ingested_at_utc": ingested_at,
            "raw_dir": str(raw_dir),
            "files": file_metadata,
        },
    )
