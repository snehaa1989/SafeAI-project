"""Small synthetic examples with hand-calculated expectations."""

import copy
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.data import dashboard, normalize, quality_report, select_rows, summarize
from backend.main import create_app


def record(day: int, service: str = "alpha", **changes) -> dict:
    return {"date": f"2026-10-{day:02d}", "service": service, "region": "ap-south-1",
            "requests": 100, "errors": 10, "p95_ms": 100, "cost_usd": 1, **changes}


@pytest.fixture
def source() -> list[dict]:
    # Deliberately unordered; beta and day 5 would overwhelm the selected KPIs
    # if either the service filter or upper date boundary were ignored.
    return [record(5, errors=100, p95_ms=10000),
            record(2, "beta", requests=5000, errors=500, p95_ms=1500, cost_usd=50),
            record(4, requests=500, errors=5, p95_ms=None, cost_usd=None),
            record(1),
            record(3, "beta", requests=1000, errors=10, p95_ms=300, cost_usd=10),
            record(2, requests=900, errors=0, p95_ms=200, cost_usd=9)]


def test_confirmed_quality_rules_preserve_originals_and_count_source_rows():
    first = record(1)
    conflict = record(2, "beta", requests=200)
    variant = record(2, " BETA ", requests=999)
    incomplete = record(3, p95_ms=None, cost_usd=-4)
    raw = [record(4, "beta"), incomplete, conflict, variant, first, first.copy()]
    original = copy.deepcopy(raw)

    dataset = normalize(raw)
    report = quality_report(dataset, date(2026, 10, 1), date(2026, 10, 4), None)

    assert raw == original
    assert [(r["date"], r["service"]) for r in dataset["rows"]] == [
        ("2026-10-01", "alpha"), ("2026-10-03", "alpha"), ("2026-10-04", "beta")]
    assert dataset["rows"][1]["cost_usd"] is None
    assert dataset["rows"][1]["p95_ms"] is None
    assert report["counts"] == {
        "source_records": 6, "usable_records": 3, "corrected_records": 2,
        "excluded_records": 3, "duplicate_records": 1, "conflicting_records": 2,
        "incomplete_records": 1,  # One row missing two metrics is one incomplete record.
    }
    conflicts = [w for w in report["excluded_records"] if w["code"] == "conflicting_key"]
    assert [w["record"] for w in conflicts] == [conflict, variant]
    invalid_cost = next(w for w in report["warnings"] if w["code"] == "invalid_metric")
    assert invalid_cost["record"]["cost_usd"] == -4
    assert invalid_cost["source_row"] == 2


@pytest.mark.parametrize("start,end,expected_dates", [
    (1, 2, ["2026-10-01", "2026-10-02"]),
    (2, 4, ["2026-10-02", "2026-10-04"]),
    (2, 2, ["2026-10-02"]),
    (3, 3, []),
])
def test_date_filter_includes_both_boundaries(source, start, end, expected_dates):
    rows = select_rows(normalize(source), date(2026, 10, start), date(2026, 10, end), "alpha")
    assert [r["date"] for r in rows] == expected_dates
    assert all(r["service"] == "alpha" for r in rows)


def test_service_filter_isolates_kpis_daily_values_and_service_summaries(source):
    dataset = normalize(source)
    result = dashboard(dataset, date(2026, 10, 1), date(2026, 10, 2), "alpha")
    summary = result["summary"]
    assert summary["requests"] == 1000
    assert summary["errors"] == 10
    assert summary["error_rate_pct"] == pytest.approx(1)  # 10/1000; not (10% + 0%)/2.
    assert summary["cost_usd"] == 10
    assert summary["cost_per_1000_requests_usd"] == pytest.approx(10)
    assert summary["max_daily_p95_ms"] == 200  # Neither a mean nor a pooled P95.
    assert summary["max_daily_p95_at"] == {
        "service": "alpha", "date": "2026-10-02", "region": "ap-south-1"}
    assert [d["requests"] for d in result["daily"]] == [100, 900]
    assert [s["service"] for s in result["services"]] == ["alpha"]
    assert result["services"][0]["requests"] == 1000
    assert result["available_services"] == ["alpha", "beta"]
    assert len(select_rows(dataset, date(2026, 10, 1), date(2026, 10, 5))) == 6
    assert [r["requests"] for r in select_rows(dataset, date(2026, 10, 1), date(2026, 10, 5), "beta")] == [5000, 1000]


def test_missing_day_is_a_gap_and_missing_cost_uses_paired_denominator(source):
    result = dashboard(normalize(source), date(2026, 10, 2), date(2026, 10, 4), "alpha")
    assert [d["requests"] for d in result["daily"]] == [900, None, 500]
    assert [d["cost_usd"] for d in result["daily"]] == [9, None, None]
    assert result["quality"]["missing_service_days"] == [{"service": "alpha", "date": "2026-10-03"}]
    assert result["summary"]["observed_service_days"] == 2
    assert result["summary"]["expected_service_days"] == 3
    assert result["summary"]["error_rate_pct"] == pytest.approx(100 * 5 / 1400)
    assert result["summary"]["cost_requests"] == 900
    assert result["summary"]["cost_per_1000_requests_usd"] == 10
    assert result["summary"]["latency_record_count"] == 1


def test_all_missing_metrics_remain_null_with_observed_requests():
    result = summarize(normalize([record(1, cost_usd=None, p95_ms=None)])["rows"])
    assert result["requests"] == 100
    assert result["error_rate_pct"] == 10
    assert result["cost_usd"] is None
    assert result["cost_requests"] is None
    assert result["cost_per_1000_requests_usd"] is None
    assert result["max_daily_p95_ms"] is None


def test_cost_with_zero_requests_keeps_spend_but_not_undefined_unit_cost():
    result = summarize(normalize([record(1, requests=0, errors=0, cost_usd=7)])["rows"])
    assert result["cost_usd"] == 7
    assert result["cost_requests"] == 0
    assert result["cost_per_1000_requests_usd"] is None
    assert result["error_rate_pct"] is None


def test_selected_quality_warnings_do_not_leak_other_services_or_dates(source):
    result = dashboard(normalize(source), date(2026, 10, 1), date(2026, 10, 2), "alpha")
    assert result["quality"]["warnings"] == []  # Nulls are on Oct 4, outside selection.
    result = dashboard(normalize(source), date(2026, 10, 4), date(2026, 10, 4), "beta")
    assert result["quality"]["warnings"] == []  # Oct 4 nulls belong to alpha.
    assert result["status"] == "no_data"
    assert result["summary"]["requests"] is None
    assert result["summary"]["error_rate_pct"] is None
    assert result["insights"] == []


def test_api_integration_with_temporary_source(source, tmp_path: Path):
    path = tmp_path / "usage.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    original = path.read_bytes()
    with TestClient(create_app(path)) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/services").json()["services"] == ["alpha", "beta"]
        filters = {"service": " ALPHA ", "start_date": "2026-10-01", "end_date": "2026-10-02"}
        response = client.get("/api/dashboard", params=filters)
        assert response.status_code == 200
        body = response.json()
        assert body["filters"]["service"] == "alpha"
        assert body["effective_date_range"] == {"start_date": "2026-10-01", "end_date": "2026-10-02"}
        assert body["summary"]["requests"] == 1000
        assert body["summary"]["error_rate_pct"] == 1
        usage = client.get("/api/usage", params=filters)
        assert usage.status_code == 200
        assert usage.json()["count"] == 2
        assert [r["date"] for r in usage.json()["records"]] == ["2026-10-01", "2026-10-02"]
        empty = client.get("/api/dashboard", params={**filters, "start_date": "2026-10-03", "end_date": "2026-10-03"})
        assert empty.status_code == 200
        assert empty.json()["status"] == "no_data"
        assert empty.json()["daily"][0]["requests"] is None
        for endpoint in ("/api/usage", "/api/dashboard"):
            assert client.get(endpoint, params={"service": "unknown"}).status_code == 422
            assert client.get(endpoint, params={"start_date": "2026-10-04", "end_date": "2026-10-02"}).status_code == 422
    assert path.read_bytes() == original
