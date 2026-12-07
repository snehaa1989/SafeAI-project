import json
from collections import Counter
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.data import dashboard, deterioration, normalize, summarize
from backend.main import DATA_PATH, create_app


def row(**changes):
    return {"date": "2026-10-01", "service": "example", "region": "ap-south-1",
            "requests": 1000, "errors": 10, "p95_ms": 100, "cost_usd": 2, **changes}


@pytest.fixture
def dataset():
    return normalize(json.loads(DATA_PATH.read_text(encoding="utf-8")))


def test_real_dataset_findings(dataset):
    assert dataset["source_rows"] == 241
    assert len(dataset["rows"]) == 238
    assert len(dataset["services"]) == 8
    assert Counter(i["code"] for i in dataset["issues"]) == {
        "missing_metric": 2, "invalid_metric": 1, "exact_duplicate": 1,
        "normalized_identity": 1, "conflicting_key": 2}
    result = dashboard(dataset, date(2026, 10, 1), date(2026, 10, 30))
    assert result["quality"]["missing_service_days"] == [
        {"service": "payments-api", "date": "2026-10-19"},
        {"service": "web-gateway", "date": "2026-10-19"}]
    assert result["summary"]["latency_record_count"] == 236
    assert result["summary"]["cost_record_count"] == 237
    flagged = [s["service"] for s in result["services"]
               if s["deterioration"]["status"] == "deteriorating"]
    assert flagged == ["search"]


def test_normalization_does_not_mutate_source():
    raw = [row(service=" Example ", cost_usd=-5)]
    result = normalize(raw)
    assert raw[0]["cost_usd"] == -5
    assert raw[0]["service"] == " Example "
    assert result["rows"][0]["cost_usd"] is None
    assert result["rows"][0]["service"] == "example"


def test_duplicate_and_conflict_policy():
    original = row()
    assert len(normalize([original, original.copy()])["rows"]) == 1
    assert normalize([original, row(service="Example", requests=2000)])["rows"] == []


def test_weighted_rate_and_matched_cost_denominator():
    result = summarize([row(requests=100, errors=10, cost_usd=None),
                        row(requests=900, errors=0, cost_usd=9)])
    assert result["error_rate_pct"] == 1  # Averaging daily rates would incorrectly give 5%.
    assert result["cost_per_1000_requests_usd"] == 10
    assert result["cost_requests"] == 900


def test_missing_and_zero_are_distinct():
    empty = summarize([])
    assert empty["requests"] is None
    assert empty["cost_usd"] is None
    assert empty["max_daily_p95_ms"] is None
    zero = summarize([row(requests=0, errors=0, cost_usd=0, p95_ms=None)])
    assert zero["requests"] == 0
    assert zero["cost_usd"] == 0
    assert zero["error_rate_pct"] is None
    assert zero["cost_per_1000_requests_usd"] is None
    assert zero["max_daily_p95_ms"] is None


@pytest.mark.parametrize("changes", [
    {"requests": -1}, {"errors": 1001}, {"requests": True},
    {"date": "2026-02-30"}, {"service": " "}])
def test_invalid_records_rejected(changes):
    assert normalize([row(**changes)])["rows"] == []


def test_missing_latencies_preserved_and_sorted():
    result = normalize([row(date="2026-10-02", p95_ms=None), row()])
    assert [r["date"] for r in result["rows"]] == ["2026-10-01", "2026-10-02"]
    assert result["rows"][1]["p95_ms"] is None


def test_deterioration_thresholds_and_insufficient_data():
    rows = [row(date=(date(2026, 10, 1) + timedelta(days=i)).isoformat(),
                errors=10 if i < 7 else 20, p95_ms=100 if i < 7 else 150) for i in range(14)]
    result = deterioration(rows, date(2026, 10, 1), date(2026, 10, 14))
    assert result["status"] == "deteriorating"
    assert len(result["reasons"]) == 2
    assert deterioration(rows[:-1], date(2026, 10, 1), date(2026, 10, 14))["status"] == "insufficient_data"
    assert deterioration(rows, date(2026, 10, 8), date(2026, 10, 14))["status"] == "insufficient_data"


def test_partial_latency_does_not_claim_healthy():
    rows = [row(date=(date(2026, 10, 1) + timedelta(days=i)).isoformat(),
                p95_ms=None if i == 1 else 100) for i in range(14)]
    result = deterioration(rows, date(2026, 10, 1), date(2026, 10, 14))
    assert result["status"] == "insufficient_data"
    assert result["latency"] is None
    assert result["error_rate"] is not None


def test_api_filters_errors_and_missing_day():
    with TestClient(create_app()) as client:
        assert client.get("/api/health").json() == {"status": "ok", "application": "OpsPulse", "data_status": "ready"}
        response = client.get("/api/dashboard")
        assert response.status_code == 200
        assert response.json()["summary"]["record_count"] == 238
        result = client.get("/api/dashboard", params={"service": "WEB-GATEWAY",
                            "start_date": "2026-10-19", "end_date": "2026-10-19"}).json()
        assert result["summary"]["requests"] is None
        assert result["daily"][0]["error_rate_pct"] is None
        for params in ({"service": "unknown"}, {"start_date": "nonsense"},
                       {"start_date": "2026-10-20", "end_date": "2026-10-10"},
                       {"end_date": "2026-11-01"}):
            assert client.get("/api/dashboard", params=params).status_code == 422


def test_services_usage_and_quality_audit():
    original = DATA_PATH.read_bytes()
    with TestClient(create_app()) as client:
        services = client.get("/api/services").json()
        assert services["count"] == 8
        assert services["services"] == sorted(services["services"])
        usage = client.get("/api/usage").json()
        assert usage["count"] == 238
        assert [r["date"] for r in usage["records"]] == sorted(r["date"] for r in usage["records"])
        assert usage["quality"]["counts"] == {
            "source_records": 241, "usable_records": 238, "corrected_records": 2,
            "excluded_records": 3, "duplicate_records": 1, "conflicting_records": 2,
            "incomplete_records": 3}
        conflicts = [w for w in usage["quality"]["excluded_records"] if w["code"] == "conflicting_key"]
        assert {w["record"]["requests"] for w in conflicts} == {95398, 588035}
        selected = client.get("/api/usage", params={"service": "auth-api", "start_date": "2026-10-15",
                                                  "end_date": "2026-10-15"}).json()
        assert selected["count"] == 1
        assert selected["records"][0]["p95_ms"] is None
        assert len(selected["quality"]["warnings"]) == 1
        result = client.get("/api/dashboard").json()
        assert result["insights"][0]["service"] == "search"
        assert result["insights"][0]["action"]
    assert DATA_PATH.read_bytes() == original


def test_empty_dataset_endpoints(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")
    with TestClient(create_app(path)) as client:
        assert client.get("/api/health").json()["data_status"] == "empty"
        assert client.get("/api/services").json()["services"] == []
        assert client.get("/api/usage").json()["records"] == []
        result = client.get("/api/dashboard").json()
        assert result["status"] == "no_data"
        assert result["summary"]["error_rate_pct"] is None
        assert result["effective_date_range"] == {"start_date": None, "end_date": None}
        assert result["daily"] == []
        assert client.get("/api/dashboard?service=unknown").status_code == 422
        assert client.get("/api/dashboard?start_date=2026-10-02&end_date=2026-10-01").status_code == 422


def test_all_invalid_dataset_exposes_warnings(tmp_path):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps([row(date="bad"), row(errors=2000)]), encoding="utf-8")
    with TestClient(create_app(path)) as client:
        result = client.get("/api/dashboard").json()
        assert result["status"] == "no_data"
        assert result["quality"]["counts"]["excluded_records"] == 2
        assert len(result["quality"]["warnings"]) == 2
