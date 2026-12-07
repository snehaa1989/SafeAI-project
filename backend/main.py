"""OpsPulse HTTP API. Calculations live in data.py."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request

from backend.data import Dataset, dashboard, data_range, normalize, quality_report, select_rows

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "service-usage.json"
Selection = tuple[str | None, date | None, date | None]


def resolve_filters(request: Request, service: str | None = None,
                    start_date: date | None = None, end_date: date | None = None) -> Selection:
    dataset: Dataset = request.app.state.dataset
    if service is not None:
        service = service.strip().lower()
        if service not in dataset["services"]:
            raise HTTPException(422, "Unknown service")
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must be on or before end_date")
    if not dataset["dates"]:
        if start_date or end_date:
            raise HTTPException(422, "Dataset has no date range to filter")
        return service, None, None
    start = start_date or dataset["dates"][0]
    end = end_date or dataset["dates"][-1]
    if start > end:
        raise HTTPException(422, "start_date must be on or before end_date")
    if start < dataset["dates"][0] or end > dataset["dates"][-1]:
        raise HTTPException(422, "Dates must be inside the dataset date range")
    return service, start, end


def create_app(data_path: Path = DATA_PATH) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Empty arrays are valid; unreadable files or malformed JSON fail startup clearly.
        app.state.dataset = normalize(json.loads(Path(data_path).read_text(encoding="utf-8")))
        yield

    app = FastAPI(title="OpsPulse", version="0.1.0", lifespan=lifespan,
                  description="Operations metrics from the supplied local service usage dataset.")

    @app.get("/api/health")
    def health(request: Request) -> dict[str, str]:
        dataset: Dataset = request.app.state.dataset
        status = "ready" if dataset["rows"] else "no_usable_data" if dataset["source_rows"] else "empty"
        return {"status": "ok", "application": "OpsPulse", "data_status": status}

    @app.get("/api/services")
    def get_services(request: Request) -> dict[str, Any]:
        dataset: Dataset = request.app.state.dataset
        return {"services": dataset["services"], "count": len(dataset["services"]),
                "data_range": data_range(dataset)}

    @app.get("/api/usage")
    def get_usage(request: Request, selection: Selection = Depends(resolve_filters)) -> dict[str, Any]:
        dataset: Dataset = request.app.state.dataset
        service, start, end = selection
        rows = select_rows(dataset, start, end, service)
        effective = {"start_date": start.isoformat() if start else None,
                     "end_date": end.isoformat() if end else None}
        return {"records": rows, "count": len(rows), "data_range": data_range(dataset),
                "effective_date_range": effective, "filters": {**effective, "service": service},
                "quality": quality_report(dataset, start, end, service)}

    @app.get("/api/dashboard")
    def get_dashboard(request: Request, selection: Selection = Depends(resolve_filters)) -> dict[str, Any]:
        service, start, end = selection
        return dashboard(request.app.state.dataset, start, end, service)

    return app


app = create_app()
