"""Deterministic investigation heuristics, not contractual service-level objectives."""

from datetime import date, timedelta
from math import isclose
from statistics import median
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from backend.data import UsageRow

MIN_WEEK_REQUESTS = 1000
MIN_DAY_REQUESTS = 100
MIN_CURRENT_ERRORS = 20
ERROR_CHANGE_PP = 0.5
ERROR_RELATIVE_INCREASE = 50
LATENCY_CHANGE_MS = 50
LATENCY_RELATIVE_INCREASE = 30
USAGE_CHANGE_REQUESTS = 10_000
USAGE_RELATIVE_CHANGE = 50
DEFAULT_INSIGHT_LIMIT = 3


def reaches(value: float, threshold: float) -> bool:
    """Include exact boundaries despite binary floating-point roundoff."""
    return value >= threshold or isclose(value, threshold, rel_tol=1e-12, abs_tol=1e-12)


def relative_change(before: float, after: float) -> float | None:
    return 100 * (after - before) / before if before > 0 else None


def deterioration(rows: list['UsageRow'], start: date | None, end: date | None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "insufficient_data", "reasons": [], "current_start": None,
        "current_end": None, "previous_start": None, "previous_end": None,
        "error_rate": None, "latency": None, "usage": None,
        "unavailable_reasons": {},
    }

    def unavailable(reason: str) -> dict[str, Any]:
        result["unavailable_reasons"] = dict.fromkeys(("error_rate", "latency", "usage"), reason)
        return result

    if start is None or end is None:
        return unavailable("No date coverage is available.")
    if (end - start).days < 13:
        return unavailable("Select at least 14 calendar days for two complete seven-day windows.")
    current_start = end - timedelta(days=6)
    previous_start = end - timedelta(days=13)
    result.update(current_start=current_start.isoformat(), current_end=end.isoformat(),
                  previous_start=previous_start.isoformat(),
                  previous_end=(current_start - timedelta(days=1)).isoformat())
    windows = [[r for r in rows if lo.isoformat() <= r["date"] <= hi.isoformat()]
               for lo, hi in ((previous_start, current_start - timedelta(days=1)), (current_start, end))]
    if any(len(w) != 7 or len({r["date"] for r in w}) != 7 for w in windows):
        return unavailable("Each window needs seven distinct daily observations; missing or conflicting days are not filled.")
    if len({r["region"] for w in windows for r in w}) != 1:
        return unavailable("Comparison requires the same single region in both windows.")

    previous_requests, current_requests = [sum(r["requests"] for r in w) for w in windows]
    if previous_requests >= MIN_WEEK_REQUESTS:
        change = current_requests - previous_requests
        relative = relative_change(previous_requests, current_requests)
        result["usage"] = {"previous_requests": previous_requests, "current_requests": current_requests,
                           "change_requests": change, "relative_change_pct": relative,
                           "flagged": abs(change) >= USAGE_CHANGE_REQUESTS and reaches(abs(relative), USAGE_RELATIVE_CHANGE)}
    else:
        result["unavailable_reasons"]["usage"] = f"Usage comparison requires at least {MIN_WEEK_REQUESTS:,} requests in the previous week."

    enough_volume = (min(previous_requests, current_requests) >= MIN_WEEK_REQUESTS
                     and all(r["requests"] >= MIN_DAY_REQUESTS for w in windows for r in w))
    if not enough_volume:
        reason = f"Performance comparison requires at least {MIN_WEEK_REQUESTS:,} requests per week and {MIN_DAY_REQUESTS} per day."
        result["unavailable_reasons"].update(error_rate=reason, latency=reason)
        return result

    previous_errors, current_errors = [sum(r["errors"] for r in w) for w in windows]
    before = 100 * previous_errors / previous_requests
    after = 100 * current_errors / current_requests
    relative = relative_change(before, after)
    # A zero baseline has no defined relative change; retain the absolute and event-count gates.
    flagged = (reaches(after - before, ERROR_CHANGE_PP) and current_errors >= MIN_CURRENT_ERRORS
               and (before == 0 or reaches(relative, ERROR_RELATIVE_INCREASE)))
    result["error_rate"] = {"previous_pct": before, "current_pct": after,
                            "change_pp": after - before, "relative_change_pct": relative,
                            "current_errors": current_errors, "current_requests": current_requests,
                            "flagged": flagged}
    if flagged:
        result["reasons"].append("Weighted error rate exceeded the absolute, relative, and event-count gates.")

    if any(r["p95_ms"] is None for w in windows for r in w):
        result["unavailable_reasons"]["latency"] = "Latency comparison requires all 14 daily P95 observations; missing latency is not zero."
    else:
        before, after = [median(r["p95_ms"] for r in w) for w in windows]
        if before <= 0:
            result["unavailable_reasons"]["latency"] = "Previous median daily P95 must be positive for a relative comparison."
        else:
            relative = relative_change(before, after)
            flagged = reaches(after - before, LATENCY_CHANGE_MS) and reaches(relative, LATENCY_RELATIVE_INCREASE)
            result["latency"] = {"previous_median_daily_p95_ms": before,
                                 "current_median_daily_p95_ms": after,
                                 "change_ms": after - before, "relative_change_pct": relative,
                                 "current_requests": current_requests, "flagged": flagged}
            if flagged:
                result["reasons"].append("Median daily P95 increased by at least 30% and 50 ms.")

    result["status"] = ("deteriorating" if result["reasons"] else
                        "no_deterioration_detected" if result["latency"] is not None else "insufficient_data")
    return result


def make_insight(service: str, signal: dict[str, Any], metric: str, label: str,
                 before: float, after: float, unit: str, change_unit: str,
                 level: str, message: str, action: str) -> dict[str, Any]:
    return {"id": f"{service}:{metric}", "service": service, "metric": metric, "metric_label": label,
            "type": "usage_change" if metric == "requests" else "deterioration",
            "previous_value": before, "current_value": after, "unit": unit,
            "absolute_change": after - before, "change_unit": change_unit,
            "relative_change_pct": relative_change(before, after), "attention_level": level,
            "message": message, "action": action,
            "previous_period": {"start_date": signal["previous_start"], "end_date": signal["previous_end"]},
            "current_period": {"start_date": signal["current_start"], "end_date": signal["current_end"]}}


def insights_for(services: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Performance first, then traffic decline, then growth. Never alert on coverage alone."""
    ranked: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
    for service in services:
        name, signal = service["service"], service["deterioration"]
        error, latency, usage = (signal[k] for k in ("error_rate", "latency", "usage"))
        if error and error["flagged"]:
            insight = make_insight(name, signal, "error_rate_pct", "Request-weighted error rate",
                                   error["previous_pct"], error["current_pct"], "%", "percentage points", "high",
                                   "A larger share of requests failed across equal seven-day windows. Request volume is accounted for in the rate.",
                                   "Inspect error categories, recent deployments, and upstream failures; compare affected endpoints.")
            ranked.append(((0, -error["current_errors"], -error["change_pp"], name), insight))
        if latency and latency["flagged"]:
            insight = make_insight(name, signal, "median_daily_p95_ms", "Median daily P95 latency",
                                   latency["previous_median_daily_p95_ms"], latency["current_median_daily_p95_ms"], "ms", "ms", "high",
                                   "Typical daily tail latency increased materially. This is a median of daily P95 values, not a combined weekly P95.",
                                   "Review slow endpoints, dependency latency, saturation, and recent changes; check whether traffic changed too.")
            ranked.append(((1, -latency["current_requests"], -latency["relative_change_pct"], name), insight))
        if usage and usage["flagged"]:
            increase = usage["change_requests"] > 0
            context = ("Performance deterioration was also detected; investigate that separately."
                       if signal["status"] == "deteriorating" else
                       "No performance deterioration was detected in the available comparisons."
                       if signal["status"] == "no_deterioration_detected" else
                       "Performance could not be fully assessed because observations or volume are insufficient.")
            insight = make_insight(name, signal, "requests", "Weekly request volume",
                                   usage["previous_requests"], usage["current_requests"], "requests", "requests",
                                   "info" if increase else "medium",
                                   ("Usage increased substantially; increased usage alone is not degradation. " if increase else
                                    "Usage decreased substantially; a decline alone does not establish an outage. ") + context,
                                   "Check planned demand changes and capacity headroom." if increase else
                                   "Check instrumentation, routing, scheduled demand, and upstream traffic before assuming a service failure.")
            ranked.append(((3 if increase else 2, -abs(usage["change_requests"]), 0, name), insight))
    return [insight for _, insight in sorted(ranked, key=lambda item: item[0])]
