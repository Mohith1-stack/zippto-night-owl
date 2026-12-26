from __future__ import annotations

import fitz
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.core.database import _redact_credentials, get_db, LOCAL_TEST_DB_PATH
from app.main import app as fastapi_app
from app.services.unit_economics import compute_pilot_sensitivity_scenarios

client = TestClient(fastapi_app)


def test_phase9_pilot_sensitivity_scenarios_a_b_c() -> None:
    db_gen = get_db()
    db = next(db_gen)
    try:
        res = compute_pilot_sensitivity_scenarios(db)
        scen_a = {r["threshold_inr"]: r for r in res["scenario_a_basket_thresholds"]}
        assert scen_a[650]["eligible_orders"] == 5221
        assert scen_a[650]["pct_night_orders"] == 17.79
        assert scen_a[650]["observed_var_cm_per_order"] == 130.69

        scen_b = {int(r["rider_cost_per_order"]): r for r in res["scenario_b_rider_costs"]}
        assert scen_b[58]["fully_loaded_cm"] == -631513.43
        assert scen_b[50]["savings_vs_baseline"] == 234744.0
        assert scen_b[50]["fully_loaded_cm_per_order"] == -13.52
        assert scen_b[46]["savings_vs_baseline"] == 352116.0
        assert scen_b[46]["fully_loaded_cm_per_order"] == -9.52

        scen_c = {r["city"]: r for r in res["scenario_c_store_consolidation"]}
        assert scen_c["Hyderabad"]["theoretical_fixed_savings"] == 257600.0
        assert scen_c["Hyderabad"]["theoretical_cm_per_order"] == -1.24
        assert scen_c["Gurugram"]["theoretical_cm_per_order"] == -1.49
        assert len(res["assumptions_not_verified_by_dataset"]) == 3
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass


def test_production_source_control_disables_sqlite_and_requires_postgres(monkeypatch) -> None:
    prod_settings = Settings(
        APP_ENV="production",
        DATABASE_URL="",
        ALLOW_SQLITE_FALLBACK=True,  # Must be ignored in production!
    )
    assert prod_settings.is_production is True
    assert prod_settings.sqlite_fallback_allowed is False
    try:
        prod_settings.validate_startup()
        raise AssertionError("Expected RuntimeError when DATABASE_URL is missing in production")
    except RuntimeError as exc:
        assert "DATABASE_URL" in str(exc)

    # Simulate production mode on live app: /api/ready MUST return 503 with no SQLite fallback
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DATABASE_URL", "")
    r_ready = client.get("/api/ready")
    assert r_ready.status_code == 503
    body = r_ready.json()
    assert body["ready"] is False
    assert body["analytics_source"] == "unavailable"
    assert body["application_status"] == "not_ready"


def test_readiness_endpoint_dev_mode_and_credential_redaction() -> None:
    masked = _redact_credentials("postgresql+psycopg2://zippto_app:dummyRedactedPass99@db.render.com:5432/zippto")
    assert "dummyRedactedPass99" not in masked
    assert "***:***" in masked

    r_ready = client.get("/api/ready")
    assert r_ready.status_code == 200
    body = r_ready.json()
    assert body["ready"] is True
    assert body["schema_ready"] is True
    assert body["analytics_source"] in {"postgresql", "local_sqlite_test_db"}


def test_api_hardening_payload_limit_and_rate_limiting(monkeypatch) -> None:
    # Oversized content-length rejected with 413
    r_big = client.post(
        "/api/assistant/chat",
        content=b"x" * (settings.MAX_REQUEST_BYTES + 100),
        headers={"Content-Type": "application/json"},
    )
    assert r_big.status_code == 413

    # Rate limit enforcement check
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_PER_MINUTE", 2)
    r1 = client.get("/api/analytics/cities")
    r2 = client.get("/api/analytics/cities")
    r3 = client.get("/api/analytics/cities")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429


def test_deliverable_pdfs_and_submission_folder_integrity() -> None:
    repo_root = LOCAL_TEST_DB_PATH.parents[2]
    cfo_pdf = repo_root / "analytics" / "reports" / "CFO_Decision_Memo.pdf"
    master_pdf = repo_root / "analytics" / "reports" / "Zippto_Night_Owl_Final_Report.pdf"
    submission_dir = repo_root / "submission"

    with fitz.open(cfo_pdf) as d_cfo:
        assert len(d_cfo) == 1
        assert "-₹21.52" in d_cfo[0].get_text()

    with fitz.open(master_pdf) as d_master:
        assert len(d_master) >= 10
        full_txt = "\n".join(p.get_text() for p in d_master)
        assert "316,981" in full_txt
        assert "Pilot Sensitivity Scenarios" in full_txt

    expected_submission = {
        "Zippto_Night_Owl_Final_Report.pdf",
        "CFO_Decision_Memo.pdf",
        "CFO_Decision_Memo.md",
        "12_Questions_Answers.md",
        "12_Questions_Answers.csv",
        "Data_Quality_Report.md",
        "Unit_Economics_Report.md",
        "Experiment_Analysis.md",
        "AI_Judgment_Report.md",
        "Forecasting_Report.md",
        "Submission_Readme.md",
    }
    actual = {p.name for p in submission_dir.iterdir() if p.is_file()}
    assert expected_submission.issubset(actual)
