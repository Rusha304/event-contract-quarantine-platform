from __future__ import annotations

from collections import Counter, defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
async def dashboard_summary(session: AsyncSession = Depends(get_session)):
    repo = Repository(session)
    counts = await repo.dashboard_counts()
    results = list(await repo.list_validation_results(limit=500))
    quarantine = list(await repo.list_quarantined_events())
    producers = await EventProcessingService(session).producer_quality_all()
    top_failing = min(producers, key=lambda item: item["quality_score"], default=None)
    top_error = Counter(
        error.get("error_code", "unknown")
        for result in results
        for error in result.validation_errors_json
    ).most_common(1)
    success_rate = round((counts["valid_events"] / counts["total_events"]) * 100, 2) if counts["total_events"] else 100.0
    return {
        **counts,
        "quarantined_events": len(quarantine),
        "validation_success_rate": success_rate,
        "top_failing_producer": top_failing["producer"] if top_failing else None,
        "most_common_validation_error": top_error[0][0] if top_error else None,
        "sqs_quarantine_depth": SQSService().quarantine_depth().get("depth", 0),
        "s3_reports_generated": counts["reports_count"],
    }


@router.get("/recent-activity")
async def recent_activity(session: AsyncSession = Depends(get_session)):
    results = await Repository(session).list_recent_events(limit=20)
    return [
        {
            "type": "validation",
            "title": f"{item.event_type} from {item.producer}",
            "status": "valid" if item.valid else "quarantined",
            "severity": item.severity,
            "created_at": item.created_at.isoformat(),
        }
        for item in results
    ]


@router.get("/trends")
async def dashboard_trends(session: AsyncSession = Depends(get_session)):
    results = list(await Repository(session).list_validation_results(limit=500))
    buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"valid": 0, "invalid": 0})
    for item in results:
        key = item.created_at.strftime("%Y-%m-%d %H:00")
        buckets[key]["valid" if item.valid else "invalid"] += 1
    quality = await EventProcessingService(session).producer_quality_all()
    return {
        "event_validation_trend": [
            {"bucket": key, **value}
            for key, value in sorted(buckets.items())[-24:]
        ],
        "producer_quality_trend": [
            {
                "producer": item["producer"],
                "quality_score": item["quality_score"],
                "invalid_event_rate": item["invalid_event_rate"],
            }
            for item in quality
        ],
    }
