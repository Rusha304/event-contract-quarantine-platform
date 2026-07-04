from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.api.schemas import EventBatchPayload, EventIngestPayload
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("")
async def post_event(payload: EventIngestPayload, session: AsyncSession = Depends(get_session)):
    return await EventProcessingService(session).ingest_event(payload.model_dump())


@router.post("/batch")
async def post_event_batch(payload: EventBatchPayload, session: AsyncSession = Depends(get_session)):
    service = EventProcessingService(session)
    return await service.ingest_batch([item.model_dump() for item in payload.events])


@router.get("/recent")
async def recent_events(session: AsyncSession = Depends(get_session)):
    results = await Repository(session).list_recent_events(limit=25)
    return [
        {
            "validation_id": item.id,
            "event_type": item.event_type,
            "event_version": item.event_version,
            "producer": item.producer,
            "valid": item.valid,
            "severity": item.severity,
            "created_at": item.created_at.isoformat(),
        }
        for item in results
    ]


@router.get("/validation-results")
async def validation_results(session: AsyncSession = Depends(get_session)):
    results = await Repository(session).list_validation_results(limit=100)
    return [
        {
            "validation_id": item.id,
            "event_type": item.event_type,
            "event_version": item.event_version,
            "producer": item.producer,
            "valid": item.valid,
            "severity": item.severity,
            "validation_errors": item.validation_errors_json,
            "validation_time_ms": item.validation_time_ms,
            "routed_to": item.routed_to,
            "redpanda_topic": item.redpanda_topic,
            "sqs_message_id": item.sqs_message_id,
            "created_at": item.created_at.isoformat(),
        }
        for item in results
    ]
