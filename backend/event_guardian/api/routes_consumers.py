from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.api.schemas import ImpactAnalyzePayload
from event_guardian.consumers.impact import analyze_consumer_impact
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(tags=["consumers", "impact"])


@router.get("/api/consumers")
async def list_consumers(session: AsyncSession = Depends(get_session)):
    items = await Repository(session).list_consumers()
    return [
        {
            "name": item.name,
            "owner_team": item.owner_team,
            "criticality": item.criticality,
            "description": item.description,
            "consumed_events": item.consumed_events_json,
            "required_fields": item.required_fields_json,
        }
        for item in items
    ]


@router.get("/api/consumers/{consumer_name}")
async def get_consumer(consumer_name: str, session: AsyncSession = Depends(get_session)):
    item = await Repository(session).get_consumer(consumer_name)
    if not item:
        raise HTTPException(status_code=404, detail="Consumer not found")
    return {
        "name": item.name,
        "owner_team": item.owner_team,
        "criticality": item.criticality,
        "description": item.description,
        "consumed_events": item.consumed_events_json,
        "required_fields": item.required_fields_json,
    }


@router.post("/api/impact/analyze")
async def impact_analyze(payload: ImpactAnalyzePayload, session: AsyncSession = Depends(get_session)):
    consumers = await Repository(session).list_consumers()
    return analyze_consumer_impact(consumers, payload.event_type, payload.payload, set(payload.changed_fields))
