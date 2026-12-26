from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services import health_service

client = TestClient(app)


def test_health_includes_analytics_source():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert "analytics_source" in body
    assert body["analytics_source"] in {"postgresql", "local_sqlite_test_db", "unavailable"}


def test_health_disconnected_reports_analytics_source(monkeypatch):
    monkeypatch.setattr(
        health_service,
        "check_database_connection",
        lambda: ("disconnected", "connection refused"),
    )
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["database"] == "disconnected"
    assert "analytics_source" in body


def test_phase5_trends_and_city_detail():
    trends = client.get("/api/analytics/trends")
    assert trends.status_code == 200
    t_body = trends.json()
    assert len(t_body["daily"]) > 0
    assert len(t_body["weekly"]) == 8  # since launch default is 8 weeks

    detail = client.get("/api/analytics/cities/Bengaluru")
    assert detail.status_code == 200
    d_body = detail.json()
    assert d_body["city"] == "Bengaluru"
    assert 20 <= len(d_body["by_hour"]) <= 24
    assert len(d_body["weekly"]) == 8


def test_phase5_week_and_experiment_group_filters():
    ov_w10 = client.get("/api/analytics/overview?week=10")
    assert ov_w10.status_code == 200
    b_w10 = ov_w10.json()
    assert b_w10["filters"]["week"] == "10"
    assert b_w10["delivered_orders"] > 0
    assert "night_repeat_rate_pct" in b_w10

    ue_trt = client.get("/api/analytics/unit-economics?experiment_group=free_delivery")
    assert ue_trt.status_code == 200
    ue_body = ue_trt.json()
    assert len(ue_body["store_nights_summary"]) == 4
    assert "applicable_store_night_cost" in ue_body["reconciliation"]


def test_phase5_customers_retention_and_docs():
    ret = client.get("/api/analytics/customers/retention")
    assert ret.status_code == 200
    r_body = ret.json()
    assert r_body["summary"]["total_customers"] == 42000
    assert r_body["summary"]["night_customers"] > 0
    assert len(r_body["frequency_distribution"]) >= 4
    assert len(r_body["weekly_new_vs_returning"]) == 8
    assert len(r_body["cohort_retention"]) == 36
    assert len(r_body["daytime_purchasing_overlap"]) == 2

    docs_list = client.get("/api/analytics/docs")
    assert docs_list.status_code == 200
    docs = docs_list.json()
    assert any(d["doc_id"] == "data_quality_report" for d in docs)

    doc_content = client.get("/api/analytics/docs/data_quality_report")
    assert doc_content.status_code == 200
    assert len(doc_content.json()["content"]) > 100

    missing = client.get("/api/analytics/docs/does_not_exist")
    assert missing.status_code == 404


def test_invalid_date_range_returns_422():
    resp = client.get("/api/analytics/overview?start_date=2026-11-01&end_date=2026-10-01")
    assert resp.status_code == 422
