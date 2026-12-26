"""
Reproducible Dataset Acquisition & Integrity Verification Script for Zippto Night Owl.

Downloads the public CloudFront dataset archive to data/raw/ and verifies all required files.
"""
from __future__ import annotations

import hashlib
import urllib.request
import zipfile
from pathlib import Path

DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
REQUIRED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_sheet.json",
    "cost_rider_by_hour.csv",
    "questions.md",
]


def main() -> int:
    root_dir = Path(__file__).resolve().parents[1]
    raw_dir = root_dir / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = root_dir / "data" / "zippto_night_owl_v1.1.zip"

    print(f"Downloading dataset archive from:\n  {DATASET_URL}")
    urllib.request.urlretrieve(DATASET_URL, zip_path)

    sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    print(f"Downloaded {zip_path.stat().st_size:,} bytes | SHA256: {sha256}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            fname = Path(member).name
            if not fname or member.endswith("/"):
                continue
            target = raw_dir / fname
            with zf.open(member) as src, target.open("wb") as dst:
                dst.write(src.read())

    missing = [f for f in REQUIRED_FILES if not (raw_dir / f).is_file()]
    if missing:
        raise RuntimeError(f"Missing expected dataset files after extraction: {missing}")

    print(f"Verified all {len(REQUIRED_FILES)} raw dataset files inside {raw_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
