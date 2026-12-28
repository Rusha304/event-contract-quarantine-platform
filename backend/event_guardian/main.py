from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

from event_guardian.api.routes_aws import router as aws_router
from event_guardian.api.routes_consumers import router as consumers_router
from event_guardian.api.routes_contracts import router as contracts_router
from event_guardian.api.routes_dashboard import router as dashboard_router
from event_guardian.api.routes_events import router as events_router
from event_guardian.api.routes_producers import router as producers_router
from event_guardian.api.routes_quarantine import router as quarantine_router
from event_guardian.api.routes_reports import router as reports_router
from event_guardian.aws.cloudwatch_metrics import CloudWatchMetricsPublisher
from event_guardian.config import get_settings
from event_guardian.streaming.publisher import PublishError
from event_guardian.utils.logging import configure_logging

settings = get_settings()
configure_logging()

app = FastAPI(title=settings.app_name, version="0.1.0")
registry = CollectorRegistry()
EVENT_COUNTER = Counter("event_guardian_events_total", "Total API events processed", registry=registry)
REQUEST_LATENCY = Histogram("event_guardian_request_latency_seconds", "API request latency", registry=registry)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(contracts_router)
app.include_router(events_router)
app.include_router(quarantine_router)
app.include_router(producers_router)
app.include_router(consumers_router)
app.include_router(reports_router)
app.include_router(aws_router)
app.include_router(dashboard_router)


@app.exception_handler(PublishError)
async def publish_failed(_: Request, exc: PublishError) -> JSONResponse:
    """The event was not delivered. 503 tells the caller that it is safe to retry."""
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}


@app.get("/metrics")
async def metrics() -> PlainTextResponse:
    EVENT_COUNTER.inc()
    return PlainTextResponse(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/metrics/summary")
async def metrics_summary() -> dict:
    return CloudWatchMetricsPublisher().summary()
