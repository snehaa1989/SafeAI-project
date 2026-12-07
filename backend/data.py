"""Small, explicit data pipeline. Source rows are never modified on disk."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import isfinite
from typing import Any, TypedDict

from backend.insights import DEFAULT_INSIGHT_LIMIT, deterioration, insights_for


class UsageRow(TypedDict):
    date: str
    service: str
    region: str
    requests: int
    errors: int
    p95_ms: int | float | None
    cost_usd: int | float | None
    source_row: int


class Issue(TypedDict):
    code: str
    source_row: int
    field: str | None
    record: Any


class Dataset(TypedDict):
    rows: list[UsageRow]
    services: list[str]
    dates: list[date]
    issues: list[Issue]
    source_rows: int


# Counts are distinct source rows within each category; categories may overlap.
EXCLUDED_CODES = {"invalid_schema", "invalid_date", "invalid_identity", "invalid_value",
                  "invalid_counts", "exact_duplicate", "conflicting_key"}
ISSUE_MESSAGES = {
    "invalid_schema": "Record excluded: expected the seven supplied dataset fields.",
    "invalid_date": "Record excluded: date is not a valid YYYY-MM-DD value.",
    "invalid_identity": "Record excluded: service or region is missing or invalid.",
    "invalid_value": "Record excluded: a field contains an unsupported non-scalar value.",
    "invalid_counts": "Record excluded: counts must be nonnegative integers and errors cannot exceed requests.",
    "exact_duplicate": "Repeated source record excluded; the first copy is retained for validation.",
    "conflicting_key": "Conflicting date/service/region records excluded from KPIs; originals retained for review.",
    "normalized_identity": "Whitespace/case normalized in service or region; original identity retained in this warning.",
    "missing_metric": "Metric is missing; retained as null without imputation.",
    "invalid_metric": "Invalid metric replaced with null; other valid metrics remain usable.",
}

FIELDS = {"date", "service", "region", "requests", "errors", "p95_ms", "cost_usd"}


def number(value: Any) -> bool:
    return type(value) in (int, float) and isfinite(value)


def normalize(raw: Any) -> Dataset:
    if not isinstance(raw, list):
        raise ValueError("Dataset must be a JSON array")
    issues: list[Issue] = []
    groups: dict[tuple[str, str, str], list[UsageRow]] = defaultdict(list)
    seen: set[tuple[Any, ...]] = set()
    services: set[str] = set()
    dates: set[date] = set()
    for index, source in enumerate(raw, 1):
        def issue(code: str, field: str | None = None) -> None:
            issues.append({"code": code, "source_row": index, "field": field,
                           "record": source})

        if not isinstance(source, dict) or set(source) != FIELDS:
            issue("invalid_schema")
            continue
        try:
            day = date.fromisoformat(source["date"])
            if day.isoformat() != source["date"]:
                raise ValueError()
        except (ValueError, TypeError):
            issue("invalid_date", "date")
            continue
        if any(not isinstance(source[k], str) or not source[k].strip()
               for k in ("service", "region")):
            issue("invalid_identity")
            continue
        row: UsageRow = dict(source)
        row["service"] = source["service"].strip().lower()
        row["region"] = source["region"].strip().lower()
        services.add(row["service"])
        dates.add(day)
        if any(row[k] != source[k] for k in ("service", "region")):
            issue("normalized_identity")
        fingerprint = tuple(source[k] for k in sorted(FIELDS))
        # Values have scalar types in the supplied schema; malformed values are rejected below.
        try:
            if fingerprint in seen:
                issue("exact_duplicate")
                continue
            seen.add(fingerprint)
        except TypeError:
            issue("invalid_value")
            continue
        if (any(type(row[k]) is not int or row[k] < 0 for k in ("requests", "errors"))
                or row["errors"] > row["requests"]):
            issue("invalid_counts")
            continue
        for field in ("p95_ms", "cost_usd"):
            value = row[field]
            if value is None:
                issue("missing_metric", field)
            elif not number(value) or value < 0:
                issue("invalid_metric", field)
                row[field] = None
        row["source_row"] = index
        groups[(row["date"], row["service"], row["region"])].append(row)

    rows: list[UsageRow] = []
    for group in groups.values():
        if len(group) > 1:
            for row in group:
                issues.append({"code": "conflicting_key", "source_row": row["source_row"],
                               "field": "service", "record": raw[row["source_row"] - 1]})
        else:
            rows.extend(group)
    return {"rows": sorted(rows, key=lambda r: (r["date"], r["service"], r["region"])),
            "services": sorted(services), "dates": sorted(dates), "issues": issues,
            "source_rows": len(raw)}


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def summarize(rows: list[UsageRow]) -> dict[str, Any]:
    requests = sum(r["requests"] for r in rows) if rows else None
    errors = sum(r["errors"] for r in rows) if rows else None
    latency = [r for r in rows if r["p95_ms"] is not None]
    costs = [r for r in rows if r["cost_usd"] is not None]
    cost = round(sum(r["cost_usd"] for r in costs), 2) if costs else None
    cost_requests = sum(r["requests"] for r in costs) if costs else None
    worst = max(latency, key=lambda r: r["p95_ms"], default=None)
    return {"requests": requests, "errors": errors,
            "error_rate_pct": 100 * errors / requests if requests else None,
            "max_daily_p95_ms": worst["p95_ms"] if worst else None,
            "max_daily_p95_at": {k: worst[k] for k in ("service", "date", "region")} if worst else None,
            "cost_usd": cost,
            "cost_per_1000_requests_usd": 1000 * cost / cost_requests if cost_requests else None,
            "cost_requests": cost_requests, "record_count": len(rows),
            "latency_record_count": len(latency), "cost_record_count": len(costs)}


def select_rows(dataset: Dataset, start: date | None, end: date | None,
                service: str | None = None) -> list[UsageRow]:
    if start is None or end is None:
        return []
    return [r for r in dataset["rows"] if (service is None or r["service"] == service)
            and start.isoformat() <= r["date"] <= end.isoformat()]


def data_range(dataset: Dataset) -> dict[str, str | None]:
    return {"start_date": dataset["dates"][0].isoformat() if dataset["dates"] else None,
            "end_date": dataset["dates"][-1].isoformat() if dataset["dates"] else None}


def quality_counts(issues: list[Issue], source_count: int, usable_count: int) -> dict[str, int]:
    def count(codes: set[str]) -> int:
        return len({i["source_row"] for i in issues if i["code"] in codes})

    return {"source_records": source_count, "usable_records": usable_count,
            "corrected_records": count({"normalized_identity", "invalid_metric"}),
            "excluded_records": count(EXCLUDED_CODES),
            "duplicate_records": count({"exact_duplicate"}),
            "conflicting_records": count({"conflicting_key"}),
            "incomplete_records": count({"missing_metric", "invalid_metric"})}


def quality_report(dataset: Dataset, start: date | None, end: date | None,
                   service: str | None) -> dict[str, Any]:
    selected = []
    unscoped = []
    for issue in dataset["issues"]:
        record = issue["record"]
        if not isinstance(record, dict) or issue["code"] in {"invalid_schema", "invalid_date", "invalid_identity"}:
            unscoped.append(issue)
        elif (service is None or str(record.get("service", "")).strip().lower() == service):
            if start is None or end is None or start.isoformat() <= record["date"] <= end.isoformat():
                selected.append(issue)
    # Unscopable errors remain visible even when filtering, never silently disappear.
    warnings = [{**i, "message": ISSUE_MESSAGES[i["code"]]} for i in selected + unscoped]
    return {"counts": quality_counts(dataset["issues"], dataset["source_rows"], len(dataset["rows"])),
            "counts_scope": "entire_source_dataset; categories overlap",
            "issue_counts_by_code": dict(Counter(i["code"] for i in dataset["issues"])),
            "warnings": warnings, "unscoped_warning_count": len(unscoped),
            "excluded_records": [w for w in warnings if w["code"] in EXCLUDED_CODES]}


def dashboard(dataset: Dataset, start: date | None, end: date | None,
              service: str | None = None) -> dict[str, Any]:
    services = [service] if service else dataset["services"]
    days = days_between(start, end) if start is not None and end is not None else []
    rows = select_rows(dataset, start, end, service)
    present = {(r["service"], r["date"]) for r in rows}
    missing = [{"service": s, "date": d.isoformat()} for s in services for d in days
               if (s, d.isoformat()) not in present]
    summary = summarize(rows)
    summary["expected_service_days"] = len(days) * len(services)
    summary["observed_service_days"] = len(present)
    quality = quality_report(dataset, start, end, service)
    quality["missing_service_days"] = missing
    performance = [{"service": s, **summarize([r for r in rows if r["service"] == s]),
                    "deterioration": deterioration([r for r in rows if r["service"] == s], start, end)} for s in services]
    effective = {"start_date": start.isoformat() if start else None,
                 "end_date": end.isoformat() if end else None}
    return {"data_range": data_range(dataset), "effective_date_range": effective,
            "status": "ok" if rows else "no_data",
            "available_services": dataset["services"],
            "filters": {**effective, "service": service},
            "summary": summary,
            "daily": [{"date": d.isoformat(), **summarize([r for r in rows if r["date"] == d.isoformat()])} for d in days],
            "services": performance, "insights": insights_for(performance),
            "insight_default_limit": DEFAULT_INSIGHT_LIMIT,
            "quality": quality}
