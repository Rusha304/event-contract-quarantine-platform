from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.producers.analytics import group_validation_errors
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(prefix="/api/producers", tags=["producers"])


@router.get("")
async def list_producers(session: AsyncSession = Depends(get_session)):
    repo = Repository(session)
    producers = await repo.list_producers()
    service = EventProcessingService(session)
    quality = {item["producer"]: item for item in await service.producer_quality_all()}
    return [
        {
            "name": producer.name,
            "owner_team": producer.owner_team,
            "service_tier": producer.service_tier,
            "description": producer.description,
            "quality": quality.get(producer.name, {}),
        }
        for producer in producers
    ]


@router.get("/{producer_name}")
async def get_producer(producer_name: str, session: AsyncSession = Depends(get_session)):
    repo = Repository(session)
    producer = await repo.get_producer(producer_name)
    if not producer:
        raise HTTPException(status_code=404, detail="Producer not found")
    quality = await EventProcessingService(session).producer_quality(producer_name)
    return {
        "name": producer.name,
        "owner_team": producer.owner_team,
        "service_tier": producer.service_tier,
        "description": producer.description,
        "quality": quality,
    }


@router.get("/{producer_name}/quality")
async def producer_quality(producer_name: str, session: AsyncSession = Depends(get_session)):
    return await EventProcessingService(session).producer_quality(producer_name)


@router.get("/{producer_name}/errors")
async def producer_errors(producer_name: str, session: AsyncSession = Depends(get_session)):
    results = [item for item in await Repository(session).list_validation_results(limit=500) if item.producer == producer_name]
    return group_validation_errors(results)
