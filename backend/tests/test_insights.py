from datetime import date, timedelta

import pytest

from backend.data import dashboard, normalize
from backend.insights import deterioration, insights_for

START, END = date(2026, 10, 1), date(2026, 10, 14)


def rows(before=None, after=None, service="example"):
    base = {"service": service, "region": "ap-south-1", "requests": 2000,
            "errors": 20, "p95_ms": 100, "cost_usd": 2}
    return [{**base, **((before or {}) if i < 7 else (after or {})),
             "date": (START + timedelta(days=i)).isoformat()} for i in range(14)]


def assess(records):
    signal = deterioration(records, START, END)
    return signal, insights_for([{"service": records[0]["service"], "deterioration": signal}])


def test_growth_does_not_imply_degradation():
    signal, insights = assess(rows(after={"requests": 4000, "errors": 40}))
    assert signal["status"] == "no_deterioration_detected"
    assert len(insights) == 1
    assert insights[0]["type"] == "usage_change"
    assert insights[0]["attention_level"] == "info"
    assert insights[0]["relative_change_pct"] == 100


def test_observed_zero_traffic_is_different_from_missing_day():
    records = rows(after={"requests": 0, "errors": 0, "p95_ms": None})
    signal, insights = assess(records)
    assert signal["error_rate"] is None
    assert insights[0]["attention_level"] == "medium"
    assert insights[0]["current_value"] == 0
    assert insights[0]["relative_change_pct"] == -100
    assert assess(records[:-1])[1] == []


def test_tiny_request_denominators_and_zero_usage_baseline_abstain():
    for requests in (0, 10):
        signal, insights = assess(rows(before={"requests": requests, "errors": 0},
                                        after={"requests": 20, "errors": 10, "p95_ms": 500}))
        assert signal["status"] == "insufficient_data"
        assert insights == []
        assert "usage" in signal["unavailable_reasons"]


def test_low_current_error_count_suppresses_alert():
    _, insights = assess(rows(before={"requests": 150, "errors": 0}, after={"requests": 150, "errors": 1}))
    assert insights == []  # 0.67 percentage-point rise, but only seven observed errors.


@pytest.mark.parametrize("after", [
    {"errors": 29},  # Below the 0.5pp and 50% error gates.
    {"p95_ms": 149},  # Above 30% but below the 50ms absolute latency gate.
    {"requests": 3000, "errors": 30},  # 50% traffic rise but fewer than 10,000 extra requests.
])
def test_below_threshold_changes_do_not_alert(after):
    assert assess(rows(after=after))[1] == []


def test_exact_error_and_latency_thresholds():
    _, insights = assess(rows(after={"errors": 30, "p95_ms": 150}))
    assert [i["metric"] for i in insights] == ["error_rate_pct", "median_daily_p95_ms"]
    assert insights[0]["absolute_change"] == 0.5
    assert insights[0]["relative_change_pct"] == 50


def test_zero_error_baseline_uses_absolute_gate_without_infinity():
    _, insights = assess(rows(before={"errors": 0}, after={"errors": 20}))
    assert insights[0]["relative_change_pct"] is None
    assert insights[0]["absolute_change"] == 1


@pytest.mark.parametrize("before,after", [(4, 14), (32, 48)])
def test_error_threshold_roundoff_does_not_suppress_boundary(before, after):
    # 0.2% -> 0.7% is exactly +0.5pp; 1.6% -> 2.4% is exactly +50%.
    # Neither boundary is exactly representable in binary floating point.
    _, insights = assess(rows(before={"errors": before}, after={"errors": after}))
    assert [i["metric"] for i in insights] == ["error_rate_pct"]
    assert insights[0]["previous_value"] == pytest.approx(before / 2000 * 100)
    assert insights[0]["current_value"] == pytest.approx(after / 2000 * 100)


def test_missing_latency_does_not_hide_error_deterioration():
    records = rows(after={"errors": 60})
    records[0]["p95_ms"] = None
    signal, insights = assess(records)
    assert signal["latency"] is None
    assert "latency" in signal["unavailable_reasons"]
    assert [i["metric"] for i in insights] == ["error_rate_pct"]


def test_equivalent_windows_and_mixed_regions():
    records = rows(after={"errors": 60})
    assert deterioration(records, START + timedelta(days=1), END)["error_rate"] is None
    records[0]["region"] = "other-region"
    assert assess(records)[1] == []


def test_neutral_without_invented_alerts():
    signal, insights = assess(rows())
    assert signal["status"] == "no_deterioration_detected"
    assert insights == []


def test_ranking_complete_payload_and_default_limit():
    raw = (rows(after={"errors": 40, "p95_ms": 200}, service="degraded")
           + rows(after={"requests": 0, "errors": 0}, service="decline")
           + rows(after={"requests": 4000, "errors": 40}, service="growth"))
    result = dashboard(normalize(raw), START, END)
    assert result["insight_default_limit"] == 3
    assert len(result["insights"]) == 4  # UI reveals more only on explicit expansion.
    assert [i["attention_level"] for i in result["insights"]] == ["high", "high", "medium", "info"]
    for insight in result["insights"]:
        assert {"service", "metric", "previous_value", "current_value", "absolute_change",
                "relative_change_pct", "attention_level", "message", "action"} <= insight.keys()
        assert insight["current_period"] == {"start_date": "2026-10-08", "end_date": "2026-10-14"}
        assert insight["previous_period"] == {"start_date": "2026-10-01", "end_date": "2026-10-07"}
    assert result["insights"] == dashboard(normalize(list(reversed(raw))), START, END)["insights"]
