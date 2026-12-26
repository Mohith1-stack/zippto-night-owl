from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import check_database_connection, engine as pg_engine  # noqa: E402
from app.services.migrations import apply_migrations  # noqa: E402
from app.services.question_answers import (  # noqa: E402
    compute_all_12_questions,
    verify_sql_vs_pandas_reconciliation,
)
from app.services.unit_economics import compute_unit_economics  # noqa: E402
from app.services.warehouse_loader import load_warehouse  # noqa: E402


def _make_local_test_engine(db_path: Path):
    if db_path.exists():
        db_path.unlink()
    eng = create_engine(f"sqlite:///{db_path}")

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return eng


def _write_reports(
    reports_dir: Path,
    questions: list[dict],
    ue: dict,
    recon: dict,
    db_mode: str,
) -> None:
    reports_dir.mkdir(parents=True, exist_ok=True)

    # 1. 12_questions_answers.csv
    csv_path = reports_dir / "12_questions_answers.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "Question Number",
                "Business Question",
                "Answer",
                "SQL Query",
                "Methodology",
                "Validation Status",
            ],
        )
        writer.writeheader()
        for q in questions:
            writer.writerow({
                "Question Number": q["question_number"],
                "Business Question": q["business_question"],
                "Answer": q["answer"],
                "SQL Query": " ".join(q["sql_query"].split()),
                "Methodology": q["metric_definition"],
                "Validation Status": f"{q['validation_status']} ({db_mode})",
            })

    # 2. 12_questions_answers.md
    md_lines = [
        "# Zippto Night Owl — The 12 Business Questions (Phase 3)",
        "",
        f"*Execution Engine:* `{db_mode}` | *SQL vs Pandas Reconciliation:* `{'PASSED' if recon['all_reconciled'] else 'FAILED'}`",
        "",
        "| # | Business Question | Answer | SQL Query | Methodology | Validation Status |",
        "|---:|---|---|---|---|---|",
    ]
    for q in questions:
        sql_oneline = " ".join(q["sql_query"].split()).replace("|", "\\|")
        ans_clean = q["answer"].replace("|", "\\|")
        meth_clean = q["metric_definition"].replace("|", "\\|")
        md_lines.append(
            f"| {q['question_number']} | {q['business_question']} | **{ans_clean}** | `{sql_oneline}` | {meth_clean} | {q['validation_status']} ({db_mode}) |"
        )
    (reports_dir / "12_questions_answers.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # 3. unit_economics.md
    ue_lines = [
        "# Zippto Night Owl — Unit Economics Report (Phase 3)",
        "",
        f"*Scope:* Post-Launch (`order_date >= 2026-09-28 IST`, Delivered Orders) | *Engine:* `{db_mode}`",
        f"*Fixed Store-Night Cost Reconciliation:* Eligible = `INR {ue['reconciliation']['total_eligible_store_night_cost']:,.2f}` | City Sum = `INR {ue['reconciliation']['sum_city_night_store_cost']:,.2f}` | Hour-Band Sum = `INR {ue['reconciliation']['sum_hour_band_night_store_cost']:,.2f}` | Reconciled = `{ue['reconciliation']['reconciled']}`",
        "",
        "## 1. Day vs Night Contribution Margin Waterfall",
        "",
        "| Segment | Delivered Orders | GMV (INR) | Discounts (INR) | Goods Margin 22% (INR) | Delivery Fees (INR) | Net Revenue (INR) | Rider Costs (INR) | Packaging (INR) | Night Store Costs (INR) | Contribution Margin (INR) | CM / Order (INR) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in ue["day_vs_night"]:
        ue_lines.append(
            f"| {row['segment']} | {row['delivered_orders']:,} | {row['gmv']:,.2f} | {row['discounts']:,.2f} | "
            f"{row['gross_profit']:,.2f} | {row['delivery_fee_revenue']:,.2f} | {row['net_revenue']:,.2f} | "
            f"{row['rider_costs']:,.2f} | {row['packaging_costs']:,.2f} | {row['night_store_costs']:,.2f} | "
            f"{row['contribution_margin']:,.2f} | **{row['contribution_margin_per_order']:+.2f}** |"
        )

    ue_lines.extend([
        "",
        "## 2. City Breakdown (Night vs Day)",
        "",
        "| Segment | Orders | Net Revenue (INR) | Rider + Packaging (INR) | Night Store Costs (INR) | Contribution Margin (INR) | CM / Order (INR) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in ue["by_city"]:
        rp = row["rider_costs"] + row["packaging_costs"]
        ue_lines.append(
            f"| {row['segment']} | {row['delivered_orders']:,} | {row['net_revenue']:,.2f} | {rp:,.2f} | "
            f"{row['night_store_costs']:,.2f} | {row['contribution_margin']:,.2f} | **{row['contribution_margin_per_order']:+.2f}** |"
        )

    ue_lines.extend([
        "",
        "## 3. Hour-Band Breakdown (Allocated Store-Night Fixed Costs Reconciled to 100%)",
        "",
        "| Hour Band | Orders | Net Revenue / Ord (INR) | Rider / Ord (INR) | Pack / Ord (INR) | Night Store / Ord (INR) | CM / Order (INR) | Total CM (INR) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in ue["by_hour_band"]:
        ue_lines.append(
            f"| {row['hour_band']} | {row['delivered_orders']:,} | {row['net_revenue_per_order']:,.2f} | "
            f"{row['rider_cost_per_order']:,.2f} | {row['packaging_cost_per_order']:,.2f} | "
            f"{row['night_store_cost_per_order']:,.2f} | **{row['contribution_margin_per_order']:+.2f}** | {row['contribution_margin']:,.2f} |"
        )

    ue_lines.extend([
        "",
        "## 4. City x Hour Band Breakdown (Night Hours)",
        "",
        "| City & Hour Band | Orders | Net Revenue (INR) | Rider + Pack (INR) | Night Store Cost (INR) | Total CM (INR) | CM / Order (INR) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in ue["by_city_hour_band"]:
        if row["day_part"] == "Night":
            rp = row["rider_costs"] + row["packaging_costs"]
            seg_label = f"{row['city']} - {row['hour_band']}"
            ue_lines.append(
                f"| {seg_label} | {row['delivered_orders']:,} | {row['net_revenue']:,.2f} | {rp:,.2f} | "
                f"{row['night_store_costs']:,.2f} | {row['contribution_margin']:,.2f} | **{row['contribution_margin_per_order']:+.2f}** |"
            )

    (reports_dir / "unit_economics.md").write_text("\n".join(ue_lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Zippto Night Owl Phase 3 analytics & report generation")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    parser.add_argument("--reports-dir", type=Path, default=PROJECT_ROOT / "analytics" / "reports")
    args = parser.parse_args()

    pg_status, pg_detail = check_database_connection()
    if pg_status == "connected":
        target_engine = pg_engine
        db_mode = "postgresql"
    else:
        test_db_path = args.processed_dir / "zippto_test_warehouse.db"
        target_engine = _make_local_test_engine(test_db_path)
        db_mode = "local_sqlite_test_db (postgresql_pending)"

    apply_migrations(target_engine)
    load_warehouse(target_engine, args.raw_dir, args.processed_dir, chunk_size=50000)

    SessionLocalTest = sessionmaker(autocommit=False, autoflush=False, bind=target_engine)
    with SessionLocalTest() as db:
        questions = compute_all_12_questions(db)
        ue = compute_unit_economics(db)
        recon = verify_sql_vs_pandas_reconciliation(db, args.processed_dir, args.raw_dir)

    _write_reports(args.reports_dir, questions, ue, recon, db_mode)

    print(
        json.dumps(
            {
                "postgresql_status": pg_status,
                "postgresql_detail": pg_detail if pg_status != "connected" else None,
                "execution_mode": db_mode,
                "reconciliation": recon["checks"],
                "all_reconciled": recon["all_reconciled"],
                "unit_economics_reconciliation": ue["reconciliation"],
                "answers": {f"Q{q['question_number']}": q["answer"] for q in questions},
            },
            indent=2,
        )
    )
    if not recon["all_reconciled"] or not ue["reconciliation"]["reconciled"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
